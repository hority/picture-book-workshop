import base64
import io
import logging
import os
import re
from datetime import datetime, timezone, timedelta
from flask import (
    Blueprint,
    Flask,
    current_app,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
    send_file,
    session,
)
from dotenv import load_dotenv
from flask_login import current_user, login_required, login_user, logout_user
from server.models import *
from server import db, begin_transaction
from PIL import Image as PILImage
from .services.ai_router import router
from .services.runtime_settings import (
    DEFAULT_IMAGE_MODEL,
    ai_model_options,
    ensure_settings_table_exists,
    GPT_IMAGE_QUALITY_OPTIONS,
    normalize_image_model,
    resolve_ai_runtime_settings,
    set_setting,
)
from server.models.user import UserSchema
import hashlib
from pathlib import Path
import requests
from io import BytesIO
import subprocess
from itsdangerous import BadData, URLSafeSerializer
from hmac import compare_digest
import qrcode
from uuid import uuid4
from .services.image_service import (
    generate_image_core,
    edit_image_core,
    resize_image_to_app_size,
    ImageGenerator,
)
from .services.story_service import (
    StoryRewriteError,
    generate_story_and_prompt,
    create_prompt_hint_messages,
    generate_story_core,
    create_chat_prompt,
    create_story_prompt,
    generate_missing_page_story,
    rewrite_stories_for_new_hero,
    rewrite_stories_with_instruction,
)

from .services.picturebook_prompts import speech_instructions as get_tts_instructions


import secrets

# Configure logger for this module
logger = logging.getLogger(__name__)

load_dotenv()

# 環境変数から設定を読み込む
image_size = os.getenv("IMAGE_SIZE", "1024x1024")
tts_model = router.cfg.ai.media.openai.tts_model
tts_voice = os.getenv("TTS_VOICE", "nova")
from server import cache_dir

speech_cache = Path(cache_dir) / "speech"
video_cache = Path(cache_dir) / "video"
# Directory containing fonts for subtitles
# Can be overridden by the FONTS_DIR environment variable
fonts_dir = Path(os.getenv("FONTS_DIR", str(Path(__file__).resolve().parent / "fonts")))
logger.info("Using subtitle fonts from %s (font: Rounded M+ 1c)", fonts_dir)


def ensure_page_video(page_obj: Page, language: str) -> Path:
    """Generate a fresh page video without using the cache."""
    if not page_obj.image_url:
        raise FileNotFoundError("Image not found")

    image_obj = Image.get(str(page_obj.image_url))
    if not image_obj:
        raise FileNotFoundError("Image not found")
    text = page_obj.story or ""
    if str(page_obj.page_number) == "0" and page_obj.picturebook:
        text = page_obj.picturebook.title or ""

    video_cache.mkdir(parents=True, exist_ok=True)
    cache_path = video_cache / f"{uuid4().hex}.mp4"

    import tempfile
    audio_path = None
    duration = 3.0
    if text.strip():
        speech_cache.mkdir(parents=True, exist_ok=True)
        sh = hashlib.sha1(text.encode("utf-8")).hexdigest()
        audio_path = speech_cache / f"{sh}.mp3"
        if not audio_path.exists():
            logger.info(
                "Creating speech for page %s with model=%s voice=%s text=%r",
                page_obj.key,
                tts_model,
                tts_voice,
                text,
            )
            speech = router.tts(text, voice=tts_voice, instructions=get_tts_instructions(language))
            speech.stream_to_file(str(audio_path))
            chars_header = speech.response.headers.get("openai-usage-characters") or speech.response.headers.get("x-openai-usage-characters")
            if chars_header:
                try:
                    chars = int(chars_header)
                    from types import SimpleNamespace
                    from .services.usage_service import record_api_usage

                    usage_obj = SimpleNamespace(prompt_tokens=chars, completion_tokens=0)
                    record_api_usage(current_user.key, tts_model, usage_obj)
                except Exception as e:
                    logger.warning("Failed to record TTS usage: %s", e)
        if audio_path.exists():
            try:
                result = subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "format=duration",
                        "-of",
                        "default=noprint_wrappers=1:nokey=1",
                        str(audio_path),
                    ]
                )
                duration = float(result.decode().strip())
            except Exception as e:
                raise RuntimeError(f"ffprobe failed: {e}")

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_img:
        img = PILImage.open(BytesIO(image_obj.data))
        img.save(tmp_img, format="JPEG")
        tmp_img_path = tmp_img.name

    try:
        from . import video_jobs

        video_jobs.render_page_video(
            Path(tmp_img_path),
            text,
            cache_path,
            duration,
            audio_path=audio_path,
            line_spacing=10,
            scroll=str(page_obj.page_number) != "0",
            outline=0,
            shadow=0,
            font_size=96 if str(page_obj.page_number) == "0" else 72,
        )
    finally:
        try:
            os.unlink(tmp_img_path)
        except FileNotFoundError:
            pass

    if not cache_path.exists():
        raise RuntimeError("Failed to create video")

    return cache_path


def format_ass_time(seconds: float) -> str:
    """Return ASS time format h:mm:ss.cs"""
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"

# timezone helpers
JST = timezone(timedelta(hours=9))


