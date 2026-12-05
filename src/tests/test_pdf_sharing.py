"""Signed PDF access exercised through the real registered Flask routes."""
import time
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from flask import Response, g
from itsdangerous import URLSafeTimedSerializer

from tests.test_authorization import AuthorizationFixture
from server import db
from server.models import PictureBook
from server.sharing import PDF_SHARE_MAX_AGE, PDF_SHARE_SALT


class TestPDFSharing(AuthorizationFixture, unittest.TestCase):
    url_prefix = '/workshop'

    def setUp(self):
        super().setUp()
        self.second_book = PictureBook(user_key=self.other.key, title='Other book',
                                      hero='Other', user_story='Other story')
        db.session.add(self.second_book)
        db.session.commit()
        self.renderers = []
        for name in ('export_pdf_portrait', 'export_pdf_landscape'):
            patcher = patch(f'server.views.{name}', side_effect=lambda *args:
                            Response(b'%PDF-stub', mimetype='application/pdf'))
            self.renderers.append(patcher.start())
            self.addCleanup(patcher.stop)

    def sign_out(self):
        with self.client.session_transaction() as session:
            session.clear()
        g.pop('_login_user', None)

    def share_path(self, key=None):
        return f'{self.url_prefix}/api/picturebook/{key or self.book.key}/share'

    def pdf_paths(self, key=None):
        base = f'{self.url_prefix}/api/picturebook/{key or self.book.key}'
        return [base + '.pdf', base + '-landscape.pdf']

    def issue(self):
        self.sign_in(self.owner)
        response = self.client.get(self.share_path())
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertEqual(response.json['expires_in'], 7 * 24 * 60 * 60)
        self.sign_out()
        return response.json

    def assert_denied(self, urls):
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertIn(response.status_code, (401, 403, 404))
        for renderer in self.renderers:
            renderer.assert_not_called()

    def test_anonymous_unsigned_download_and_share_are_denied(self):
        self.assert_denied(self.pdf_paths() + [self.share_path()])

    def test_only_owner_or_admin_can_issue_links(self):
        self.sign_in(self.other)
        self.assertEqual(self.client.get(self.share_path()).status_code, 404)
        self.sign_in(self.admin)
        self.assertEqual(self.client.get(self.share_path()).status_code, 200)
        self.assertEqual(self.client.get(self.share_path(987654)).status_code, 404)

    def test_owner_and_admin_can_download_without_a_token(self):
        for user in (self.owner, self.admin):
            self.sign_in(user)
            for path in self.pdf_paths():
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_other_user_cannot_download_unsigned(self):
        self.sign_in(self.other)
        self.assert_denied(self.pdf_paths())

    def test_signed_anonymous_urls_preserve_prefix_and_work_for_both_layouts(self):
        links = self.issue()
        for orientation in ('portrait', 'landscape'):
            parsed = urlsplit(links[orientation])
            self.assertEqual(parsed.netloc, 'localhost')
            self.assertTrue(parsed.path.startswith('/workshop/api/picturebook/'))
            self.assertTrue(parse_qs(parsed.query)['token'][0])
            response = self.client.get(links[orientation])
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, 'application/pdf')
        for renderer in self.renderers:
            renderer.assert_called_once_with(self.book.key, None)

    def test_tampering_and_another_book_are_denied(self):
        links = self.issue()
        token = parse_qs(urlsplit(links['portrait']).query)['token'][0]
        # Change the signed payload, not a base64 padding bit.
        tampered = ('A' if token[0] != 'A' else 'B') + token[1:]
        self.assert_denied([p + '?token=' + tampered for p in self.pdf_paths()])
        self.assert_denied([p + '?token=' + token for p in self.pdf_paths(self.second_book.key)])

    def test_expired_token_is_denied(self):
        now = int(time.time())
        with patch('itsdangerous.timed.time.time', return_value=now - PDF_SHARE_MAX_AGE - 1):
            links = self.issue()
        self.assert_denied([links['portrait'], links['landscape']])

    def test_shared_pdf_survives_login_session_expiry(self):
        # A workshop login need not remain active for a take-home PDF link.
        links = self.issue()
        with patch('itsdangerous.timed.time.time', return_value=int(time.time()) + 86400):
            self.assertEqual(self.client.get(links['portrait']).status_code, 200)

    def test_wrong_purpose_or_magic_salt_is_denied(self):
        for salt, purpose in ((PDF_SHARE_SALT, 'login'), ('magic-qr', 'pdf-download')):
            token = URLSafeTimedSerializer(self.app.secret_key, salt=salt).dumps({
                'purpose': purpose, 'book_key': self.book.key})
            self.assert_denied([p + '?token=' + token for p in self.pdf_paths()])

    def test_qr_is_rendered_locally(self):
        self.sign_in(self.owner)
        response = self.client.get(self.url_prefix + '/api/qrcode', query_string={
            'data': 'https://example.invalid/workshop/api/picturebook/1.pdf?token=example',
            'size': '200x200'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'image/png')
