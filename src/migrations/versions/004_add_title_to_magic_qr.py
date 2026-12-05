"""Add title column to magic_qr_code

Revision ID: 004_add_title_to_magic_qr
Revises: 003_add_created_at_to_image
Create Date: 2024-06-16 00:00:00.000000

"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "004_add_title_to_magic_qr"
down_revision = "003_add_created_at_to_image"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("magic_qr_code", sa.Column("title", sa.String(), nullable=True))


def downgrade():
    op.drop_column("magic_qr_code", "title")