def to_utc(dt: datetime) -> datetime:
    """Ensure datetime is timezone-aware in UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_magic_serializer(purpose):
    return URLSafeSerializer(
        current_app.config["SECRET_KEY"], salt=f"workshop-{purpose}-v2",
        signer_kwargs={"digest_method": hashlib.sha256},
    )


def make_magic_ticket(mu, purpose):
    return get_magic_serializer(purpose).dumps({
        "link": mu.key,
        "event": mu.qr_key,
        "end": int(to_utc(mu.qr.end_at).timestamp()),
        "binding": hashlib.sha256(mu.ticket_nonce.encode("utf-8")).hexdigest(),
    })


def load_magic_ticket(token, purpose, qr_key=None):
    try:
        data = get_magic_serializer(purpose).loads(token)
    except BadData:
        return None
    if (
        not isinstance(data, dict)
        or type(data.get("link")) is not int
        or type(data.get("event")) is not int
        or type(data.get("end")) is not int
        or not isinstance(data.get("binding"), str)
        or data["end"] <= datetime.now(timezone.utc).timestamp()
    ):
        return None
    mu = db.session.get(MagicUser, data["link"])
    if (
        mu is None or mu.user is None or not mu.has_current_ticket_nonce
        or data["event"] != mu.qr_key
        or not compare_digest(
            data["binding"], hashlib.sha256(mu.ticket_nonce.encode("utf-8")).hexdigest()
        )
        or not active_magic_user(mu.user, qr_key)
    ):
        return None
    return mu


def sign_in_magic(mu):
    remaining = to_utc(mu.qr.end_at) - datetime.now(timezone.utc)
    if remaining <= timedelta(0):
        return "invalid", 403
    login_user(mu.user, remember=True, duration=remaining)
    return redirect(after_login_url(mu.user))


def generate_qr_base64(url: str) -> str:
    img = qrcode.make(url)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


app = Blueprint(
    "aibook",
    __name__,
    template_folder="templates",
    static_folder="static",
    static_url_path="/static",
)


def active_magic_user(user, qr_key=None):
    """Validate stable account linkage and the workshop window, including re-entry."""
    mu = MagicUser.query.filter_by(user_key=user.key).first()
    now = datetime.now(timezone.utc)
    if (
        user.status != 1 or mu is None or mu.qr is None
        or mu.user_id != user.id
        or (qr_key is not None and mu.qr_key != qr_key)
        or not (to_utc(mu.qr.start_at) <= now <= to_utc(mu.qr.end_at))
    ):
        return None
    return mu


@app.before_request
def validate_magic_session():
    if not current_user.is_authenticated:
        return None
    mu = MagicUser.query.filter_by(user_key=current_user.key).first()
    if (mu is not None or current_user.id.startswith("magic-")) and not active_magic_user(current_user):
        # Keep only the linked event destination for an explicit author switch.
        # The entry view still enforces the workshop window after logout.
        if (request.endpoint == "aibook.logout" and mu is not None
                and mu.qr is not None and mu.user_id == current_user.id):
            g.logout_magic_slug = mu.qr.slug
        logout_user()
        g.clear_magic_cookie = True
        # Expired cookies must not block a new workshop or a valid take-home link.
        if (request.endpoint or "").rsplit(".", 1)[-1] in PUBLIC_ENDPOINTS:
            return None
        if request.path.startswith((current_app.config.get("URL_PREFIX", "") + "/api/")):
            resp = jsonify({"error": "Workshop session expired"})
            resp.status_code = 401
        else:
            resp = redirect(url_for("aibook.login"))
        resp.delete_cookie("magic_auth")
        return resp


from .security import PUBLIC_ENDPOINTS, enforce_access
app.before_request(enforce_access)


@app.after_request
def refresh_magic_cookie(response):
    if getattr(g, "clear_magic_cookie", False):
        response.delete_cookie("magic_auth")
    if request.endpoint != "aibook.static":
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
    if response.status_code == 503:
        return response
    if current_user.is_authenticated:
        mu = active_magic_user(current_user)
        if mu and mu.has_current_ticket_nonce:
            token = make_magic_ticket(mu, "browser")
            response.set_cookie(
                "magic_auth", token, expires=to_utc(mu.qr.end_at), httponly=True,
                samesite="Lax", secure=(request.is_secure or current_app.config["SESSION_COOKIE_SECURE"]),
            )
    return response


@app.route("/api/language", methods=["GET", "POST"])
def language_setting():
    lang = session.get("language", "ja")
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        lang = data.get("language", "ja")
        if lang not in ("ja", "en"):
            return jsonify({"error": "invalid language"}), 400
        session["language"] = lang
    return jsonify({"language": lang})


# --------------
# ログイン機能
# --------------
@app.route("/login", methods=["GET", "POST"])
def login():
    """ログイン画面"""
    if request.method == "GET":
        # GETアクセスの場合はログイン画面を表示
        return render_template(
            "login.html",
            url_prefix=current_app.config["URL_PREFIX"],
            system_version=current_app.config["SYSTEM_VERSION"],
        )
    else:
        user_id = request.form["userid"]
        password = request.form["password"]
        candidate = User.query.filter_by(id=user_id, status=1).first()
        # Workshop identity is restored only by workshop-specific credentials.
        user = (
            User.auth(user_id, password)
            if candidate and not (
                candidate.id.startswith("magic-")
                or MagicUser.query.filter_by(user_key=candidate.key).first()
            )
            else None
        )
        if user:
            # ログイン成功
            login_user(user)
            return redirect(after_login_url(user))
        else:
            # ログイン失敗
            return render_template(
                "login.html",
                error_message="ユーザーIDまたはパスワードが間違っている可能性があります。",
                url_prefix=current_app.config["URL_PREFIX"],
                system_version=current_app.config["SYSTEM_VERSION"],
            )


@app.route("/logout")
def logout():
    """End this author session and return workshop users to name entry."""
    slug = getattr(g, "logout_magic_slug", None)
    if current_user.is_authenticated:
        mu = active_magic_user(current_user)
        if mu is not None:
            slug = mu.qr.slug
    logout_user()
    language = session.get("language")
    session.clear()
    if language in ("ja", "en"):
        session["language"] = language
    # Clear remembered login even when its account no longer loads. Flask-Login
    # deletes the cookie using the configured name, domain and path.
    session["_remember"] = "clear"
    destination = url_for("aibook.magic_qr", slug=slug) if slug else url_for("aibook.login")
    resp = redirect(destination)
    resp.delete_cookie("magic_auth")
    return resp


# ----------------------
# Magic QR Code
# ----------------------
@app.route("/magicqr/admin", methods=["GET", "POST"])
@login_required
def magicqr_admin():
    if current_user.id != "admin":
        return redirect(url_for("aibook.index"))
    if request.method == "POST":
        start_str = request.form.get("start")
        end_str = request.form.get("end")
        title = request.form.get("title")
        jst = JST
        start_at = (
            datetime.fromisoformat(start_str)
            .replace(tzinfo=jst)
            .astimezone(timezone.utc)
            if start_str
            else datetime.now(timezone.utc)
        )
        end_at = (
            datetime.fromisoformat(end_str).replace(tzinfo=jst).astimezone(timezone.utc)
        )
        MagicQRCode.create(start_at, end_at, title)
        return redirect(url_for("aibook.magicqr_admin"))
    qrs = MagicQRCode.query.order_by(MagicQRCode.key.desc()).all()
    jst = JST
    # Use the actual protocol and host from the admin client's request
    base_url = f"{request.scheme}://{request.host}"
    rotated_legacy = False
    for q in qrs:
        url = base_url + url_for("aibook.magic_qr", slug=q.slug)
        q.qr_image = generate_qr_base64(url)
        q.start_local = to_utc(q.start_at).astimezone(jst).strftime("%Y-%m-%dT%H:%M")
        q.end_local = to_utc(q.end_at).astimezone(jst).strftime("%Y-%m-%dT%H:%M")
        for u in q.users:
            if not u.has_current_ticket_nonce:
                u.ticket_nonce = MagicUser.new_ticket_nonce()
                rotated_legacy = True
            token = make_magic_ticket(u, "recovery")
            login_url = base_url + url_for("aibook.magic_qr_user", token=token)
            u.login_qr_image = generate_qr_base64(login_url)
            u.latest_title = PictureBook.get_latest_title(u.user_key)
    if rotated_legacy:
        db.session.commit()
    return render_template("magicqr_admin.html", qrs=qrs, base_url=base_url)


@app.route("/magicqr/delete/<int:key>", methods=["POST"])
@login_required
def magicqr_delete(key):
    if current_user.id != "admin":
        return redirect(url_for("aibook.index"))
    from .models.reuse_consent import ReuseConsent
    if ReuseConsent.query.filter_by(qr_key=key).first():
        return "同意記録のあるイベントは削除できません。終了日時を更新して受付を終了してください。", 409
    MagicQRCode.delete(key)
    return redirect(url_for("aibook.magicqr_admin"))


@app.route("/magicqr/update/<int:key>", methods=["POST"])
@login_required
def magicqr_update(key):
    if current_user.id != "admin":
        return redirect(url_for("aibook.index"))
    title = request.form.get("title")
    start_str = request.form.get("start")
    end_str = request.form.get("end")
    jst = JST
    start_at = (
        datetime.fromisoformat(start_str).replace(tzinfo=jst).astimezone(timezone.utc)
        if start_str
        else None
    )
    end_at = (
        datetime.fromisoformat(end_str).replace(tzinfo=jst).astimezone(timezone.utc)
        if end_str
        else None
    )
    MagicQRCode.update(key, title, start_at, end_at)
    return redirect(url_for("aibook.magicqr_admin"))


@app.route("/usage", methods=["GET"])
@login_required
def usage_summary():
    if current_user.id != "admin":
        return redirect(url_for("aibook.index"))

    start_str = request.args.get("start")
    end_str = request.args.get("end")
    start = datetime.fromisoformat(start_str) if start_str else None
    end = datetime.fromisoformat(end_str) if end_str else None

    query = db.session.query(ApiUsage, User.id).join(
        User, ApiUsage.user_key == User.key
    )
    if start:
        query = query.filter(ApiUsage.created_at >= start)
    if end:
        query = query.filter(ApiUsage.created_at <= end + timedelta(days=1))

    records = query.all()
    PRICES = {
        "gpt-image-2": {"in": 0.008, "out": 0.030},
        "gpt-image-1": {"in": 0.005, "out": 0.040},
        "gpt-4o-mini": {"in": 0.00015, "out": 0.00060},
        "gpt-5.6-luna": {"in": 0.00020, "out": 0.00120},
        # Standard text rates per 1K tokens; OpenAI model docs, 2026-11-05.
        "gpt-6-luna": {"in": 0.00010, "out": 0.00050},
    }

    summary = []
    for rec, user_id in records:
        price = PRICES.get(rec.model, {"in": 0, "out": 0})
        cost = (
            rec.prompt_tokens * price["in"] + rec.completion_tokens * price["out"]
        ) / 1000
        summary.append(
            {
                "user_id": user_id,
                "model": rec.model,
                "prompt_tokens": rec.prompt_tokens,
                "completion_tokens": rec.completion_tokens,
                "cost": cost,
            }
        )

    total_cost = sum(row["cost"] for row in summary)

    return render_template(
        "usage_admin.html",
        summary=summary,
        start=start_str or "",
        end=end_str or "",
        total_cost=total_cost,
    )


@app.route("/magic/<slug>", methods=["GET", "POST"])
def magic_qr(slug):
    qr = MagicQRCode.get_by_slug(slug)
    jst = JST
    if not qr:
        return render_template("magicqr_login.html", error="もうつかえないよ"), 404
    now = datetime.now(timezone.utc)
    start_at_utc = to_utc(qr.start_at)
    end_at_utc = to_utc(qr.end_at)
    if not (start_at_utc <= now <= end_at_utc):
        return (
            render_template(
                "magicqr_login.html",
                error="もうつかえないよ",
                title=qr.title,
                start=start_at_utc.astimezone(jst).strftime("%Y/%m/%d %H:%M"),
                end=end_at_utc.astimezone(jst).strftime("%Y/%m/%d %H:%M"),
            ),
            403,
        )

    cookie = request.cookies.get("magic_auth")
    if cookie:
        mu = load_magic_ticket(cookie, "browser", qr.key)
        if mu:
            return sign_in_magic(mu)

    if request.method == "POST":
        name = request.form["name"]
        user_id = "magic-" + secrets.token_hex(12)
        with begin_transaction() as ctx:
            user = User(id=user_id, name=name)
            # Workshop accounts never expose or persist a conventional password.
            user.set_password(secrets.token_urlsafe(32))
            ctx.add(user)
            ctx.flush()
            mu = MagicUser(
                qr_key=qr.key, user_key=user.key, user_id=user.id,
                ticket_nonce=MagicUser.new_ticket_nonce(),
            )
            ctx.add(mu)
            ctx.flush()
            link_key = mu.key
        return sign_in_magic(db.session.get(MagicUser, link_key))
    return render_template(
        "magicqr_login.html",
        error=None,
        title=qr.title,
        start=start_at_utc.astimezone(jst).strftime("%Y/%m/%d %H:%M"),
        end=end_at_utc.astimezone(jst).strftime("%Y/%m/%d %H:%M"),
    )


@app.route("/magic/user/<token>")
def magic_qr_user(token):
    """クッキー再発行用QRコード"""
    mu = load_magic_ticket(token, "recovery")
    if mu is None:
        return "invalid", 403
    return sign_in_magic(mu)


@app.route("/")
@login_required
def index():
    return render_template(
        "index.html",
        url_prefix=current_app.config["URL_PREFIX"],
        hide_page_controls=current_app.config.get("HIDE_PAGE_CONTROLS", True),
    )


# --------------
# ユーザー情報API
# --------------
@app.route("/api/current_user")
@login_required
def get_current_user():
    """ログイン中のユーザー情報取得"""
    user = UserSchema().dump(current_user)
    user["is_magic_user"] = active_magic_user(current_user) is not None
    return jsonify(user)


@app.route("/api/users", methods=["GET"])
@login_required
def get_users():
    include_deleted = request.args.get("include_deleted", "false").lower() == "true"
    users = User.list(include_deleted=include_deleted)
    users = UserSchema().dump(users, many=True)
    return jsonify(users)


@app.route("/api/users", methods=["POST"])
@login_required
def add_user():
    id = request.json["id"]
    name = request.json["name"]
    password = request.json["password"]

    new_user = User.add(id, name, password)
    new_user = UserSchema().dump(new_user)
    return jsonify(new_user)


@app.route("/api/users/<int:key>", methods=["PUT"])
@login_required
def update_user(key):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request data"}), 400
    # Participants, including magic-QR accounts, can only change their own
    # display name. Login IDs determine admin identity and must not be editable.
    if current_user.id != "admin" and (
        key != current_user.key or set(data) - {"name"}
    ):
        return jsonify({"error": "Forbidden"}), 403
    if set(data) - {"id", "name", "password"}:
        return jsonify({"error": "Invalid user fields"}), 400
    for field in ("id", "name", "password"):
        if field in data and not isinstance(data[field], str):
            return jsonify({"error": "Invalid user fields"}), 400
    if any(field in data and not data[field].strip() for field in ("id", "name")):
        return jsonify({"error": "ID and name must not be empty"}), 400
    if db.session.get(User, key) is None:
        return jsonify({"error": "User not found"}), 404
    user = User.update(key, data.get("id"), data.get("name"), data.get("password"))
    return jsonify(UserSchema().dump(user))


# --------------
# 絵本作成API
# --------------
@app.route("/api/picturebook", methods=["GET"])
@login_required
def get_picture_book_list():
    """絵本一覧取得"""
    picturebooks = PictureBook.get_list(current_user.key)
    return jsonify(picturebooks)


@app.route("/api/picturebook/all", methods=["GET"])
@login_required
def get_picture_book_list_all():
    """絵本一覧取得"""
    include_deleted = request.args.get("include_deleted", "false").lower() == "true"
    picturebooks = PictureBook.get_list_all(include_deleted=include_deleted)
    return jsonify(picturebooks)


@app.route("/api/picturebook/<int:key>", methods=["GET"])
@login_required
def get_picture_book(key):
    """絵本取得"""
    picturebook = PictureBook.get(key)
    return jsonify(picturebook)


@app.route("/api/picturebook", methods=["POST"])
@login_required
def add_picture_book():
    """本の作成"""
    title = request.json["title"]
    hero = request.json["hero"]
    user_story = request.json["user_story"]
    # AIでページ内容を作成する
    try:
        page_info = generate_story_and_prompt(
            title, hero, user_story, current_user.key, session.get('language', 'ja')
        )
    except StoryRewriteError:
        logger.warning("Story generation returned incomplete or invalid pages")
        return jsonify({"error": "おはなしを　つくれませんでした。もういちど　ためして　ください。"}), 502
    picturebook = PictureBook.add(current_user.key, title, hero, user_story, page_info)

    # 表紙の画像自動生成は行わない

    return jsonify(picturebook)


@app.route("/api/picturebook/<int:key>", methods=["PUT"])
@login_required
def update_picture_book(key):
    """本の情報の更新"""
    data = request.get_json(silent=True) or {}
    title = data.get("title", None)
    hero = data.get("hero", None)
    user_story = data.get("user_story", None)

    picture_book_obj = db.session.query(PictureBook).filter_by(key=key).first()
    if picture_book_obj is None or picture_book_obj.user_key != current_user.key:
        return jsonify({"error": "Picture book not found"}), 404

    if hero is not None:
        if not isinstance(hero, str) or not hero.strip():
            return jsonify({"error": "しゅじんこうを　かいて　ください"}), 400
        hero = hero.strip()

    if hero is not None and hero != picture_book_obj.hero:
        story_pages = [
            {
                "page_key": page.key,
                "page_number": page.page_number,
                "story": page.story or "",
            }
            for page in picture_book_obj.pages
            if str(page.page_number) != "0"
        ]
        story_summary = (
            user_story if user_story is not None else picture_book_obj.user_story
        )
        try:
            rewritten = rewrite_stories_for_new_hero(
                title if title is not None else picture_book_obj.title,
                picture_book_obj.hero,
                hero,
                story_summary,
                story_pages,
                current_user.key,
                session.get('language', 'ja'),
            )
        except StoryRewriteError as err:
            logger.warning("Story hero rewrite validation failed for book %s: %s", key, err)
            return jsonify({
                "error": "おはなしを　たもったまま　しゅじんこうを　かえられませんでした。もういちど　ためしてください"
            }), 502
        except Exception:
            logger.exception("Story hero rewrite failed for book %s", key)
            return jsonify({
                "error": "しゅじんこうの　へんこうちゅうに　エラーが　おきました"
            }), 502

        picturebook = PictureBook.update_with_page_stories(
            key,
            hero,
            rewritten["stories"],
            title=title,
            user_story=rewritten["user_story"],
        )
        return jsonify(picturebook)

    picturebook = PictureBook.update(key, title, hero, user_story)
    return jsonify(picturebook)


@app.route("/api/page/<int:key>", methods=["PUT"])
@login_required
def update_page(key):
    """ページの情報の更新"""
    story = request.json.get("story", None)
    prompt = request.json.get("prompt", None)
    image_url = request.json.get("image_url", None)
    page_obj = db.session.query(Page).filter_by(key=key).first()
    if not page_obj:
        return jsonify({"error": "Page not found"}), 404

    old_story = page_obj.story or ""
    old_image_key = page_obj.image_url
    old_image_bytes = None
    if old_image_key:
        img_obj = Image.get(str(old_image_key))
        if img_obj:
            old_image_bytes = img_obj.data

    if image_url is not None:
        image_key = str(image_url)
        image = Image.get(image_key)
        if image is not None:
            prompt = image.prompt

    page = Page.update(key, story, prompt, image_url)

    if story is not None and story != old_story:
        h = hashlib.sha1(old_story.encode("utf-8")).hexdigest()
        cache_file = speech_cache / f"{h}.mp3"
        if cache_file.exists():
            cache_file.unlink()

    if (story is not None and story != old_story) or (
        image_url is not None and image_url != old_image_key
    ):
        if old_image_bytes is not None:
            vh = hashlib.sha1(old_image_bytes + old_story.encode("utf-8")).hexdigest()
            vfile = video_cache / f"{vh}.mp4"
            if vfile.exists():
                vfile.unlink()

    return jsonify(page)


@app.route("/api/page/<int:key>/story/rewrite", methods=["POST"])
@login_required
def rewrite_page_story(key):
    """Rewrite one story page or every story page from a user's instruction."""
    data = request.get_json(silent=True) or {}
    instruction = data.get("instruction")
    scope = data.get("scope", "page")
    if not isinstance(instruction, str) or not instruction.strip():
        return jsonify({"error": "どんな　おはなしに　かえるか　かいて　ください"}), 400
    instruction = instruction.strip()
    if len(instruction) > 500:
        return jsonify({"error": "おはなしの　へんこうは　500もじまでに　してください"}), 400
    if scope not in {"page", "all"}:
        return jsonify({"error": "おはなしを　かえる　はんいが　ただしくありません"}), 400

    page_obj = db.session.query(Page).filter_by(key=key).first()
    if (
        page_obj is None
        or str(page_obj.page_number) == "0"
        or page_obj.picturebook is None
        or page_obj.picturebook.user_key != current_user.key
    ):
        return jsonify({"error": "Page not found"}), 404

    book = page_obj.picturebook
    story_pages = sorted(
        (
            {
                "page_key": page.key,
                "page_number": page.page_number,
                "story": page.story or "",
            }
            for page in book.pages
            if str(page.page_number) != "0"
        ),
        key=lambda page: int(page["page_number"]),
    )
    try:
        rewritten = rewrite_stories_with_instruction(
            book.title,
            book.hero,
            book.user_story,
            story_pages,
            instruction,
            scope,
            current_user.key,
            target_page_key=key if scope == "page" else None,
            language=session.get('language', 'ja'),
        )
    except StoryRewriteError as err:
        logger.warning("Instruction story rewrite validation failed for page %s: %s", key, err)
        return jsonify({
            "error": "おはなしを　うまく　かえられませんでした。もういちど　ためしてください"
        }), 502
    except Exception:
        logger.exception("Instruction story rewrite failed for page %s", key)
        return jsonify({"error": "おはなしを　かえている　とちゅうで　エラーが　おきました"}), 502

    picturebook = PictureBook.update_story_pages(
        book.key,
        rewritten["stories"],
        user_story=rewritten["user_story"] if scope == "all" else None,
    )
    return jsonify(picturebook)


