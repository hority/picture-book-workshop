import unittest
from unittest.mock import patch, MagicMock
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from server import app, db
from server.models.user import User
from server.models.picturebook import PictureBook
from server.models.page import Page
from server.models.image import Image
from server.views import ensure_page_video

class TestCoverPageVideo(unittest.TestCase):
    @patch('server.video_jobs.render_page_video')
    @patch('server.views.subprocess')
    @patch('server.views.router.tts')
    def test_cover_page_uses_book_title(self, mock_tts, mock_subproc, mock_render):
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(id='u', name='u', password='pw')
            db.session.add(user)
            db.session.commit()
            pb = PictureBook(user_key=user.key, title='My Book', hero='h', user_story='u')
            db.session.add(pb)
            db.session.commit()
            from PIL import Image as PILImage
            import io
            buf = io.BytesIO()
            PILImage.new('RGB', (1, 1), color='white').save(buf, format='PNG')
            img = Image(key='img', user_key=user.key, data=buf.getvalue(), prompt='p')
            db.session.add(img)
            db.session.commit()
            page = Page(book_key=pb.key, page_number=0, story='', prompt='', image_url='img')
            db.session.add(page)
            db.session.commit()

            fake_speech = MagicMock()
            fake_speech.response = MagicMock(headers={})
            fake_speech.stream_to_file = lambda p: open(p, 'wb').write(b'0')
            mock_tts.return_value = fake_speech
            mock_subproc.check_output.return_value = b'1'
            mock_subproc.run.return_value = MagicMock(returncode=0)
            mock_render.side_effect = lambda img_path, text, out_path, dur, **kw: open(out_path, 'wb').write(b'0')

            path = ensure_page_video(page, 'ja')
            args, kwargs = mock_render.call_args
            self.assertEqual(args[1], 'My Book')
            self.assertFalse(kwargs['scroll'])
            self.assertEqual(kwargs['font_size'], 96)
            self.assertTrue(path.exists())
            path.unlink()

if __name__ == '__main__':
    unittest.main()
