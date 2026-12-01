"""Reset temporal ÚNICO de la BD en la nube + stamp de schema.

Se ejecuta desde el ENTRYPOINT del Dockerfile durante un deploy.
Crea todas las tablas desde los modelos actuales y marca la revisión de Alembic
sin depender del CLI (que choca con el bootstrap create_all de app.py).
El marker evita que un segundo arranque vuelva a borrar datos.
"""
from sqlalchemy import inspect, text

from app import create_app
from models import db

HEAD = 'c9d0e1f2a3b4'

app = create_app()
with app.app_context():
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()
    if 'schema_reset_marker' in tables:
        print('[DB] reset ya aplicado (marker presente) — no se borra nada')
    else:
        print('[DB] RESET temporal: dropping all tables')
        db.drop_all()
        db.create_all()
        with db.engine.connect() as conn:
            conn.execute(text('CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)'))
            conn.execute(text("INSERT INTO alembic_version (version_num) VALUES (:v)"), {'v': HEAD})
            conn.execute(text('CREATE TABLE schema_reset_marker (id INTEGER PRIMARY KEY, applied_at DATETIME)'))
            conn.execute(text('INSERT INTO schema_reset_marker (id, applied_at) VALUES (1, CURRENT_TIMESTAMP)'))
            conn.commit()
        print('[DB] reset completado: schema creado y stamp', HEAD)