@app.route("/api/picturebook/<int:book_key>/page", methods=["POST"])
@login_required
def add_page(book_key):
    """Add a new page before or after the specified page."""
    position = request.json.get("position")
    ref_page_number = int(request.json.get("page_number"))
    if position not in {"before", "after"}:
        return jsonify({"error": "Invalid position"}), 400

    book = db.session.query(PictureBook).filter_by(key=book_key, user_key=current_user.key).first()
    if not book:
        return jsonify({"error": "Book not found"}), 404

    new_page_number = ref_page_number if position == "before" else ref_page_number + 1
    pages = (
        db.session.query(Page)
        .filter_by(book_key=book_key)
        .order_by(Page.page_number.asc())
        .all()
    )
    stories = {int(p.page_number): p.story or "" for p in pages}
    stories[new_page_number] = ""
    try:
        data = generate_missing_page_story(
            book.title, book.hero, stories, new_page_number, current_user.key, session.get('language', 'ja')
        )
    except StoryRewriteError:
        logger.warning("Invalid generated page for book %s", book_key)
        return jsonify({"error": "おはなしを　つくれませんでした。もういちど　ためしてください"}), 502
    story_data = data.get(f"story{new_page_number}", "")
    if isinstance(story_data, dict):
        story = story_data.get("story", "")
    else:
        story = story_data
    page = Page.insert(book_key, new_page_number, story=story, prompt="", image_url="")
    return jsonify(page)


