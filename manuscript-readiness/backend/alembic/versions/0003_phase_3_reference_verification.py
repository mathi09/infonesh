"""phase 3 reference verification

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-11 09:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('review_runs', schema=None) as batch_op:
        batch_op.add_column(sa.Column('reference_checks', sa.Text(), nullable=True))
    with op.batch_alter_table('module_progress', schema=None) as batch_op:
        batch_op.add_column(sa.Column('progress_done', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('progress_total', sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('module_progress', schema=None) as batch_op:
        batch_op.drop_column('progress_total')
        batch_op.drop_column('progress_done')
    with op.batch_alter_table('review_runs', schema=None) as batch_op:
        batch_op.drop_column('reference_checks')
