from types import SimpleNamespace

from PIL import Image as PILImage
import pytest

from server.services import image_service


def _image_response(value="image-data"):
    return SimpleNamespace(
        data=[SimpleNamespace(b64_json=value)],
        usage=SimpleNamespace(input_tokens=1, output_tokens=2),
    )


def test_gpt_image_2_generation_uses_runtime_model(monkeypatch):
    request = {}

    def generate(**kwargs):
        request.update(kwargs)
        return _image_response()

    monkeypatch.setattr(
        image_service,
        "client",
        SimpleNamespace(images=SimpleNamespace(generate=generate)),
    )
    monkeypatch.setattr(
        image_service,
        "resolve_ai_runtime_settings",
        lambda _cfg: {
            "image_model": "gpt-image-2",
            "gpt_image_quality": "low",
        },
    )

    result, usage = image_service.GPTImageGenerator.create_image("a red dragon")

    assert result == "image-data"
    assert usage.input_tokens == 1
    assert request["model"] == "gpt-image-2"
    assert request["quality"] == "low"


@pytest.mark.parametrize("model", ["gpt-image-2", "gpt-image-2-2026-04-21"])
@pytest.mark.parametrize("input_fidelity", ["high", "low", None])
def test_gpt_image_2_edit_omits_unsupported_input_fidelity(monkeypatch, model, input_fidelity):
    request = {}

    def edit(**kwargs):
        request.update(kwargs)
        return _image_response("edited-image-data")

    monkeypatch.setattr(
        image_service,
        "client",
        SimpleNamespace(images=SimpleNamespace(edit=edit)),
    )
    monkeypatch.setattr(
        image_service,
        "resolve_ai_runtime_settings",
        lambda _cfg: {
            "image_model": model,
            "gpt_image_quality": "low",
        },
    )

    image = PILImage.new("RGBA", (32, 32), "white")
    result, _usage = image_service.GPTImageGenerator.edit_image(
        image,
        "make the dragon blue",
        0,
        0,
        32,
        32,
        input_fidelity=input_fidelity,
    )

    assert result == "edited-image-data"
    assert request["model"] == model
    assert request["quality"] == "low"
    assert "input_fidelity" not in request
    assert "input_fidelity" not in request.get("extra_body", {})


@pytest.mark.parametrize("input_fidelity", ["high", "low", None])
def test_gpt_image_1_5_edit_retains_supported_input_fidelity(monkeypatch, input_fidelity):
    request = {}

    def edit(**kwargs):
        request.update(kwargs)
        return _image_response()

    monkeypatch.setattr(
        image_service, "client", SimpleNamespace(images=SimpleNamespace(edit=edit))
    )
    monkeypatch.setattr(
        image_service, "resolve_ai_runtime_settings",
        lambda _cfg: {"image_model": "gpt-image-1.5", "gpt_image_quality": "low"},
    )
    image_service.GPTImageGenerator.edit_image(
        PILImage.new("RGBA", (32, 32), "white"), "a blue octopus",
        0, 0, 32, 32, input_fidelity=input_fidelity,
    )
    assert request["model"] == "gpt-image-1.5"
    assert request.get("extra_body", {}).get("input_fidelity") == input_fidelity


def test_legacy_generator_environment_values_route_to_gpt_image_2(monkeypatch):
    received = []

    def create_image(prompt, **_kwargs):
        received.append(prompt)
        return "image-data", None

    monkeypatch.setattr(
        image_service.GPTImageGenerator,
        "create_image",
        staticmethod(create_image),
    )
    monkeypatch.setattr(
        image_service,
        "translate_image_prompt",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("GPT Image prompts must not use the legacy translator")
        ),
    )

    for legacy_value in ("GPT_IMAGE_1", "DALLE", "STABILITY"):
        monkeypatch.setenv("IMAGE_GENERATOR", legacy_value)
        assert image_service.generate_image_core("あかい ドラゴン", 1) == "image-data"

    assert received == ["あかい ドラゴン"] * 3

