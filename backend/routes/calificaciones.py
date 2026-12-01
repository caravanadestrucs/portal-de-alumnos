"""
Rutas para gestión de Calificaciones
"""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt

from models import db, Alumno, Calificacion, Materia, Asignacion, GrupoIntegrante, CalificacionAudit
from utils.decorators import admin_required, require_sede, forbidden_uniform, uniform_missing_response

calificaciones_bp = Blueprint('calificaciones', __name__)


def _audit(accion, calificacion, alumno_id=None, materia_id=None):
    """Append-only audit record. Best-effort: never breaks the main write."""
    try:
        claims = get_jwt()
        db.session.add(CalificacionAudit(
            calificacion_id=getattr(calificacion, 'id', None),
            alumno_id=alumno_id or getattr(calificacion, 'alumno_id', None),
            materia_id=materia_id or getattr(calificacion, 'materia_id', None),
            accion=accion,
            actor_id=claims.get('id'),
            actor_role=claims.get('type'),
            snapshot=calificacion.to_dict() if calificacion is not None else None,
        ))
    except Exception:
        pass


def _periodo_id_para_nota(materia_id, alumno_id):
    """Hereda el periodo_id de la asignación vinculada (profesor + grupo + materia).

    Busca los grupos del alumno, intersecta con las asignaciones de la materia
    y devuelve el periodo_id de la asignación con id mayor. Sin match: None.
    """
    grupo_ids = [r[0] for r in db.session.query(GrupoIntegrante.grupo_id)
                 .filter_by(alumno_id=alumno_id).all()]
    if not grupo_ids:
        return None
    asig = (Asignacion.query
            .filter(Asignacion.materia_id == materia_id, Asignacion.grupo_id.in_(grupo_ids))
            .order_by(Asignacion.id.desc()).first())
    return asig.periodo_id if asig else None


def _alumno_sede_forbidden(alumno):
    claims = get_jwt()
    if (claims.get('user_type') or claims.get('type')) == 'admin' and claims.get('role') == 'sede_admin':
        return alumno.sede_id != claims.get('sede_id')
    return False


@calificaciones_bp.route('/alumnos/<int:alumno_id>', methods=['GET'])
@jwt_required()
@require_sede
def get_alumno_calificaciones(alumno_id):
    """
    Obtiene todas las calificaciones de un alumno — scoped via alumno.sede_id
    """
    claims = get_jwt()
    
    # Verificar permisos: solo el admin o el propio alumno
    if claims.get('type') == 'alumno' and claims['id'] != alumno_id:
        return jsonify({'error': 'No tienes permiso para ver estas calificaciones'}), 403
    
    alumno = db.session.get(Alumno, alumno_id)
    if alumno is None:
        miss = uniform_missing_response(claims)
        if miss is not None:
            return miss
        return jsonify({'error': 'Alumno no encontrado'}), 404
    if _alumno_sede_forbidden(alumno):
        return forbidden_uniform()
    
    # Filtros opcionales
    periodo = request.args.get('periodo')
    anio = request.args.get('anio', type=int)
    materia_id = request.args.get('materia_id', type=int)
    
    query = Calificacion.query.filter_by(alumno_id=alumno_id)
    
    if periodo:
        query = query.filter(Calificacion.periodo == periodo)
    if anio:
        query = query.filter(Calificacion.anio == anio)
    if materia_id:
        query = query.filter(Calificacion.materia_id == materia_id)
    
    calificaciones = query.order_by(Calificacion.anio.desc(), Calificacion.periodo).all()

    # Also fetch all materias of alumno's carrera for frontend merging
    materias = []
    materias_con_calificacion = []
    try:
        materias = Materia.query.filter_by(carrera_id=alumno.carrera_id).order_by(Materia.nombre).all()
        # Build latest calificacion per materia for convenience
        latest_by_materia = {}
        for cal in calificaciones:
            if cal.materia_id not in latest_by_materia:
                latest_by_materia[cal.materia_id] = cal
        for m in materias:
            cal = latest_by_materia.get(m.id)
            materias_con_calificacion.append({
                'materia': m.to_dict(),
                'calificacion': cal.to_dict() if cal else None
            })
    except Exception:
        materias = []
        materias_con_calificacion = []
    
    return jsonify({
        'alumno': alumno.to_dict_public(),
        'calificaciones': [c.to_dict() for c in calificaciones],
        'total': len(calificaciones),
        'materias': [m.to_dict() for m in materias],
        'total_materias': len(materias),
        'materias_con_calificacion': materias_con_calificacion
    }), 200