@app.route("/api/page/<int:key>", methods=["DELETE"])
@login_required
def delete_page(key):
    """Delete a page"""
    page = db.session.query(Page).filter_by(key=key).first()
    if not page or page.page_number == "0" or page.picturebook.user_key != current_user.key:
        return jsonify({"error": "Page not found"}), 404
    Page.delete(key)
    return jsonify({"status": "ok"})


UPLOAD_IMAGE_FORMATS = ("JPEG", "PNG", "GIF", "BMP", "WEBP", "HEIF", "AVIF", "ICO", "TIFF")
MAX_UPLOAD_IMAGE_PIXELS = 50_000_000
MAX_UPLOAD_IMAGE_SIDE = 16_384


class InvalidImageUpload(ValueError):
    pass


def open_uploaded_image(file):
    """Validate dimensions and detected format before decoding image pixels."""
    try:
        with PILImage.open(file.stream, formats=UPLOAD_IMAGE_FORMATS) as source:
            width, height = source.size
            if (
                not (0 < width <= MAX_UPLOAD_IMAGE_SIDE and 0 < height <= MAX_UPLOAD_IMAGE_SIDE)
                or width * height > MAX_UPLOAD_IMAGE_PIXELS
            ):
                raise InvalidImageUpload("Image dimensions exceed the upload limit")
            return source.convert("RGBA")
    except (OSError, PILImage.DecompressionBombError) as exc:
        raise InvalidImageUpload("Unsupported or invalid image") from exc


