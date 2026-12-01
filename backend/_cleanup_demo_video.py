"""Limpia únicamente los datos sembrados para los videos tutoriales."""
import sqlite3

c = sqlite3.connect('instance/portal.db')
c.execute('PRAGMA foreign_keys = OFF')

alumno_ids = [r[0] for r in c.execute(
    "SELECT id FROM alumnos WHERE email IN ('demo_alumno@test.local')")]
prof_ids = [r[0] for r in c.execute(
    "SELECT id FROM profesores WHERE email IN ('demo_prof@test.local')")]
admin_ids = [r[0] for r in c.execute(
    "SELECT id FROM admins WHERE username IN ('demo_admin')")]
carrera_ids = [r[0] for r in c.execute("SELECT id FROM carreras WHERE codigo IN ('DEMO','HEAVY')")]
heavy_ids = [r[0] for r in c.execute("SELECT id FROM alumnos WHERE email LIKE 'heavy%@test.local'")]
alumno_ids += heavy_ids
materia_ids = [r[0] for r in c.execute("SELECT id FROM materias WHERE codigo LIKE 'DMO-%'")]
grupo_ids = [r[0] for r in c.execute("SELECT id FROM grupos WHERE nombre='Demo A'")]
periodo_ids = [r[0] for r in c.execute("SELECT id FROM periodos WHERE nombre='Demo 2026'")]
asig_ids = [r[0] for r in c.execute(
    "SELECT id FROM asignaciones WHERE periodo_id IN (%s)" % (','.join(map(str, periodo_ids)) or 'NULL'))]

ids = lambda xs: ','.join(map(str, xs)) or 'NULL'

statements = [
    f"DELETE FROM calificacion_audit WHERE alumno_id IN ({ids(alumno_ids)}) OR materia_id IN ({ids(materia_ids)})",
    f"DELETE FROM calificaciones WHERE alumno_id IN ({ids(alumno_ids)}) OR materia_id IN ({ids(materia_ids)})",
    f"DELETE FROM notas_remision WHERE alumno_id IN ({ids(alumno_ids)})",
    f"DELETE FROM grupo_integrantes WHERE alumno_id IN ({ids(alumno_ids)}) OR grupo_id IN ({ids(grupo_ids)})",
    f"DELETE FROM asignaciones WHERE id IN ({ids(asig_ids)})",
    f"DELETE FROM notas_remision WHERE alumno_id IN ({ids(alumno_ids)})",
    f"DELETE FROM practicas_profesionales WHERE alumno_id IN ({ids(alumno_ids)})",
    f"DELETE FROM sede_transfer_history WHERE alumno_id IN ({ids(alumno_ids)})",
    f"DELETE FROM alumnos WHERE id IN ({ids(alumno_ids)})",
    f"DELETE FROM profesores WHERE id IN ({ids(prof_ids)})",
    f"DELETE FROM admins WHERE id IN ({ids(admin_ids)})",
    f"DELETE FROM grupos WHERE id IN ({ids(grupo_ids)})",
    f"DELETE FROM materias WHERE id IN ({ids(materia_ids)})",
    f"DELETE FROM periodos WHERE id IN ({ids(periodo_ids)})",
    f"DELETE FROM carreras WHERE id IN ({ids(carrera_ids)})",
]
for sql in statements:
    c.execute(sql)

c.commit()
print('eliminados:', {
    'alumnos': alumno_ids, 'profesores': prof_ids, 'admins': admin_ids,
    'carreras': carrera_ids, 'materias': materia_ids, 'grupos': grupo_ids,
    'periodos': periodo_ids, 'asignaciones': asig_ids,
})
print('restantes alumnos/materias/calificaciones:',
      c.execute('SELECT COUNT(*) FROM alumnos').fetchone()[0],
      c.execute('SELECT COUNT(*) FROM materias').fetchone()[0],
      c.execute('SELECT COUNT(*) FROM calificaciones').fetchone()[0])
