"""phase 4 AI review

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-11 12:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('review_runs', schema=None) as batch_op:
        batch_op.add_column(sa.Column('ai_review', sa.Text(), nullable=True))
    with op.batch_alter_table('run_targets', schema=None) as batch_op:
        batch_op.add_column(sa.Column('journal_fit', sa.Text(), nullable=True))
    with op.batch_alter_table('usage_events', schema=None) as batch_op:
        batch_op.add_column(sa.Column('error_key', sa.String(length=60), nullable=True))
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('monthly_ai_limit_usd', sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('monthly_ai_limit_usd')
    with op.batch_alter_table('usage_events', schema=None) as batch_op:
        batch_op.drop_column('error_key')
    with op.batch_alter_table('run_targets', schema=None) as batch_op:
        batch_op.drop_column('journal_fit')
    with op.batch_alter_table('review_runs', schema=None) as batch_op:
        batch_op.drop_column('ai_review')