@app.route("/api/image/upload", methods=["POST"])
@login_required
def upload_image():
    """ユーザーがアップロードした画像を保存"""
    if "image" not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    file = request.files["image"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    try:
        # 画像を読み込み
        img = open_uploaded_image(file)

        # 中央で正方形に切り取り
        width, height = img.size
        crop_size = min(width, height)
        left = (width - crop_size) // 2
        top = (height - crop_size) // 2
        img = img.crop((left, top, left + crop_size, top + crop_size))

        # 512x512 PNG に変換
        img = img.resize((512, 512), PILImage.Resampling.LANCZOS)
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)

        b64_image = base64.b64encode(buffer.getvalue()).decode("utf-8")
        new_key = Image.add(current_user.key, b64_image, "")
        return jsonify({"key": new_key})
    except InvalidImageUpload as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        logger.error(f"Error uploading image: {str(e)}")
        return jsonify({"error": "Failed to process image"}), 500


@app.route("/api/page/<int:key>/image", methods=["POST"])
@login_required
def create_image(key):
    """画像の作成"""
    original_prompt = request.json["prompt"]
    use_image = request.json.get("use_image", True)
    logger.info(
        f"Creating image for page {key}, original prompt: '{original_prompt}', use_image: {use_image}"
    )

    prompt = original_prompt
    # Get page and book information to include hero in prompt
    page_obj = db.session.query(Page).filter_by(key=key).first()
    if page_obj and page_obj.picturebook and page_obj.picturebook.hero:
        # Prepend hero description to maintain consistency
        prompt = f"{page_obj.picturebook.hero}, {prompt}"
        logger.info(f"Hero added to prompt. Final prompt: '{prompt}'")
    else:
        logger.info(
            f"No hero found or no book associated. Using original prompt: '{prompt}'"
        )

    # Check if page already has an image and use inpainting if requested
    if use_image and page_obj and page_obj.image_url and page_obj.image_url.strip():
        logger.info(
            f"Existing image found for page {key}: {page_obj.image_url}. Using inpainting."
        )
        # Use existing image as base for inpainting with full image dimensions
        existing_image_key = page_obj.image_url

        # Get the existing image to determine its dimensions
        existing_image = Image.get(existing_image_key)
        if existing_image:
            img = PILImage.open(io.BytesIO(existing_image.data))
            width, height = img.size
            b64_image = edit_image_core(
                existing_image_key, prompt, 0, 0, width, height, current_user.key
            )
            if b64_image is None:
                logger.warning(
                    f"Inpainting failed for page {key}, falling back to new image generation"
                )
                b64_image = generate_image_core(prompt, current_user.key)
        else:
            logger.warning(
                f"Could not load existing image {existing_image_key}, creating new image"
            )
            b64_image = generate_image_core(prompt, current_user.key)
    else:
        logger.info(f"No existing image for page {key}, creating new image")
        b64_image = generate_image_core(prompt, current_user.key)

    # アプリケーション統一サイズにリサイズ
    b64_image = resize_image_to_app_size(b64_image)
    new_key = Image.add(current_user.key, b64_image, prompt)
    Page.update(key, prompt=prompt, image_url=f"{new_key}")
    return jsonify({"key": new_key})


@app.route("/api/page/<int:key>/hint", methods=["POST"])
@login_required
def generate_prompt_hint(key):
    """ページ用のプロンプトヒントの生成"""
    try:
        # ページ情報を取得
        page_obj = db.session.query(Page).filter_by(key=key).first()
        if not page_obj:
            return jsonify({"error": "Page not found"}), 404

        # 絵本情報を取得
        book_obj = page_obj.picturebook
        if not book_obj:
            return jsonify({"error": "Book not found"}), 404

        # AIにプロンプトヒントを生成してもらう
        messages = create_prompt_hint_messages(
            book_obj.title, book_obj.hero, page_obj.story, session.get('language', 'ja')
        )

        completion = router.llm_chat(messages, temperature=0.7)
        from .services.usage_service import record_api_usage

        record_api_usage(current_user.key, resolve_ai_runtime_settings(router.cfg)["llm_model"], completion.usage)

        hint_prompt = completion.choices[0].message.content.strip()
        logger.info(f"Generated prompt hint for page {key}: '{hint_prompt}'")

        return jsonify({"prompt": hint_prompt})

    except Exception as e:
        logger.error(f"Error generating prompt hint for page {key}: {str(e)}")
        return jsonify({"error": "プロンプトヒントの生成中にエラーが発生しました"}), 500


@app.route("/api/page/<int:key>/speech", methods=["GET"])
@login_required
def get_page_speech(key):
    """指定ページのストーリーを読み上げ音声として返す"""
    page_obj = db.session.query(Page).filter_by(key=key).first()
    if not page_obj:
        return jsonify({"error": "Page not found"}), 404

    text = page_obj.story or ""
    if str(page_obj.page_number) == "0" and page_obj.picturebook:
        text = page_obj.picturebook.title or ""
    if not text.strip():
        return jsonify({"error": "Story is empty"}), 400

    # Determine current language for TTS instructions and cache key
    lang = session.get("language", "ja")

    speech_cache.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1(f"{lang}:{text}".encode("utf-8")).hexdigest()
    cache_path = speech_cache / f"{h}.mp3"

    if not cache_path.exists():
        try:
            logger.info(
                "Creating speech for page %s with model=%s voice=%s text=%r",
                key,
                tts_model,
                tts_voice,
                text,
            )
            instructions = get_tts_instructions(lang)
            speech = router.tts(text, voice=tts_voice, instructions=instructions)
            speech.stream_to_file(str(cache_path))

            # record usage if header is available
            chars_header = speech.response.headers.get(
                "openai-usage-characters"
            ) or speech.response.headers.get("x-openai-usage-characters")
            if chars_header:
                try:
                    chars = int(chars_header)
                    from types import SimpleNamespace
                    from .services.usage_service import record_api_usage

                    usage_obj = SimpleNamespace(
                        prompt_tokens=chars,
                        completion_tokens=0,
                    )
                    record_api_usage(current_user.key, tts_model, usage_obj)
                except Exception as e:
                    logger.warning(f"Failed to record TTS usage: {e}")
        except Exception as e:
            logger.error(f"Error generating speech for page {key}: {e}")
            return jsonify({"error": "Failed to generate speech"}), 500

    if not cache_path.exists():
        logger.error(f"Speech file missing for page {key} at {cache_path}")
        return jsonify({"error": "Failed to generate speech"}), 500

    return send_file(cache_path, mimetype="audio/mpeg")


