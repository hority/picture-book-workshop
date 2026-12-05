import json
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from flask import session
from flask_login import login_user

from server import app, db
from server.models.page import Page
from server.models.picturebook import PictureBook
from server.models.user import User
from server.services.story_service import (
    StoryRewriteError,
    create_story_instruction_rewrite_messages,
    rewrite_stories_with_instruction,
)
from server.views import rewrite_page_story


class TestInstructionStoryRewriteService(unittest.TestCase):
    def setUp(self):
        self.pages = [
            {"page_key": 11, "page_number": "1", "story": "ねこは　もりを　あるいた。"},
            {"page_key": 12, "page_number": "2", "story": "ねこは　ともだちに　あった。"},
        ]

    def test_prompt_contains_change_request_scope_and_complete_context(self):
        messages = create_story_instruction_rewrite_messages(
            "もりのぼうけん",
            "あかいぼうしのねこ",
            "ねこのぼうけん",
            self.pages,
            "うちゅうの　おはなしにして",
            "page",
            11,
            "ja",
        )

        payload = json.loads(messages[1]["content"])
        self.assertEqual(payload["change_request"], "うちゅうの　おはなしにして")
        self.assertEqual(payload["scope"], "page")
        self.assertEqual(payload["target_page_key"], 11)
        self.assertEqual(len(payload["pages"]), 2)
        self.assertIn("target_page_keyだけ", messages[0]["content"])

    def test_page_scope_requires_a_target_page(self):
        with self.assertRaises(StoryRewriteError):
            rewrite_stories_with_instruction(
                "title",
                "hero",
                "summary",
                self.pages,
                "change",
                "page",
                7,
            )

    @patch('server.services.usage_service.record_api_usage')
    @patch('server.services.story_service.router.llm_chat')
    def test_page_scope_rewrites_only_the_target_page(
        self,
        mock_llm_chat,
        mock_record_usage,
    ):
        usage = SimpleNamespace(prompt_tokens=80, completion_tokens=20)
        mock_llm_chat.return_value = SimpleNamespace(
            usage=usage,
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({
                "stories": [{"page_key": 11, "story": "ねこは　つきのうえを　あるいた。"}],
            })))],
        )

        result = rewrite_stories_with_instruction(
            "もりのぼうけん",
            "あかいぼうしのねこ",
            "ねこのぼうけん",
            self.pages,
            "うちゅうの　おはなしにして",
            "page",
            7,
            target_page_key=11,
            language="ja",
        )

        self.assertEqual(result["stories"], {11: "ねこは　つきのうえを　あるいた。"})
        self.assertIsNone(result["user_story"])
        self.assertEqual(mock_llm_chat.call_args.kwargs["model"], "gpt-6-luna")
        schema = mock_llm_chat.call_args.kwargs["response_format"]["json_schema"]["schema"]
        self.assertEqual(schema["required"], ["stories"])
        self.assertNotIn("user_story", schema["properties"])
        mock_record_usage.assert_called_once_with(7, "gpt-6-luna", usage)

    @patch('server.services.usage_service.record_api_usage')
    @patch('server.services.story_service.router.llm_chat')
    def test_all_scope_rewrites_every_page_and_summary(
        self,
        mock_llm_chat,
        _mock_record_usage,
    ):
        mock_llm_chat.return_value = SimpleNamespace(
            usage=SimpleNamespace(prompt_tokens=100, completion_tokens=40),
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({
                "user_story": "ねこが　うちゅうを　ぼうけんする　おはなし",
                "stories": [
                    {"page_key": 11, "story": "ねこは　ロケットに　のりました。"},
                    {"page_key": 12, "story": "ねこは　つきで　ともだちに　あいました。"},
                ],
            })))],
        )

        result = rewrite_stories_with_instruction(
            "もりのぼうけん",
            "あかいぼうしのねこ",
            "ねこのぼうけん",
            self.pages,
            "うちゅうの　おはなしにして",
            "all",
            7,
            language="ja",
        )

        self.assertEqual(set(result["stories"]), {11, 12})
        self.assertEqual(result["user_story"], "ねこが　うちゅうを　ぼうけんする　おはなし")
        schema = mock_llm_chat.call_args.kwargs["response_format"]["json_schema"]["schema"]
        self.assertIn("user_story", schema["required"])

    @patch('server.services.usage_service.record_api_usage')
    @patch('server.services.story_service.router.llm_chat')
    def test_all_scope_rejects_a_partial_response(self, mock_llm_chat, _mock_record_usage):
        mock_llm_chat.return_value = SimpleNamespace(
            usage=SimpleNamespace(prompt_tokens=40, completion_tokens=10),
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({
                "user_story": "あたらしいおはなし",
                "stories": [{"page_key": 11, "story": "あたらしい1ページ"}],
            })))],
        )

        with self.assertRaises(StoryRewriteError):
            rewrite_stories_with_instruction(
                "title",
                "hero",
                "summary",
                self.pages,
                "change",
                "all",
                7,
            )


