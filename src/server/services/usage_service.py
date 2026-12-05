from server import db
from server.models import ApiUsage


def record_api_usage(user_key: int, model: str, usage) -> None:
    """Store OpenAI API usage information."""
    if usage is None:
        return
    try:
        prompt_tokens = getattr(usage, "prompt_tokens", None)
        completion_tokens = getattr(usage, "completion_tokens", None)

        if prompt_tokens is None or completion_tokens is None:
            # GPT Image models return input_tokens/output_tokens.
            prompt_tokens = getattr(usage, "input_tokens", None)
            completion_tokens = getattr(usage, "output_tokens", None)

        if prompt_tokens is None or completion_tokens is None:
            return
        entry = ApiUsage(
            user_key=user_key,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
