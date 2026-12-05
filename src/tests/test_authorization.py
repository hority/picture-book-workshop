"""Authorization regressions through real request dispatch and an isolated database."""
import base64
from contextlib import ExitStack
import hashlib
import io
import inspect
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from flask import Flask, g, url_for
from PIL import Image as PILImage

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from server import app as production_app, db, login_manager
from server.models import Image, ImageStyle, Job, Page, PictureBook, User
from server.views import app as blueprint


class AuthorizationFixture:
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.app = Flask(__name__)
        self.app.config.update(production_app.config)
        self.app.config.update(
            TESTING=True, SECRET_KEY='authorization-test-secret',
            SQLALCHEMY_DATABASE_URI=f'sqlite:///{self.directory.name}/test.sqlite',
            LOGIN_DISABLED=False, URL_PREFIX=getattr(self, 'url_prefix', ''),
        )
        db.init_app(self.app)
        login_manager.init_app(self.app)
        # Preserve application-level hooks as well as blueprint-level guards.
        for name in ('before_request_funcs', 'after_request_funcs'):
            hooks = getattr(production_app, name).get(None, [])
            getattr(self.app, name)[None] = list(hooks)
        self.app.register_blueprint(blueprint, url_prefix=getattr(self, 'url_prefix', ''))
        self.client = self.app.test_client()
        self.context = self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        self.addCleanup(db.engine.dispose)
        self.addCleanup(db.session.remove)
        db.create_all()
        self.owner = User(id='owner', name='Owner', status=1)
        self.other = User(id='other', name='Other', status=1)
        self.admin = User(id='admin', name='Administrator', status=1)
        self.disabled = User(id='disabled', name='Disabled', status=0)
        for user in (self.owner, self.other, self.admin, self.disabled):
            user.set_password('original-secret')
            db.session.add(user)
        db.session.commit()
        self.book = PictureBook(user_key=self.owner.key, title='Original title',
                                hero='Hero', user_story='Original story')
        db.session.add(self.book)
        db.session.commit()
        self.page = Page(book_key=self.book.key, page_number='1',
                         story='Original page', prompt='Original prompt', image_url='')
        buffer = io.BytesIO()
        PILImage.new('RGB', (2, 2), 'white').save(buffer, format='PNG')
        self.png = buffer.getvalue()
        self.image = Image(user_key=self.owner.key, data=self.png, prompt='Original image')
        db.session.add_all([self.page, self.image])
        db.session.commit()
        self.image_key = self.image.key
        for name in ('CACHE_DIR', 'speech_cache', 'video_cache'):
            patcher = patch(f'server.views.{name}', Path(self.directory.name) / name)
            patcher.start()
            self.addCleanup(patcher.stop)

    def sign_in(self, user):
        # The fixture keeps one app context for DB assertions; clear its login cache.
        g.pop('_login_user', None)
        with self.client.session_transaction() as session:
            session['_user_id'] = user.id
            session['_fresh'] = True

    def assert_no_password(self, response):
        self.assertNotIn('password', response.get_data(as_text=True))
        self.assertNotIn(self.owner.password, response.get_data(as_text=True))


