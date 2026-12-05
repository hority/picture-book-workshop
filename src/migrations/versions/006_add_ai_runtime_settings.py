"""Add ai_runtime_settings table

Revision ID: 006_add_ai_runtime_settings
Revises: 005_add_image_styles
Create Date: 2026-03-06 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '006_add_ai_runtime_settings'
down_revision = '005_add_image_styles'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'ai_runtime_settings',
        sa.Column('key', sa.String(length=128), nullable=False),
        sa.Column('value', sa.Text(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('key')
    )


def downgrade():
    op.drop_table('ai_runtime_settings')
