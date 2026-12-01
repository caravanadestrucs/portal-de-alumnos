"""
Rutas para gestión de Alumnos
"""
import secrets
import string
import logging
import re
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

from models import db, Alumno, Carrera, Materia, Calificacion, Sede
from utils.decorators import admin_required, get_admin_or_403, general_admin_required, require_sede, forbidden_uniform, uniform_missing_response
from utils.scope import scope_by_sede
from extensions import limiter
from utils.mail import send_credentials_email

logger = logging.getLogger(__name__)

alumnos_bp = Blueprint('alumnos', __name__)


@alumnos_bp.route('', methods=['GET'])
@admin_required
@require_sede
def list_alumnos():
    """
    Lista todos los alumnos (admin)
    Query params: 
        - search: búsqueda por nombre/numero_control/email
        - carrera_id: filtrar por carrera
        - activo: true/false
        - page: número de página
        - per_page: items por página
        - sede_id: filter by sede (general_admin only)
    """
    # Obtener parámetros de query
    search = request.args.get('search', '').strip()
    carrera_id = request.args.get('carrera_id', type=int)
    activo = request.args.get('activo')
    page = request.args.get('page', 1, type=int)
    try:
        per_page = max(1, min(int(request.args.get('per_page', 20)), 100))
    except ValueError:
        per_page = 20
    
    # Query base with sede scoping
    query = scope_by_sede(Alumno.query, Alumno.sede_id)
    
    # Aplicar filtros
    if search:
        search_term = f'%{search}%'
        query = query.filter(
            db.or_(
                Alumno.nombre.ilike(search_term),
                Alumno.apellido_paterno.ilike(search_term),
                Alumno.apellido_materno.ilike(search_term),
                Alumno.numero_control.ilike(search_term),
                Alumno.email.ilike(search_term)
            )
        )
    
    if carrera_id:
        query = query.filter(Alumno.carrera_id == carrera_id)
    
    if activo is not None:
        query = query.filter(Alumno.activo == (activo.lower() == 'true'))
    
    # Ordenar por nombre
    query = query.order_by(Alumno.apellido_paterno, Alumno.nombre)
    
    # Paginar
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'alumnos': [a.to_dict() for a in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages
    }), 200