class TestAuthorization(AuthorizationFixture, unittest.TestCase):
    def test_anonymous_registered_routes_reject_before_work(self):
        """Covers every route that formerly had @login_required above @app.route."""
        routes = [
            ('PUT', f'/api/users/{self.owner.key}'),
            ('GET', '/api/users'), ('POST', '/api/users'),
            ('GET', '/api/picturebook'), ('GET', '/api/picturebook/all'),
            ('GET', f'/api/picturebook/{self.book.key}'), ('POST', '/api/picturebook'),
            ('PUT', f'/api/picturebook/{self.book.key}'),
            ('PUT', f'/api/page/{self.page.key}'),
            ('POST', f'/api/page/{self.page.key}/story/rewrite'),
            ('POST', f'/api/picturebook/{self.book.key}/page'),
            ('DELETE', f'/api/page/{self.page.key}'), ('POST', '/api/image/upload'),
            ('POST', f'/api/page/{self.page.key}/image'),
            ('POST', f'/api/page/{self.page.key}/hint'),
            ('GET', f'/api/page/{self.page.key}/speech'),
            ('GET', f'/api/page/{self.page.key}/video'),
            ('GET', f'/api/page/{self.page.key}/video_url'),
            ('GET', '/api/page_video/missing.mp4'),
            ('GET', f'/api/page/{self.page.key}/video_log'),
            ('GET', f'/api/picturebook/{self.book.key}/video_cache'),
            ('DELETE', f'/api/page/{self.page.key}/video_cache'),
            ('GET', f'/api/picturebook/{self.book.key}/final_video'),
            ('DELETE', f'/api/picturebook/{self.book.key}/final_video'),
            ('POST', '/api/image'), ('POST', f'/api/image/{self.image_key}/edit'),
            ('GET', f'/api/image/{self.image_key}.png'), ('GET', '/api/image'),
            ('POST', '/api/chat'), ('POST', f'/api/picturebook/{self.book.key}/video'),
            ('GET', '/api/video_job/missing'), ('GET', '/api/video/missing.mp4'),
        ]
        with patch('server.views.generate_image_core') as generate, \
                patch('server.views.edit_image_core') as edit, \
                patch('server.views.router') as router:
            for method, path in routes:
                with self.subTest(method=method, path=path):
                    response = self.client.open(path, method=method, json={
                        'name': 'Changed', 'prompt': 'Draw', 'story': 'Changed',
                        'id': 'attacker', 'password': 'changed-secret'})
                    if path.startswith('/api/'):
                        self.assertEqual(response.status_code, 401)
                    else:
                        self.assertIn(response.status_code, (302, 401))
                        if response.status_code == 302:
                            self.assertIn('/login', response.location)
            generate.assert_not_called()
            edit.assert_not_called()
            self.assertEqual(router.mock_calls, [])
        db.session.expire_all()
        self.assertEqual(self.owner.name, 'Owner')
        self.assertEqual(self.page.story, 'Original page')
        self.assertEqual(Image.query.count(), 1)

    def test_public_video_routes_reject_nonopaque_names(self):
        for path in ('/video/missing.mp4', '/player/missing.mp4'):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_normal_user_cannot_list_or_create_users(self):
        self.sign_in(self.owner)
        self.assertEqual(self.client.get('/api/users').status_code, 403)
        response = self.client.post('/api/users', json={
            'id': 'new-user', 'name': 'New', 'password': 'secret'})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(User.query.count(), 4)

    def test_normal_user_cannot_modify_other_account(self):
        self.sign_in(self.other)
        response = self.client.put(f'/api/users/{self.owner.key}', json={
            'id': 'stolen', 'name': 'Stolen', 'password': 'stolen-secret'})
        self.assertEqual(response.status_code, 403)
        db.session.expire_all()
        self.assertEqual((self.owner.id, self.owner.name), ('owner', 'Owner'))
        self.assertTrue(self.owner.is_password_correct('original-secret'))

    def test_normal_user_cannot_change_own_credentials(self):
        self.sign_in(self.owner)
        for body in ({'id': 'admin'}, {'id': 'replacement'},
                     {'password': 'replacement'}, {'name': 'Changed', 'password': 'replacement'}):
            with self.subTest(body=body):
                response = self.client.put(f'/api/users/{self.owner.key}', json=body)
                self.assertEqual(response.status_code, 403)
                db.session.expire_all()
                self.assertEqual((self.owner.id, self.owner.name), ('owner', 'Owner'))
                self.assertTrue(self.owner.is_password_correct('original-secret'))

    def test_normal_user_can_update_own_name(self):
        self.sign_in(self.owner)
        response = self.client.put(f'/api/users/{self.owner.key}', json={'name': 'Updated'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['name'], 'Updated')
        self.assert_no_password(response)
        db.session.expire_all()
        self.assertEqual(self.owner.name, 'Updated')
        self.assertTrue(self.owner.is_password_correct('original-secret'))
        self.assert_no_password(self.client.get('/api/current_user'))

    def test_admin_can_manage_accounts_and_missing_target_is_404(self):
        self.sign_in(self.admin)
        response = self.client.get('/api/users')
        self.assertEqual(response.status_code, 200)
        self.assert_no_password(response)
        response = self.client.post('/api/users', json={
            'id': 'new-user', 'name': 'New', 'password': 'new-secret'})
        self.assertIn(response.status_code, (200, 201))
        self.assert_no_password(response)
        created = User.query.filter_by(id='new-user').one()
        self.assertTrue(created.is_password_correct('new-secret'))
        response = self.client.put(f'/api/users/{created.key}', json={
            'id': 'renamed', 'name': 'Renamed', 'password': 'updated-secret'})
        self.assertEqual(response.status_code, 200)
        self.assert_no_password(response)
        db.session.expire_all()
        self.assertEqual((created.id, created.name), ('renamed', 'Renamed'))
        self.assertTrue(created.is_password_correct('updated-secret'))
        self.assertEqual(self.client.put('/api/users/999999', json={'name': 'Missing'}).status_code, 404)

    def test_cross_user_page_and_image_mutations_have_no_side_effects(self):
        self.sign_in(self.other)
        with patch('server.views.generate_image_core') as generate, \
                patch('server.views.edit_image_core') as edit:
            for path, body in (
                (f'/api/page/{self.page.key}', {'story': 'Stolen', 'prompt': 'Stolen'}),
                (f'/api/page/{self.page.key}/image', {'prompt': 'Stolen', 'use_image': False}),
                (f'/api/image/{self.image_key}/edit', {'prompt': 'Stolen', 'left': 0,
                                                      'top': 0, 'width': 2, 'height': 2}),
            ):
                with self.subTest(path=path):
                    method = 'PUT' if path == f'/api/page/{self.page.key}' else 'POST'
                    self.assertIn(self.client.open(path, method=method, json=body).status_code, (403, 404))
            generate.assert_not_called()
            edit.assert_not_called()
        db.session.expire_all()
        self.assertEqual((self.page.story, self.page.prompt, self.page.image_url),
                         ('Original page', 'Original prompt', ''))
        self.assertEqual(Image.query.count(), 1)
        self.assertEqual(self.image.data, self.png)

    def test_other_users_cannot_read_private_book_or_image(self):
        self.sign_in(self.other)
        for path in (f'/api/picturebook/{self.book.key}',
                     f'/api/image/{self.image_key}.png'):
            with self.subTest(path=path):
                self.assertIn(self.client.get(path).status_code, (403, 404))

    def test_missing_resources_return_404_for_owner(self):
        self.sign_in(self.owner)
        self.assertEqual(self.client.put('/api/page/999999',
                                         json={'story': 'Missing'}).status_code, 404)
        self.assertEqual(self.client.post('/api/page/999999/image',
                                          json={'prompt': 'Missing'}).status_code, 404)

    def test_nonowner_resource_matrix_denies_before_ai_db_or_cache_work(self):
        self.page.image_url = self.image_key
        cache_root = Path(self.directory.name)
        video_dir = cache_root / 'video_cache'
        video_dir.mkdir()
        video_hash = hashlib.sha1(self.png + self.page.story.encode()).hexdigest()
        video_file = video_dir / f'{video_hash}.mp4'
        video_log = video_file.with_suffix('.log')
        final_file = cache_root / 'final-test.mp4'
        final_log = final_file.with_suffix('.log')
        for path in (video_file, video_log, final_file, final_log):
            path.write_bytes(b'private cached content')
        job = Job(book_id=self.book.key, status='finished', progress=100,
                  download_url=str(final_file))
        db.session.add(job)
        db.session.commit()
        self.sign_in(self.other)
        page = f'/api/page/{self.page.key}'
        book = f'/api/picturebook/{self.book.key}'
        routes = [
            ('GET', book), ('PUT', book), ('POST', book + '/page'),
            ('GET', book + '/video_cache'), ('GET', book + '/final_video'),
            ('DELETE', book + '/final_video'), ('POST', book + '/video'),
            ('PUT', page), ('DELETE', page), ('POST', page + '/story/rewrite'),
            ('POST', page + '/image'), ('POST', page + '/hint'),
            ('GET', page + '/speech'), ('GET', page + '/video'),
            ('GET', page + '/video_url'), ('GET', page + '/video_log'),
            ('DELETE', page + '/video_cache'), ('GET', '/api/video_job/' + job.id),
            ('GET', f'/api/image/{self.image_key}.png'),
            ('POST', f'/api/image/{self.image_key}/edit'),
        ]
        with ExitStack() as stack:
            mocks = [stack.enter_context(patch('server.views.' + name)) for name in (
                'router', 'generate_image_core', 'edit_image_core', 'ensure_page_video',
                'generate_story_and_prompt', 'generate_missing_page_story',
                'rewrite_stories_for_new_hero', 'rewrite_stories_with_instruction')]
            mocks.append(stack.enter_context(patch('server.video_jobs.start_job')))
            for method, path in routes:
                with self.subTest(method=method, path=path):
                    response = self.client.open(path, method=method, json={
                        'title': 'Changed', 'hero': 'Changed', 'story': 'Changed',
                        'prompt': 'Changed', 'instruction': 'Changed', 'page_number': 2})
                    self.assertEqual(response.status_code, 404)
            for mock in mocks:
                self.assertEqual(mock.mock_calls, [])
        db.session.expire_all()
        self.assertEqual((self.book.title, self.book.hero), ('Original title', 'Hero'))
        self.assertEqual((self.page.story, self.page.prompt, self.page.image_url),
                         ('Original page', 'Original prompt', self.image_key))
        self.assertEqual((PictureBook.query.count(), Page.query.count(), Image.query.count(),
                          Job.query.count(), User.query.count()), (1, 1, 1, 1, 4))
        self.assertEqual((job.status, job.progress, job.download_url),
                         ('finished', 100, str(final_file)))
        for path in (video_file, video_log, final_file, final_log):
            self.assertEqual(path.read_bytes(), b'private cached content')

    def test_warm_image_and_speech_cache_cannot_bypass_ownership(self):
        image_dir = Path(self.directory.name) / 'CACHE_DIR'
        speech_dir = Path(self.directory.name) / 'speech_cache'
        image_dir.mkdir()
        speech_dir.mkdir()
        image_file = image_dir / f'{self.image_key}.png'
        image_file.write_bytes(self.png)
        speech_hash = hashlib.sha1(f'ja:{self.page.story}'.encode()).hexdigest()
        speech_file = speech_dir / f'{speech_hash}.mp3'
        speech_file.write_bytes(b'private speech')
        self.sign_in(self.other)
        with patch('server.views.router') as router:
            self.assertEqual(self.client.get(f'/api/image/{self.image_key}.png').status_code, 404)
            self.assertEqual(self.client.get(f'/api/page/{self.page.key}/speech').status_code, 404)
            self.assertEqual(router.mock_calls, [])
        self.assertEqual(image_file.read_bytes(), self.png)
        self.assertEqual(speech_file.read_bytes(), b'private speech')

    def test_owner_cannot_attach_another_users_image(self):
        foreign_image = Image(user_key=self.other.key, data=self.png, prompt='Private image')
        db.session.add(foreign_image)
        db.session.commit()
        self.sign_in(self.owner)
        response = self.client.put(f'/api/page/{self.page.key}', json={
            'image_url': foreign_image.key, 'story': 'Changed'})
        self.assertEqual(response.status_code, 404)
        db.session.expire_all()
        self.assertEqual((self.page.image_url, self.page.story), ('', 'Original page'))
        self.assertEqual(Image.query.count(), 2)

    def test_public_opaque_video_supports_ranges_and_rejects_path_traversal(self):
        cache = Path(self.directory.name) / 'video_cache'
        final = Path(self.directory.name) / 'final-videos'
        cache.mkdir()
        final.mkdir()
        filename = '0123456789abcdef0123456789abcdef.mp4'
        data = b'0123456789abcdef'
        with patch('server.video_jobs.VIDEOS_DIR', final):
            for directory in (cache, final):
                with self.subTest(directory=directory.name):
                    path = directory / filename
                    path.write_bytes(data)
                    response = self.client.get('/video/' + filename,
                                               headers={'Range': 'bytes=2-5'})
                    self.assertEqual(response.status_code, 206)
                    self.assertEqual(response.data, b'2345')
                    self.assertEqual(response.headers['Content-Range'], 'bytes 2-5/16')
                    response.close()
                    for prefix in ('../', '%2e%2e/', 'nested/', '%2e%2e%2f'):
                        with self.subTest(prefix=prefix):
                            self.assertEqual(self.client.get('/video/' + prefix + filename).status_code, 404)
                    self.assertEqual(path.read_bytes(), data)
                    path.unlink()

    def test_owner_can_edit_page_and_generate_image(self):
        self.sign_in(self.owner)
        response = self.client.put(f'/api/page/{self.page.key}', json={'story': 'Updated page'})
        self.assertEqual(response.status_code, 200)
        encoded = base64.b64encode(self.png).decode()
        with patch('server.views.generate_image_core', return_value=encoded) as generate, \
                patch('server.views.resize_image_to_app_size', return_value=encoded):
            response = self.client.post(f'/api/page/{self.page.key}/image',
                                        json={'prompt': 'New image', 'use_image': False})
        self.assertEqual(response.status_code, 200)
        generate.assert_called_once()
        db.session.expire_all()
        saved_page = db.session.get(Page, self.page.key)
        self.assertEqual(saved_page.story, 'Updated page')
        self.assertEqual(saved_page.image_url, response.get_json()['key'])
        self.assertEqual(Image.query.count(), 2)

    def test_owner_can_edit_owned_image(self):
        self.sign_in(self.owner)
        encoded = base64.b64encode(self.png).decode()
        with patch('server.views.edit_image_core', return_value=encoded) as edit, \
                patch('server.views.resize_image_to_app_size', return_value=encoded):
            response = self.client.post(f'/api/image/{self.image_key}/edit', json={
                'prompt': 'Changed', 'left': 0, 'top': 0, 'width': 2, 'height': 2})
        self.assertEqual(response.status_code, 200)
        edit.assert_called_once()
        self.assertEqual(Image.query.count(), 2)

    def test_admin_can_read_other_users_books_and_images(self):
        self.sign_in(self.admin)
        response = self.client.get(f'/api/picturebook/{self.book.key}')
        self.assertEqual(response.status_code, 200)
        self.assert_no_password(response)
        self.assertEqual(self.client.get(f'/api/image/{self.image_key}.png').status_code, 200)

    def test_disabled_user_session_is_rejected(self):
        self.sign_in(self.disabled)
        self.assertEqual(self.client.get('/api/current_user').status_code, 401)
        self.assertEqual(self.client.put(f'/api/users/{self.disabled.key}',
                                         json={'name': 'Changed'}).status_code, 401)
        db.session.expire_all()
        self.assertEqual(self.disabled.name, 'Disabled')



class TestStyleThumbnailAuthorization(AuthorizationFixture, unittest.TestCase):
    url_prefix = '/workshop'

    def setUp(self):
        super().setUp()
        self.thumbnail = Image(user_key=self.admin.key, data=self.png, prompt='Style sample')
        db.session.add(self.thumbnail)
        db.session.commit()
        with self.app.test_request_context():
            self.path = url_for('aibook.get_image', key=self.thumbnail.key)
            self.absolute_url = url_for('aibook.get_image', key=self.thumbnail.key, _external=True)
        self.style = ImageStyle(name='Test style', prompt_addition='Test style',
                                image_url=self.path, is_active=True)
        db.session.add(self.style)
        db.session.commit()

    def test_active_style_thumbnail_allows_relative_and_absolute_prefixed_urls(self):
        self.sign_in(self.owner)
        for image_url in (self.path, self.absolute_url):
            with self.subTest(image_url=image_url):
                self.style.image_url = image_url
                db.session.commit()
                response = self.client.get(self.path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, 'image/png')

    def test_inactive_or_unreferenced_admin_image_is_private_even_when_cached(self):
        self.sign_in(self.owner)
        self.assertEqual(self.client.get(self.path).status_code, 200)
        self.style.is_active = False
        db.session.commit()
        self.assertEqual(self.client.get(self.path).status_code, 404)
        self.style.is_active = True
        self.style.image_url = None
        db.session.commit()
        self.assertEqual(self.client.get(self.path).status_code, 404)

    def test_style_thumbnail_still_requires_login(self):
        self.assertEqual(self.client.get(self.path).status_code, 401)

    def test_style_thumbnail_cannot_be_edited_or_attached_to_participant_page(self):
        self.sign_in(self.owner)
        with patch('server.views.edit_image_core') as edit:
            response = self.client.post(
                f'{self.url_prefix}/api/image/{self.thumbnail.key}/edit',
                json={'prompt': 'Changed', 'left': 0, 'top': 0, 'width': 2, 'height': 2})
            self.assertEqual(response.status_code, 404)
            edit.assert_not_called()
        response = self.client.put(f'{self.url_prefix}/api/page/{self.page.key}',
                                   json={'image_url': self.thumbnail.key})
        self.assertEqual(response.status_code, 404)
        db.session.expire_all()
        self.assertEqual(self.page.image_url, '')
        self.assertEqual(self.thumbnail.prompt, 'Style sample')
        self.assertEqual(Image.query.count(), 2)



class TestProductionSessionSecret(AuthorizationFixture, unittest.TestCase):
    placeholders = ('dev-secret-key-change-in-production',
                    'your-secret-key-change-in-production',
                    'your-very-secure-secret-key')

    def set_session_cookie(self, value):
        name = self.app.config.get('SESSION_COOKIE_NAME', 'session')
        if 'server_name' in inspect.signature(self.client.set_cookie).parameters:
            self.client.set_cookie('localhost', name, value)
        else:
            self.client.set_cookie(name, value)

    def test_production_rejects_missing_short_and_placeholder_secrets(self):
        self.app.config['TESTING'] = False
        for secret in (None, '', 'short', 'x' * 31, *self.placeholders,
                       *(value.encode() for value in self.placeholders)):
            with self.subTest(secret=secret):
                self.app.config['SECRET_KEY'] = secret
                self.assertEqual(self.client.get('/login').status_code, 503)
                self.assertEqual(self.client.get('/api/current_user').status_code, 503)
        self.assertEqual(User.query.count(), 4)

    def test_forged_admin_cookie_with_known_secret_fails_closed(self):
        self.app.config['TESTING'] = False
        for secret in self.placeholders:
            with self.subTest(secret=secret):
                self.app.config['SECRET_KEY'] = secret
                signer = self.app.session_interface.get_signing_serializer(self.app)
                forged = signer.dumps({'_user_id': self.admin.id, '_fresh': True})
                self.set_session_cookie(forged)
                g.pop('_login_user', None)
                response = self.client.put(f'/api/users/{self.owner.key}',
                                           json={'password': 'attacker-password', 'name': 'Attacker'})
                self.assertEqual(response.status_code, 503)
                self.assertEqual(self.client.post('/api/users', json={
                    'id': 'attacker', 'name': 'Attacker', 'password': 'attacker-password'}).status_code, 503)
                db.session.expire_all()
                self.assertEqual(self.owner.name, 'Owner')
                self.assertTrue(self.owner.is_password_correct('original-secret'))
                self.assertEqual(User.query.count(), 4)

    def test_secure_production_secret_allows_login_and_admin_operations(self):
        self.app.config.update(TESTING=False, SECRET_KEY='test-only-active-secret-' + 'a9f2' * 12)
        self.assertEqual(self.client.get('/login').status_code, 200)
        self.assertEqual(self.client.get('/api/current_user').status_code, 401)
        response = self.client.post('/login', data={
            'userid': self.admin.id, 'password': 'original-secret'})
        self.assertEqual(response.status_code, 302)
        g.pop('_login_user', None)
        response = self.client.put(f'/api/users/{self.owner.key}', json={'name': 'Admin updated'})
        self.assertEqual(response.status_code, 200)
        self.assert_no_password(response)
        db.session.expire_all()
        self.assertEqual(self.owner.name, 'Admin updated')

    def test_testing_mode_allows_fixture_secret(self):
        self.app.config.update(TESTING=True, SECRET_KEY='short-test-secret')
        self.assertEqual(self.client.get('/login').status_code, 200)
        self.assertEqual(self.client.get('/api/current_user').status_code, 401)


if __name__ == '__main__':
    unittest.main()
