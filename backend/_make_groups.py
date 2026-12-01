"""Crea SOLO grupos y sus integrantes, a partir de boletas-grupos.csv."""
import os, csv, re
from collections import defaultdict
os.environ['USE_SQLITE'] = 'true'
from app import create_app
from models import db, Carrera, Sede, Alumno, Materia, Grupo, GrupoIntegrante

ROMANOS = {'PRIMERO':1,'SEGUNDO':2,'TERCERO':3,'CUARTO':4,'QUINTO':5,'SEXTO':6,
           'SEPTIMO':7,'OCTAVO':8,'NOVENO':9}
CODES = {'ISC','ENF','CON','DER','PED','DEP','PSI'}

def cuatri(v):
    v = (v or '').upper().strip()
    m = re.match(r'(\d+)', v)
    if m: return int(m.group(1))
    return ROMANOS.get(v, 0)

def split_name(full):
    """Mismo criterio que la importación: (nombre, ap_pat, ap_mat)."""
    p = (full or '').split()
    if len(p) < 3:
        return (p[0] if p else ''), (p[1] if len(p)>1 else ''), ''
    return p[-1], p[0], ' '.join(p[1:-1])

def find_alumno(full):
    nombre, ap_pat, ap_mat = split_name(full)
    from sqlalchemy import func
    return Alumno.query.filter(
        func.upper(Alumno.nombre) == nombre.upper(),
        func.upper(Alumno.apellido_paterno) == ap_pat.upper(),
        func.upper(func.coalesce(Alumno.apellido_materno, '')) == (ap_mat or '').upper(),
    ).first()

app = create_app()
with app.app_context():
    rows = []
    for r in csv.DictReader(open('../docs/audits/boletas-grupos.csv', encoding='utf-8'), delimiter=';'):
        if r.get('carrera') not in CODES or not (r.get('sede') or '').isdigit():
            continue
        if len(r.get('alumno') or '') > 100:
            continue
        c = cuatri(r.get('cuatrimestre'))
        if not c: continue
        rows.append((r['carrera'], int(r['sede']), c, r['alumno']))

    # caso PDF: nombre se capturó mal en el CSV, se agrega por nombre conocido
    pdf = Alumno.query.filter_by(nombre='FLORENCIO', apellido_paterno='HERNANDEZ',
                                 apellido_materno='SANTIAGO').first()
    if pdf:
        rows.append(('PED', 1, 6, 'HERNANDEZ SANTIAGO FLORENCIO'))

    buckets = defaultdict(list)
    for carrera, sede, c, alumno in rows:
        buckets[(carrera, sede, c)].append(alumno)

    creados = 0
    integrantes = 0
    report = ['# Grupos creados', '', 'Solo se crearon grupos e integrantes. No se tocaron carreras ni materias.', '']
    for (codigo, sede_id, c), alumnos in sorted(buckets.items()):
        carrera = Carrera.query.filter_by(codigo=codigo).first()
        sede = db.session.get(Sede, sede_id)
        if not carrera or not sede:
            continue
        sede_code = sede.codigo
        nombre = f'{codigo}-{sede_code}-C{c:02d}'
        periodo = f'Cuatrimestre {c:03d}'
        grupo = Grupo.query.filter_by(nombre=nombre, carrera_id=carrera.id,
                                      sede_id=sede.id, periodo=periodo, anio=2026).first()
        if not grupo:
            grupo = Grupo(nombre=nombre, carrera_id=carrera.id, sede_id=sede.id,
                          periodo=periodo, anio=2026, activo=True)
            db.session.add(grupo)
            db.session.flush()
            creados += 1
        agregados = 0
        no_encontrados = []
        for full in dict.fromkeys(alumnos):
            a = find_alumno(full)
            if not a:
                no_encontrados.append(full)
                continue
            if not GrupoIntegrante.query.filter_by(grupo_id=grupo.id, alumno_id=a.id).first():
                db.session.add(GrupoIntegrante(grupo_id=grupo.id, alumno_id=a.id))
                integrantes += 1
                agregados += 1
        report.append(f'- **{nombre}** — {carrera.nombre}, sede {sede_code}, {periodo}: {agregados} integrantes'
                      + (f' | sin match: {", ".join(no_encontrados)}' if no_encontrados else ''))
    db.session.commit()
    report += ['', '## Resumen', f'- Grupos: {creados}', f'- Integrantes: {integrantes}',
               f'- Carreras: {Carrera.query.count()} | Materias: {Materia.query.count()} (sin cambios)',
               f'- Alumnos: {Alumno.query.count()} | Grupos totales: {Grupo.query.count()}']
    open('../docs/audits/grupos-creados.md', 'w', encoding='utf-8').write('\n'.join(report))
    print('STATS', {'grupos_creados': creados, 'integrantes': integrantes,
                   'carreras': Carrera.query.count(), 'materias': Materia.query.count()})
