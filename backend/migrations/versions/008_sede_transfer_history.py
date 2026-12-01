"""SedeTransferHistory append-only for audited alumno transfer (Slice 1 Task 7).

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2 (007 head)

CHAIN RULING (task-7-brief.md): 007 already committed — do NOT touch 007.
History ships here in its own migration.

Portable SQLite/Postgres: named FKs, no engine-specific defaults.
Append-only: no UPDATE/DELETE path touches this table by design.
"""
from alembic import op
import sqlalchemy as sa

revision = 'b8c9d0e1f2a3'
down_revision = 'a7b8c9d0e1f2'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('sede_transfer_history',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('alumno_id', sa.Integer(), nullable=False),
        sa.Column('origin_sede_id', sa.Integer(), nullable=False),
        sa.Column('dest_sede_id', sa.Integer(), nullable=False),
        sa.Column('actor_id', sa.Integer(), nullable=False),
        sa.Column('reason', sa.String(300), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['alumno_id'], ['alumnos.id'], name='fk_hist_alumno'),
        sa.ForeignKeyConstraint(['origin_sede_id'], ['sedes.id'], name='fk_hist_origin'),
        sa.ForeignKeyConstraint(['dest_sede_id'], ['sedes.id'], name='fk_hist_dest'))
    op.create_index('ix_hist_alumno', 'sede_transfer_history', ['alumno_id'])


def downgrade():
    op.drop_index('ix_hist_alumno', table_name='sede_transfer_history')
    op.drop_table('sede_transfer_history')
