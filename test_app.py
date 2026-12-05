import os
import unittest
from unittest.mock import patch

from app import app

class PublicCopyTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.key = patch.dict(os.environ, {'OPENAI_API_KEY': ''})
        self.key.start()
        self.addCleanup(self.key.stop)

    def test_workshop_flow(self):
        home = self.client.get('/')
        self.assertIn('見本モード', home.get_data(as_text=True))
        self.assertIn("connect-src 'self'", home.headers['Content-Security-Policy'])
        with self.client.get('/static/editor.mjs') as script:
            self.assertEqual(script.status_code, 200)
        story = self.client.post('/api/story', json={'title':'もり', 'hero':'うさぎ', 'idea':'かぎ'})
        self.assertEqual(story.status_code, 200)
        pages = story.json['pages']
        self.assertEqual(len(pages), 4)
        self.assertTrue(pages[-1].endswith('おしまい'))
        image = self.client.post('/api/illustration', json={'page':0, 'text':'もり'})
        self.assertEqual(image.status_code, 200)
        png = image.json['png']
        self.assertTrue(png.startswith('iVBOR'))
        pages[0] = 'へんしゅうした おはなしです。'
        for orientation in ('portrait', 'landscape'):
            pdf = self.client.post('/api/pdf', json={'title':'もり', 'pages':pages, 'images':[png]+[None]*4, 'orientation':orientation})
            self.assertEqual(pdf.status_code, 200)
            self.assertEqual(pdf.mimetype, 'application/pdf')
            self.assertTrue(pdf.data.startswith(b'%PDF'))
            self.assertIn(b'/Count 5', pdf.data)

    def test_rejects_wrong_shape_and_invalid_image(self):
        self.assertEqual(self.client.post('/api/illustration', json={'page':True,'text':''}).status_code,400)
        self.assertEqual(self.client.post('/api/pdf', json={'title':'test','pages':['']*4,'images':['ab!']+[None]*4}).status_code,400)
        self.assertEqual(self.client.post('/api/story', json=[]).status_code,400)

if __name__ == '__main__':
    unittest.main()
