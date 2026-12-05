import json
import logging

from .ai_router import router
from .runtime_settings import resolve_ai_runtime_settings
from . import picturebook_prompts as prompts

logger = logging.getLogger(__name__)


def _active_text_model():
    return resolve_ai_runtime_settings(router.cfg)["llm_model"]


def _complete_content(completion):
    """Never persist a refusal or an incomplete generation as story text."""
    choices = getattr(completion, "choices", None)
    if not choices:
        raise StoryRewriteError("The story response returned no choices")
    choice = choices[0]
    message = choice.message
    if (
        getattr(choice, "finish_reason", "stop") != "stop"
        or getattr(message, "refusal", None)
        or not isinstance(message.content, str)
        or not message.content.strip()
    ):
        raise StoryRewriteError("The story response returned no complete content")
    return message.content


class StoryRewriteError(ValueError):
    """Raised when generated or rewritten story pages cannot safely be saved."""


def create_hero_rewrite_messages(
    title,
    old_hero,
    new_hero,
    user_story,
    pages,
    language='ja',
):
    """Build one prompt that preserves the story while changing its protagonist."""
    story_payload = {
        "title": title or "",
        "old_hero": old_hero or "",
        "new_hero": new_hero or "",
        "user_story": user_story or "",
        "pages": pages,
    }

    return prompts.hero_rewrite_messages(story_payload, language)


def rewrite_stories_for_new_hero(
    title,
    old_hero,
    new_hero,
    user_story,
    pages,
    user_key,
    language='ja',
):
    """Rewrite all existing story pages in one LLM call and validate the result."""
    story_pages = [
        {
            "page_key": int(page["page_key"]),
            "page_number": str(page["page_number"]),
            "story": page["story"],
        }
        for page in pages
        if page.get("story")
    ]

    if not story_pages and not user_story:
        return {"user_story": user_story or "", "stories": {}}

    expected_page_keys = {page["page_key"] for page in story_pages}
    page_key_schema = {"type": "integer"}
    if expected_page_keys:
        page_key_schema["enum"] = sorted(expected_page_keys)

    response_format = {
        "type": "json_schema",
        "json_schema": {
            "name": "rewritten_picture_book_stories",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {
                    "user_story": {
                        "type": "string",
                        "description": "Story summary rewritten for the new protagonist",
                    },
                    "stories": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "page_key": page_key_schema,
                                "story": {
                                    "type": "string",
                                    "description": "Page story rewritten for the new protagonist",
                                },
                            },
                            "required": ["page_key", "story"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["user_story", "stories"],
                "additionalProperties": False,
            },
        },
    }

    model = _active_text_model()
    completion = router.llm_chat(
        create_hero_rewrite_messages(
            title,
            old_hero,
            new_hero,
            user_story,
            story_pages,
            language,
        ),
        model=model,
        response_format=response_format,
    )

    from .usage_service import record_api_usage
    record_api_usage(
        user_key,
        model,
        completion.usage,
    )

    content = _complete_content(completion)

    try:
        result = json.loads(content)
    except (TypeError, json.JSONDecodeError) as err:
        raise StoryRewriteError("The story rewrite returned invalid JSON") from err

    if not isinstance(result, dict):
        raise StoryRewriteError("The story rewrite response has an invalid shape")

    rewritten_items = result.get("stories")
    rewritten_user_story = result.get("user_story")
    if not isinstance(rewritten_items, list) or not isinstance(rewritten_user_story, str):
        raise StoryRewriteError("The story rewrite response has an invalid shape")

    rewritten_stories = {}
    for item in rewritten_items:
        if not isinstance(item, dict):
            raise StoryRewriteError("The story rewrite contains an invalid page")
        page_key = item.get("page_key")
        story = item.get("story")
        if (
            not isinstance(page_key, int)
            or page_key in rewritten_stories
            or not isinstance(story, str)
            or not story.strip()
        ):
            raise StoryRewriteError("The story rewrite contains an invalid page")
        story = story.strip()
        if old_hero and old_hero not in new_hero:
            story = story.replace(old_hero, new_hero)
        rewritten_stories[page_key] = story

    if set(rewritten_stories) != expected_page_keys:
        raise StoryRewriteError("The story rewrite did not return every page exactly once")

    rewritten_user_story = rewritten_user_story.strip()
    if not user_story:
        rewritten_user_story = ""
    elif not rewritten_user_story:
        raise StoryRewriteError("The story rewrite removed the story summary")
    elif old_hero and old_hero not in new_hero:
        rewritten_user_story = rewritten_user_story.replace(old_hero, new_hero)

    return {
        "user_story": rewritten_user_story,
        "stories": rewritten_stories,
    }


