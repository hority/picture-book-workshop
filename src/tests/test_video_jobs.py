import unittest
from unittest.mock import patch, MagicMock

# Add src to path
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from server import app, db
from server.models.job import Job
from server.models.picturebook import PictureBook
from server.models.page import Page
from server.models.user import User
from server.video_jobs import start_job


class TestStartJob(unittest.TestCase):
    @patch('server.video_jobs.Popen')
    def test_start_job_creates_pending_job(self, mock_popen):
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(id='u', name='User', password='pw')
            db.session.add(user)
            db.session.commit()
            pb = PictureBook(user_key=user.key, title='t', hero='h', user_story='u')
            db.session.add(pb)
            db.session.commit()
            for i in range(5):
                page = Page(book_key=pb.key, page_number=i, story='s', prompt='', image_url='img')
                db.session.add(page)
            db.session.commit()

            job_id = start_job(pb.key)
            job = Job.query.get(job_id)
            self.assertIsNotNone(job)
            self.assertEqual(job.status, 'pending')
        mock_popen.assert_called_once()

    @patch('server.video_jobs.Popen')
    def test_start_job_returns_existing_finished_job(self, mock_popen):
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(id='u3', name='User3', password='pw')
            db.session.add(user)
            db.session.commit()
            pb = PictureBook(user_key=user.key, title='t', hero='h', user_story='u')
            db.session.add(pb)
            db.session.commit()
            for i in range(3):
                page = Page(book_key=pb.key, page_number=i, story='s', prompt='', image_url='img')
                db.session.add(page)
            db.session.commit()

            vid_path = os.path.join('videos', 'cached.mp4')
            os.makedirs('videos', exist_ok=True)
            with open(vid_path, 'wb') as f:
                f.write(b'0')

            job = Job(book_id=pb.key, status='finished', progress=100, download_url=vid_path)
            db.session.add(job)
            db.session.commit()

            job_id = start_job(pb.key)
            self.assertEqual(job_id, job.id)
            mock_popen.assert_not_called()

    @patch('server.video_jobs.Popen')
    def test_start_job_raises_for_incomplete_book(self, mock_popen):
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(id='u2', name='User2', password='pw')
            db.session.add(user)
            db.session.commit()
            pb = PictureBook(user_key=user.key, title='t', hero='h', user_story='u')
            db.session.add(pb)
            db.session.commit()
            db.session.add(Page(book_key=pb.key, page_number=0, story='', prompt='', image_url='img'))
            db.session.add(Page(book_key=pb.key, page_number=1, story='s', prompt='', image_url=''))
            db.session.commit()
            with self.assertRaises(ValueError):
                start_job(pb.key)
            mock_popen.assert_not_called()

class TestJobModel(unittest.TestCase):
    def test_create_job(self):
        with app.app_context():
            db.create_all()
            job = Job(book_id=1)
            db.session.add(job)
            db.session.commit()
            self.assertIsNotNone(job.id)
            self.assertEqual(job.status, 'pending')

if __name__ == '__main__':
    unittest.main()

