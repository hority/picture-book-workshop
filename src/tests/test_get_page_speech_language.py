import unittest
from unittest.mock import MagicMock, patch
import os, sys, hashlib
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from server import app, db
from server.models.user import User
from server.models.picturebook import PictureBook
from server.models.page import Page
from server.views import get_page_speech, speech_cache


class TestPageSpeechLanguage(unittest.TestCase):
    @patch('server.views.router.tts')
    def test_speech_uses_language_and_cache(self, mock_tts):
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(id='u', name='u', password='pw')
            db.session.add(user)
            db.session.commit()
            pb = PictureBook(user_key=user.key, title='Book', hero='hero', user_story='')
            db.session.add(pb)
            db.session.commit()
            page = Page(book_key=pb.key, page_number=1, story='hello world', prompt='')
            db.session.add(page)
            db.session.commit()

            fake_speech = MagicMock()
            fake_speech.response = MagicMock(headers={})
            fake_speech.stream_to_file = lambda p: open(p, 'wb').write(b'0')
            mock_tts.return_value = fake_speech

            text = page.story
            h_en = hashlib.sha1(f'en:{text}'.encode('utf-8')).hexdigest()
            h_ja = hashlib.sha1(f'ja:{text}'.encode('utf-8')).hexdigest()
            path_en = speech_cache / f'{h_en}.mp3'
            path_ja = speech_cache / f'{h_ja}.mp3'
            for p in (path_en, path_ja):
                if p.exists():
                    p.unlink()

            from flask_login import login_user
            from flask import session

            with app.test_request_context(f'/api/page/{page.key}/speech'):
                session['language'] = 'en'
                login_user(user)
                get_page_speech(page.key)

            with app.test_request_context(f'/api/page/{page.key}/speech'):
                session['language'] = 'ja'
                login_user(user)
                get_page_speech(page.key)

            self.assertEqual(mock_tts.call_count, 2)
            _, kwargs_en = mock_tts.call_args_list[0]
            _, kwargs_ja = mock_tts.call_args_list[1]
            self.assertTrue(kwargs_en['instructions'].startswith('Read with a stable tone'))
            self.assertTrue(kwargs_ja['instructions'].startswith('安定したトーンで'))
            self.assertTrue(path_en.exists())
            self.assertTrue(path_ja.exists())

            for p in (path_en, path_ja):
                if p.exists():
                    p.unlink()


if __name__ == '__main__':
    unittest.main()
