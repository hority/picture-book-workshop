from types import SimpleNamespace

import pytest

from server import app
from server.models.user import User
from server.services.ai_router import router
from server.services.ai_text import TextLLMClientFactory, chat_completion
from server.services.ai_media import MediaClient
from server.views import chat, generate_story
from flask_login import login_user


def _ns(d):
    return SimpleNamespace(**{k: _ns(v) if isinstance(v, dict) else v for k, v in d.items()})


def make_cfg(provider="openai"):
    return _ns(
        {
            "ai": {
                "text": {
                    "provider": provider,
                    "timeout_seconds": 60,
                    "max_output_tokens": None,
                    "openai": {
                        "api_key": "sk-openai",
                        "base_url": "https://api.openai.com/v1",
                        "model": "gpt-5.6-luna",
                        "reasoning_effort": "none",
                    },
                    "groq": {
                        "api_key": "sk-groq",
                        "base_url": "https://api.groq.com/openai/v1",
                        "model": "openai/gpt-oss-120b",
                    },
                },
                "media": {
                    "provider": "openai",
                    "timeout_seconds": 60,
                    "openai": {
                        "api_key": "sk-openai",
                        "base_url": "https://api.openai.com/v1",
                        "image_model": "gpt-image-2",
                        "tts_model": "gpt-4o-mini-tts",
                        "stt_model": "gpt-4o-transcribe",
                    },
                },
            }
        }
    )


class DummyClient:
    last_chat_request = None
    last_image_request = None

    def __init__(self, api_key=None, base_url=None):
        self.base_url = base_url

        def create_chat_completion(**kwargs):
            DummyClient.last_chat_request = kwargs
            return SimpleNamespace()

        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=create_chat_completion)
        )
        def generate_image(**kwargs):
            DummyClient.last_image_request = kwargs
            return None

        self.images = SimpleNamespace(generate=generate_image)
        self.audio = SimpleNamespace(
            speech=SimpleNamespace(create=lambda **_: SimpleNamespace()),
            transcriptions=SimpleNamespace(create=lambda **_: SimpleNamespace()),
        )


def test_text_factory_switch(monkeypatch):
    monkeypatch.setattr("server.services.ai_text.OpenAI", DummyClient)
    cfg = make_cfg(provider="openai")
    factory = TextLLMClientFactory(cfg)
    client, model = factory.client()
    assert client.base_url == "https://api.openai.com/v1"
    assert model == "gpt-5.6-luna"

    cfg.ai.text.provider = "groq"
    client, model = factory.client()
    assert client.base_url == "https://api.groq.com/openai/v1"
    assert model == "openai/gpt-oss-120b"


def test_media_client_openai_only(monkeypatch):
    monkeypatch.setattr("server.services.ai_media.OpenAI", DummyClient)
    cfg = make_cfg()
    media = MediaClient(cfg)
    media.generate_image("prompt")
    media.tts("text")
    media.transcribe(__file__)
    assert media._openai.base_url == "https://api.openai.com/v1"
    assert DummyClient.last_image_request["model"] == "gpt-image-2"


def test_luna_omits_temperature_and_sets_reasoning_effort(monkeypatch):
    monkeypatch.setattr("server.services.ai_text.OpenAI", DummyClient)
    monkeypatch.delenv("CHAT_MODEL", raising=False)
    cfg = make_cfg(provider="openai")
    factory = TextLLMClientFactory(cfg)

    chat_completion(factory, cfg, [], temperature=0.0)

    request = DummyClient.last_chat_request
    assert request["model"] == "gpt-5.6-luna"
    assert request["reasoning_effort"] == "none"
    assert "temperature" not in request


def test_model_override_takes_precedence_over_runtime_setting(monkeypatch):
    monkeypatch.setattr("server.services.ai_text.OpenAI", DummyClient)
    monkeypatch.setenv("CHAT_MODEL", "gpt-4o-mini")
    cfg = make_cfg(provider="openai")
    factory = TextLLMClientFactory(cfg)

    chat_completion(factory, cfg, [], model="gpt-5.6-luna", temperature=0.7)

    request = DummyClient.last_chat_request
    assert request["model"] == "gpt-5.6-luna"
    assert request["reasoning_effort"] == "none"
    assert "temperature" not in request


