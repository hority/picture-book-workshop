from types import SimpleNamespace

from flask_login import login_user

from server import app
from server.models.user import User
from server.services.runtime_settings import ai_model_options
from server.views import get_settings


def make_cfg(provider="openai"):
    return SimpleNamespace(ai=SimpleNamespace(
        text=SimpleNamespace(
            provider=provider,
            openai=SimpleNamespace(model="gpt-5.6-luna"),
            groq=SimpleNamespace(model="openai/gpt-oss-120b"),
        ),
        media=SimpleNamespace(openai=SimpleNamespace(image_model="gpt-image-2")),
    ))


def test_model_options_preserve_current_custom_models_without_duplicates():
    options = ai_model_options(make_cfg(), {
        "llm_model": "gpt-6-luna-2026-10-01",
        "image_model": "custom-image-model",
    })

    assert options["chatModelOptions"] == [
        "gpt-6-luna", "gpt-5.6-luna", "gpt-4o-mini", "gpt-6-luna-2026-10-01"
    ]
    assert options["imageModelOptions"] == [
        "gpt-image-2", "gpt-image-1.5", "custom-image-model"
    ]


def test_groq_options_only_offer_configured_and_current_provider_models():
    options = ai_model_options(make_cfg("groq"), {
        "llm_model": "custom-groq-model", "image_model": "gpt-image-2"
    })

    assert options["chatModelOptions"] == ["openai/gpt-oss-120b", "custom-groq-model"]
    assert "gpt-image-1" not in options["imageModelOptions"]


def test_admin_settings_include_model_choices_and_keep_selected_values(monkeypatch):
    monkeypatch.setattr("server.views.resolve_ai_runtime_settings", lambda cfg: {
        "llm_model": "gpt-6-luna", "image_model": "gpt-image-1.5",
        "gpt_image_quality": "low", "custom_text": "",
    })

    with app.test_request_context("/api/admin/settings"):
        login_user(User(key=7, id="admin", name="Admin"))
        response = get_settings()

    settings = response.get_json()
    assert response.status_code == 200
    assert settings["chatModel"] == "gpt-6-luna"
    assert settings["chatModel"] in settings["chatModelOptions"]
    assert settings["imageModel"] == "gpt-image-1.5"
    assert settings["imageModel"] in settings["imageModelOptions"]
