"""Consent evidence is optional, private, versioned and tied to newly made books."""
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import re
import unittest
from unittest.mock import patch
import zipfile

from flask import Response, g
from server.views import make_magic_ticket
from server import db
from server.models import MagicQRCode, MagicUser, PictureBook, ReuseConsent, ConsentPdfExport
from server.reuse_consent import POLICY_TEXT, POLICY_VERSION, book_consent_data
from tests.test_authorization import AuthorizationFixture


class TestReuseConsent(AuthorizationFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        now = datetime.now(timezone.utc)
        self.qr = MagicQRCode(slug='consent1', title='テスト絵本イベント',
                              start_at=now - timedelta(hours=1), end_at=now + timedelta(hours=1))
        db.session.add(self.qr)
        db.session.commit()
        db.session.add(MagicUser(qr_key=self.qr.key, user_key=self.owner.key,
                                 user_id=self.owner.id, ticket_nonce=MagicUser.new_ticket_nonce()))
        db.session.commit()
        self.sign_in(self.owner)

    def request(self, method, path, **kwargs):
        g.pop('_login_user', None)
        g.pop('clear_magic_cookie', None)
        return self.client.open(path, method=method, **kwargs)

    def form(self):
        response = self.request('GET', '/reuse-consent')
        self.assertEqual(response.status_code, 200)
        token = re.search(r'name="csrf_token" value="([^"]+)"', response.text).group(1)
        return {'csrf_token': token, 'policy_version': POLICY_VERSION}

    def submit(self, decision='accepted', **extra):
        form = self.form()
        form.update({'decision': decision, 'guardian_attested': 'yes'})
        form.update(extra)
        return self.request('POST', '/reuse-consent', data=form)

    def new_book(self):
        # Exercise production model binding. No AI/network calls.
        result = PictureBook.add(self.owner.key, '新しい絵本', 'hero', 'story', {})
        return db.session.get(PictureBook, result['key'])

    def test_login_redirects_to_guardian_page(self):
        response = self.request('GET', '/magic/user/' + make_magic_ticket(
                MagicUser.query.filter_by(user_key=self.owner.key).one(), "recovery"))
        self.assertTrue(response.location.endswith('/reuse-consent'))

    def test_unknown_is_offered_again_at_login_but_decisions_are_remembered(self):
        for decision, destination in [('unknown', '/reuse-consent'), ('declined', '/'), ('accepted', '/')]:
            self.submit(decision)
            response = self.request('GET', '/magic/user/' + make_magic_ticket(
                MagicUser.query.filter_by(user_key=self.owner.key).one(), "recovery"))
            self.assertEqual(response.location, destination)

    def test_new_qr_participant_redirects_to_guardian_page(self):
        self.request('GET', '/logout')
        response = self.request('POST', '/magic/consent1', data={'name': 'new author'})
        self.assertTrue(response.location.endswith('/reuse-consent'))

    def test_page_has_unchecked_attestation_and_free_refusal(self):
        response = self.request('GET', '/reuse-consent')
        self.assertIn('そのまま えほんを つくれるよ。', response.text)
        self.assertIn('value="unknown"', response.text)
        self.assertNotIn('checked', response.text)

    def test_child_choice_precedes_collapsed_guardian_agreement(self):
        response = self.request('GET', '/reuse-consent')
        html = response.text
        self.assertIn('おうちの ひとに', html)
        self.assertIn('みせてね', html)
        self.assertIn('いまは かくにん できない', html)
        self.assertRegex(html, r'<details class="guardian-panel"\s*>')
        self.assertLess(html.index('value="unknown"'), html.index('<details'))
        self.assertGreater(html.index('value="accepted"'), html.index('<details'))
        self.assertNotIn('guardian_attested', html[html.index('<section'):html.index('</section>')])

    def test_guardian_section_opens_when_validation_fails(self):
        response = self.submit(guardian_attested='')
        self.assertEqual(response.status_code, 400)
        self.assertIn('<details class="guardian-panel" open>', response.text)
        self.assertIn('role="alert" tabindex="-1"', response.text)
        self.assertIn("consentError.focus({ preventScroll: true })", response.text)
        self.assertIn("consentError.scrollIntoView({ block: 'center' })", response.text)
        self.assertNotIn('consentError.focus', self.request('GET', '/reuse-consent').text)

    def test_acceptance_records_server_author_event_and_policy(self):
        self.assertEqual(self.submit(user_key=self.other.key, qr_key=999, policy_text='forged', recorded_at='1900').status_code, 303)
        record = ReuseConsent.query.one()
        self.assertEqual((record.user_key, record.qr_key), (self.owner.key, self.qr.key))
        self.assertEqual(record.policy_text, POLICY_TEXT)
        self.assertEqual(record.policy_version, POLICY_VERSION)
        self.assertEqual(record.source, 'participant_screen')
        self.assertEqual(record.recorded_by_user_key, self.owner.key)
        self.assertTrue(record.guardian_attested)
        self.assertGreater(record.recorded_at.replace(tzinfo=timezone.utc), datetime.now(timezone.utc)-timedelta(minutes=1))

    def test_acceptance_requires_guardian_attestation(self):
        self.assertEqual(self.submit(guardian_attested='').status_code, 400)
        self.assertEqual(ReuseConsent.query.count(), 0)

    def test_refusal_and_unknown_allow_creation_without_guardian(self):
        for decision in ('declined', 'unknown'):
            self.assertEqual(self.submit(decision, guardian_attested='').status_code, 303)
            book = self.new_book()
            self.assertEqual(book_consent_data(book)['status'], decision)
            self.assertFalse(ReuseConsent.query.order_by(ReuseConsent.key.desc()).first().guardian_attested)

    def test_direct_creation_without_consent_is_unknown(self):
        book = self.new_book()
        self.assertIsNone(book.reuse_consent_key)
        self.assertEqual(book.event_key, self.qr.key)
        self.assertEqual(book_consent_data(book)['status'], 'unknown')

    def test_old_books_never_gain_consent_from_later_acceptance(self):
        self.submit()
        self.assertEqual(book_consent_data(self.book)['status'], 'unknown')
        new = self.new_book()
        self.assertEqual(book_consent_data(new)['status'], 'accepted')
        self.assertEqual(new.reuse_consent_key, ReuseConsent.query.one().key)
        self.assertFalse(book_consent_data(new)['creation_declaration']['guardian_identity_verified'])

    def test_later_acceptance_does_not_upgrade_unknown_or_refused_books(self):
        self.submit('unknown')
        unknown = self.new_book()
        self.submit('declined')
        declined = self.new_book()
        self.submit('accepted')
        self.assertEqual(book_consent_data(unknown)['status'], 'unknown')
        self.assertEqual(book_consent_data(declined)['status'], 'declined')

    def test_withdrawal_is_append_only_and_invalidates_old_acceptance(self):
        self.submit()
        book = self.new_book()
        original = book.reuse_consent_key
        self.submit('declined')
        self.assertEqual(ReuseConsent.query.count(), 2)
        self.assertEqual(db.session.get(ReuseConsent, original).decision, 'accepted')
        self.assertEqual(book_consent_data(book)['status'], 'declined')

    def test_unknown_after_acceptance_is_not_permission(self):
        self.submit()
        book = self.new_book()
        self.submit('unknown')
        self.assertEqual(book_consent_data(book)['status'], 'unknown')

    def test_wrong_event_record_never_grants_permission(self):
        self.submit()
        book = self.new_book()
        book.event_key = 999
        db.session.commit()
        self.assertEqual(book_consent_data(book)['status'], 'unknown')

    def test_version_change_requires_review_and_new_books_stay_unknown(self):
        self.submit()
        with patch('server.reuse_consent.POLICY_VERSION', 'next-version'):
            response = self.request('GET', '/magic/user/' + make_magic_ticket(
                MagicUser.query.filter_by(user_key=self.owner.key).one(), "recovery"))
            self.assertTrue(response.location.endswith('/reuse-consent'))
            self.assertEqual(book_consent_data(self.new_book())['status'], 'unknown')

    def test_old_version_form_is_rejected(self):
        self.assertEqual(self.submit(policy_version='obsolete').status_code, 400)
        self.assertEqual(ReuseConsent.query.count(), 0)

    def test_csrf_missing_wrong_and_replayed_rejected(self):
        self.assertEqual(self.request('POST', '/reuse-consent', data={'decision':'accepted'}).status_code, 400)
        form = self.form()
        form.update(decision='accepted', guardian_attested='yes')
        for invalid in ('wrong', '不正なトークン'):
            self.assertEqual(self.request('POST', '/reuse-consent', data={**form, 'csrf_token': invalid}).status_code, 400)
        self.assertEqual(self.request('POST', '/reuse-consent', data=form).status_code, 303)
        self.assertEqual(self.request('POST', '/reuse-consent', data=form).status_code, 400)
        self.assertEqual(ReuseConsent.query.count(), 1)

    def test_admin_export_and_history_are_private(self):
        for method, path in [('GET','/magicqr/consents'),('POST',f'/magicqr/consents/{self.book.key}/pdf.zip'),
                             ('POST','/magicqr/consents/1/withdraw'), ('GET','/magicqr/consents/exports/test.json')]:
            self.assertEqual(self.request(method, path).status_code, 403)
        self.sign_in(self.other)
        self.assertEqual(self.request('GET','/reuse-consent').status_code, 403)

    def admin_token(self):
        self.sign_in(self.admin)
        response = self.request('GET', '/magicqr/consents')
        self.assertEqual(response.status_code, 200)
        return re.search(r'name="csrf_token" value="([^"]+)"', response.text).group(1)

    def test_pdf_manifest_matches_bytes_and_persisted_evidence(self):
        self.submit()
        book = self.new_book()
        token = self.admin_token()
        with patch('server.print_service.export_pdf_portrait', return_value=Response(b'%PDF-local-test', mimetype='application/pdf')):
            response = self.request('POST', f'/magicqr/consents/{book.key}/pdf.zip', data={'csrf_token':token})
        self.assertEqual(response.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
            data = json.loads(archive.read('consent.json'))
            pdf = archive.read(data['pdf_filename'])
            self.assertIn('consent.csv', archive.namelist())
            self.assertEqual(hashlib.sha256(pdf).hexdigest(), data['pdf_sha256'])
            self.assertEqual(data['consent']['status'], 'accepted')
            self.assertNotIn('password', archive.read('consent.json').decode())
        stored = ConsentPdfExport.query.one()
        self.assertEqual(json.loads(stored.manifest_json), data)
        self.assertEqual(stored.pdf_sha256, data['pdf_sha256'])
        response = self.request('GET', f'/magicqr/consents/exports/{stored.key}.json')
        self.assertEqual(response.json, data)

    def test_admin_can_record_external_withdrawal_and_preserve_event(self):
        self.submit()
        record = ReuseConsent.query.one()
        book = self.new_book()
        token = self.admin_token()
        response = self.request('POST', f'/magicqr/consents/{record.key}/withdraw', data={'csrf_token':token})
        self.assertEqual(response.status_code, 303)
        latest = ReuseConsent.query.order_by(ReuseConsent.key.desc()).first()
        self.assertEqual(latest.source, 'admin_withdrawal')
        self.assertEqual(latest.recorded_by_user_key, self.admin.key)
        self.assertEqual(book_consent_data(book)['status'], 'declined')
        response = self.request('POST', f'/magicqr/delete/{self.qr.key}')
        self.assertEqual(response.status_code, 409)
        self.assertIsNotNone(db.session.get(MagicQRCode, self.qr.key))

    def test_admin_export_and_withdrawal_require_csrf(self):
        self.submit()
        self.sign_in(self.admin)
        with patch('server.print_service.export_pdf_portrait') as render:
            self.assertEqual(self.request('POST', f'/magicqr/consents/{self.book.key}/pdf.zip').status_code, 400)
            render.assert_not_called()
        self.assertEqual(self.request('POST', '/magicqr/consents/1/withdraw').status_code, 400)

    def test_public_book_payload_does_not_expose_consent(self):
        self.submit()
        result = self.request('GET', f'/api/picturebook/{self.book.key}').json
        self.assertNotIn('reuse_consent', json.dumps(result))
        self.assertNotIn('guardian_attested', json.dumps(result))

    def test_withdraw_then_reaccept_never_revives_original_book(self):
        for withdrawal in ('declined', 'unknown'):
            self.submit()
            book = self.new_book()
            self.submit(withdrawal)
            self.submit()
            self.assertNotEqual(book_consent_data(book)['status'], 'accepted')
            self.assertEqual(book_consent_data(self.new_book())['status'], 'accepted')

    def test_stale_form_cannot_accept_for_different_author(self):
        form = self.form()
        form.update(decision='accepted', guardian_attested='yes')
        db.session.add(MagicUser(qr_key=self.qr.key, user_key=self.other.key,
                                 user_id=self.other.id, ticket_nonce=MagicUser.new_ticket_nonce()))
        db.session.commit()
        token = make_magic_ticket(MagicUser.query.filter_by(user_key=self.other.key).one(), "recovery")
        self.assertEqual(self.request('GET', '/magic/user/' + token).status_code, 302)
        self.assertEqual(self.request('POST', '/reuse-consent', data=form).status_code, 400)
        self.assertEqual(ReuseConsent.query.count(), 0)
        self.form()  # Loading the next author's page also invalidates the old token.
        self.assertEqual(self.request('POST', '/reuse-consent', data=form).status_code, 400)

    def test_archive_uses_real_pdf_renderer_response(self):
        # Exercise actual PDF generation with the public Japanese CID fallback.
        self.submit()
        book = self.new_book()
        token = self.admin_token()
        response = self.request('POST', f'/magicqr/consents/{book.key}/pdf.zip', data={'csrf_token': token})
        self.assertEqual(response.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
            manifest = json.loads(archive.read('consent.json'))
            pdf = archive.read(manifest['pdf_filename'])
            self.assertTrue(pdf.startswith(b'%PDF-'))
            self.assertGreater(len(pdf), 1000)
            self.assertEqual(hashlib.sha256(pdf).hexdigest(), manifest['pdf_sha256'])
