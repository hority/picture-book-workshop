"""Request-level authorization. Run before views, cache reads, or AI calls."""
import re
from urllib.parse import urlsplit

from flask import current_app, jsonify, request, url_for
from flask_login import current_user

from server import db
from server.models import Image, ImageStyle, Job, Page, PictureBook


# Public entry points are deliberate. PDFs validate a scoped sharing token in
# their view; video/player URLs are existing unguessable bearer share links.
PUBLIC_ENDPOINTS = {
    "static", "login", "logout", "language_setting", "magic_qr", "magic_qr_user",
    "export_pdf", "export_pdf_landscape_route", "serve_video", "player",
}
ADMIN_ENDPOINTS = {
    "get_users", "add_user", "get_picture_book_list_all", "get_logs",
    "get_settings", "update_settings", "magicqr_admin", "magicqr_delete",
    "magicqr_update", "usage_summary", "style_admin", "admin_get_image_styles",
    "admin_create_image_style", "admin_update_image_style",
    "admin_delete_image_style", "admin_upload_style_image",
    "consent_admin", "consent_pdf_export", "consent_withdraw", "consent_export_record",
}
BOOK_ENDPOINTS = {
    "get_picture_book", "update_picture_book", "add_page", "list_video_cache",
    "get_final_video_status", "delete_final_video", "start_picture_book_video",
}
PAGE_ENDPOINTS = {
    "update_page", "rewrite_page_story", "delete_page", "create_image",
    "generate_prompt_hint", "get_page_speech", "get_page_video",
    "get_page_video_url", "get_page_video_log", "delete_page_video_cache",
}
VIDEO_ENDPOINTS = {"download_page_video", "download_video", "serve_video", "player"}
VIDEO_NAME = re.compile(
    r"(?:[0-9a-f]{32}|final_[0-9]+_[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})\.mp4\Z"
)


def is_admin():
    return current_user.is_authenticated and current_user.id == "admin"


def owns_resource(user_key, allow_admin=False):
    return current_user.is_authenticated and (
        current_user.key == user_key or (allow_admin and is_admin())
    )


def is_style_thumbnail(image_key):
    """Active styles intentionally expose their thumbnails to participants."""
    image_path = url_for("aibook.get_image", key=image_key)
    return any(
        style.image_url and urlsplit(style.image_url).path == image_path
        for style in ImageStyle.query.filter_by(is_active=True).all()
    )


def _browser_write_is_same_origin():
    """Reject foreign browser writes; non-browser clients may omit headers."""
    if request.headers.get("Sec-Fetch-Site") in {"cross-site", "same-site"}:
        return False
    origin = request.headers.get("Origin")
    if origin is None:
        return True
    # Behind a TLS terminator, use the explicit HTTPS-only deployment setting
    # rather than trusting arbitrary forwarded request headers.
    secure = request.is_secure or current_app.config.get("SESSION_COOKIE_SECURE", False)
    expected_scheme = "https" if secure else "http"
    return origin.lower() == f"{expected_scheme}://{request.host.lower()}"


def enforce_access():
    """Deny by default; authorize referenced objects before entering a view."""
    endpoint = (request.endpoint or "").rsplit(".", 1)[-1]
    args = request.view_args or {}
    if request.method not in {"GET", "HEAD", "OPTIONS"} and not _browser_write_is_same_origin():
        return jsonify({"error": "Cross-origin writes are not allowed"}), 403
    if endpoint not in PUBLIC_ENDPOINTS and not current_user.is_authenticated:
        return current_app.login_manager.unauthorized()
    if endpoint in VIDEO_ENDPOINTS and not VIDEO_NAME.fullmatch(args.get("filename", "")):
        return jsonify({"error": "Video not found"}), 404

    if endpoint in PUBLIC_ENDPOINTS:
        return None
    if endpoint in ADMIN_ENDPOINTS and not is_admin():
        return jsonify({"error": "Forbidden"}), 403

    # Administrators can inspect/print workshop books. Mutating them remains
    # owner-only, matching the existing editor permissions.
    allow_admin = request.method in {"GET", "HEAD"}
    if endpoint in BOOK_ENDPOINTS:
        book = db.session.get(PictureBook, args.get("book_key", args.get("key")))
        if book is None or not owns_resource(book.user_key, allow_admin):
            return jsonify({"error": "Picture book not found"}), 404
    elif endpoint in PAGE_ENDPOINTS:
        page = db.session.get(Page, args["key"])
        if page is None or page.picturebook is None or not owns_resource(page.picturebook.user_key, allow_admin):
            return jsonify({"error": "Page not found"}), 404
        if endpoint == "update_page":
            data = request.get_json(silent=True)
            if not isinstance(data, dict):
                return jsonify({"error": "Invalid request data"}), 400
            image_key = data.get("image_url")
            if image_key not in (None, ""):
                image = db.session.get(Image, str(image_key))
                if image is None or not owns_resource(image.user_key):
                    return jsonify({"error": "Image not found"}), 404
    elif endpoint in {"get_image", "edit_image"}:
        image = db.session.get(Image, str(args["key"]))
        readable_thumbnail = (
            image is not None and endpoint == "get_image" and is_style_thumbnail(image.key)
        )
        if image is None or not (owns_resource(image.user_key, allow_admin) or readable_thumbnail):
            return jsonify({"error": "Image not found"}), 404
    elif endpoint == "get_video_job":
        job = db.session.get(Job, args["job_id"])
        book = db.session.get(PictureBook, job.book_id) if job else None
        if book is None or not owns_resource(book.user_key, allow_admin):
            return jsonify({"error": "Job not found"}), 404
    return None

