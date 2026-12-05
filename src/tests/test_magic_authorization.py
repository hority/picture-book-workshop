"""Workshop entry, legacy QR and remembered-session authorization regressions."""
from datetime import datetime, timedelta, timezone
import unittest
import inspect
from unittest.mock import patch

from flask import Response, g
from flask_login.utils import encode_cookie

from tests.test_authorization import AuthorizationFixture
from server import db
from server.models import MagicQRCode, MagicUser, User
from server.views import get_magic_serializer, make_magic_ticket


class TestMagicAuthorization(AuthorizationFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        now = datetime.now(timezone.utc)
        self.qr = MagicQRCode(slug='testqr01', title='Test workshop',
                              start_at=now - timedelta(hours=1),
                              end_at=now + timedelta(hours=1))
        self.second_qr = MagicQRCode(slug='testqr02', title='Other workshop',
                                     start_at=now - timedelta(hours=1),
                                     end_at=now + timedelta(hours=1))
        self.participant = User(id='magic-test0001', name='Test participant', status=1)
        self.participant.set_password('test-magic-password')
        db.session.add_all([self.qr, self.second_qr, self.participant])
        db.session.commit()
        self.link = MagicUser(qr_key=self.qr.key, user_key=self.participant.key,
                              user_id=self.participant.id, ticket_nonce=MagicUser.new_ticket_nonce())
        db.session.add(self.link)
        db.session.commit()
        self.token = make_magic_ticket(self.link, "recovery")
        self.browser_token = make_magic_ticket(self.link, "browser")

    def request(self, method, path, **kwargs):
        # A fresh production request has a fresh g, unlike the fixture DB context.
        g.pop('_login_user', None)
        g.pop('clear_magic_cookie', None)
        return self.client.open(path, method=method, **kwargs)

    def set_cookie(self, name, value):
        if 'server_name' in inspect.signature(self.client.set_cookie).parameters:
            self.client.set_cookie('localhost', name, value)
        else:
            self.client.set_cookie(name, value)

    def cookie(self, name):
        if hasattr(self.client, 'get_cookie'):
            return self.client.get_cookie(name)
        return next((cookie for cookie in self.client.cookie_jar if cookie.name == name), None)

    def delete_cookie(self, name):
        if 'server_name' in inspect.signature(self.client.delete_cookie).parameters:
            self.client.delete_cookie('localhost', name)
        else:
            self.client.delete_cookie(name)

    def assert_logged_out(self):
        with self.client.session_transaction() as session:
            self.assertNotIn('_user_id', session)
        self.assertEqual(self.request('GET', '/api/current_user').status_code, 401)

    def expire_workshop(self):
        self.qr.end_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.session.commit()

    def test_cross_origin_write_does_not_modify_workshop(self):
        before = MagicUser.query.count()
        for headers in ({"Sec-Fetch-Site": "cross-site"},
                        {"Origin": "https://other.example"},
                        {"Sec-Fetch-Site": "same-site"}):
            self.assertEqual(self.request('POST', '/magic/testqr01', headers=headers,
                                          data={'name': 'Ignored'}).status_code, 403)
        self.assertEqual(MagicUser.query.count(), before)
        self.assertEqual(self.request('GET', '/magic/testqr01',
                                      headers={"Sec-Fetch-Site": "cross-site"}).status_code, 200)

    def test_same_origin_browser_can_join_workshop(self):
        response = self.request('POST', '/magic/testqr01', data={'name': 'New author'},
                                headers={"Sec-Fetch-Site": "same-origin", "Origin": "http://localhost"})
        self.assertEqual(response.status_code, 302)

    def test_first_entry_creates_participant_and_allows_name_edit(self):
        response = self.request('POST', '/magic/testqr01', data={'name': 'New participant'})
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            user_id = session['_user_id']
        created = User.query.filter_by(id=user_id).one()
        self.assertTrue(created.id.startswith('magic-'))
        self.assertEqual(created.name, 'New participant')
        self.assertEqual(MagicUser.query.filter_by(user_key=created.key).one().qr_key, self.qr.key)
        self.assertIsNotNone(self.cookie('remember_token'))
        self.assertIsNotNone(self.cookie('magic_auth'))
        response = self.request('PUT', f'/api/users/{created.key}', json={'name': 'Updated participant'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['name'], 'Updated participant')
        self.assert_no_password(response)

    def test_magic_cookie_restores_same_workshop_session(self):
        self.set_cookie('magic_auth', self.browser_token)
        response = self.request('GET', '/magic/testqr01')
        self.assertEqual(response.status_code, 302)
        response = self.request('GET', '/api/current_user')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['key'], self.participant.key)

    def test_magic_cookie_does_not_restore_different_workshop(self):
        self.set_cookie('magic_auth', self.browser_token)
        self.assertEqual(self.request('GET', '/magic/testqr02').status_code, 200)
        self.assert_logged_out()

    def test_recovery_link_restores_active_participant(self):
        self.assertEqual(self.request('GET', '/magic/user/' + self.token).status_code, 302)
        self.assertEqual(self.request('GET', '/api/current_user').json['key'], self.participant.key)
        self.assertIsNotNone(self.cookie('remember_token'))

    def test_expired_recovery_link_rejected(self):
        self.expire_workshop()
        self.assertEqual(self.request('GET', '/magic/user/' + self.token).status_code, 403)
        self.assert_logged_out()

    def test_future_recovery_link_rejected(self):
        self.qr.start_at = datetime.now(timezone.utc) + timedelta(minutes=10)
        self.qr.end_at = datetime.now(timezone.utc) + timedelta(hours=2)
        db.session.commit()
        self.assertEqual(self.request('GET', '/magic/user/' + self.token).status_code, 403)
        self.assert_logged_out()

    def test_missing_participant_link_rejected(self):
        db.session.delete(self.link)
        db.session.commit()
        self.assertEqual(self.request('GET', '/magic/user/' + self.token).status_code, 403)
        self.assert_logged_out()

    def test_orphan_workshop_link_rejected(self):
        self.link.qr_key = 999999
        db.session.commit()
        db.session.expire_all()
        self.assertEqual(self.request('GET', '/magic/user/' + self.token).status_code, 403)
        self.assert_logged_out()

    def test_malformed_and_tampered_recovery_tokens_rejected(self):
        tampered = ('A' if self.token[0] != 'A' else 'B') + self.token[1:]
        for token in ('not-a-token', get_magic_serializer("recovery").dumps({'id': self.participant.id}),
                      get_magic_serializer("recovery").dumps(['invalid']), tampered):
            with self.subTest(token=token):
                self.assertEqual(self.request('GET', '/magic/user/' + token).status_code, 403)
                self.assert_logged_out()

    def test_disabled_recovery_participant_rejected(self):
        self.participant.status = 0
        db.session.commit()
        self.assertEqual(self.request('GET', '/magic/user/' + self.token).status_code, 403)
        self.assert_logged_out()

    def test_remember_cookie_only_restores_active_then_rejects_expiry(self):
        self.set_cookie('remember_token', encode_cookie(self.participant.id))
        response = self.request('GET', '/api/current_user')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['key'], self.participant.key)
        self.expire_workshop()
        # Remove session + magic cookie: exercise remember restoration alone again.
        with self.client.session_transaction() as session:
            session.clear()
        self.delete_cookie('magic_auth')
        self.assertEqual(self.request('GET', '/api/current_user').status_code, 401)
        self.assert_logged_out()
        self.assertIsNone(self.cookie('remember_token'))

    def test_renamed_magic_account_cannot_evade_expiry_guard(self):
        self.participant.id = 'renamed-participant'
        self.link.user_id = 'renamed-participant'
        db.session.commit()
        self.sign_in(self.participant)
        self.assertEqual(self.request('GET', '/api/current_user').status_code, 200)
        self.expire_workshop()
        self.assertEqual(self.request('GET', '/api/current_user').status_code, 401)
        self.assert_logged_out()

    def test_expired_magic_session_can_use_signed_take_home_pdf(self):
        self.sign_in(self.owner)
        response = self.request('GET', f'/api/picturebook/{self.book.key}/share')
        self.assertEqual(response.status_code, 200)
        self.sign_in(self.participant)
        self.expire_workshop()
        with patch('server.views.export_pdf_portrait', return_value=Response(
                b'%PDF-stub', mimetype='application/pdf')) as render:
            response = self.request('GET', response.json['portrait'])
        self.assertEqual(response.status_code, 200)
        render.assert_called_once_with(self.book.key, None)
        self.assert_logged_out()

    def expire_current_session(self):
        self.sign_in(self.participant)
        self.set_cookie('magic_auth', self.browser_token)
        self.expire_workshop()

    def test_expired_session_can_open_another_active_workshop_in_one_scan(self):
        self.expire_current_session()
        response = self.request('GET', '/magic/testqr02')
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self.cookie('magic_auth'))
        self.assert_logged_out()

    def test_expired_session_can_join_another_active_workshop_in_one_post(self):
        self.expire_current_session()
        response = self.request('POST', '/magic/testqr02', data={'name': 'New workshop participant'})
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            new_id = session['_user_id']
        self.assertNotEqual(new_id, self.participant.id)
        new_user = User.query.filter_by(id=new_id).one()
        self.assertEqual(MagicUser.query.filter_by(user_key=new_user.key).one().qr_key,
                         self.second_qr.key)
        self.assertIsNotNone(self.cookie('magic_auth'))
        self.assertEqual(self.request('GET', '/api/current_user').json['key'], new_user.key)

    def test_expired_session_can_use_another_active_recovery_link_in_one_scan(self):
        next_user = User(id='magic-next0001', name='Next participant', status=1)
        next_user.set_password('test-next-password')
        db.session.add(next_user)
        db.session.commit()
        next_link = MagicUser(qr_key=self.second_qr.key, user_key=next_user.key,
                              user_id=next_user.id, ticket_nonce=MagicUser.new_ticket_nonce())
        db.session.add(next_link)
        db.session.commit()
        next_token = make_magic_ticket(next_link, "recovery")
        self.expire_current_session()
        response = self.request('GET', '/magic/user/' + next_token)
        self.assertEqual(response.status_code, 302)
        cookie = self.cookie('magic_auth')
        self.assertIsNotNone(cookie)
        self.assertEqual(get_magic_serializer("browser").loads(cookie.value)["link"], next_link.key)
        self.assertEqual(self.request('GET', '/api/current_user').json['key'], next_user.key)

    def test_browser_ticket_is_not_a_recovery_ticket(self):
        self.assertEqual(self.request('GET', '/magic/user/' + self.browser_token).status_code, 403)
        self.assert_logged_out()

    def test_recovery_payload_contains_no_password_or_nonce(self):
        data = get_magic_serializer("recovery").loads(self.token)
        self.assertEqual(set(data), {"link", "event", "end", "binding"})
        self.assertNotIn(self.link.ticket_nonce, str(data))

    def test_regular_login_rejects_expired_magic_account(self):
        self.expire_workshop()
        response = self.request('POST', '/login', data={
            'userid': self.participant.id, 'password': 'test-magic-password'})
        self.assertEqual(response.status_code, 200)
        self.assert_logged_out()


if __name__ == '__main__':
    unittest.main()
