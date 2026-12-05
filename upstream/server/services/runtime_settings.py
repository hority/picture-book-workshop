"""Standalone setting adapter; no private URLs, models, or databases."""
import os
def resolve_ai_runtime_settings(_cfg):
    return {'llm_model': os.getenv('PICTUREBOOK_TEXT_MODEL', 'gpt-4.1-mini')}
