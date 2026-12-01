"""Reset temporal ÚNICO de la BD en la nube + migración.

Se ejecuta desde el ENTRYPOINT del Dockerfile durante un deploy.
El marker evita que un segundo arranque vuelva a borrar datos.
Este archivo se elimina en el commit siguiente.
"""
import os
from sqlalchemy import text

from app import create_app
from models import db

app = create_app()
with app.app_context():
    conn = db.engine.connect()
    inspector = __import__('sqlalchemy').inspect(db.engine)
    if 'schema_reset_marker' in inspector.get_table_names():
        print('[DB] reset ya aplicado (marker presente) — no se borra nada')
    else:
        print('[DB] RESET temporal: droppping all tables')
        db.drop_all()
        conn.close()
        conn = db.engine.connect()
        conn.execute(text('CREATE TABLE schema_reset_marker (id INTEGER PRIMARY KEY, applied_at DATETIME)'))
        conn.execute(text('INSERT INTO schema_reset_marker (id, applied_at) VALUES (1, CURRENT_TIMESTAMP)'))
        conn.commit()
        print('[DB] reset completado, marker escrito')
    conn.close()