@calificaciones_bp.route('', methods=['POST'])
@admin_required
@require_sede
def create_or_update_calificacion():
    """
    Crea o actualiza una calificación (admin)
    Body: {
        alumno_id, materia_id, asistencia_1-5, practica_1, practica_2,
        calificacion_final, periodo, anio
    }
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'Datos requeridos'}), 400
    
    # Validaciones
    required_fields = ['alumno_id', 'materia_id', 'periodo', 'anio']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'error': f'El campo {field} es requerido'}), 400
    
    # Verificar que el alumno exista
    alumno = db.session.get(Alumno, data['alumno_id'])
    if not alumno:
        return jsonify({'error': 'El alumno no existe'}), 404
    if _alumno_sede_forbidden(alumno):
        return jsonify({'error': 'Cross-sede forbidden', 'code': 'CROSS_SEDE'}), 403
    
    # Verificar que la materia exista
    materia = db.session.get(Materia, data['materia_id'])
    if not materia:
        return jsonify({'error': 'La materia no existe'}), 404
    # Integridad: la materia debe pertenecer a la carrera del alumno
    if materia.carrera_id != alumno.carrera_id:
        return jsonify({'error': 'La materia no pertenece a la carrera del alumno', 'code': 'MATERIA_CARRERA_MISMATCH'}), 400
    
    # Buscar calificación existente o crear nueva
    calificacion = Calificacion.query.filter_by(
        alumno_id=data['alumno_id'],
        materia_id=data['materia_id'],
        periodo=data['periodo'],
        anio=data['anio']
    ).first()
    
    try:
        if calificacion:
            # Actualizar existente
            if 'asistencia_1' in data:
                calificacion.asistencia_1 = max(0, min(1, int(data['asistencia_1'])))
            if 'asistencia_2' in data:
                calificacion.asistencia_2 = max(0, min(1, int(data['asistencia_2'])))
            if 'asistencia_3' in data:
                calificacion.asistencia_3 = max(0, min(1, int(data['asistencia_3'])))
            if 'asistencia_4' in data:
                calificacion.asistencia_4 = max(0, min(1, int(data['asistencia_4'])))
            if 'asistencia_5' in data:
                calificacion.asistencia_5 = max(0, min(1, int(data['asistencia_5'])))
            if 'practica_1' in data:
                calificacion.practica_1 = max(0, min(10, float(data['practica_1'])))
            if 'practica_2' in data:
                calificacion.practica_2 = max(0, min(10, float(data['practica_2'])))
            if 'extra_1' in data:
                calificacion.extra_1 = max(0, min(10, float(data['extra_1'])))
            if 'extra_2' in data:
                calificacion.extra_2 = max(0, min(10, float(data['extra_2'])))
            if 'calificacion_final' in data:
                calificacion.calificacion_final = max(0, min(10, float(data['calificacion_final'])))
            
            message = 'Calificación actualizada exitosamente'
        else:
            # Crear nueva
            calificacion = Calificacion(
                alumno_id=data['alumno_id'],
                materia_id=data['materia_id'],
                asistencia_1=max(0, min(1, int(data.get('asistencia_1', 0)))),
                asistencia_2=max(0, min(1, int(data.get('asistencia_2', 0)))),
                asistencia_3=max(0, min(1, int(data.get('asistencia_3', 0)))),
                asistencia_4=max(0, min(1, int(data.get('asistencia_4', 0)))),
                asistencia_5=max(0, min(1, int(data.get('asistencia_5', 0)))),
                practica_1=max(0, min(10, float(data.get('practica_1', 0)))),
                practica_2=max(0, min(10, float(data.get('practica_2', 0)))),
                extra_1=max(0, min(10, float(data.get('extra_1', 0)))),
                extra_2=max(0, min(10, float(data.get('extra_2', 0)))),
                calificacion_final=max(0, min(10, float(data.get('calificacion_final', 0)))),
                periodo=data['periodo'],
                anio=data['anio']
            )
            db.session.add(calificacion)
            message = 'Calificación creada exitosamente'
        
        calificacion.periodo_id = _periodo_id_para_nota(data['materia_id'], data['alumno_id'])
        _audit('create' if message.startswith('Calificación creada') else 'update', calificacion)
        db.session.commit()
        
        return jsonify({
            'message': message,
            'calificacion': calificacion.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Error al guardar calificación: {str(e)}'}), 500


@calificaciones_bp.route('/alumnos/<int:alumno_id>/historial', methods=['GET'])
@jwt_required()
@require_sede
def get_historial(alumno_id):
    """
    Obtiene el historial completo del alumno (para el portal) — scoped
    Incluye calificaciones, promedio general, etc.
    """
    claims = get_jwt()
    
    # Verificar permisos
    if claims.get('type') == 'alumno' and claims['id'] != alumno_id:
        return jsonify({'error': 'No tienes permiso para ver este historial'}), 403
    
    alumno = db.session.get(Alumno, alumno_id)
    if alumno is None:
        miss = uniform_missing_response(claims)
        if miss is not None:
            return miss
        return jsonify({'error': 'Alumno no encontrado'}), 404
    if _alumno_sede_forbidden(alumno):
        return forbidden_uniform()
    
    # Obtener todas las calificaciones
    calificaciones = Calificacion.query.filter_by(alumno_id=alumno_id)\
        .order_by(Calificacion.anio.desc(), Calificacion.periodo.desc()).all()
    
    # Calcular estadísticas
    total_calificaciones = len(calificaciones)
    materias_aprobadas = sum(1 for c in calificaciones if c.calificacion_efectiva >= 8)
    materias_reprobadas = sum(1 for c in calificaciones if c.calificacion_efectiva > 0 and c.calificacion_efectiva < 8)

    promedios = [c.calificacion_efectiva for c in calificaciones if c.calificacion_efectiva > 0]
    promedio_general = round(sum(promedios) / len(promedios), 1) if promedios else 0
    
    # Agrupar por periodo/año
    historial = {}
    for cal in calificaciones:
        key = f"{cal.periodo} {cal.anio}"
        if key not in historial:
            historial[key] = {
                'periodo': cal.periodo,
                'anio': cal.anio,
                'materias': []
            }
        historial[key]['materias'].append(cal.to_dict())
    
    return jsonify({
        'alumno': alumno.to_dict_public(),
        'promedio_general': promedio_general,
        'estadisticas': {
            'total_materias': total_calificaciones,
            'aprobadas': materias_aprobadas,
            'reprobadas': materias_reprobadas,
            'en_curso': total_calificaciones - materias_aprobadas - materias_reprobadas
        },
        'historial': list(historial.values())
    }), 200


@calificaciones_bp.route('/<int:id>', methods=['GET'])
@jwt_required()
@require_sede
def get_calificacion(id):
    """
    Obtiene una calificación por ID — scoped
    """
    calificacion = db.session.get(Calificacion, id)
    if calificacion is None:
        miss = uniform_missing_response(get_jwt())
        if miss is not None:
            return miss
        return jsonify({'error': 'Calificación no encontrada'}), 404
    
    claims = get_jwt()
    if claims.get('type') == 'alumno' and claims['id'] != calificacion.alumno_id:
        return jsonify({'error': 'No tienes permiso para ver esta calificación'}), 403
    # admin sede check via alumno
    alumno = db.session.get(Alumno, calificacion.alumno_id)
    if alumno and _alumno_sede_forbidden(alumno):
        return forbidden_uniform()
    
    return jsonify({'calificacion': calificacion.to_dict()}), 200


@calificaciones_bp.route('/<int:id>', methods=['PUT'])
@admin_required
@require_sede
def update_calificacion(id):
    """
    Actualiza una calificación por ID (admin) — scoped via alumno
    Body may contain: asistencia_1-5, practica_1, practica_2, extra_1, extra_2, calificacion_final, periodo, anio
    """
    calificacion = Calificacion.query.get_or_404(id)
    alumno = db.session.get(Alumno, calificacion.alumno_id)
    if alumno and _alumno_sede_forbidden(alumno):
        return jsonify({'error': 'Cross-sede forbidden', 'code': 'CROSS_SEDE'}), 403

    data = request.get_json()
    if not data:
        return jsonify({'error': 'Datos requeridos'}), 400

    try:
        if 'asistencia_1' in data:
            calificacion.asistencia_1 = max(0, min(1, int(data['asistencia_1'])))
        if 'asistencia_2' in data:
            calificacion.asistencia_2 = max(0, min(1, int(data['asistencia_2'])))
        if 'asistencia_3' in data:
            calificacion.asistencia_3 = max(0, min(1, int(data['asistencia_3'])))
        if 'asistencia_4' in data:
            calificacion.asistencia_4 = max(0, min(1, int(data['asistencia_4'])))
        if 'asistencia_5' in data:
            calificacion.asistencia_5 = max(0, min(1, int(data['asistencia_5'])))
        if 'practica_1' in data:
            calificacion.practica_1 = max(0, min(10, float(data['practica_1'])))
        if 'practica_2' in data:
            calificacion.practica_2 = max(0, min(10, float(data['practica_2'])))
        if 'extra_1' in data:
            calificacion.extra_1 = max(0, min(10, float(data['extra_1'])))
        if 'extra_2' in data:
            calificacion.extra_2 = max(0, min(10, float(data['extra_2'])))
        if 'calificacion_final' in data:
            calificacion.calificacion_final = max(0, min(10, float(data['calificacion_final'])))
        if 'periodo' in data:
            calificacion.periodo = data['periodo']
        if 'anio' in data:
            calificacion.anio = int(data['anio'])

        calificacion.periodo_id = _periodo_id_para_nota(calificacion.materia_id, calificacion.alumno_id)
        _audit('update', calificacion)
        db.session.commit()

        return jsonify({
            'message': 'Calificación actualizada exitosamente',
            'calificacion': calificacion.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Error al actualizar calificación: {str(e)}'}), 500


@calificaciones_bp.route('/<int:id>', methods=['DELETE'])
@admin_required
@require_sede
def delete_calificacion(id):
    """
    Elimina una calificación (admin) — scoped via alumno
    """
    calificacion = Calificacion.query.get_or_404(id)
    alumno = db.session.get(Alumno, calificacion.alumno_id)
    if alumno and _alumno_sede_forbidden(alumno):
        return jsonify({'error': 'Cross-sede forbidden', 'code': 'CROSS_SEDE'}), 403
    
    try:
        _audit('delete', calificacion)
        db.session.delete(calificacion)
        db.session.commit()
        
        return jsonify({'message': 'Calificación eliminada exitosamente'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Error al eliminar calificación: {str(e)}'}), 500


@calificaciones_bp.route('/periodos', methods=['GET'])
@jwt_required()
@require_sede
def get_periodos():
    """
    Obtiene todos los periodos/años únicos en las calificaciones
    """
    from sqlalchemy import func, distinct
    
    resultados = db.session.query(
        Calificacion.periodo,
        Calificacion.anio
    ).distinct().order_by(Calificacion.anio.desc()).all()
    
    periodos = []
    seen = set()
    for periodo, anio in resultados:
        key = f"{periodo} {anio}"
        if key not in seen:
            seen.add(key)
            periodos.append({
                'periodo': periodo,
                'anio': anio,
                'label': f"{periodo} {anio}"
            })
    
    return jsonify({'periodos': periodos}), 200


@calificaciones_bp.route('/bulk', methods=['POST', 'PUT'])
@admin_required
@require_sede
def bulk_create_calificaciones():
    """
    Crea múltiples calificaciones a la vez (admin)
    Body: { calificaciones: [...] }
    """
    data = request.get_json()
    
    if not data or not data.get('calificaciones'):
        return jsonify({'error': 'Se requiere un array de calificaciones'}), 400
    
    created = []
    errors = []
    
    for i, cal_data in enumerate(data['calificaciones']):
        try:
            # Validaciones básicas
            if not cal_data.get('alumno_id') or not cal_data.get('materia_id'):
                errors.append(f"Fila {i}: alumno_id y materia_id son requeridos")
                continue
            
            # Verificar existencia
            alumno = db.session.get(Alumno, cal_data['alumno_id'])
            materia = db.session.get(Materia, cal_data['materia_id'])
            
            if not alumno or not materia:
                errors.append(f"Fila {i}: Alumno o materia no encontrada")
                continue
            if materia.carrera_id != alumno.carrera_id:
                errors.append(f"Fila {i}: La materia no pertenece a la carrera del alumno")
                continue
            if _alumno_sede_forbidden(alumno):
                errors.append(f"Fila {i}: Cross-sede alumno {alumno.id} forbidden")
                continue
            
            # Buscar existente
            existente = Calificacion.query.filter_by(
                alumno_id=cal_data['alumno_id'],
                materia_id=cal_data['materia_id'],
                periodo=cal_data.get('periodo', 'Regular'),
                anio=cal_data.get('anio', 2026)
            ).first()
            
            target = None
            if existente:
                target = existente
                existente.calificacion_final = max(0, min(10, float(cal_data.get('calificacion_final', 0))))
                existente.periodo_id = _periodo_id_para_nota(existente.materia_id, existente.alumno_id)
                existente.practica_1 = max(0, min(10, float(cal_data.get('practica_1', 0))))
                existente.practica_2 = max(0, min(10, float(cal_data.get('practica_2', 0))))
                existente.extra_1 = max(0, min(10, float(cal_data.get('extra_1', 0))))
                existente.extra_2 = max(0, min(10, float(cal_data.get('extra_2', 0))))
            else:
                nueva = Calificacion(
                    alumno_id=cal_data['alumno_id'],
                    materia_id=cal_data['materia_id'],
                    practica_1=max(0, min(10, float(cal_data.get('practica_1', 0)))),
                    practica_2=max(0, min(10, float(cal_data.get('practica_2', 0)))),
                    extra_1=max(0, min(10, float(cal_data.get('extra_1', 0)))),
                    extra_2=max(0, min(10, float(cal_data.get('extra_2', 0)))),
                    calificacion_final=max(0, min(10, float(cal_data.get('calificacion_final', 0)))),
                    periodo=cal_data.get('periodo', 'Regular'),
                    anio=cal_data.get('anio', 2026),
                    periodo_id=_periodo_id_para_nota(cal_data['materia_id'], cal_data['alumno_id']),
                )
                db.session.add(nueva)
                target = nueva

            _audit('bulk', target)
            created.append(i)
            
        except Exception as e:
            errors.append(f"Fila {i}: {str(e)}")
    
    try:
        db.session.commit()
        return jsonify({
            'message': f'{len(created)} calificaciones procesadas',
            'created': len(created),
            'errors': errors
        }), 200 if not errors else 207
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Error al guardar: {str(e)}'}), 500
