"""phase 5 pre-submission checklist

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-11 18:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('run_targets', schema=None) as batch_op:
        batch_op.add_column(sa.Column('checklist', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('checklist_state', sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('run_targets', schema=None) as batch_op:
        batch_op.drop_column('checklist_state')
        batch_op.drop_column('checklist')
