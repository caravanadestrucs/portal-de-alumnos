"""Data-integrity audit endpoint (admin only, sede-scoped)."""
from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt
from sqlalchemy import text

from models import db
from utils.decorators import admin_required, require_sede

audit_bp = Blueprint('audit', __name__)


def _sede_filter(claims):
    """Return SQL fragment + params limiting calificaciones to the caller's sede."""
    role = claims.get('role')
    sede_id = claims.get('sede_id')
    if role == 'sede_admin' and sede_id is not None:
        return " AND a.sede_id = :sede_id", {"sede_id": sede_id}
    return "", {}


@audit_bp.route('/integridad', methods=['GET'])
@admin_required
@require_sede
def integridad():
    claims = get_jwt()
    extra, params = _sede_filter(claims)

    def one(sql, **kw):
        p = dict(params)
        p.update(kw)
        return db.session.execute(text(sql + extra), p).scalar() or 0

    result = {
        'alumnos': one("SELECT COUNT(*) FROM alumnos a WHERE 1=1"),
        'materias': one("SELECT COUNT(*) FROM materias m WHERE 1=1"),
        'calificaciones': one(
            "SELECT COUNT(*) FROM calificaciones cal JOIN alumnos a ON cal.alumno_id=a.id WHERE 1=1"
        ),
        'calificaciones_huerfanas': one(
            "SELECT COUNT(*) FROM calificaciones cal LEFT JOIN materias m ON cal.materia_id=m.id "
            "JOIN alumnos a ON cal.alumno_id=a.id WHERE m.id IS NULL"
        ),
        'calificaciones_cruzadas': one(
            "SELECT COUNT(*) FROM calificaciones cal JOIN materias m ON cal.materia_id=m.id "
            "JOIN alumnos a ON cal.alumno_id=a.id WHERE m.carrera_id != a.carrera_id"
        ),
        'duplicados_logicos': one(
            "SELECT COUNT(*) FROM (SELECT cal.alumno_id, cal.materia_id, cal.periodo, cal.anio, "
            "COUNT(*) c FROM calificaciones cal JOIN alumnos a ON cal.alumno_id=a.id WHERE 1=1 "
            "GROUP BY 1,2,3,4 HAVING c>1)"
        ),
        'periodo_null': one(
            "SELECT COUNT(*) FROM calificaciones cal JOIN alumnos a ON cal.alumno_id=a.id "
            "WHERE cal.periodo IS NULL OR cal.anio IS NULL"
        ),
        'final_inconsistente': one(
            "SELECT COUNT(*) FROM calificaciones cal JOIN alumnos a ON cal.alumno_id=a.id "
            "WHERE (cal.calificacion_final=0 OR cal.calificacion_final IS NULL) "
            "AND (COALESCE(cal.practica_1,0)>0 OR COALESCE(cal.practica_2,0)>0)"
        ),
    }
    ok = (
        result['calificaciones_huerfanas'] == 0
        and result['calificaciones_cruzadas'] == 0
        and result['duplicados_logicos'] == 0
        and result['periodo_null'] == 0
        and result['final_inconsistente'] == 0
    )
    result['ok'] = ok
    return jsonify(result), 200