@pytest.mark.parametrize(
    "provider, model",
    [
        ("openai", "gpt-4o-mini"),
        ("openai", "gpt-60"),
        ("groq", "openai/gpt-oss-120b"),
    ],
)
def test_other_models_keep_temperature(monkeypatch, provider, model):
    monkeypatch.setattr("server.services.ai_text.OpenAI", DummyClient)
    monkeypatch.delenv("CHAT_MODEL", raising=False)
    cfg = make_cfg(provider=provider)
    getattr(cfg.ai.text, provider).model = model
    factory = TextLLMClientFactory(cfg)

    chat_completion(factory, cfg, [], temperature=0.7)

    request = DummyClient.last_chat_request
    assert request["model"] == model
    assert request["temperature"] == 0.7
    assert "reasoning_effort" not in request


@pytest.mark.parametrize(
    "model, temperature",
    [
        ("gpt-6", 0.0),
        ("gpt-6-luna", 0.0),
        ("gpt-6-2026-10-01", 0.7),
        ("gpt-6-luna-2026-10-01", 0.7),
    ],
)
def test_gpt6_omits_temperature(monkeypatch, model, temperature):
    monkeypatch.setattr("server.services.ai_text.OpenAI", DummyClient)
    monkeypatch.delenv("CHAT_MODEL", raising=False)
    cfg = make_cfg()
    cfg.ai.text.openai.model = model

    chat_completion(TextLLMClientFactory(cfg), cfg, [], temperature=temperature)

    request = DummyClient.last_chat_request
    assert request["model"] == model
    assert "temperature" not in request
    assert request["reasoning_effort"] == "none"


@pytest.mark.parametrize("source", ["environment", "database", "override"])
def test_gpt6_compatibility_uses_effective_model(monkeypatch, source):
    monkeypatch.setattr("server.services.ai_text.OpenAI", DummyClient)
    monkeypatch.setenv("CHAT_MODEL", "gpt-4o-mini")
    cfg = make_cfg()
    kwargs = {}
    if source == "environment":
        monkeypatch.setenv("CHAT_MODEL", "gpt-6-luna")
    elif source == "database":
        monkeypatch.setattr(
            "server.services.runtime_settings.get_setting",
            lambda key, fallback=None: "gpt-6-luna" if key == "llm_model" else fallback,
        )
    else:
        kwargs["model"] = "gpt-6-luna"

    chat_completion(TextLLMClientFactory(cfg), cfg, [], temperature=0.0, **kwargs)

    request = DummyClient.last_chat_request
    assert request["model"] == "gpt-6-luna"
    assert "temperature" not in request
    assert request["reasoning_effort"] == "none"


@pytest.mark.parametrize("endpoint", ["chat", "story"])
def test_chat_and_story_routes_use_gpt6_compatible_requests(monkeypatch, endpoint):
    monkeypatch.setenv("CHAT_MODEL", "gpt-6-luna")
    monkeypatch.setattr(
        "server.services.runtime_settings.get_setting", lambda key, fallback=None: fallback
    )
    requests = []

    def create_completion(**kwargs):
        requests.append(kwargs)
        assert "temperature" not in kwargs
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="generated text"))],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
        )

    monkeypatch.setattr(
        router.text_factory._openai.chat.completions, "create", create_completion
    )
    monkeypatch.setattr(
        "server.services.usage_service.record_api_usage", lambda *args: None
    )
    path = "/api/chat" if endpoint == "chat" else "/api/story/generate?t=title&h=hero"
    with app.test_request_context(
        path,
        method="POST" if endpoint == "chat" else "GET",
        json={"messages": [{"role": "user", "content": "hello"}]},
    ):
        login_user(User(key=7, id="temperature-test", name="Temperature Test"))
        response = app.make_response(chat() if endpoint == "chat" else generate_story())

    assert response.status_code == 200
    if endpoint == "chat":
        assert response.get_json()[-1] == {"role": "assistant", "content": "generated text"}
    else:
        assert response.get_data(as_text=True) == "generated text"
    assert len(requests) == 1
    assert requests[0]["model"] == "gpt-6-luna"
    assert requests[0]["reasoning_effort"] == "none"
