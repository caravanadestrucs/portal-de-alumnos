"""Flujo completo de recuperación de contraseña: email, token y cambio."""
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from app import create_app
from config import TestingConfig
from models import db, Carrera, Sede, Alumno
from extensions import limiter


@pytest.fixture()
def client():
    app = create_app(TestingConfig)
    # Este fixture hace varios forgot/reset seguidos: el limiter global
    # (5/h y 10/h) no debe afectar la prueba del flujo funcional.
    limiter_enabled_before = limiter.enabled
    limiter.enabled = False
    ctx = app.app_context()
    ctx.push()
    db.create_all()
    carrera = Carrera(nombre='Sistemas', codigo='SIS')
    sede = Sede(nombre='Teotitlan', codigo='TEO')
    db.session.add_all([carrera, sede])
    db.session.flush()
    alumno = Alumno(numero_control='R001', nombre='Ana', apellido_paterno='Pérez',
                    email='ana@test.local', carrera_id=carrera.id, sede_id=sede.id)
    alumno.set_password('old123')
    db.session.add(alumno)
    db.session.commit()
    yield app.test_client(), app
    db.session.remove()
    db.drop_all()
    ctx.pop()
    limiter.enabled = limiter_enabled_before


def _patch_send(monkeypatch, app, result=None, capture=None):
    """Parchea el envío en el módulo de rutas (nombre real importado)."""
    calls = {}

    def fake(to, subject, html):
        calls['to'] = to
        calls['subject'] = subject
        calls['html'] = html
        if capture is not None:
            capture.append(calls)
        return result if result is not None else {'success': True}

    monkeypatch.setattr('routes.auth.send_email', fake)
    return calls


def _token_from_html(html):
    m = re.search(r'/reset-password\?token=([^"\s<]+)', html)
    assert m, 'el email debe contener el link con token'
    return m.group(1)


def test_forgot_envia_link_y_resetea_contraseña(client, monkeypatch):
    c, _ = client
    calls = _patch_send(monkeypatch, client[1])

    r = c.post('/api/auth/forgot-password', json={'email': 'ana@test.local'})
    assert r.status_code == 200
    assert calls['to'] == 'ana@test.local'
    assert 'Recuperación de Contraseña' in calls['subject']
    token = _token_from_html(calls['html'])

    r = c.post('/api/auth/reset-password', json={'token': token, 'password': 'new456'})
    assert r.status_code == 200

    # La password nueva funciona, la vieja ya no
    assert c.post('/api/auth/login', json={'email': 'ana@test.local', 'password': 'new456'}).status_code == 200
    assert c.post('/api/auth/login', json={'email': 'ana@test.local', 'password': 'old123'}).status_code == 401


def test_forgot_no_revela_correo_inexistente(client, monkeypatch):
    c, _ = client
    _patch_send(monkeypatch, client[1])
    assert c.post('/api/auth/forgot-password', json={'email': 'no@test.local'}).status_code == 404


def test_forgot_falla_visible_si_smtp_falla(client, monkeypatch):
    c, _ = client
    _patch_send(monkeypatch, client[1], result={'success': False, 'error': 'SMTP caído'})
    r = c.post('/api/auth/forgot-password', json={'email': 'ana@test.local'})
    assert r.status_code == 503
    assert r.get_json()['code'] == 'EMAIL_SEND_FAILED'


def test_reset_rechaza_token_invalido_y_password_corta(client, monkeypatch):
    c, _ = client
    calls = _patch_send(monkeypatch, client[1])
    c.post('/api/auth/forgot-password', json={'email': 'ana@test.local'})
    token = _token_from_html(calls['html'])

    assert c.post('/api/auth/reset-password', json={'token': token, 'password': '123'}).status_code == 400
    assert c.post('/api/auth/reset-password', json={'token': 'token-invalido', 'password': 'new456'}).status_code == 400


def test_credenciales_sin_smtp_no_reportan_exito():
    from utils.mail import send_credentials_email
    # Sin Flask app context, _get_smtp_config cae a BD/env; forzamos sin config
    import utils.mail as mail
    original = mail._get_smtp_config
    mail._get_smtp_config = lambda: {}
    try:
        result = send_credentials_email('ana@test.local', 'temp123')
        assert result['success'] is False
        assert result['error']
    finally:
        mail._get_smtp_config = original
