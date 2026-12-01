"""Aplica SOLO email y password a alumnos existentes. No crea ni modifica nada más."""
import os, csv, re, unicodedata
from collections import defaultdict
os.environ['USE_SQLITE'] = 'true'
from app import create_app
from models import db, Alumno, Carrera, Materia, Grupo

CSV = '../boletas/Formulario_sin_titulo_normalizado.csv'
REPORT = '../docs/audits/credenciales-aplicadas.md'

def norm(s):
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', s).strip().upper()

def parse_ts(s):
    m = re.match(r'(\d{4})/(\d{2})/(\d{2})\s+(\d{1,2}):(\d{2}):(\d{2})\s+([ap])\.m\.', s or '')
    if not m: return 0
    y, mo, d, h, mi, se, ap = m.groups()
    h = int(h) % 12 + (12 if ap.lower() == 'p' else 0)
    import datetime
    return datetime.datetime(int(y), int(mo), int(d), h, int(mi), int(se)).timestamp()

app = create_app()
with app.app_context():
    antes = (Alumno.query.count(), Carrera.query.count(), Materia.query.count(), Grupo.query.count())
    alumnos = Alumno.query.all()
    def name_key(*partes):
        # El orden de apellidos/nombre puede variar entre boleta y formulario:
        # se comparan las palabras sin importar el orden ni repeticiones.
        return frozenset(norm(' '.join(partes)).split())

    por_nombre = {}
    for a in alumnos:
        key = name_key(a.nombre, a.apellido_paterno, a.apellido_materno)
        por_nombre.setdefault(key, []).append(a)
    por_control = {}
    for a in alumnos:
        c = re.sub(r'\D', '', a.numero_control or '')
        if c:
            por_control.setdefault(c, []).append(a)

    rows = list(csv.DictReader(open(CSV, encoding='utf-8')))
    # si un mismo alumno aparece en varias filas, gana la más reciente
    mejores = {}
    for r in rows:
        key = name_key(r['Nombres'], r['Apellido paterno'], r['Apellido materno'])
        if key not in mejores or parse_ts(r['Marca temporal']) > parse_ts(mejores[key]['Marca temporal']):
            mejores[key] = r

    actualizados = 0
    fuzzy_aplicados = []
    sin_match = []
    emails_en_uso = []
    multi_match = []
    report = ['# Credenciales aplicadas', '', 'Solo se actualizaron **correo** y **contraseña** de alumnos existentes.', '']

    for key, r in mejores.items():
        candidatos = por_nombre.get(key, [])
        control = re.sub(r'\D', '', r['Numero de control'] or '')
        if len(candidatos) != 1 and control in por_control and len(por_control[control]) == 1:
            candidatos = por_control[control]
        match_fuzzy = False
        if len(candidatos) != 1:
            from difflib import SequenceMatcher
            target = ' '.join(sorted(key))
            scored = sorted(((SequenceMatcher(None, target, ' '.join(sorted(k))).ratio(), k, v)
                             for k, v in por_nombre.items()), key=lambda x: -x[0])
            if scored and scored[0][0] >= 0.88 and (
                    len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.05):
                candidatos = scored[0][2]
                match_fuzzy = True
            if len(candidatos) != 1:
                if candidatos:
                    multi_match.append(' '.join(sorted(key)))
                else:
                    sin_match.append(' '.join(sorted(key)))
                continue
        alumno = candidatos[0]
        correo = (r['Correo'] or '').strip().lower()
        password = (r['Contrasena'] or '').strip()
        if not correo or not password:
            continue
        otro = Alumno.query.filter(Alumno.email == correo, Alumno.id != alumno.id).first()
        if otro:
            emails_en_uso.append(f'{correo} -> alumno {alumno.id} (ya lo usa {otro.id})')
            continue
        alumno.email = correo
        alumno.set_password(password)
        actualizados += 1
        if match_fuzzy:
            fuzzy_aplicados.append(f'{" ".join(sorted(key))} -> id {alumno.id}')
        report.append(f'- id {alumno.id} — {" ".join(sorted(key))}: correo y contraseña actualizados'
                      + (' (match fuzzy)' if match_fuzzy else ''))

    db.session.commit()
    despues = (Alumno.query.count(), Carrera.query.count(), Materia.query.count(), Grupo.query.count())
    report += ['', '## Resumen',
               f'- Filas del formulario: {len(rows)} | alumnos únicos: {len(mejores)}',
               f'- Actualizados: {actualizados} (fuzzy: {len(fuzzy_aplicados)})',
               f'- Sin coincidencia: {len(sin_match)}',
               f'- Coincidencia múltiple (omitido): {len(multi_match)}',
               f'- Correo ya en uso por otro alumno (omitido): {len(emails_en_uso)}',
               f'- Antes: alumnos/carreras/materias/grupos = {antes}',
               f'- Después: alumnos/carreras/materias/grupos = {despues}']
    if fuzzy_aplicados:
        report += ['', '## Match fuzzy aplicado', ''] + [f'- {x}' for x in fuzzy_aplicados]
    if sin_match:
        report += ['', '## Sin coincidencia', ''] + [f'- {x}' for x in sin_match]
    if multi_match:
        report += ['', '## Múltiple coincidencia', ''] + [f'- {x}' for x in multi_match]
    if emails_en_uso:
        report += ['', '## Correo en uso', ''] + [f'- {x}' for x in emails_en_uso]
    open(REPORT, 'w', encoding='utf-8').write('\n'.join(report))
    print({'actualizados': actualizados, 'sin_match': len(sin_match),
           'multi': len(multi_match), 'email_en_uso': len(emails_en_uso),
           'antes': antes, 'despues': despues})
