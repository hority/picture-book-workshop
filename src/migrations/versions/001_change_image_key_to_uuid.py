"""Change image key to UUID

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
import uuid

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # First, we need to backup existing image data if any exist
    # This migration assumes we're starting fresh or with minimal data
    # In production, you'd want a more sophisticated data migration
    
    # Create a temporary table for backup
    op.execute("""
        CREATE TABLE IF NOT EXISTS image_backup AS 
        SELECT * FROM image WHERE 1=0
    """)
    
    # Backup existing data
    op.execute("""
        INSERT INTO image_backup 
        SELECT * FROM image
    """)
    
    # Drop the original table
    op.drop_table('image')
    
    # Create new table with UUID key
    op.create_table('image',
        sa.Column('key', sa.String(36), primary_key=True),
        sa.Column('user_key', sa.Integer(), sa.ForeignKey('user.key'), nullable=False),
        sa.Column('data', sa.LargeBinary(), nullable=False),
        sa.Column('prompt', sa.String(), nullable=False),
    )
    
    # Migrate data from backup with new UUIDs
    # Note: This will generate new UUIDs, breaking existing references
    # In a real migration, you'd want to update all references
    op.execute("""
        INSERT INTO image (key, user_key, data, prompt)
        SELECT 
            lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-' || 
                  '4' || substr(hex(randomblob(2)), 2) || '-' || 
                  substr('89ab', abs(random()) % 4 + 1, 1) ||
                  substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
            user_key, data, prompt
        FROM image_backup
    """)
    
    # Clean up backup table
    op.drop_table('image_backup')


def downgrade() -> None:
    # Warning: This will lose data due to UUID -> int conversion
    op.drop_table('image')
    op.create_table('image',
        sa.Column('key', sa.Integer(), primary_key=True),
        sa.Column('user_key', sa.Integer(), sa.ForeignKey('user.key'), nullable=False),
        sa.Column('data', sa.LargeBinary(), nullable=False),
        sa.Column('prompt', sa.String(), nullable=False),
    )