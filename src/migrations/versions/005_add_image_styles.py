"""Add image_styles table

Revision ID: 005_add_image_styles
Revises: 004
Create Date: 2025-08-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '005_add_image_styles'
down_revision = '004_add_title_to_magic_qr'
branch_labels = None
depends_on = None

def upgrade():
    # Create image_styles table
    op.create_table('image_styles',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('prompt_addition', sa.Text(), nullable=False),
        sa.Column('image_url', sa.String(length=255), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('sort_order', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )
    
    # Insert default styles
    from sqlalchemy import text
    op.execute(text("""
        INSERT INTO image_styles (name, prompt_addition, is_active, sort_order) VALUES
        ('なし', '', true, 1),
        ('アニメ', '日本のアニメ風', true, 2),
        ('しゃしん', '実写', true, 3),
        ('えのぐ', '柔らかい雰囲気の水彩イラスト', true, 4),
        ('クレヨン', 'クレヨン画', true, 5),
        ('ぬりえ', '白黒、線画、塗り絵用', true, 6)
    """))

def downgrade():
    op.drop_table('image_styles')
