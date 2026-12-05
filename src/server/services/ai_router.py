import os
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

import yaml

from .ai_text import TextLLMClientFactory, chat_completion
from .ai_media import MediaClient


def _to_namespace(obj):
    if isinstance(obj, dict):
        return SimpleNamespace(**{k: _to_namespace(v) for k, v in obj.items()})
    if isinstance(obj, list):
        return [_to_namespace(v) for v in obj]
    if isinstance(obj, str):
        return os.path.expandvars(obj)
    return obj


def load_config(path: Optional[Path] = None):
    base = Path(__file__).resolve().parents[3]
    env_path = os.getenv("AI_CONFIG_PATH")
    cfg_path = path or (Path(env_path) if env_path else base / "config" / "ai.yaml")
    with open(cfg_path) as f:
        data = yaml.safe_load(f) or {}
    return _to_namespace(data)


class AIRouter:
    def __init__(self, cfg):
        self.cfg = cfg
        self.text_factory = TextLLMClientFactory(cfg)
        self.media = MediaClient(cfg)

    def llm_chat(self, messages, **kwargs):
        return chat_completion(self.text_factory, self.cfg, messages, **kwargs)

    def image(self, prompt, **kwargs):
        return self.media.generate_image(prompt, **kwargs)

    def tts(self, text, **kwargs):
        return self.media.tts(text, **kwargs)

    def stt(self, file_path, **kwargs):
        return self.media.transcribe(file_path, **kwargs)


# Global router instance
router = AIRouter(load_config())