def create_story_instruction_rewrite_messages(
    title,
    hero,
    user_story,
    pages,
    instruction,
    scope,
    target_page_key=None,
    language='ja',
):
    """Build a prompt for changing one page or the complete existing story."""
    payload = {
        "title": title or "",
        "hero": hero or "",
        "user_story": user_story or "",
        "change_request": instruction,
        "scope": scope,
        "target_page_key": target_page_key,
        "pages": pages,
    }

    return prompts.instruction_rewrite_messages(payload, language)


def rewrite_stories_with_instruction(
    title,
    hero,
    user_story,
    pages,
    instruction,
    scope,
    user_key,
    target_page_key=None,
    language='ja',
):
    """Apply a user's change request in one call to the selected text model."""
    normalized_pages = [
        {
            "page_key": int(page["page_key"]),
            "page_number": str(page["page_number"]),
            "story": page.get("story") or "",
        }
        for page in pages
    ]
    if scope == "page" and target_page_key is None:
        raise StoryRewriteError("A target page is required for page scope")
    if scope == "page":
        expected_page_keys = {int(target_page_key)}
    elif scope == "all":
        expected_page_keys = {page["page_key"] for page in normalized_pages}
    else:
        raise StoryRewriteError("Invalid story rewrite scope")

    available_page_keys = {page["page_key"] for page in normalized_pages}
    if not expected_page_keys or not expected_page_keys.issubset(available_page_keys):
        raise StoryRewriteError("The requested story page does not exist")

    schema_properties = {
        "stories": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "page_key": {
                        "type": "integer",
                        "enum": sorted(expected_page_keys),
                    },
                    "story": {
                        "type": "string",
                        "description": "Page story rewritten for change_request",
                    },
                },
                "required": ["page_key", "story"],
                "additionalProperties": False,
            },
        },
    }
    schema_required = ["stories"]
    if scope == "all":
        schema_properties["user_story"] = {
            "type": "string",
            "description": "A concise summary of the rewritten complete story",
        }
        schema_required.append("user_story")

    response_format = {
        "type": "json_schema",
        "json_schema": {
            "name": "instruction_rewritten_picture_book_stories",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": schema_properties,
                "required": schema_required,
                "additionalProperties": False,
            },
        },
    }

    model = _active_text_model()
    completion = router.llm_chat(
        create_story_instruction_rewrite_messages(
            title,
            hero,
            user_story,
            normalized_pages,
            instruction,
            scope,
            target_page_key,
            language,
        ),
        model=model,
        response_format=response_format,
    )

    from .usage_service import record_api_usage
    record_api_usage(user_key, model, completion.usage)

    content = _complete_content(completion)
    try:
        result = json.loads(content)
    except (TypeError, json.JSONDecodeError) as err:
        raise StoryRewriteError("The story rewrite returned invalid JSON") from err
    if not isinstance(result, dict) or not isinstance(result.get("stories"), list):
        raise StoryRewriteError("The story rewrite response has an invalid shape")

    rewritten_stories = {}
    for item in result["stories"]:
        if not isinstance(item, dict):
            raise StoryRewriteError("The story rewrite contains an invalid page")
        page_key = item.get("page_key")
        story = item.get("story")
        if (
            not isinstance(page_key, int)
            or page_key in rewritten_stories
            or not isinstance(story, str)
            or not story.strip()
        ):
            raise StoryRewriteError("The story rewrite contains an invalid page")
        rewritten_stories[page_key] = story.strip()

    if set(rewritten_stories) != expected_page_keys:
        raise StoryRewriteError("The story rewrite did not return every page exactly once")

    rewritten_user_story = None
    if scope == "all":
        rewritten_user_story = result.get("user_story")
        if not isinstance(rewritten_user_story, str) or not rewritten_user_story.strip():
            raise StoryRewriteError("The story rewrite returned an invalid summary")
        rewritten_user_story = rewritten_user_story.strip()

    return {
        "user_story": rewritten_user_story,
        "stories": rewritten_stories,
    }

