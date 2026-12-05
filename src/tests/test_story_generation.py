import json
from types import SimpleNamespace

import pytest
from flask_login import login_user

from server import app, db
from server.models.page import Page
from server.models.picturebook import PictureBook
from server.models.user import User
from server.services import story_service
from server.views import add_page, add_picture_book


def completion(content, finish_reason="stop", refusal=None):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                finish_reason=finish_reason,
                message=SimpleNamespace(content=content, refusal=refusal),
            )
        ],
        usage=SimpleNamespace(prompt_tokens=100, completion_tokens=100),
    )


@pytest.fixture
def mock_llm(monkeypatch):
    requests = []
    response = completion(json.dumps({f"story{i}": f"page {i}" for i in range(1, 5)}))

    def llm_chat(messages, **kwargs):
        requests.append({"messages": messages, **kwargs})
        return response

    monkeypatch.setattr(story_service.router, "llm_chat", llm_chat)
    monkeypatch.setattr(
        "server.services.usage_service.record_api_usage", lambda *args: None
    )
    return requests, response


@pytest.mark.parametrize("language,ending", [("ja", "　おしまい"), ("en", " The end.")])
def test_new_book_uses_structured_four_page_output(mock_llm, language, ending):
    requests, response = mock_llm
    pages = {f"story{i}": f"  page {i}\nsecond sentence  " for i in range(1, 5)}
    response.choices[0].message.content = json.dumps(pages)

    result = story_service.generate_story_and_prompt("title", "hero", "summary", 7, language)

    assert result == {
        key: value.strip() + (ending if key == "story4" else "")
        for key, value in pages.items()
    }
    assert len(requests) == 1
    response_format = requests[0]["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    schema = response_format["json_schema"]["schema"]
    assert set(schema["required"]) == set(pages)
    assert set(schema["properties"]) == set(pages)
    assert schema["additionalProperties"] is False
    assert all(field["type"] == "string" for field in schema["properties"].values())
    prompt = requests[0]["messages"][0]["content"]
    assert "JSON" in prompt
    assert "story1_org:" not in prompt
    assert "story1:" not in prompt


@pytest.mark.parametrize(
    "content",
    [
        None,
        "",
        "not JSON",
        "\n".join(f"**story{i}:** page {i}" for i in range(1, 5)),
        "```json\n" + json.dumps({f"story{i}": f"page {i}" for i in range(1, 5)}) + "\n```",
        json.dumps([]),
        json.dumps({"story1": "only one page"}),
        json.dumps({f"story{i}": "" for i in range(1, 5)}),
        json.dumps({f"story{i}": " \n　" for i in range(1, 5)}),
        json.dumps({f"story{i}": None for i in range(1, 5)}),
        json.dumps({**{f"story{i}": "text" for i in range(1, 5)}, "extra": "text"}),
    ],
)
def test_invalid_generated_pages_raise_instead_of_returning_empty_book(mock_llm, content):
    _, response = mock_llm
    response.choices[0].message.content = content

    with pytest.raises(story_service.StoryRewriteError):
        story_service.generate_story_and_prompt("title", "hero", "summary", 7)


@pytest.mark.parametrize("finish_reason,refusal", [("length", None), ("content_filter", None), ("stop", "refused")])
def test_incomplete_or_refused_response_is_rejected(mock_llm, finish_reason, refusal):
    _, response = mock_llm
    response.choices[0].finish_reason = finish_reason
    response.choices[0].message.refusal = refusal

    with pytest.raises(story_service.StoryRewriteError):
        story_service.generate_story_and_prompt("title", "hero", "summary", 7)


def test_missing_choices_are_rejected(mock_llm):
    _, response = mock_llm
    response.choices = []

    with pytest.raises(story_service.StoryRewriteError):
        story_service.generate_story_and_prompt("title", "hero", "summary", 7)


@pytest.mark.parametrize("language", ["ja", "en"])
def test_raw_story_generation_keeps_legacy_output_mode(mock_llm, language):
    requests, response = mock_llm
    response.choices[0].message.content = "story1: legacy text"

    content, usage = story_service.generate_story_core("title", "scene", "hero", "summary", language)

    assert content == "story1: legacy text"
    assert usage is response.usage
    assert "response_format" not in requests[0]
    assert "story1:" in requests[0]["messages"][0]["content"]


@pytest.mark.parametrize("language", ["ja", "en"])
@pytest.mark.parametrize("structured", [False, True])
def test_story_prompt_preserves_the_submitted_plot_and_ending(language, structured):
    user_story = "ねこが　かぎを　みつけ、いえに　かえして、おともだちと　ねむる。"
    messages = story_service.create_story_prompt(
        "title", "scene", "hero", user_story, language, structured=structured
    )

    assert json.loads(messages[1]["content"])["user_story"] == user_story
    prompt = messages[0]["content"]
    if language == "en":
        assert "authoritative plot" in prompt
        assert "characters, events, event order, resolution, and ending" in prompt
        assert "only when user_story is empty" in prompt
        assert "Never change the ending to invent a moral" in prompt
    else:
        assert "できるだけ忠実に4ページ" in prompt
        assert "登場人物、出来事、その順番、解決のしかた、結末を保って" in prompt
        assert "user_storyが空の場合だけ" in prompt
        assert "教訓のために指定された結末を変えない" in prompt


@pytest.fixture
def book_user():
    with app.app_context():
        db.drop_all()
        db.create_all()
        user = User(id="story-generation-test", name="Story Generation Test")
        user.set_password("test-password")
        db.session.add(user)
        db.session.commit()
        yield user
        db.session.remove()
        db.drop_all()


def test_create_book_persists_all_four_validated_pages(mock_llm, book_user):
    with app.test_request_context(
        "/api/picturebook", method="POST", json={"title": "title", "hero": "hero", "user_story": "summary"}
    ):
        login_user(book_user)
        response = app.make_response(add_picture_book())

    assert response.status_code == 200
    assert PictureBook.query.count() == 1
    pages = Page.query.filter(Page.page_number != "0").order_by(Page.page_number).all()
    assert [page.story for page in pages] == ["page 1", "page 2", "page 3", "page 4　おしまい"]


def test_create_book_does_not_save_invalid_generation(mock_llm, book_user):
    _, response = mock_llm
    response.choices[0].message.content = json.dumps({"story1": "missing remaining pages"})

    with app.test_request_context(
        "/api/picturebook", method="POST", json={"title": "title", "hero": "hero", "user_story": "summary"}
    ):
        login_user(book_user)
        response = app.make_response(add_picture_book())

    assert response.status_code == 502
    assert response.get_json()["error"]
    assert PictureBook.query.count() == 0
    assert Page.query.count() == 0


def test_invalid_missing_page_returns_json_error_without_saving(mock_llm, book_user):
    _, response = mock_llm
    response.choices[0].message.content = 'not a page'
    book = PictureBook(user_key=book_user.key, title='book', hero='cat', user_story='summary')
    db.session.add(book)
    db.session.commit()
    original = Page(book_key=book.key, page_number='1', story='original', prompt='')
    db.session.add(original)
    db.session.commit()

    with app.test_request_context(
        f'/api/picturebook/{book.key}/page', method='POST',
        json={'position': 'after', 'page_number': 1},
    ):
        login_user(book_user)
        result = app.make_response(add_page(book.key))

    assert result.status_code == 502
    assert result.get_json()['error']
    assert Page.query.count() == 1
    assert Page.query.first().story == 'original'
