"""CalificacionAudit + reconciliacion idempotente de periodo_id e indices.

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3 (008 head)

Codifica los cambios que antes se aplicaban a mano con ALTER TABLE en SQLite.
Idempotente: puede correrse sobre una BD que ya tiene las columnas/tablas.
"""
from alembic import op
import sqlalchemy as sa

revision = 'c9d0e1f2a3b4'
down_revision = 'b8c9d0e1f2a3'
branch_labels = None
depends_on = None

AUDIT_TABLE = 'calificacion_audit'
AUDIT_COLUMNS = (
    ('calificacion_id', sa.Integer(), True),
    ('alumno_id', sa.Integer(), False),
    ('materia_id', sa.Integer(), False),
    ('accion', sa.String(20), False),
    ('actor_id', sa.Integer(), True),
    ('actor_role', sa.String(30), True),
    ('snapshot', sa.JSON(), True),
    ('created_at', sa.DateTime(), False),
)
INDEXES = (
    ('ix_asignaciones_periodo_id', 'asignaciones', 'periodo_id'),
    ('ix_calificaciones_periodo_id', 'calificaciones', 'periodo_id'),
)


def _inspector():
    return sa.inspect(op.get_bind())


def _column_names(table):
    return {c['name'] for c in _inspector().get_columns(table)}


def _table_names():
    return set(_inspector().get_table_names())


def _index_names(table):
    return {ix['name'] for ix in _inspector().get_indexes(table)}


def upgrade():
    # 004/005 normally add these; running against a hand-patched DB must be safe.
    for table in ('asignaciones', 'calificaciones'):
        if 'periodo_id' not in _column_names(table):
            with op.batch_alter_table(table) as batch:
                batch.add_column(sa.Column('periodo_id', sa.Integer(), nullable=True))

    for name, table, column in INDEXES:
        if name not in _index_names(table):
            op.create_index(name, table, [column])

    # Remove the ad-hoc index names created by the manual ALTER, if present.
    for legacy, table in (('ix_asig_periodo', 'asignaciones'),
                          ('ix_calif_periodo', 'calificaciones')):
        if legacy in _index_names(table):
            op.drop_index(legacy, table_name=table)

    if AUDIT_TABLE not in _table_names():
        op.create_table(
            AUDIT_TABLE,
            sa.Column('id', sa.Integer(), primary_key=True),
            *[sa.Column(name, typ, nullable=nullable) for name, typ, nullable in AUDIT_COLUMNS],
        )
        for column in ('calificacion_id', 'alumno_id', 'materia_id'):
            op.create_index(f'ix_{AUDIT_TABLE}_{column}', AUDIT_TABLE, [column])


def downgrade():
    if AUDIT_TABLE in _table_names():
        for column in ('calificacion_id', 'alumno_id', 'materia_id'):
            name = f'ix_{AUDIT_TABLE}_{column}'
            if name in _index_names(AUDIT_TABLE):
                op.drop_index(name, table_name=AUDIT_TABLE)
        op.drop_table(AUDIT_TABLE)

    for name, table, _ in INDEXES:
        if name in _index_names(table):
            op.drop_index(name, table_name=table)

    # No se eliminan las columnas periodo_id: 004/005 las poseen.