@app.route("/api/page/<int:key>/video", methods=["GET"])
@login_required
def get_page_video(key):
    """Return page video file, generating it if necessary."""
    page_obj = db.session.query(Page).filter_by(key=key).first()
    if not page_obj or page_obj.picturebook.user_key != current_user.key:
        return jsonify({"error": "Page not found"}), 404
    try:
        cache_path = ensure_page_video(page_obj, session.get('language', 'ja'))
    except FileNotFoundError:
        return jsonify({"error": "Image not found"}), 404
    except Exception as e:
        logger.error("Failed to create video for page %s: %s", key, e)
        return jsonify({"error": "Failed to create video"}), 500

    return send_file(cache_path, mimetype="video/mp4")


@app.route("/api/page/<int:key>/video_url", methods=["GET"])
@login_required
def get_page_video_url(key):
    """Return URL for the cached page video, generating it if needed."""
    page_obj = db.session.query(Page).filter_by(key=key).first()
    if not page_obj or page_obj.picturebook.user_key != current_user.key:
        return jsonify({"error": "Page not found"}), 404
    try:
        cache_path = ensure_page_video(page_obj, session.get('language', 'ja'))
    except FileNotFoundError:
        return jsonify({"error": "Image not found"}), 404
    except Exception as e:
        logger.error("Failed to create video for page %s: %s", key, e)
        return jsonify({"error": "Failed to create video"}), 500

    url = url_for("aibook.download_page_video", filename=cache_path.name)
    player_url = url_for("aibook.player", filename=cache_path.name)
    return jsonify({"url": url, "player_url": player_url})


@app.route("/api/page_video/<path:filename>", methods=["GET"])
@login_required
def download_page_video(filename):
    """Serve cached page videos"""
    safe_name = os.path.basename(filename)
    path = video_cache / safe_name
    if not path.exists():
        return jsonify({"error": "Video not found"}), 404
    return send_file(path, mimetype="video/mp4", conditional=True)


@app.route("/api/page/<int:key>/video_log", methods=["GET"])
@login_required
def get_page_video_log(key):
    """Return the ffmpeg log for a generated page video"""
    page_obj = db.session.query(Page).filter_by(key=key).first()
    if not page_obj or not page_obj.image_url:
        return jsonify({"error": "Image not found"}), 404

    image_obj = Image.get(str(page_obj.image_url))
    if not image_obj:
        return jsonify({"error": "Image not found"}), 404

    img_bytes = image_obj.data
    text = page_obj.story or ""
    if str(page_obj.page_number) == "0" and page_obj.picturebook:
        text = page_obj.picturebook.title or ""
    text_bytes = text.encode("utf-8")
    h = hashlib.sha1(img_bytes + text_bytes).hexdigest()
    cache_path = video_cache / f"{h}.mp4"
    log_path = cache_path.with_suffix(".log")
    if not log_path.exists():
        return jsonify({"error": "Log not found"}), 404
    return send_file(log_path, mimetype="text/plain")


@app.route("/api/picturebook/<int:key>/video_cache", methods=["GET"])
@login_required
def list_video_cache(key):
    book = db.session.query(PictureBook).filter_by(key=key).first()
    if not book or book.user_key != current_user.key:
        return jsonify({"error": "Picture book not found"}), 404
    pages = (
        db.session.query(Page)
        .filter_by(book_key=key)
        .order_by(Page.page_number.asc())
        .all()
    )
    result = []
    for p in pages:
        exists = False
        if p.image_url:
            img = Image.get(str(p.image_url))
            if img:
                text = p.story or ""
                if str(p.page_number) == "0" and p.picturebook:
                    text = p.picturebook.title or ""
                h = hashlib.sha1(img.data + text.encode("utf-8")).hexdigest()
                path = video_cache / f"{h}.mp4"
                exists = path.exists()
        result.append({"key": p.key, "page_number": p.page_number, "exists": exists})
    return jsonify(result)


@app.route("/api/page/<int:key>/video_cache", methods=["DELETE"])
@login_required
def delete_page_video_cache(key):
    page = db.session.query(Page).filter_by(key=key).first()
    if not page or page.picturebook.user_key != current_user.key:
        return jsonify({"error": "Page not found"}), 404
    if not page.image_url:
        return jsonify({"removed": False})
    img = Image.get(str(page.image_url))
    if not img:
        return jsonify({"removed": False})
    text = page.story or ""
    if str(page.page_number) == "0" and page.picturebook:
        text = page.picturebook.title or ""
    h = hashlib.sha1(img.data + text.encode("utf-8")).hexdigest()
    cache_path = video_cache / f"{h}.mp4"
    log_path = cache_path.with_suffix(".log")
    removed = False
    if cache_path.exists():
        cache_path.unlink()
        removed = True
    if log_path.exists():
        log_path.unlink()
    return jsonify({"removed": removed})


@app.route("/api/picturebook/<int:key>/final_video", methods=["GET"])
@login_required
def get_final_video_status(key):
    """Return whether the final concatenated video exists and its URL"""
    from . import video_jobs
    book = db.session.query(PictureBook).filter_by(key=key).first()
    if not book or book.user_key != current_user.key:
        return jsonify({"error": "Picture book not found"}), 404

    job = (
        db.session.query(Job)
        .filter_by(book_id=key)
        .order_by(Job.created_at.desc())
        .first()
    )
    if not job or not job.download_url:
        return jsonify({"exists": False})

    path = Path(job.download_url)
    if not path.exists():
        return jsonify({"exists": False})

    url = url_for("aibook.download_video", filename=path.name)
    player_url = url_for("aibook.player", filename=path.name)
    return jsonify({"exists": True, "url": url, "player_url": player_url})


@app.route("/api/picturebook/<int:key>/final_video", methods=["DELETE"])
@login_required
def delete_final_video(key):
    """Delete concatenated video for a picture book"""
    book = db.session.query(PictureBook).filter_by(key=key).first()
    if not book or book.user_key != current_user.key:
        return jsonify({"error": "Picture book not found"}), 404
    job = (
        db.session.query(Job)
        .filter_by(book_id=key)
        .order_by(Job.created_at.desc())
        .first()
    )
    if not job or not job.download_url:
        return jsonify({"removed": False})
    path = Path(job.download_url)
    removed = False
    if path.exists():
        path.unlink()
        removed = True
    log_path = path.with_suffix(".log")
    if log_path.exists():
        log_path.unlink()
    job.download_url = None
    db.session.commit()
    return jsonify({"removed": removed})


@app.route("/api/image", methods=["POST"])
@login_required
def create_single_image():
    """画像の作成"""
    prompt = request.json["prompt"]
    logger.info(f"Creating single image with prompt: '{prompt}'")
    b64_image = generate_image_core(prompt, current_user.key)
    # アプリケーション統一サイズにリサイズ
    b64_image = resize_image_to_app_size(b64_image)
    new_key = Image.add(current_user.key, b64_image, prompt)
    return jsonify({"key": new_key})