@alumnos_bp.route('', methods=['POST'])
@admin_required
@require_sede
def create_alumno():
    """
    Crea un nuevo alumno (admin)
    Body: {
        numero_control, nombre, apellido_paterno, apellido_materno,
        email, password, carrera_id, activo
    }
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'Datos requeridos'}), 400
    
    # Validaciones
    required_fields = ['numero_control', 'nombre', 'apellido_paterno', 'email', 'password', 'carrera_id']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'error': f'El campo {field} es requerido'}), 400

    # Validación defensiva (el footer del modal puede saltear la validación HTML5)
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', str(data['email']).strip()):
        return jsonify({'error': 'Formato de email inválido'}), 400
    if len(str(data['password'])) < 6:
        return jsonify({'error': 'La contraseña debe tener al menos 6 caracteres'}), 400

    # Verificar número de control único
    if Alumno.query.filter_by(numero_control=data['numero_control']).first():
        return jsonify({'error': 'El número de control ya existe'}), 409
    
    # Verificar email único
    if Alumno.query.filter_by(email=data['email'].lower()).first():
        return jsonify({'error': 'El email ya existe'}), 409
    
    # Verificar que la carrera exista
    carrera = db.session.get(Carrera, data['carrera_id'])
    if not carrera:
        return jsonify({'error': 'La carrera especificada no existe'}), 404

    # Sede validation: required and scoped
    sede_id = data.get('sede_id')
    claims = get_jwt()
    role = claims.get('role')
    token_sede = claims.get('sede_id')
    if not sede_id:
        return jsonify({'error': 'sede_id is required', 'code': 'SEDE_REQUIRED'}), 400
    try:
        sede_id = int(sede_id)
    except (ValueError, TypeError):
        return jsonify({'error': 'sede_id must be integer'}), 400
    sede = db.session.get(Sede, sede_id)
    if not sede:
        return jsonify({'error': 'Sede not found'}), 404
    if role == 'sede_admin' and token_sede != sede_id:
        return jsonify({'error': 'Cross-sede creation forbidden', 'code': 'CROSS_SEDE'}), 403

    try:
        alumno = Alumno(
            numero_control=data['numero_control'],
            nombre=data['nombre'].strip(),
            apellido_paterno=data['apellido_paterno'].strip(),
            apellido_materno=data.get('apellido_materno', '').strip() or None,
            email=data['email'].lower().strip(),
            carrera_id=data['carrera_id'],
            sede_id=sede_id,
            activo=data.get('activo', True),
            fecha_registro=datetime.utcnow().date()
        )
        alumno.set_password(data['password'])
        
        db.session.add(alumno)
        db.session.flush()  # Obtener el ID del alumno
        
        # Crear boletas (calificaciones) para todas las materias de su carrera
        materias = Materia.query.filter_by(carrera_id=data['carrera_id']).all()
        from models import Periodo
        periodo_activo = Periodo.query.filter_by(activa=True).order_by(Periodo.id.desc()).first()
        periodo_actual = periodo_activo.nombre if periodo_activo else f"Enero-Abril {datetime.now().year}"
        anio_actual = periodo_activo.fecha_inicio.year if periodo_activo and periodo_activo.fecha_inicio else datetime.now().year
        for materia in materias:
            calif = Calificacion(
                alumno_id=alumno.id,
                materia_id=materia.id,
                asistencia_1=0,
                asistencia_2=0,
                asistencia_3=0,
                asistencia_4=0,
                asistencia_5=0,
                practica_1=0,
                practica_2=0,
                extra_1=0,
                extra_2=0,
                calificacion_final=0,
                periodo=periodo_actual,
                anio=anio_actual
            )
            db.session.add(calif)
        
        db.session.commit()
        
        return jsonify({
            'message': 'Alumno creado exitosamente',
            'alumno': alumno.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Error al crear alumno: {str(e)}'}), 500


@alumnos_bp.route('/<int:id>', methods=['GET'])
@jwt_required()
@require_sede
def get_alumno(id):
    """
    Obtiene un alumno por ID (admin o el propio alumno) — scoped by sede for admins.
    """
    claims = get_jwt()
    # Self-access check first: non-self alumno ids always 403 (no existence leak).
    if claims.get('type') == 'alumno' and claims['id'] != id:
        return jsonify({'error': 'No tienes permiso para ver este alumno'}), 403
    alumno = db.session.get(Alumno, id)
    if alumno is None:
        miss = uniform_missing_response(claims)
        if miss is not None:
            return miss
        return jsonify({'error': 'Alumno no encontrado'}), 404

    # Admin sede scoping: sede_admin can only view own sede
    if (claims.get('user_type') or claims.get('type')) == 'admin':
        role = claims.get('role')
        token_sede = claims.get('sede_id')
        if role == 'sede_admin' and alumno.sede_id != token_sede:
            return forbidden_uniform()
    
    return jsonify({'alumno': alumno.to_dict()}), 200


@alumnos_bp.route('/<int:id>', methods=['PUT'])
@admin_required
@require_sede
def update_alumno(id):
    """
    Actualiza un alumno (admin) — scoped by sede.
    Si se cambia la carrera, se eliminan las calificaciones anteriores
    (porque pertenecían a la carrera anterior).
    """
    alumno = Alumno.query.get_or_404(id)
    # sede scoping check
    claims = get_jwt()
    role = claims.get('role')
    token_sede = claims.get('sede_id')
    if role == 'sede_admin' and alumno.sede_id != token_sede:
        return jsonify({'error': 'Cross-sede update forbidden', 'code': 'CROSS_SEDE'}), 403
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'Datos requeridos'}), 400

    # Sin UPDATE silencioso de sede_id fuera del flujo de traslado:
    # cualquier otro PUT que incluya sede_id se rechaza (usar PATCH /sede).
    if 'sede_id' in data:
        return jsonify({'error': 'use PATCH /sede for transfers', 'code': 'TRANSFER_ONLY'}), 400
    
    try:
        carrera_cambiada = False
        antigua_carrera_id = alumno.carrera_id
        
        # Actualizar campos
        if 'nombre' in data:
            alumno.nombre = data['nombre'].strip()
        if 'apellido_paterno' in data:
            alumno.apellido_paterno = data['apellido_paterno'].strip()
        if 'apellido_materno' in data:
            alumno.apellido_materno = data['apellido_materno'].strip() or None
        if 'email' in data:
            new_email = data['email'].lower().strip()
            if new_email != alumno.email:
                if Alumno.query.filter_by(email=new_email).first():
                    return jsonify({'error': 'El email ya está en uso'}), 409
                alumno.email = new_email
        if 'carrera_id' in data:
            nueva_carrera_id = int(data['carrera_id'])
            if nueva_carrera_id != alumno.carrera_id:
                carrera = db.session.get(Carrera, nueva_carrera_id)
                if not carrera:
                    return jsonify({'error': 'La carrera especificada no existe'}), 404
                alumno.carrera_id = nueva_carrera_id
                carrera_cambiada = True
        if 'activo' in data:
            nuevo_activo = bool(data['activo'])
            reactivado = (not alumno.activo) and nuevo_activo
            alumno.activo = nuevo_activo
            if reactivado:
                from datetime import datetime as _dt
                materias_carrera = Materia.query.filter_by(carrera_id=alumno.carrera_id).all()
                periodo_actual = f"Enero-Abril {_dt.now().year}"
                for materia in materias_carrera:
                    existe = Calificacion.query.filter_by(
                        alumno_id=id, materia_id=materia.id, periodo=periodo_actual, anio=_dt.now().year
                    ).first()
                    if not existe:
                        db.session.add(Calificacion(
                            alumno_id=id, materia_id=materia.id,
                            periodo=periodo_actual, anio=_dt.now().year
                        ))
        if 'password' in data and data['password']:
            if len(data['password']) < 6:
                return jsonify({'error': 'La contraseña debe tener al menos 6 caracteres'}), 400
            alumno.set_password(data['password'])
        
        # Requisitos de titulación
        if 'servicio_social' in data:
            alumno.servicio_social = bool(data['servicio_social'])
        if 'examen_idiomas' in data:
            alumno.examen_idiomas = bool(data['examen_idiomas'])
        if 'credenciales_completas' in data:
            alumno.credenciales_completas = bool(data['credenciales_completas'])
        if 'documentacion_completa' in data:
            alumno.documentacion_completa = bool(data['documentacion_completa'])
        
        # Si cambió de carrera, eliminar calificaciones anteriores y crear las de la nueva carrera
        calificaciones_eliminadas = 0
        calificaciones_creadas = 0
        if carrera_cambiada:
            calificaciones_eliminadas = Calificacion.query.filter_by(alumno_id=id).delete()
            # Backfill calificaciones vacías para las materias de la nueva carrera
            from datetime import datetime as _dt
            materias_nuevas = Materia.query.filter_by(carrera_id=nueva_carrera_id).all()
            periodo_actual = f"Enero-Abril {_dt.now().year}"
            for materia in materias_nuevas:
                existe = Calificacion.query.filter_by(
                    alumno_id=id, materia_id=materia.id, periodo=periodo_actual, anio=_dt.now().year
                ).first()
                if not existe:
                    db.session.add(Calificacion(
                        alumno_id=id, materia_id=materia.id,
                        periodo=periodo_actual, anio=_dt.now().year
                    ))
                    calificaciones_creadas += 1
        
        db.session.commit()
        
        response_data = {
            'message': 'Alumno actualizado exitosamente',
            'alumno': alumno.to_dict()
        }
        if carrera_cambiada:
            response_data['calificaciones_eliminadas'] = calificaciones_eliminadas
            response_data['calificaciones_creadas'] = calificaciones_creadas
            response_data['warning'] = 'Se eliminaron las calificaciones anteriores al cambiar de carrera'
        
        return jsonify(response_data), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Error al actualizar alumno: {str(e)}'}), 500


@alumnos_bp.route('/<int:id>', methods=['DELETE'])
@admin_required
@require_sede
def delete_alumno(id):
    """
    Elimina un alumno (admin) — scoped by sede.
    """
    alumno = Alumno.query.get_or_404(id)
    claims = get_jwt()
    role = claims.get('role')
    token_sede = claims.get('sede_id')
    if role == 'sede_admin' and alumno.sede_id != token_sede:
        return jsonify({'error': 'Cross-sede delete forbidden', 'code': 'CROSS_SEDE'}), 403
    
    try:
        # Eliminar registros relacionados (redundante con cascade, pero seguro)
        from models import Calificacion, GrupoIntegrante, PracticaProfesional, NotaRemision
        
        Calificacion.query.filter_by(alumno_id=id).delete()
        GrupoIntegrante.query.filter_by(alumno_id=id).delete()
        PracticaProfesional.query.filter_by(alumno_id=id).delete()
        NotaRemision.query.filter_by(alumno_id=id).delete()
        
        db.session.delete(alumno)
        db.session.commit()
        
        return jsonify({'message': 'Alumno eliminado exitosamente'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Error al eliminar alumno: {str(e)}'}), 500


@alumnos_bp.route('/mis-datos', methods=['GET'])
@jwt_required()
@require_sede
def mis_datos():
    """
    Obtiene los datos del alumno logueado (alumno only)
    """
    claims = get_jwt()
    
    if claims.get('type') != 'alumno':
        return jsonify({'error': 'Solo alumnos pueden acceder a esta ruta'}), 403
    
    alumno = Alumno.query.get_or_404(claims['id'])
    
    # Incluir estadísticas
    num_calificaciones = alumno.calificaciones.count()
    num_practicas = alumno.practicas.count()
    practicas_completadas = alumno.practicas.filter_by(validada=True).count()
    
    return jsonify({
        'alumno': alumno.to_dict(),
        'estadisticas': {
            'calificaciones_registradas': num_calificaciones,
            'practicas_totales': num_practicas,
            'practicas_completadas': practicas_completadas
        }
    }), 200


def _check_alumno_sede_access(alumno, claims):
    """Return 403 response if sede_admin tries cross-sede, else None."""
    role = claims.get('role')
    token_sede = claims.get('sede_id')
    if role == 'sede_admin' and alumno.sede_id != token_sede:
        return jsonify({'error': 'Cross-sede access forbidden', 'code': 'CROSS_SEDE'}), 403
    return None


def _generate_temp_password() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(8))


@alumnos_bp.route('/send-credentials', methods=['POST'])
@admin_required
@limiter.limit("20/minute")
@require_sede
def send_credentials():
    """
    POST /api/alumnos/send-credentials
    Body: {ids: [7,12], alumno_ids: [7,12], reset_password: bool}
    Rate: 20/min per admin IP+user
    Returns 200 with results or 207 if partial failures.
    """
    data = request.get_json(silent=True) or {}
    # Support both ids and alumno_ids for compat
    ids = data.get("ids")
    if ids is None:
        ids = data.get("alumno_ids")
    if ids is None:
        ids = data.get("alumnoIds")

    if not ids or not isinstance(ids, list) or len(ids) == 0:
        return jsonify({"error": "ids required", "code": "IDS_REQUIRED"}), 400

    # Validate all ids are ints
    try:
        ids = [int(x) for x in ids]
    except (ValueError, TypeError):
        return jsonify({"error": "ids must be integers"}), 400

    reset_password = data.get("reset_password", True)
    # Feature flag
    try:
        from flask import current_app
        if not current_app.config.get("BULK_EMAIL_ENABLED", True):
            return jsonify({"error": "bulk email disabled"}), 403
    except Exception:
        pass

    from utils.frontend import get_frontend_url
    login_url = f"{get_frontend_url()}/login"

    # Sede scoping for bulk: sede_admin can only target own sede
    claims_scope = get_jwt()
    role_scope = claims_scope.get('role')
    token_sede_scope = claims_scope.get('sede_id')

    results = []
    enviados = 0
    fallidos = 0

    for alumno_id in ids:
        alumno = db.session.get(Alumno, alumno_id)
        if not alumno:
            results.append({"id": alumno_id, "status": "failed", "error": "Alumno not found", "email": None})
            fallidos += 1
            continue
        # per-id sede check for sede_admin
        if role_scope == 'sede_admin' and alumno.sede_id != token_sede_scope:
            results.append({"id": alumno_id, "email": alumno.email, "status": "failed", "error": "Cross-sede forbidden", "code": "CROSS_SEDE"})
            fallidos += 1
            continue

        temp_pw = _generate_temp_password()
        # Hash and store — never log plaintext
        try:
            # Generate hash
            hashed = generate_password_hash(temp_pw)
            # Store in dedicated temp cols + overwrite password_hash for login
            if hasattr(alumno, "temp_password_hash"):
                alumno.temp_password_hash = hashed
                alumno.temp_password_expires_at = datetime.utcnow() + timedelta(hours=24)
                alumno.must_change_password = True
            # Also set main password so check_password works
            alumno.set_password(temp_pw)
            # Ensure expiry is set even if temp cols missing (fallback)
            if hasattr(alumno, "temp_password_expires_at") and not alumno.temp_password_expires_at:
                alumno.temp_password_expires_at = datetime.utcnow() + timedelta(hours=24)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.error(f"Failed to set temp password for alumno {alumno_id}: {str(e)}")
            results.append({"id": alumno_id, "email": alumno.email, "status": "failed", "error": "Failed to set password"})
            fallidos += 1
            continue

        # Send email per alumno
        try:
            res = send_credentials_email(alumno.email, temp_pw, alumno.nombre_completo, login_url)
            if res.get("success"):
                results.append({"id": alumno_id, "email": alumno.email, "status": "sent"})
                enviados += 1
            else:
                results.append({"id": alumno_id, "email": alumno.email, "status": "failed", "error": res.get("error", "SMTP error")})
                fallidos += 1
        except Exception as e:
            logger.error(f"Send email failed for {alumno.email}: {str(e)}")
            results.append({"id": alumno_id, "email": alumno.email, "status": "failed", "error": str(e)})
            fallidos += 1

    total = len(ids)
    body = {
        "results": results,
        "enviados": enviados,
        "fallidos": fallidos,
        "total": total,
    }
    # 207 if partial, 200 if all sent, 200 also if all failed? Use 207 for partial
    if fallidos > 0 and enviados > 0:
        return jsonify(body), 207
    return jsonify(body), 200


@alumnos_bp.route('/<int:id>/sede', methods=['PATCH'])
@general_admin_required
@require_sede(resolve="body_sede_id")
def transfer_sede(id):
    from models import SedeTransferHistory, AuditLog, GrupoIntegrante, Grupo
    from flask_jwt_extended import get_jwt as _gj
    alumno = Alumno.query.filter_by(id=id).first()
    claims = _gj()
    # 403 uniforme sin enumerar si fuera de scope general-auditado o inexistente
    if alumno is None:
        return forbidden_uniform()
    data = request.get_json(silent=True) or {}
    try:
        new_sede_id = int(data.get('sede_id'))
    except (TypeError, ValueError):
        return jsonify({'error': 'sede_id required', 'code': 'SEDE_REQUIRED'}), 400
    reason = (data.get('reason') or '').strip()
    if not reason:
        return jsonify({'error': 'reason required', 'code': 'REASON_REQUIRED'}), 400
    sede = db.session.get(Sede, new_sede_id)
    if not sede:
        return jsonify({'error': 'Sede not found'}), 404
    origin = alumno.sede_id
    try:
        GrupoIntegrante.query.filter(
            GrupoIntegrante.alumno_id == alumno.id,
            GrupoIntegrante.grupo_id.in_(
                db.session.query(Grupo.id).filter(Grupo.sede_id == origin))).delete(synchronize_session=False)
        alumno.sede_id = new_sede_id
        db.session.add(SedeTransferHistory(alumno_id=alumno.id, origin_sede_id=origin,
            dest_sede_id=new_sede_id, actor_id=claims.get('id'), reason=reason))
        db.session.add(AuditLog(actor_id=claims.get('id'), actor_role='general_admin',
            method='PATCH', path=request.path, target_sede_id=new_sede_id,
            resource_ids={'alumno_id': alumno.id, 'origin_sede_id': origin}))
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    return jsonify({'message': 'Sede transferred', 'alumno': alumno.to_dict()}), 200


@alumnos_bp.route('/stats', methods=['GET'])
@admin_required
@require_sede
def get_stats():
    """
    Estadísticas generales de alumnos (admin)
    """
    total = Alumno.query.count()
    activos = Alumno.query.filter_by(activo=True).count()
    inactivos = Alumno.query.filter_by(activo=False).count()
    
    # Alumnos por carrera
    from sqlalchemy import func
    por_carrera = db.session.query(
        Carrera.nombre,
        func.count(Alumno.id).label('total')
    ).join(Alumno).group_by(Carrera.id).all()
    
    return jsonify({
        'total': total,
        'activos': activos,
        'inactivos': inactivos,
        'por_carrera': [{'carrera': c, 'total': t} for c, t in por_carrera]
    }), 200
