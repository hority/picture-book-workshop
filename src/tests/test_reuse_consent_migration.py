"""Apply migration to a populated, disposable legacy SQLite schema."""
import importlib.util
from pathlib import Path
import unittest

from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.migration import MigrationContext
from alembic.operations import Operations
import sqlalchemy as sa


class TestConsentMigration(unittest.TestCase):
    def test_upgrade_preserves_legacy_books_as_unknown_and_downgrades(self):
        path = Path(__file__).parents[1] / 'migrations/versions/007_add_reuse_consent.py'
        spec = importlib.util.spec_from_file_location('consent_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        engine = sa.create_engine('sqlite:///:memory:')
        with engine.begin() as connection:
            connection.exec_driver_sql('CREATE TABLE user (key INTEGER PRIMARY KEY)')
            connection.exec_driver_sql('CREATE TABLE magic_qr_code (key INTEGER PRIMARY KEY)')
            connection.exec_driver_sql('CREATE TABLE picture_book (key INTEGER PRIMARY KEY, title TEXT NOT NULL)')
            connection.exec_driver_sql("INSERT INTO picture_book VALUES (42, 'Legacy book')")
            migration.op = Operations(MigrationContext.configure(connection))
            migration.upgrade()
            row = connection.execute(sa.text('SELECT key, title, event_key, reuse_consent_key FROM picture_book')).one()
            self.assertEqual(tuple(row), (42, 'Legacy book', None, None))
            self.assertEqual(connection.execute(sa.text('SELECT count(*) FROM reuse_consent')).scalar(), 0)
            self.assertIn('consent_pdf_export', sa.inspect(connection).get_table_names())
            migration.downgrade()
            self.assertEqual(connection.execute(sa.text('SELECT * FROM picture_book')).one(), (42, 'Legacy book'))
            self.assertNotIn('reuse_consent', sa.inspect(connection).get_table_names())
        engine.dispose()

    def test_revision_graph_can_reach_existing_and_new_heads(self):
        config = Config()
        config.set_main_option('script_location', str(Path(__file__).parents[1] / 'migrations'))
        scripts = ScriptDirectory.from_config(config)
        self.assertEqual(scripts.get_heads(), ['007_add_reuse_consent'])
        self.assertEqual([revision.revision for revision in scripts.walk_revisions()], [
            '007_add_reuse_consent', '006_add_ai_runtime_settings', '005_add_image_styles',
            '004_add_title_to_magic_qr', '003_add_created_at_to_image', '002_add_hero_field', '001'])