@app.route("/api/image/<uuid:key>/edit", methods=["POST"])
@login_required
def edit_image(key):
    """画像の編集"""
    try:
        # 入力パラメータのバリデーション
        if not request.json:
            return jsonify({"error": "Invalid request data"}), 400

        prompt = request.json.get("prompt")
        left = request.json.get("left")
        top = request.json.get("top")
        width = request.json.get("width")
        height = request.json.get("height")
        input_fidelity = request.json.get("input_fidelity")

        # 必須パラメータのチェック
        if not prompt:
            return jsonify({"error": "Missing required parameters"}), 400

        # 座標が省略された場合は画像全体を対象にする
        if left is None or top is None or width is None or height is None:
            image = Image.get(str(key))
            if image is None:
                return jsonify({"error": "Image not found"}), 404

            with PILImage.open(io.BytesIO(image.data)) as img:
                left, top = 0, 0
                width, height = img.size

        logger.info(
            f"Editing image {key} with prompt: '{prompt}', coords: ({left},{top},{width},{height})"
        )
        # 画像編集を実行
        b64_image = edit_image_core(
            str(key), prompt, left, top, width, height, current_user.key, input_fidelity
        )

        # edit_image_coreがNoneを返した場合のハンドリング
        if b64_image is None:
            return jsonify({"error": "Image not found or edit failed"}), 404

        # アプリケーション統一サイズにリサイズ
        b64_image = resize_image_to_app_size(b64_image)

        new_key = Image.add(current_user.key, b64_image, prompt)
        return jsonify({"key": new_key})

    except Exception as e:
        # エラーログを出力（詳細な情報を含む）
        request_data = {
            "key": str(key),
            "prompt": prompt,
            "left": left,
            "top": top,
            "width": width,
            "height": height,
            "input_fidelity": input_fidelity,
        }
        logger.error(
            f"Error in edit_image with request data {request_data}: {str(e)}",
            exc_info=True,
        )
        return jsonify({"error": "Internal server error during image editing"}), 500


# キャッシュディレクトリの設定
from server import cache_dir

CACHE_DIR = Path(cache_dir)


@app.route("/api/image/<uuid:key>.png", methods=["GET"])
@login_required
def get_image(key):
    """画像を取得（キャッシュ機能付き）"""
    # キャッシュディレクトリが存在しない場合は作成
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    # キャッシュのパスを生成 (UUID文字列を使用)
    cache_path = CACHE_DIR / f"{key}.png"

    # キャッシュが存在する場合はそれを返す
    if cache_path.exists():
        return send_file(cache_path, mimetype="image/png")

    # キャッシュが存在しない場合は画像を生成してキャッシュに保存
    image = Image.get(str(key))
    if image is not None:
        # バイナリデータをPILImageに変換
        img_data = io.BytesIO(image.data)
        pil_image = PILImage.open(img_data)

        # キャッシュに保存
        pil_image.save(cache_path, "PNG")

        # キャッシュから画像を返す
        return send_file(cache_path, mimetype="image/png")
    else:
        return "Image not found", 404


@app.route("/api/image", methods=["GET"])
@login_required
def get_image_list():
    images = Image.get_user_list(current_user.key)
    return jsonify(images)


# --------------
# PDF出力API
# --------------
from server.print_service import (
    export_pdf_portrait,
    export_pdf_landscape,
    is_prohibited_char,
)


from .sharing import require_pdf_access, picturebook_share
app.add_url_rule(
    "/api/picturebook/<int:key>/share", "picturebook_share", picturebook_share, methods=["GET"]
)


@app.route("/api/picturebook/<int:key>.pdf", methods=["GET"])
def export_pdf(key):
    require_pdf_access(key)
    border_color = request.args.get("borderColor")
    return export_pdf_portrait(key, border_color)


@app.route("/api/picturebook/<int:key>-landscape.pdf", methods=["GET"])
def export_pdf_landscape_route(key):
    require_pdf_access(key)
    border_color = request.args.get("borderColor")
    return export_pdf_landscape(key, border_color)


@app.route("/api/qrcode", methods=["GET"])
def generate_qrcode_image():
    """Generate QR code image for given data."""
    data = request.args.get("data")
    size_str = request.args.get("size", "100x100")
    if not data:
        return "data parameter required", 400
    try:
        width, height = (int(x) for x in size_str.split("x"))
    except Exception:
        width, height = 100, 100
    img = qrcode.make(data)
    img = img.resize((width, height))
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


@app.route("/api/story/generate")
@login_required
def generate_story():
    title = request.args.get("t", default="うさぎとかめ", type=str)
    scene = request.args.get("s", default="森", type=str)
    hero = request.args.get("h", default="うさぎとかめ", type=str)
    user_story = request.args.get(
        "p", default="うさぎとかめがかけっこしている", type=str
    )
    result, usage = generate_story_core(title, scene, hero, user_story, session.get('language', 'ja'))
    from .services.usage_service import record_api_usage

    record_api_usage(current_user.key, resolve_ai_runtime_settings(router.cfg)["llm_model"], usage)
    return result


@app.route("/api/chat", methods=["POST"])
@login_required
def chat():
    messages = create_chat_prompt(request.json["messages"], session.get('language', 'ja'))
    completion = router.llm_chat(
        messages,
        temperature=0.0,
    )
    result = completion.choices[0].message.content
    from .services.usage_service import record_api_usage

    record_api_usage(current_user.key, resolve_ai_runtime_settings(router.cfg)["llm_model"], completion.usage)
    messages = [x for x in messages if x["role"] != "system"] + [
        {"role": "assistant", "content": result}
    ]
    return jsonify(messages)


@app.route("/api/admin/logs", methods=["GET"])
@login_required
def get_logs():
    """管理者用のログ取得API"""
    if current_user.id != "admin":
        return jsonify({"error": "Unauthorized"}), 403

    # Operational logs can include access tokens, prompts, or participant data.
    # Keep the admin screen intact without exposing host logs through HTTP.
    return jsonify({"logs": ["Server logs are available to operators only."]})


@app.route("/api/admin/settings", methods=["GET"])
@login_required
def get_settings():
    """管理者用の設定情報取得API"""
    if current_user.id != "admin":
        return jsonify({"error": "Unauthorized"}), 403

    runtime_settings = resolve_ai_runtime_settings(router.cfg)
    settings = {
        "imageGenerator": ImageGenerator.active_generator(),
        "chatModel": runtime_settings.get("llm_model"),
        "imageModel": runtime_settings.get("image_model"),
        "imageSize": os.getenv("IMAGE_SIZE", "1024x1024"),
        "imageQuality": runtime_settings.get("gpt_image_quality"),
        "customText": runtime_settings.get("custom_text", ""),
        "imageQualityOptions": list(GPT_IMAGE_QUALITY_OPTIONS),
        **ai_model_options(router.cfg, runtime_settings),
    }
    return jsonify(settings)


@app.route("/api/admin/settings", methods=["POST"])
@login_required
def update_settings():
    """管理者用の設定更新API"""
    if current_user.id != "admin":
        return jsonify({"error": "Unauthorized"}), 403

    payload = request.get_json(silent=True) or {}
    mapping = {
        "chatModel": "llm_model",
        "imageModel": "image_model",
        "imageQuality": "gpt_image_quality",
        "customText": "custom_text",
    }

    updates = payload.get("settings") if isinstance(payload.get("settings"), dict) else payload
    if not isinstance(updates, dict):
        return jsonify({"error": "Invalid payload"}), 400

    ensure_settings_table_exists()
    saved = {}
    for input_key, raw_value in updates.items():
        key = mapping.get(input_key, input_key)
        if raw_value is None:
            continue
        value = str(raw_value).strip()

        if key == "gpt_image_quality":
            normalized_quality = value.lower()
            if normalized_quality not in GPT_IMAGE_QUALITY_OPTIONS:
                return jsonify({
                    "error": "Invalid imageQuality",
                    "allowed": list(GPT_IMAGE_QUALITY_OPTIONS),
                }), 400
            value = normalized_quality

        if key == "image_model":
            value = normalize_image_model(value or DEFAULT_IMAGE_MODEL)

        if set_setting(key, value):
            saved[key] = value

    return jsonify({"saved": saved})


