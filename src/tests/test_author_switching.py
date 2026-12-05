"""Logout returns workshop participants to name entry, never the previous author."""
from datetime import datetime, timedelta, timezone
import inspect
import unittest

from flask import g
from flask_login.utils import encode_cookie

from tests.test_authorization import AuthorizationFixture
from server import db
from server.models import MagicQRCode, MagicUser, PictureBook, User
from server.views import make_magic_ticket


class AuthorSwitchingFixture(AuthorizationFixture):
    def setUp(self):
        super().setUp()
        now = datetime.now(timezone.utc)
        self.qr = MagicQRCode(slug='switch-event', title='Switch workshop',
                              start_at=now - timedelta(hours=1),
                              end_at=now + timedelta(hours=1))
        self.participant = User(id='magic-switch01', name='First author', status=1)
        self.participant.set_password('private-author-password')
        db.session.add_all([self.qr, self.participant])
        db.session.commit()
        self.link = MagicUser(qr_key=self.qr.key, user_key=self.participant.key,
                              user_id=self.participant.id, ticket_nonce=MagicUser.new_ticket_nonce())
        db.session.add(self.link)
        db.session.commit()
        self.token = make_magic_ticket(self.link, "browser")

    def request(self, method, path, **kwargs):
        # The shared fixture app context must model fresh per-request g state.
        for key in ('_login_user', 'clear_magic_cookie', 'logout_magic_slug'):
            g.pop(key, None)
        return self.client.open(self.url_prefix + path, method=method, **kwargs)

    def set_cookie(self, name, value):
        if 'server_name' in inspect.signature(self.client.set_cookie).parameters:
            self.client.set_cookie('localhost', name, value)
        else:
            self.client.set_cookie(name, value)

    def cookie(self, name):
        if hasattr(self.client, 'get_cookie'):
            return self.client.get_cookie(name)
        return next((item for item in self.client.cookie_jar if item.name == name), None)

    def sign_in_author(self):
        self.sign_in(self.participant)
        self.set_cookie('magic_auth', self.token)
        self.set_cookie('remember_token', encode_cookie(self.participant.id))

    def assert_credentials_cleared(self):
        with self.client.session_transaction() as session:
            self.assertNotIn('_user_id', session)
            # Flask-Login may record _fresh=False on later anonymous requests.
            self.assertFalse(session.get('_fresh', False))
            self.assertNotIn('_id', session)
        self.assertIsNone(self.cookie('remember_token'))
        self.assertIsNone(self.cookie('magic_auth'))
        self.assertEqual(self.request('GET', '/api/current_user').status_code, 401)

    url_prefix = ''