class TestInstructionStoryRewriteRoute(unittest.TestCase):
    def setUp(self):
        self.context = app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        self.user = User(id='story-rewrite-user', name='Story Rewrite User')
        self.user.set_password('pw')
        db.session.add(self.user)
        db.session.commit()

        self.book = PictureBook(
            user_key=self.user.key,
            title='もりのぼうけん',
            hero='あかいぼうしのねこ',
            user_story='ねこが　もりを　ぼうけんする',
        )
        db.session.add(self.book)
        db.session.commit()
        self.cover = Page(
            book_key=self.book.key,
            page_number='0',
            story='',
            prompt='あかいぼうしのねこ',
            image_url='cover-image',
        )
        self.page1 = Page(
            book_key=self.book.key,
            page_number='1',
            story='ねこは　もりを　あるいた。',
            prompt='original-prompt-1',
            image_url='image-1',
        )
        self.page2 = Page(
            book_key=self.book.key,
            page_number='2',
            story='ねこは　ともだちに　あった。',
            prompt='original-prompt-2',
            image_url='image-2',
        )
        db.session.add_all([self.cover, self.page1, self.page2])
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        self.context.pop()

    @patch('server.views.rewrite_stories_with_instruction')
    def test_page_scope_updates_only_one_story(self, mock_rewrite):
        mock_rewrite.return_value = {
            "user_story": None,
            "stories": {self.page1.key: "ねこは　つきのうえを　あるいた。"},
        }

        with app.test_request_context(
            f'/api/page/{self.page1.key}/story/rewrite',
            method='POST',
            json={"instruction": "うちゅうにして", "scope": "page"},
        ):
            session['language'] = 'ja'
            login_user(self.user)
            response = app.make_response(rewrite_page_story(self.page1.key))

        self.assertEqual(response.status_code, 200)
        db.session.expire_all()
        book = db.session.get(PictureBook, self.book.key)
        page1 = db.session.get(Page, self.page1.key)
        page2 = db.session.get(Page, self.page2.key)
        self.assertEqual(page1.story, "ねこは　つきのうえを　あるいた。")
        self.assertEqual(page2.story, "ねこは　ともだちに　あった。")
        self.assertEqual(book.user_story, "ねこが　もりを　ぼうけんする")
        self.assertEqual(page1.prompt, "original-prompt-1")
        self.assertEqual(page1.image_url, "image-1")
        self.assertEqual(mock_rewrite.call_args.kwargs["target_page_key"], self.page1.key)

    @patch('server.views.rewrite_stories_with_instruction')
    def test_all_scope_updates_every_story_and_summary(self, mock_rewrite):
        mock_rewrite.return_value = {
            "user_story": "ねこが　うちゅうを　ぼうけんする",
            "stories": {
                self.page1.key: "ねこは　ロケットに　のった。",
                self.page2.key: "ねこは　つきで　ともだちに　あった。",
            },
        }

        with app.test_request_context(
            f'/api/page/{self.page1.key}/story/rewrite',
            method='POST',
            json={"instruction": "うちゅうにして", "scope": "all"},
        ):
            login_user(self.user)
            response = app.make_response(rewrite_page_story(self.page1.key))

        self.assertEqual(response.status_code, 200)
        db.session.expire_all()
        book = db.session.get(PictureBook, self.book.key)
        page1 = db.session.get(Page, self.page1.key)
        page2 = db.session.get(Page, self.page2.key)
        self.assertEqual(book.user_story, "ねこが　うちゅうを　ぼうけんする")
        self.assertIn("ロケット", page1.story)
        self.assertIn("つき", page2.story)
        self.assertEqual(page2.prompt, "original-prompt-2")
        self.assertEqual(page2.image_url, "image-2")
        self.assertIsNone(mock_rewrite.call_args.kwargs["target_page_key"])

    @patch('server.views.rewrite_stories_with_instruction')
    def test_invalid_instruction_is_rejected_before_ai_call(self, mock_rewrite):
        with app.test_request_context(
            f'/api/page/{self.page1.key}/story/rewrite',
            method='POST',
            json={"instruction": "  ", "scope": "all"},
        ):
            login_user(self.user)
            response = app.make_response(rewrite_page_story(self.page1.key))

        self.assertEqual(response.status_code, 400)
        mock_rewrite.assert_not_called()


if __name__ == '__main__':
    unittest.main()
