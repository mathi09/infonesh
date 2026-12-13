"""phase 7 batch review

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-11 22:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('review_batches',
    sa.Column('id', sa.String(length=32), nullable=False),
    sa.Column('owner_id', sa.String(length=32), nullable=False),
    sa.Column('name', sa.Text(), nullable=True),
    sa.Column('report_language', sa.String(length=8), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('review_batches', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_review_batches_owner_id'), ['owner_id'], unique=False)

    with op.batch_alter_table('review_runs', schema=None) as batch_op:
        batch_op.add_column(sa.Column('batch_id', sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column('batch_label', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('batch_position', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_review_runs_batch_id'), ['batch_id'], unique=False)
        batch_op.create_foreign_key('fk_review_runs_batch_id', 'review_batches', ['batch_id'], ['id'])



def downgrade() -> None:
    with op.batch_alter_table('review_runs', schema=None) as batch_op:
        batch_op.drop_constraint('fk_review_runs_batch_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_review_runs_batch_id'))
        batch_op.drop_column('batch_position')
        batch_op.drop_column('batch_label')
        batch_op.drop_column('batch_id')

    with op.batch_alter_table('review_batches', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_review_batches_owner_id'))

    op.drop_table('review_batches')