@app.route("/api/picturebook/<int:key>/video", methods=["POST"])
@login_required
def start_picture_book_video(key):
    """Start asynchronous video generation for a picture book"""
    from . import video_jobs

    pb = db.session.query(PictureBook).filter_by(key=key).first()
    if not pb or pb.user_key != current_user.key:
        return jsonify({"error": "Picture book not found"}), 404
    if not pb.is_complete:
        return jsonify({"error": "Book incomplete"}), 400

    try:
        job_id = video_jobs.start_job(key)
    except ValueError:
        return jsonify({"error": "Book incomplete"}), 400

    job = Job.query.get(job_id)
    download_url = None
    player_url = None
    if job.download_url and Path(job.download_url).exists():
        name = Path(job.download_url).name
        download_url = url_for("aibook.download_video", filename=name)
        player_url = url_for("aibook.player", filename=name)
    return jsonify(
        {
            "job_id": job.id,
            "status": job.status,
            "progress": job.progress,
            "download_url": download_url,
            "player_url": player_url,
        }
    )


@app.route("/api/video_job/<job_id>", methods=["GET"])
@login_required
def get_video_job(job_id):
    job = Job.query.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    download_url = None
    player_url = None
    if job.download_url and Path(job.download_url).exists():
        name = Path(job.download_url).name
        download_url = url_for("aibook.download_video", filename=name)
        player_url = url_for("aibook.player", filename=name)
    return jsonify(
        {
            "status": job.status,
            "progress": job.progress,
            "message": job.message,
            "download_url": download_url,
            "player_url": player_url,
        }
    )


@app.route("/api/video/<path:filename>", methods=["GET"])
@login_required
def download_video(filename):
    """Serve rendered book videos"""
    from . import video_jobs

    safe_name = os.path.basename(filename)
    path = Path(video_jobs.VIDEOS_DIR) / safe_name
    if not path.exists():
        return jsonify({"error": "Video not found"}), 404
    return send_file(path, mimetype="video/mp4", conditional=True)


@app.route("/video/<path:filename>")
def serve_video(filename):
    """Serve video files with Range support from cache or final output."""
    from . import video_jobs

    safe_name = os.path.basename(filename)
    path = Path(video_jobs.VIDEOS_DIR) / safe_name
    if not path.exists():
        path = video_cache / safe_name
    if not path.exists():
        return jsonify({"error": "Video not found"}), 404
    return send_file(path, mimetype="video/mp4", conditional=True)


@app.route("/player/<path:filename>")
def player(filename):
    """Render simple video player page."""
    return render_template("player.html", filename=os.path.basename(filename))


@app.route("/style-admin")
@login_required
def style_admin():
    """Style administration page."""
    if current_user.id != "admin":
        return redirect(url_for('aibook.index'))
    return render_template("style_admin.html")


# === Image Styles API ===

@app.route("/api/image-styles", methods=["GET"])
@login_required
def get_image_styles():
    """Get all active image styles."""
    try:
        styles = ImageStyle.query.filter_by(is_active=True).order_by(ImageStyle.sort_order).all()
        return jsonify([style.to_dict() for style in styles])
    except Exception as e:
        logger.error(f"Error getting image styles: {e}")
        return jsonify({"error": "Failed to get image styles"}), 500


@app.route("/api/admin/image-styles", methods=["GET"])
@login_required
def admin_get_image_styles():
    """Get all image styles for admin."""
    if current_user.id != "admin":
        return jsonify({"error": "Admin access required"}), 403
    
    try:
        styles = ImageStyle.query.order_by(ImageStyle.sort_order).all()
        return jsonify([style.to_dict() for style in styles])
    except Exception as e:
        logger.error(f"Error getting image styles for admin: {e}")
        return jsonify({"error": "Failed to get image styles"}), 500


@app.route("/api/admin/image-styles", methods=["POST"])
@login_required
def admin_create_image_style():
    """Create a new image style."""
    if current_user.id != "admin":
        return jsonify({"error": "Admin access required"}), 403
    
    try:
        data = request.get_json()
        style = ImageStyle(
            name=data.get('name'),
            prompt_addition=data.get('prompt_addition', ''),
            image_url=data.get('image_url'),
            is_active=data.get('is_active', True),
            sort_order=data.get('sort_order', 0)
        )
        db.session.add(style)
        db.session.commit()
        return jsonify(style.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating image style: {e}")
        return jsonify({"error": "Failed to create image style"}), 500


@app.route("/api/admin/image-styles/<int:style_id>", methods=["PUT"])
@login_required
def admin_update_image_style(style_id):
    """Update an image style."""
    if current_user.id != "admin":
        return jsonify({"error": "Admin access required"}), 403
    
    try:
        style = ImageStyle.query.get_or_404(style_id)
        data = request.get_json()
        
        if 'name' in data:
            style.name = data['name']
        if 'prompt_addition' in data:
            style.prompt_addition = data['prompt_addition']
        if 'image_url' in data:
            style.image_url = data['image_url']
        if 'is_active' in data:
            style.is_active = data['is_active']
        if 'sort_order' in data:
            style.sort_order = data['sort_order']
            
        db.session.commit()
        return jsonify(style.to_dict())
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error updating image style: {e}")
        return jsonify({"error": "Failed to update image style"}), 500


@app.route("/api/admin/image-styles/<int:style_id>", methods=["DELETE"])
@login_required
def admin_delete_image_style(style_id):
    """Delete an image style."""
    if current_user.id != "admin":
        return jsonify({"error": "Admin access required"}), 403
    
    try:
        style = ImageStyle.query.get_or_404(style_id)
        db.session.delete(style)
        db.session.commit()
        return jsonify({"message": "Image style deleted successfully"})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error deleting image style: {e}")
        return jsonify({"error": "Failed to delete image style"}), 500


@app.route("/api/admin/image-styles/<int:style_id>/upload-image", methods=["POST"])
@login_required
def admin_upload_style_image(style_id):
    """Upload image for a style."""
    if current_user.id != "admin":
        return jsonify({"error": "Admin access required"}), 403
    
    if "image" not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    file = request.files["image"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    try:
        style = ImageStyle.query.get_or_404(style_id)
        
        # 画像を読み込み
        img = open_uploaded_image(file)

        # 中央で正方形に切り取り
        width, height = img.size
        crop_size = min(width, height)
        left = (width - crop_size) // 2
        top = (height - crop_size) // 2
        img = img.crop((left, top, left + crop_size, top + crop_size))

        # 128x128 PNG に変換（スタイル選択用のサムネイルサイズ）
        img = img.resize((128, 128), PILImage.Resampling.LANCZOS)
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)

        b64_image = base64.b64encode(buffer.getvalue()).decode("utf-8")
        new_key = Image.add(current_user.key, b64_image, f"Style image for {style.name}")
        
        # スタイルの画像URLを更新
        # Use absolute URL for the admin UI
        style.image_url = url_for("aibook.get_image", key=new_key, _external=True)
        db.session.commit()
        
        return jsonify({
            "message": "Image uploaded successfully",
            "image_url": style.image_url,
            "style": style.to_dict()
        })
    except InvalidImageUpload as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error uploading style image: {str(e)}")
        return jsonify({"error": "Failed to upload image"}), 500




from .reuse_consent import after_login_url, register_routes as register_consent_routes
register_consent_routes(app)
