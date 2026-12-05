import re
from functools import cached_property

from openai import OpenAI

from .runtime_settings import resolve_ai_runtime_settings


class TextLLMClientFactory:
    def __init__(self, cfg):
        self.cfg = cfg
    @staticmethod
    def configured_client(settings, required_key):
        key = settings.api_key
        if not key or key.startswith("${"):
            raise RuntimeError(f"{required_key} is not configured")
        return OpenAI(api_key=key, base_url=settings.base_url)

    @cached_property
    def _openai(self):
        return self.configured_client(self.cfg.ai.text.openai, "OPENAI_API_KEY")

    @cached_property
    def _groq(self):
        return self.configured_client(self.cfg.ai.text.groq, "GROQ_API_KEY")

    def client(self):
        if self.cfg.ai.text.provider == "groq":
            return self._groq, self.cfg.ai.text.groq.model
        return self._openai, self.cfg.ai.text.openai.model


def chat_completion(factory, cfg, messages, **kwargs):
    unsafe = {
        "logprobs",
        "top_logprobs",
        "logit_bias",
        "n",
        "presence_penalty",
        "frequency_penalty",
        "seed",
    }
    safe_kwargs = {k: v for k, v in kwargs.items() if k not in unsafe}
    client, model_id = factory.client()
    model_override = safe_kwargs.pop("model", None)
    model_id = (
        model_override
        or resolve_ai_runtime_settings(cfg).get("llm_model")
        or model_id
    )

    # Preserve the workshop's non-reasoning latency baseline for Luna, including
    # DB/env-selected models. Astra and 6.1 Sol require at least low effort.
    modern_openai = cfg.ai.text.provider == "openai" and re.match(
        r"^gpt-(?:5\.6|6(?:\.1)?)(?:-|$)", model_id
    )
    if modern_openai:
        effort = safe_kwargs.get("reasoning_effort") or getattr(
            cfg.ai.text.openai, "reasoning_effort", None
        ) or "none"
        if effort == "minimal" or (
            effort == "none" and re.match(r"^gpt-(?:6-astra|6\.1-sol)(?:-|$)", model_id)
        ):
            effort = "low"
        safe_kwargs["reasoning_effort"] = effort
        # Retain the existing omission of temperature. It is not a reliable
        # creativity control across these models; prompt content sets the task.
        safe_kwargs.pop("temperature", None)
        if effort != "none":
            safe_kwargs.pop("top_p", None)

    return client.chat.completions.create(
        model=model_id,
        messages=messages,
        timeout=cfg.ai.text.timeout_seconds,
        **safe_kwargs,
    )

