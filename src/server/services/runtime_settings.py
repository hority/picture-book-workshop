import logging
import os
from typing import Dict, Iterable, Optional

from flask import has_app_context
from sqlalchemy import inspect

from server import db
from server.models.ai_runtime_setting import AIRuntimeSetting

logger = logging.getLogger(__name__)

GPT_IMAGE_QUALITY_OPTIONS = ("low", "medium", "high", "auto")
DEFAULT_IMAGE_MODEL = "gpt-image-2"
LEGACY_IMAGE_MODELS = frozenset(("dall-e-2", "dall-e-3", "gpt-image-1"))
OPENAI_CHAT_MODEL_OPTIONS = ("gpt-6-luna", "gpt-5.6-luna", "gpt-4o-mini")
IMAGE_MODEL_OPTIONS = (DEFAULT_IMAGE_MODEL, "gpt-image-1.5")


def ai_model_options(cfg, settings):
    """Offer compatible model families while retaining configured custom models."""
    text_config = cfg.ai.text.groq if cfg.ai.text.provider == "groq" else cfg.ai.text.openai
    chat_models = () if cfg.ai.text.provider == "groq" else OPENAI_CHAT_MODEL_OPTIONS
    return {
        "chatModelOptions": list(dict.fromkeys(
            model for model in (*chat_models, text_config.model, settings.get("llm_model"))
            if model
        )),
        "imageModelOptions": list(dict.fromkeys(
            model for model in (
                *IMAGE_MODEL_OPTIONS,
                normalize_image_model(cfg.ai.media.openai.image_model),
                settings.get("image_model"),
            ) if model
        )),
    }


def _has_settings_table() -> bool:
    if not has_app_context():
        return False
    try:
        return inspect(db.engine).has_table(AIRuntimeSetting.__tablename__)
    except Exception:
        return False


def ensure_settings_table_exists() -> bool:
    if not has_app_context():
        return False
    try:
        AIRuntimeSetting.__table__.create(bind=db.engine, checkfirst=True)
        return True
    except Exception as exc:
        logger.warning("Failed to ensure ai_runtime_settings table exists: %s", exc)
        return False


def get_setting(key: str, fallback: Optional[str] = None) -> Optional[str]:
    if not has_app_context() or not _has_settings_table():
        return fallback
    try:
        rec = AIRuntimeSetting.query.filter_by(key=key).first()
        if rec and rec.value:
            return rec.value
    except Exception as exc:
        logger.warning("Failed to read setting '%s': %s", key, exc)
    return fallback


def set_setting(key: str, value: str) -> bool:
    if not has_app_context():
        return False
    if not ensure_settings_table_exists():
        return False

    rec = AIRuntimeSetting.query.filter_by(key=key).first()
    if rec is None:
        rec = AIRuntimeSetting(key=key, value=value)
        db.session.add(rec)
    else:
        rec.value = value
    db.session.commit()
    return True


def migrate_llm_model(cfg, legacy_models: Iterable[str], target_model: str) -> bool:
    """Migrate only a known legacy model setting, preserving custom choices."""
    current_model = resolve_ai_runtime_settings(cfg).get("llm_model")
    if current_model not in set(legacy_models):
        return False
    return set_setting("llm_model", target_model)


def normalize_image_quality(value: Optional[str], default_value: str) -> str:
    candidate = (value or "").strip().lower()
    if candidate in GPT_IMAGE_QUALITY_OPTIONS:
        return candidate
    return default_value


def normalize_image_model(value: Optional[str]) -> str:
    """Move known legacy OpenAI image models to the application default."""
    candidate = (value or "").strip()
    if not candidate or candidate.lower() in LEGACY_IMAGE_MODELS:
        return DEFAULT_IMAGE_MODEL
    return candidate


def resolve_ai_runtime_settings(cfg) -> Dict[str, str]:
    """Resolve runtime AI settings with DB > env > file config fallback."""
    text_provider = getattr(getattr(cfg.ai, "text", None), "provider", "openai")
    default_llm_model = (
        cfg.ai.text.groq.model
        if text_provider == "groq"
        else cfg.ai.text.openai.model
    )

    llm_model = get_setting("llm_model", os.getenv("CHAT_MODEL") or default_llm_model)
    image_model = normalize_image_model(
        get_setting(
            "image_model",
            os.getenv("IMAGE_MODEL") or cfg.ai.media.openai.image_model,
        )
    )

    default_quality = normalize_image_quality(
        getattr(cfg.ai.media.openai, "gpt_image_quality", "low"),
        "low",
    )
    gpt_image_quality = normalize_image_quality(
        get_setting("gpt_image_quality", os.getenv("GPT_IMAGE_QUALITY") or default_quality),
        default_quality,
    )
    custom_text = get_setting("custom_text", os.getenv("CUSTOM_TEXT") or "")

    return {
        "llm_model": llm_model,
        "image_model": image_model,
        "gpt_image_quality": gpt_image_quality,
        "custom_text": custom_text,
    }
