"""Record optional guardian declarations and PDF export evidence; no backfill.

Revision ID: 007_add_reuse_consent
Revises: 006_add_ai_runtime_settings
"""
from alembic import op
import sqlalchemy as sa

revision = '007_add_reuse_consent'
down_revision = '006_add_ai_runtime_settings'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('reuse_consent',
        sa.Column('key', sa.Integer(), primary_key=True),
        sa.Column('user_key', sa.Integer(), sa.ForeignKey('user.key'), nullable=False),
        sa.Column('qr_key', sa.Integer(), sa.ForeignKey('magic_qr_code.key'), nullable=False),
        sa.Column('decision', sa.String(16), nullable=False),
        sa.Column('policy_version', sa.String(40), nullable=False),
        sa.Column('policy_text', sa.Text(), nullable=False),
        sa.Column('event_title', sa.String(), nullable=False),
        sa.Column('source', sa.String(32), nullable=False),
        sa.Column('recorded_by_user_key', sa.Integer(), sa.ForeignKey('user.key'), nullable=False),
        sa.Column('guardian_attested', sa.Boolean(), nullable=False),
        sa.Column('recorded_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("decision IN ('accepted', 'declined', 'unknown')", name='valid_reuse_decision'))
    op.create_index('ix_reuse_consent_user_key', 'reuse_consent', ['user_key'])
    op.create_index('ix_reuse_consent_qr_key', 'reuse_consent', ['qr_key'])
    with op.batch_alter_table('picture_book') as batch:
        batch.add_column(sa.Column('event_key', sa.Integer(), nullable=True))
        batch.add_column(sa.Column('reuse_consent_key', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_book_event', 'magic_qr_code', ['event_key'], ['key'])
        batch.create_foreign_key('fk_book_reuse_consent', 'reuse_consent', ['reuse_consent_key'], ['key'])
    op.create_table('consent_pdf_export',
        sa.Column('key', sa.String(36), primary_key=True),
        sa.Column('book_key', sa.Integer(), sa.ForeignKey('picture_book.key'), nullable=False),
        sa.Column('manifest_json', sa.Text(), nullable=False),
        sa.Column('pdf_sha256', sa.String(64), nullable=False),
        sa.Column('recorded_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_consent_pdf_export_book_key', 'consent_pdf_export', ['book_key'])


def downgrade():
    op.drop_table('consent_pdf_export')
    with op.batch_alter_table('picture_book') as batch:
        batch.drop_constraint('fk_book_reuse_consent', type_='foreignkey')
        batch.drop_constraint('fk_book_event', type_='foreignkey')
        batch.drop_column('reuse_consent_key')
        batch.drop_column('event_key')
    op.drop_table('reuse_consent')
