import os
import subprocess
import uuid
import time
from pathlib import Path
from subprocess import Popen
import sys
import logging
import shlex
import hashlib
from typing import Optional
from io import BytesIO
from PIL import Image as PILImage
from server.models.picturebook import PictureBook
from server.models.page import Page

# Directory containing fonts for subtitle rendering
# Can be overridden by the FONTS_DIR environment variable
FONTS_DIR = Path(os.getenv("FONTS_DIR", str(Path(__file__).resolve().parent / "fonts")))


def format_ass_time(seconds: float) -> str:
    """Return ASS time format h:mm:ss.cs"""
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


logger = logging.getLogger(__name__)

from server import app, db, cache_dir
from server.models import Job, PictureBook, Page, Image
from .services.ai_router import router

TTS_MODEL = router.cfg.ai.media.openai.tts_model
SUBTITLE_FONT_NAME = os.getenv("SUBTITLE_FONT_NAME", "IPA Gothic").replace(",", " ").replace("\n", " ").replace("\r", " ")

VOICE = os.getenv("TTS_VOICE", "nova")
from .services.picturebook_prompts import speech_instructions

TTS_INSTRUCTIONS = speech_instructions('ja')
BASE_DIR = Path(__file__).resolve().parents[2]
VIDEOS_DIR = Path(os.getenv("VIDEOS_DIR", BASE_DIR / "videos"))
VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
VIDEO_CROSSFADE = os.getenv("VIDEO_CROSSFADE", "0").lower() in {"1", "true", "yes"}
speech_cache = Path(cache_dir) / "speech"
video_cache = Path(cache_dir) / "video"



def update_job(job_id, **kwargs):
    job = Job.query.get(job_id)
    for k, v in kwargs.items():
        setattr(job, k, v)
    db.session.commit()


def probe_duration(path: Path) -> float:
    """Return media duration in seconds using ffprobe."""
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
                str(path),
            ]
        )
        return float(result.decode().strip())
    except Exception as e:
        raise RuntimeError(f"ffprobe failed: {e}")


def is_book_complete(book_id: int) -> bool:
    """Return True if all pages of the book have an image"""
    book = (
        db.session.query(PictureBook)
        .options(db.joinedload(PictureBook.pages))
        .filter_by(key=book_id)
        .first()
    )
    if not book:
        return False
    return all(p.image_url for p in book.pages)


