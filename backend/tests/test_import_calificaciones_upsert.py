"""Regresión: reimportar notas con otro periodo no debe crear duplicados."""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from config import TestingConfig
from models import db, Sede, Carrera, Materia, Alumno, Calificacion


@pytest.fixture()
def client():
    app = create_app(TestingConfig)
    ctx = app.app_context()
    ctx.push()
    db.create_all()

    sede = Sede(nombre='Teotitlan', codigo='TEO')
    carrera = Carrera(nombre='Sistemas', codigo='SIS')
    db.session.add_all([sede, carrera])
    db.session.flush()
    materia = Materia(carrera_id=carrera.id, nombre='Calculo', codigo='CAL-1')
    alumno = Alumno(numero_control='A1', nombre='Luz', apellido_paterno='Diaz',
                    email='l1@example.com', password_hash='x',
                    carrera_id=carrera.id, sede_id=sede.id)
    db.session.add_all([materia, alumno])
    db.session.commit()
    yield app.test_client(), {'alumno': alumno.id, 'materia': materia.id}
    db.session.remove()
    db.drop_all()
    ctx.pop()


def _h():
    tok = create_access_token(identity='a', additional_claims={
        'type': 'admin', 'role': 'general_admin', 'id': 1})
    return {'Authorization': f'Bearer {tok}'}


def test_importar_dos_periodos_no_duplica(client):
    c, ids = client

    def importar(periodo, nota):
        csv = (f'numero_control,materia,periodo,anio,calificacion_final\n'
               f'A1,CAL-1,{periodo},2026,{nota}\n').encode('utf-8')
        return c.post('/api/imports/execute',
                      data={'tipo': 'calificaciones',
                            'file': (io.BytesIO(csv), 'notas.csv')},
                      headers=_h(), content_type='multipart/form-data')

    assert importar('Cuatrimestre 1', 7).status_code == 200
    assert importar('Cuatrimestre 2', 9).status_code == 200

    filas = Calificacion.query.filter_by(
        alumno_id=ids['alumno'], materia_id=ids['materia']).all()
    assert len(filas) == 1
    assert filas[0].calificacion_final == 9
