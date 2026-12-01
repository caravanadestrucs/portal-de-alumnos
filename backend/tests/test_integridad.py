import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pytest
from flask_jwt_extended import create_access_token
from app import create_app
from config import TestingConfig
from models import db, Sede, Carrera, Materia, Alumno, Calificacion, CalificacionAudit


@pytest.fixture()
def client():
    app = create_app(TestingConfig)
    ctx = app.app_context()
    ctx.push()
    db.create_all()
    sede = Sede(nombre='Teotitlan', codigo='TEO')
    db.session.add(sede)
    db.session.flush()
    carrera1 = Carrera(nombre='Sistemas', codigo='SIS')
    carrera2 = Carrera(nombre='Derecho', codigo='DER')
    db.session.add_all([carrera1, carrera2])
    db.session.flush()
    m1 = Materia(carrera_id=carrera1.id, nombre='Calculo', codigo='CAL-1')
    m2 = Materia(carrera_id=carrera2.id, nombre='Derecho I', codigo='DER-1')
    db.session.add_all([m1, m2])
    db.session.flush()
    alumno = Alumno(numero_control='I1', nombre='Test', apellido_paterno='User',
                    email='i1@example.com', password_hash='x',
                    carrera_id=carrera1.id, sede_id=sede.id)
    db.session.add(alumno)
    db.session.commit()
    yield app.test_client(), {'sede': sede.id, 'c1': carrera1.id, 'c2': carrera2.id,
                              'm1': m1.id, 'm2': m2.id, 'alumno': alumno.id}
    db.session.remove()
    db.drop_all()
    ctx.pop()


def _h():
    tok = create_access_token(identity='1', additional_claims={
        'id': 1, 'type': 'admin', 'role': 'general_admin', 'sede_id': None})
    return {'Authorization': f'Bearer {tok}'}


def test_rechaza_materia_de_otra_carrera(client):
    c, ids = client
    r = c.post('/api/calificaciones', json={
        'alumno_id': ids['alumno'], 'materia_id': ids['m2'],
        'periodo': 'Regular', 'anio': 2026, 'calificacion_final': 9,
    }, headers=_h())
    assert r.status_code == 400
    assert r.get_json()['code'] == 'MATERIA_CARRERA_MISMATCH'


def test_calificacion_efectiva_none_safe(client):
    c, ids = client
    cal = Calificacion(alumno_id=ids['alumno'], materia_id=ids['m1'],
                       practica_1=None, practica_2=None, calificacion_final=None)
    db.session.add(cal)
    db.session.commit()
    assert cal.promedio_practicas == 0
    assert cal.calificacion_efectiva is None
    assert cal.to_dict()['calificacion_efectiva'] is None


def test_calificacion_efectiva_con_practicas(client):
    c, ids = client
    cal = Calificacion(alumno_id=ids['alumno'], materia_id=ids['m1'],
                       practica_1=8, practica_2=10, calificacion_final=0)
    db.session.add(cal)
    db.session.commit()
    assert cal.calificacion_efectiva == 9


def test_audit_endpoint(client):
    c, ids = client
    r = c.get('/api/audit/integridad', headers=_h())
    assert r.status_code == 200
    body = r.get_json()
    assert body['ok'] is True
    assert 'duplicados_logicos' in body


def test_audit_registra_creacion(client):
    c, ids = client
    r = c.post('/api/calificaciones', json={
        'alumno_id': ids['alumno'], 'materia_id': ids['m1'],
        'periodo': 'Regular', 'anio': 2026, 'calificacion_final': 8,
    }, headers=_h())
    assert r.status_code == 200
    assert CalificacionAudit.query.count() == 1