def generate_page_video(page_obj: Page) -> Path:
    """Generate a fresh page video without using the cache."""
    if not page_obj.image_url:
        raise FileNotFoundError("Image not found")

    image = Image.get(str(page_obj.image_url))
    if not image:
        raise FileNotFoundError("Image not found")

    text = page_obj.story or ""
    if str(page_obj.page_number) == "0" and page_obj.picturebook:
        text = page_obj.picturebook.title or ""

    video_cache.mkdir(parents=True, exist_ok=True)
    cache_path = video_cache / f"{uuid.uuid4().hex}.mp4"

    speech_cache.mkdir(parents=True, exist_ok=True)
    audio_path: Optional[Path] = None
    duration = 3.0
    if text.strip():
        sh = hashlib.sha1(text.encode("utf-8")).hexdigest()
        audio_path = speech_cache / f"{sh}.mp3"
        if not audio_path.exists():
            speech = router.tts(text, voice=VOICE, instructions=TTS_INSTRUCTIONS)
            speech.stream_to_file(str(audio_path))
        if audio_path.exists():
            try:
                result = subprocess.check_output([
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(audio_path),
                ])
                duration = float(result.decode().strip())
            except Exception as e:
                raise RuntimeError(f"ffprobe failed: {e}")

    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_img:
        img = PILImage.open(BytesIO(image.data))
        img.save(tmp_img, format="JPEG")
        tmp_img_path = tmp_img.name

    try:
        render_page_video(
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


def render_page_video(
    image_path: Path,
    text: str,
    output_path: Path,
    duration: float,
    *,
    audio_path: Optional[Path] = None,
    font_size: int = 72,
    line_spacing: int = 10,
    margin_l: int = 50,  
    margin_r: int = 50,
    margin_v: int = 0,
    scroll: bool = True,
    outline: int = 0,
    shadow: int = 0,
) -> Path:
    """Create a single page video.

    By default, subtitles scroll from bottom to top. Set ``scroll`` to ``False``
    to render static subtitles (used for the cover page).

    ``outline`` and ``shadow`` control the subtitle style and default to zero so
    no outline or drop shadow is rendered.
    """

    # Add 1 second of silence before and after the audio
    duration_with_pad = duration + 2.0

    # ---- Layout constants ----
    VIDEO_W, VIDEO_H = 1080, 1920
    IMAGE_TOP, IMAGE_H = 120, 1080
    IMG_BOTTOM = IMAGE_TOP + IMAGE_H  # 1200

    GAP_IMAGE_TO_TELOP = 0  # 画像とテロップ帯の隙間 20px

    # Telop clip rect (余白に合わせて算出)
    TELOP_X1 = margin_l
    TELOP_X2 = VIDEO_W - margin_r
    TELOP_Y2 = VIDEO_H - 120
    TELOP_Y1 = IMG_BOTTOM + 0
    TELOP_HEIGHT = TELOP_Y2 - TELOP_Y1

    # ---- Wrap (幅に合わせて) ----
    raw_text = (text or "").replace("\n", "")
    # 1行あたり14文字に固定する
    max_chars = 14 
    wrapped_lines = [
        raw_text[i : i + max_chars] for i in range(0, len(raw_text), max_chars)
    ] or [""]
    wrapped_text = "\n".join(wrapped_lines)
    logger.info("Wrapped text: %s", wrapped_text)

    text_height = font_size * len(wrapped_lines) + line_spacing * (
        len(wrapped_lines) - 1
    )

    # Alignment=7 (Top-Left) -> テキストブロック左上の座標で位置決め
    start_y = TELOP_Y2 + 4
    end_y = TELOP_Y1 - text_height

    escaped_text = (
        wrapped_text.replace("\\", "\\\\")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("\n", "\\N")
    )

    if scroll:
        motion_tag = f"\\move({TELOP_X1},{start_y},{TELOP_X1},{end_y})"
    else:
        static_y = TELOP_Y1 + (TELOP_HEIGHT - text_height) // 2
        motion_tag = f"\\pos({TELOP_X1},{static_y})"
    ass_text = rf"""[Script Info]
ScriptType: v4.00+
PlayResX: {VIDEO_W}
PlayResY: {VIDEO_H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{SUBTITLE_FONT_NAME},{font_size},&H00111111,&H00000000,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,{outline},{shadow},7,{margin_l},{margin_r},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,{format_ass_time(duration_with_pad)},Default,,0,0,0,,{{\clip({TELOP_X1},{TELOP_Y1},{TELOP_X2},{TELOP_Y2}){motion_tag}}}{escaped_text}
"""

    ass_path = output_path.with_suffix(".ass")
    ass_path.write_text(ass_text, encoding="utf-8")
    logger.info(
        "Created subtitle ASS file %s using font directory %s", ass_path, FONTS_DIR
    )

    filter_complex = (
        f"color=size=1080x1920:color=0xf8f8f8:d={duration_with_pad}[base];"
        "[0:v]scale=w=1080:h=1080:force_original_aspect_ratio=decrease,"
        "pad=1080:1080:(ow-iw)/2:(oh-ih)/2[img];"
        "[base][img]overlay=0:120:shortest=1[tmp];"
        f"[tmp]ass='{ass_path}':fontsdir={FONTS_DIR}[out]"
    )
    if audio_path is not None and audio_path.exists():
        filter_complex += ";[1:a]adelay=1000|1000,apad[aout]"

    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "info",
        "-loop",
        "1",
        "-t",
        str(duration_with_pad),
        "-i",
        str(image_path),
    ]
    if audio_path is not None and audio_path.exists():
        cmd += ["-i", str(audio_path)]
    cmd += [
        "-filter_complex",
        filter_complex,
        "-map",
        "[out]",
    ]
    if audio_path is not None and audio_path.exists():
        cmd += ["-map", "[aout]"]
    cmd += [
        "-r",
        "30",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "25",
        "-pix_fmt",
        "yuv420p",
    ]
    if audio_path is not None and audio_path.exists():
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd.append(str(output_path))

    logger.info("Running ffmpeg: %s", shlex.join(cmd))
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log_path = output_path.with_suffix(".log")
    with open(log_path, "wb") as log_f:
        log_f.write(f"Command: {shlex.join(cmd)}\n\n".encode())
        log_f.write(proc.stdout)
    if proc.returncode != 0 or not output_path.exists():
        raise RuntimeError(f"ffmpeg failed; see {log_path}")
    log_path.unlink()
    return ass_path



