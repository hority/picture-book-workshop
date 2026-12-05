from types import SimpleNamespace

from server import app, db
from server.models.ai_runtime_setting import AIRuntimeSetting
from server.services.runtime_settings import (
    DEFAULT_IMAGE_MODEL,
    ensure_settings_table_exists,
    normalize_image_model,
    normalize_image_quality,
    migrate_llm_model,
    resolve_ai_runtime_settings,
    set_setting,
)


def _ns(d):
    return SimpleNamespace(**{k: _ns(v) if isinstance(v, dict) else v for k, v in d.items()})


def make_cfg():
    return _ns(
        {
            "ai": {
                "text": {
                    "provider": "openai",
                    "openai": {"model": "gpt-5.6-luna"},
                    "groq": {"model": "openai/gpt-oss-120b"},
                },
                "media": {
                    "openai": {
                        "image_model": "gpt-image-2",
                        "gpt_image_quality": "low",
                    }
                },
            }
        }
    )


def test_runtime_settings_db_priority(monkeypatch):
    cfg = make_cfg()
    monkeypatch.setenv("CHAT_MODEL", "env-chat")

    with app.app_context():
        ensure_settings_table_exists()
        set_setting("llm_model", "db-chat")
        set_setting("image_model", "db-image")
        set_setting("gpt_image_quality", "high")
        set_setting("custom_text", "任意のテキスト")

        settings = resolve_ai_runtime_settings(cfg)

    assert settings["llm_model"] == "db-chat"
    assert settings["image_model"] == "db-image"
    assert settings["gpt_image_quality"] == "high"
    assert settings["custom_text"] == "任意のテキスト"


def test_runtime_settings_env_fallback(monkeypatch):
    cfg = make_cfg()
    monkeypatch.setenv("CHAT_MODEL", "env-chat")
    monkeypatch.setenv("IMAGE_MODEL", "env-image")
    monkeypatch.setenv("GPT_IMAGE_QUALITY", "medium")

    with app.app_context():
        ensure_settings_table_exists()
        AIRuntimeSetting.query.delete()
        db.session.commit()
        settings = resolve_ai_runtime_settings(cfg)

    assert settings["llm_model"] == "env-chat"
    assert settings["image_model"] == "env-image"
    assert settings["gpt_image_quality"] == "medium"


def test_normalize_image_quality_options():
    assert normalize_image_quality("HIGH", "low") == "high"
    assert normalize_image_quality(" medium ", "low") == "medium"
    assert normalize_image_quality("invalid", "low") == "low"


def test_normalize_image_model_migrates_only_known_legacy_values():
    assert normalize_image_model("gpt-image-1") == DEFAULT_IMAGE_MODEL
    assert normalize_image_model("dall-e-2") == DEFAULT_IMAGE_MODEL
    assert normalize_image_model("custom-image-model") == "custom-image-model"


def test_runtime_settings_migrates_legacy_database_image_model():
    cfg = make_cfg()

    with app.app_context():
        ensure_settings_table_exists()
        set_setting("image_model", "gpt-image-1")
        settings = resolve_ai_runtime_settings(cfg)

    assert settings["image_model"] == "gpt-image-2"


def test_runtime_settings_invalid_quality_fallback(monkeypatch):
    cfg = make_cfg()
    monkeypatch.setenv("GPT_IMAGE_QUALITY", "INVALID")

    with app.app_context():
        ensure_settings_table_exists()
        AIRuntimeSetting.query.delete()
        db.session.commit()
        settings = resolve_ai_runtime_settings(cfg)

    assert settings["gpt_image_quality"] == "low"


def test_migrate_llm_model_updates_only_known_legacy_value(monkeypatch):
    cfg = make_cfg()
    monkeypatch.setenv("CHAT_MODEL", "gpt-4o-mini")

    with app.app_context():
        AIRuntimeSetting.query.delete()
        db.session.commit()
        assert migrate_llm_model(
            cfg,
            ("gpt-4o-mini", "gpt-4-turbo-preview"),
            "gpt-5.6-luna",
        )
        assert resolve_ai_runtime_settings(cfg)["llm_model"] == "gpt-5.6-luna"

        set_setting("llm_model", "custom-model")
        assert not migrate_llm_model(cfg, ("gpt-4o-mini",), "gpt-5.6-luna")
        assert resolve_ai_runtime_settings(cfg)["llm_model"] == "custom-model"
