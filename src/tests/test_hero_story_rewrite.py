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
    create_hero_rewrite_messages,
    rewrite_stories_for_new_hero,
)
from server.views import update_picture_book


class TestHeroStoryRewriteService(unittest.TestCase):
    def test_prompt_contains_the_complete_story_and_preservation_rules(self):
        messages = create_hero_rewrite_messages(
            "もりのぼうけん",
            "しろいうさぎ",
            "あかいぼうしのねこ",
            "ともだちをたすけるおはなし",
            [{"page_key": 11, "page_number": "1", "story": "うさぎが　あるいた。"}],
            "ja",
        )

        payload = json.loads(messages[1]["content"])
        self.assertEqual(payload["old_hero"], "しろいうさぎ")
        self.assertEqual(payload["new_hero"], "あかいぼうしのねこ")
        self.assertEqual(payload["pages"][0]["page_key"], 11)
        self.assertIn("あらすじ、出来事", messages[0]["content"])

    @patch('server.services.usage_service.record_api_usage')
    @patch('server.services.story_service.router.llm_chat')
    def test_rewrites_every_existing_page_in_one_structured_call(
        self,
        mock_llm_chat,
        mock_record_usage,
    ):
        response = {
            "user_story": "うさぎが　ともだちを　たすける　おはなし",
            "stories": [
                {"page_key": 11, "story": "うさぎが　もりを　あるいた。"},
                {"page_key": 12, "story": "ねこは　ともだちを　みつけた。"},
            ],
        }
        usage = SimpleNamespace(prompt_tokens=100, completion_tokens=40)
        mock_llm_chat.return_value = SimpleNamespace(
            model="gpt-5.6-luna-2026-08-06",
            usage=usage,
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(response)))],
        )

        result = rewrite_stories_for_new_hero(
            "もりのぼうけん",
            "うさぎ",
            "ねこ",
            "うさぎが　ともだちを　たすける　おはなし",
            [
                {"page_key": 11, "page_number": "1", "story": "うさぎが　もりを　あるいた。"},
                {"page_key": 12, "page_number": "2", "story": "うさぎは　ともだちを　みつけた。"},
            ],
            7,
            "ja",
        )

        self.assertEqual(mock_llm_chat.call_count, 1)
        self.assertEqual(mock_llm_chat.call_args.kwargs["model"], "gpt-6-luna")
        response_format = mock_llm_chat.call_args.kwargs["response_format"]
        self.assertEqual(response_format["type"], "json_schema")
        self.assertTrue(response_format["json_schema"]["strict"])
        self.assertEqual(result["stories"][11], "ねこが　もりを　あるいた。")
        self.assertEqual(result["user_story"], "ねこが　ともだちを　たすける　おはなし")
        mock_record_usage.assert_called_once_with(
            7,
            "gpt-6-luna",
            usage,
        )

    @patch('server.services.usage_service.record_api_usage')
    @patch('server.services.story_service.router.llm_chat')
    def test_rejects_a_partial_page_response(self, mock_llm_chat, _mock_record_usage):
        response = {
            "user_story": "ねこのおはなし",
            "stories": [{"page_key": 11, "story": "ねこが　あるいた。"}],
        }
        mock_llm_chat.return_value = SimpleNamespace(
            model="gpt-5.6-luna",
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(response)))],
        )

        with self.assertRaises(StoryRewriteError):
            rewrite_stories_for_new_hero(
                "title",
                "うさぎ",
                "ねこ",
                "summary",
                [
                    {"page_key": 11, "page_number": "1", "story": "story 1"},
                    {"page_key": 12, "page_number": "2", "story": "story 2"},
                ],
                7,
            )


class TestHeroStoryRewriteRoute(unittest.TestCase):
    def setUp(self):
        self.context = app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        self.user = User(id='rewrite-user', name='Rewrite User')
        self.user.set_password('pw')
        db.session.add(self.user)
        db.session.commit()

        self.book = PictureBook(
            user_key=self.user.key,
            title='もりのぼうけん',
            hero='しろいうさぎ',
            user_story='うさぎが　ともだちを　たすける',
        )
        db.session.add(self.book)
        db.session.commit()
        self.cover = Page(
            book_key=self.book.key,
            page_number='0',
            story='',
            prompt='しろいうさぎ',
            image_url='cover-image',
        )
        self.page = Page(
            book_key=self.book.key,
            page_number='1',
            story='うさぎが　もりを　あるいた。',
            prompt='もりを　あるく　うさぎ',
            image_url='page-image',
        )
        db.session.add_all([self.cover, self.page])
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        self.context.pop()

    @patch('server.views.rewrite_stories_for_new_hero')
    def test_hero_change_atomically_updates_summary_pages_and_cover_prompt(self, mock_rewrite):
        mock_rewrite.return_value = {
            "user_story": "ねこが　ともだちを　たすける",
            "stories": {self.page.key: "ねこが　もりを　あるいた。"},
        }

        with app.test_request_context(
            f'/api/picturebook/{self.book.key}',
            method='PUT',
            json={"hero": "  あかいぼうしのねこ  "},
        ):
            session['language'] = 'ja'
            login_user(self.user)
            response = app.make_response(update_picture_book(self.book.key))

        self.assertEqual(response.status_code, 200)
        db.session.expire_all()
        updated_book = db.session.get(PictureBook, self.book.key)
        updated_cover = db.session.get(Page, self.cover.key)
        updated_page = db.session.get(Page, self.page.key)
        self.assertEqual(updated_book.hero, 'あかいぼうしのねこ')
        self.assertEqual(updated_book.user_story, 'ねこが　ともだちを　たすける')
        self.assertEqual(updated_cover.prompt, 'あかいぼうしのねこ')
        self.assertEqual(updated_page.story, 'ねこが　もりを　あるいた。')
        self.assertEqual(updated_page.prompt, 'もりを　あるく　うさぎ')
        self.assertEqual(updated_page.image_url, 'page-image')
        mock_rewrite.assert_called_once()

    @patch('server.views.rewrite_stories_for_new_hero')
    def test_rewrite_failure_leaves_the_book_unchanged(self, mock_rewrite):
        mock_rewrite.side_effect = StoryRewriteError('missing page')

        with app.test_request_context(
            f'/api/picturebook/{self.book.key}',
            method='PUT',
            json={"hero": "あかいぼうしのねこ"},
        ):
            login_user(self.user)
            response = app.make_response(update_picture_book(self.book.key))

        self.assertEqual(response.status_code, 502)
        db.session.expire_all()
        updated_book = db.session.get(PictureBook, self.book.key)
        updated_page = db.session.get(Page, self.page.key)
        self.assertEqual(updated_book.hero, 'しろいうさぎ')
        self.assertEqual(updated_page.story, 'うさぎが　もりを　あるいた。')


if __name__ == '__main__':
    unittest.main()