def generate_video(job_id: str, book_id: int) -> None:
    """Concatenate existing page videos into a single video."""
    with app.app_context():
        job = Job.query.get(job_id)
        if not job:
            return
        update_job(job_id, status="running", progress=0, message="じゅんびしています")
        try:
            book = PictureBook.query.get(book_id)
            pages = (
                db.session.query(Page)
                .filter_by(book_key=book_id)
                .order_by(Page.page_number.asc())
                .all()
            )
            total_steps = len(pages) + 1  # pages + concat
            video_files = []
            for idx, page in enumerate(pages, start=1):
                msg = (
                    "ひょうしを生成しています"
                    if page.page_number == 0
                    else f"{page.page_number}ページ目を生成しています"
                )
                progress = (idx - 1) / total_steps * 100
                update_job(job_id, status="running", progress=progress, message=msg)
                try:
                    vp = generate_page_video(page)
                except Exception as e:
                    update_job(job_id, status="error", message=str(e))
                    return
                video_files.append(vp)
            if not video_files:
                update_job(job_id, status="error", message="no videos")
                return
            update_job(
                job_id,
                status="running",
                progress=len(pages) / total_steps * 100,
                message="結合しています",
            )
            tmp_dir = Path("tmp") / f"book_{book_id}_{job_id}"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            final_name = f"final_{book_id}_{job_id}.mp4"
            final_path = VIDEOS_DIR / final_name
            if VIDEO_CROSSFADE:
                current = video_files[0]
                current_duration = probe_duration(current)
                for idx, vf in enumerate(video_files[1:], start=1):
                    out_path = tmp_dir / f"xfade_{idx}.mp4"
                    filter_complex = (
                        f"[0:v][1:v]xfade=transition=fade:duration=1:offset={current_duration-1}[v];"
                        f"[0:a][1:a]acrossfade=d=1[a]"
                    )
                    cmd = [
                        "ffmpeg",
                        "-y",
                        "-loglevel",
                        "info",
                        "-i",
                        str(current),
                        "-i",
                        str(vf),
                        "-filter_complex",
                        filter_complex,
                        "-map",
                        "[v]",
                        "-map",
                        "[a]",
                        "-c:v",
                        "libx264",
                        "-preset",
                        "ultrafast",
                        "-crf",
                        "25",
                        "-pix_fmt",
                        "yuv420p",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "192k",
                        str(out_path),
                    ]
                    logger.info("Running ffmpeg: %s", shlex.join(cmd))
                    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    log_path = tmp_dir / f"xfade_{idx}.log"
                    with open(log_path, "wb") as log_f:
                        log_f.write(f"Command: {shlex.join(cmd)}\n\n".encode())
                        log_f.write(proc.stdout)
                    if proc.returncode != 0 or not out_path.exists():
                        update_job(job_id, status="error", message=f"concat failed; see {log_path}")
                        return
                    log_path.unlink()
                    try:
                        if current not in video_files:
                            current.unlink()
                    except FileNotFoundError:
                        pass
                    current_duration = current_duration + probe_duration(vf) - 1
                    current = out_path
                current.rename(final_path)
            else:
                file_list = tmp_dir / "inputs.txt"
                with open(file_list, "w", encoding="utf-8") as f:
                    for vf in video_files:
                        f.write(f"file '{vf}'\n")
                cmd = [
                    "ffmpeg",
                    "-y",
                    "-loglevel",
                    "info",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(file_list),
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    "-crf",
                    "25",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    str(final_path),
                ]
                logger.info("Running ffmpeg: %s", shlex.join(cmd))
                proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                log_path = tmp_dir / "concat.log"
                with open(log_path, "wb") as log_f:
                    log_f.write(f"Command: {shlex.join(cmd)}\n\n".encode())
                    log_f.write(proc.stdout)
                if proc.returncode != 0 or not final_path.exists():
                    update_job(job_id, status="error", message=f"concat failed; see {log_path}")
                    return
                log_path.unlink()
            for vf in video_files:
                try:
                    vf.unlink()
                except FileNotFoundError:
                    pass
            for p in tmp_dir.iterdir():
                p.unlink()
            tmp_dir.rmdir()
            update_job(
                job_id,
                status="finished",
                progress=100,
                message="かんせいしました",
                download_url=str(final_path),
            )
        except Exception as e:
            update_job(job_id, status="error", message=str(e))
        finally:
            db.session.remove()
def start_job(book_id: int) -> str:
    """Start a video rendering job or return an existing one.

    If a job for the given ``book_id`` is already running or finished with a
    downloadable file, that job id is returned instead of creating a new job.
    """

    with app.app_context():
        if not is_book_complete(book_id):
            raise ValueError("book incomplete")

        existing = (
            Job.query.filter_by(book_id=book_id)
            .order_by(Job.created_at.desc())
            .first()
        )

        if existing:
            if existing.status in {"pending", "running"}:
                return existing.id
            if (
                existing.status == "finished"
                and existing.download_url
                and Path(existing.download_url).exists()
            ):
                return existing.id

        job = Job(book_id=book_id, status="pending", progress=0)
        db.session.add(job)
        db.session.commit()
        cmd = [sys.executable, "-m", "server.video_jobs_worker", job.id, str(book_id)]
        # Detach so the job survives gunicorn worker restarts
        Popen(cmd, start_new_session=True)
        return job.id