def generate_story_and_prompt(title, hero, user_story, user_key, language='ja'):
    story, usage = generate_story_core(
        title, "", hero, user_story, language, structured=True
    )
    from .usage_service import record_api_usage
    record_api_usage(user_key, _active_text_model(), usage)

    try:
        result = json.loads(story)
    except (TypeError, json.JSONDecodeError) as err:
        raise StoryRewriteError("The generated story returned invalid JSON") from err

    expected_keys = {f"story{i}" for i in range(1, 5)}
    if (
        not isinstance(result, dict)
        or set(result) != expected_keys
        or any(not isinstance(value, str) or not value.strip() for value in result.values())
    ):
        raise StoryRewriteError("The generated story must contain four nonempty pages")

    result = {key: value.strip() for key, value in result.items()}
    result["story4"] += "　おしまい" if language == 'ja' else " The end."
    return result


def generate_missing_page_story(title, hero, stories, missing_number, user_key, language='ja'):
    """Fill one gap, retaining the existing single-key JSON response contract."""
    key = f"story{missing_number}"
    completion = router.llm_chat(
        prompts.missing_page_messages(title, hero, stories, missing_number, language),
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "missing_picture_book_page", "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {key: {"type": "string", "minLength": 1}},
                    "required": [key], "additionalProperties": False,
                },
            },
        },
    )
    from .usage_service import record_api_usage
    record_api_usage(user_key, _active_text_model(), completion.usage)
    try:
        data = json.loads(_complete_content(completion))
    except (TypeError, json.JSONDecodeError) as err:
        raise StoryRewriteError("The missing page returned invalid JSON") from err
    if (
        not isinstance(data, dict) or set(data) != {key}
        or not isinstance(data[key], str) or not data[key].strip()
    ):
        raise StoryRewriteError("The missing page returned invalid content")
    return {key: data[key].strip()}


def create_prompt_hint_messages(title, hero, story, language='ja'):
    return prompts.hint_messages(title, hero, story, language)


def generate_story_core(title, scene, hero, user_story, language='ja', structured=False):
    kwargs = {"temperature": 0.0}
    if structured:
        page_keys = [f"story{i}" for i in range(1, 5)]
        kwargs["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "generated_picture_book_stories",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        key: {"type": "string", "minLength": 1} for key in page_keys
                    },
                    "required": page_keys,
                    "additionalProperties": False,
                },
            },
        }

    completion = router.llm_chat(
        create_story_prompt(title, scene, hero, user_story, language, structured=structured),
        **kwargs,
    )
    if structured and (
        not completion.choices
        or getattr(completion.choices[0], "finish_reason", None) != "stop"
        or getattr(completion.choices[0].message, "refusal", None)
        or not completion.choices[0].message.content
    ):
        raise StoryRewriteError("The generated story returned no complete content")
    result = completion.choices[0].message.content
    return result, completion.usage

def create_chat_prompt(messages, language='ja'):
    return prompts.chat_messages(messages, language)


def create_story_prompt(title, scene, hero, user_story, language='ja', structured=False):
    return prompts.story_messages(title, scene, hero, user_story, language, structured)
