import os
os.environ.setdefault('USE_SQLITE', 'true')
from datetime import date
from app import create_app
from models import db, Sede, Carrera, Materia, Alumno, Profesor, Grupo, GrupoIntegrante, Asignacion, Periodo, Calificacion

app = create_app()
with app.app_context():
    sede = Sede.query.filter_by(codigo='TEO').first()
    if not sede:
        sede = Sede(nombre='Teotitlan', codigo='TEO')
        db.session.add(sede); db.session.flush()

    carrera = Carrera.query.filter_by(codigo='DEMO').first()
    if not carrera:
        carrera = Carrera(nombre='Carrera Demo', codigo='DEMO', descripcion='Solo videos tutoriales')
        db.session.add(carrera); db.session.flush()

    per = Periodo.query.filter_by(nombre='Demo 2026').first()
    if not per:
        per = Periodo(nombre='Demo 2026', fecha_inicio=date(2026,1,1), fecha_fin=date(2026,12,31), activa=True)
        db.session.add(per); db.session.flush()

    materias = []
    for i, (nombre, codigo) in enumerate([('Matemáticas Demo','DMO-1'), ('Lenguaje Demo','DMO-2'), ('Historia Demo','DMO-3')], 1):
        m = Materia.query.filter_by(carrera_id=carrera.id, codigo=codigo).first()
        if not m:
            m = Materia(carrera_id=carrera.id, nombre=nombre, codigo=codigo, creditos=4)
            db.session.add(m); db.session.flush()
        materias.append(m)

    alumno = Alumno.query.filter_by(email='demo_alumno@test.local').first()
    if not alumno:
        alumno = Alumno(numero_control='DEMO001', nombre='Ana', apellido_paterno='Estudiante',
                        email='demo_alumno@test.local', carrera_id=carrera.id, sede_id=sede.id, activo=True)
        alumno.set_password('demo123')
        db.session.add(alumno); db.session.flush()

    prof = Profesor.query.filter_by(email='demo_prof@test.local').first()
    if not prof:
        prof = Profesor(numero_empleado='DEMO-P1', nombre='Carlos', apellido_paterno='Docente',
                        email='demo_prof@test.local', sede_id=sede.id, activo=True)
        prof.set_password('demo123')
        db.session.add(prof); db.session.flush()

    grupo = Grupo.query.filter_by(nombre='Demo A', carrera_id=carrera.id, sede_id=sede.id).first()
    if not grupo:
        grupo = Grupo(nombre='Demo A', carrera_id=carrera.id, sede_id=sede.id, periodo='Demo 2026', anio=2026)
        db.session.add(grupo); db.session.flush()

    if not GrupoIntegrante.query.filter_by(grupo_id=grupo.id, alumno_id=alumno.id).first():
        db.session.add(GrupoIntegrante(grupo_id=grupo.id, alumno_id=alumno.id))

    asig = Asignacion.query.filter_by(profesor_id=prof.id, materia_id=materias[0].id, grupo_id=grupo.id).first()
    if not asig:
        asig = Asignacion(profesor_id=prof.id, materia_id=materias[0].id, grupo_id=grupo.id,
                          periodo_id=per.id, fecha_inicio=date(2026,1,1), fecha_fin=date(2026,12,31), activo=True)
        db.session.add(asig); db.session.flush()

    for idx, m in enumerate(materias):
        cal = Calificacion.query.filter_by(alumno_id=alumno.id, materia_id=m.id, periodo='Demo 2026', anio=2026).first()
        if not cal:
            cal = Calificacion(alumno_id=alumno.id, materia_id=m.id, periodo='Demo 2026', anio=2026,
                               periodo_id=per.id, asistencia_1=1, asistencia_2=1, asistencia_3=1,
                               practica_1=8 + idx, practica_2=9, calificacion_final=8 + idx)
            db.session.add(cal)

    db.session.commit()
    print('OK', {'alumno': alumno.id, 'profesor': prof.id, 'asignacion': asig.id, 'materias': [m.id for m in materias]})