class TestAuthorSwitching(AuthorSwitchingFixture, unittest.TestCase):
    def test_author_logout_returns_same_event_and_clears_all_credentials(self):
        self.sign_in_author()
        with self.client.session_transaction() as session:
            session['language'] = 'en'
            session['pending_consent'] = 'previous-author'
        response = self.request('GET', '/logout')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, '/magic/switch-event')
        self.assertNotIn(self.token, response.location)
        self.assertNotIn('private-author-password', response.get_data(as_text=True))
        self.assert_credentials_cleared()
        with self.client.session_transaction() as session:
            self.assertEqual(session.get('language'), 'en')
            self.assertNotIn('pending_consent', session)
        response = self.request('GET', '/magic/switch-event')
        self.assertEqual(response.status_code, 200)
        self.assertIn('name="name"', response.get_data(as_text=True))
        self.assert_credentials_cleared()

    def test_next_name_creates_different_author(self):
        self.sign_in_author()
        self.request('GET', '/logout')
        response = self.request('POST', '/magic/switch-event', data={'name': 'Second author'})
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertNotEqual(session['_user_id'], self.participant.id)
            next_author = User.query.filter_by(id=session['_user_id']).one()
        self.assertEqual(next_author.name, 'Second author')
        self.assertEqual(MagicUser.query.filter_by(user_key=next_author.key).one().qr_key, self.qr.key)

    def test_next_author_cannot_read_previous_authors_book(self):
        previous = PictureBook(user_key=self.participant.key, title='Private previous book',
                               hero='hero', user_story='story')
        db.session.add(previous)
        db.session.commit()
        self.sign_in_author()
        self.assertEqual(self.request('GET', f'/api/picturebook/{previous.key}').status_code, 200)
        self.request('GET', '/logout')
        self.assertEqual(self.request('GET', f'/api/picturebook/{previous.key}').status_code, 401)
        self.request('POST', '/magic/switch-event', data={'name': 'Next author'})
        self.assertEqual(self.request('GET', f'/api/picturebook/{previous.key}').status_code, 404)

    def test_regular_logout_ignores_stale_magic_cookie_and_return_urls(self):
        self.sign_in(self.owner)
        self.set_cookie('magic_auth', self.token)
        self.set_cookie('remember_token', encode_cookie(self.owner.id))
        response = self.request('GET', '/logout?next=https://example.com&slug=switch-event')
        self.assertEqual(response.location, '/login')
        self.assert_credentials_cleared()

    def test_anonymous_logout_clears_stale_credentials(self):
        self.set_cookie('magic_auth', 'invalid')
        self.set_cookie('remember_token', 'invalid')
        response = self.request('GET', '/logout?next=//example.com')
        self.assertEqual(response.location, '/login')
        self.assert_credentials_cleared()

    def test_author_logout_ignores_arbitrary_destination(self):
        self.sign_in_author()
        response = self.request('GET', '/logout?next=https://example.com&slug=other-event')
        self.assertEqual(response.location, '/magic/switch-event')

    def test_remember_only_author_returns_event_and_is_cleared(self):
        self.set_cookie('remember_token', encode_cookie(self.participant.id))
        response = self.request('GET', '/logout')
        self.assertEqual(response.location, '/magic/switch-event')
        self.assert_credentials_cleared()

    def test_expired_author_returns_event_expiry_page_without_restoring_login(self):
        self.sign_in_author()
        self.qr.end_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.session.commit()
        response = self.request('GET', '/logout')
        self.assertEqual(response.location, '/magic/switch-event')
        self.assert_credentials_cleared()
        response = self.request('GET', '/magic/switch-event')
        self.assertEqual(response.status_code, 403)
        self.assert_credentials_cleared()

    def test_missing_link_falls_back_to_regular_login(self):
        self.sign_in_author()
        db.session.delete(self.link)
        db.session.commit()
        self.assertEqual(self.request('GET', '/logout').location, '/login')
        self.assert_credentials_cleared()

    def test_orphan_link_falls_back_to_regular_login(self):
        self.sign_in_author()
        self.link.qr_key = 999999
        db.session.commit()
        db.session.expire_all()
        self.assertEqual(self.request('GET', '/logout').location, '/login')
        self.assert_credentials_cleared()

    def test_renamed_linked_author_still_returns_event(self):
        self.participant.id = 'renamed-author'
        self.link.user_id = self.participant.id
        db.session.commit()
        self.sign_in(self.participant)
        self.assertEqual(self.request('GET', '/logout').location, '/magic/switch-event')

    def test_current_user_only_exposes_boolean_for_switch_button(self):
        self.sign_in(self.participant)
        response = self.request('GET', '/api/current_user')
        self.assertTrue(response.json['is_magic_user'])
        self.assertNotIn('private-author-password', response.get_data(as_text=True))
        self.assertNotIn(self.token, response.get_data(as_text=True))
        self.assertNotIn(self.qr.slug, response.get_data(as_text=True))
        self.sign_in(self.owner)
        self.assertFalse(self.request('GET', '/api/current_user').json['is_magic_user'])


class TestPrefixedAuthorSwitching(AuthorSwitchingFixture, unittest.TestCase):
    url_prefix = '/books'

    def test_prefixed_event_destination(self):
        self.sign_in_author()
        self.assertEqual(self.request('GET', '/logout').location, '/books/magic/switch-event')
        self.assert_credentials_cleared()
        self.assertEqual(self.request('GET', '/magic/switch-event').status_code, 200)

    def test_prefixed_regular_destination(self):
        self.sign_in(self.owner)
        self.assertEqual(self.request('GET', '/logout').location, '/books/login')
        self.assert_credentials_cleared()
