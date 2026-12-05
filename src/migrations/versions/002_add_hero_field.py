"""Add hero field to picture_book table

Revision ID: 002_add_hero_field
Revises: 001
Create Date: 2024-06-14 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '002_add_hero_field'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade():
    # Add hero column to picture_book table
    op.add_column('picture_book', sa.Column('hero', sa.String(), nullable=True))
    
    # Update existing records to have a default hero value
    op.execute("UPDATE picture_book SET hero = 'しゅじんこう' WHERE hero IS NULL")
    
    # Make the column not nullable after setting default values
    op.alter_column('picture_book', 'hero', nullable=False)


def downgrade():
    # Remove hero column
    op.drop_column('picture_book', 'hero')
