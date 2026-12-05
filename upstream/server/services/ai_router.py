"""Portfolio adapter replacing the upstream production routing/settings."""
import json
import os
from types import SimpleNamespace

class LocalRouter:
    cfg = {}

    def llm_chat(self, messages, **kwargs):
        key = os.getenv('OPENAI_API_KEY')
        if key:
            from openai import OpenAI
            model = kwargs.pop('model', os.getenv('PICTUREBOOK_TEXT_MODEL', 'gpt-4.1-mini'))
            return OpenAI(api_key=key, timeout=45, max_retries=0).chat.completions.create(
                model=model, messages=messages, **kwargs
            )
        # Completely synthetic example with the same structured response contract.
        example = {'story1': 'うさぎは もりの いりぐちで、ちいさな かぎを ひろいました。',
                   'story2': 'ことりが「おとしものかな」と たずねました。',
                   'story3': 'ふたりは かぎを なくした くまを みつけました。',
                   'story4': 'くまは ふたりに おれいを いい、みんなで おちゃを のみました。'}
        keys = kwargs.get('response_format', {}).get('json_schema', {}).get('schema', {}).get('properties', {})
        if keys and not all(k in example for k in keys):
            raise ValueError('この編集には AI API キーが必要です')
        result = {key: example[key] for key in keys} if keys else example
        return SimpleNamespace(usage=None, choices=[SimpleNamespace(finish_reason='stop',
            message=SimpleNamespace(content=json.dumps(result, ensure_ascii=False), refusal=None))])

router = LocalRouter()
