"""Add created_at column to image table

Revision ID: 003_add_created_at_to_image
Revises: 002_add_hero_field
Create Date: 2024-06-15 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '003_add_created_at_to_image'
down_revision = '002_add_hero_field'
branch_labels = None
depends_on = None


def upgrade():
    # Add created_at column with server default
    op.add_column('image', sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))
    # Populate existing records
    op.execute("UPDATE image SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL")
    # Make column non-nullable
    op.alter_column('image', 'created_at', nullable=False)


def downgrade():
    op.drop_column('image', 'created_at')
