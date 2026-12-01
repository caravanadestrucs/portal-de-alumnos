"""Importa todas las boletas. NUNCA crea carreras ni materias."""
import os, re, sys, unicodedata
from pathlib import Path
from difflib import SequenceMatcher
import docx
import fitz

os.environ['USE_SQLITE'] = 'true'
from app import create_app
from models import db, Alumno, Carrera, Materia, Calificacion

BASE = Path('..') / 'boletas'
REPORT = Path('..') / 'docs/audits/import-boletas.md'
GRUPOS_CSV = Path('..') / 'docs/audits/boletas-grupos.csv'
UNMATCHED = []
DO_REPORT = '--write' in sys.argv
LIMIT = None
if '--limit' in sys.argv:
    LIMIT = int(sys.argv[sys.argv.index('--limit') + 1])

CARRERA_MAP = [
    ('sistemas', 'ISC'), ('enfermer', 'ENF'), ('contadur', 'CON'),
    ('derecho', 'DER'), ('pedagog', 'PED'), ('deporte', 'DEP'),
    ('psicolog', 'PSI'),
]

def norm(s):
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r'[^a-z0-9 ]', ' ', s.lower())
    return re.sub(r'\s+', ' ', s).strip()

def norm_with_map(s):
    """Normaliza respetando espacios simple y devuelve (texto, posiciones originales)."""
    out, pos = [], []
    prev_space = False
    for i, ch in enumerate(s):
        c = unicodedata.normalize('NFKD', ch)
        c = ''.join(x for x in c if not unicodedata.combining(x)).lower()
        if not re.match(r'[a-z0-9]', c):
            c = ' '
        if c == ' ' and prev_space:
            continue
        out.append(c); pos.append(i)
        prev_space = c == ' '
    return ''.join(out).strip(), pos

def get_carrera(text, folder):
    t = norm(text) + ' ' + norm(folder)
    for key, code in CARRERA_MAP:
        if key in t:
            return code
    return None

def get_sede(text):
    t = norm(text)
    if 'huautla' in t:
        return 2
    if 'teotitlan' in t:
        return 1
    return 1

def parse_header(cells):
    text = ' | '.join(cells)
    def field(label):
        m = re.search(r'(?:' + label + r')\s*:?\s*([^|]+)', text, re.I)
        return m.group(1).strip() if m else ''
    return {
        'matricula': field('MATRICULA|MATRÍCULA'),
        'nombre': field('NOMBRE'),
        'carrera_texto': field('CARRERA'),
        'unidad': field('UNIDAD'),
        'cuatrimestre': field('CUATRIMESTRE'),
    }

CATALOG = {}

def catalog_names(carrera_code):
    if not carrera_code:
        return []
    if carrera_code not in CATALOG:
        rows = Materia.query.filter_by(carrera_id=Carrera.query.filter_by(codigo=carrera_code).first().id).all()
        entries = []
        for m in rows:
            base = norm(m.nombre)
            entries.append((base, m.id, m.codigo, m.nombre))
            # variante sin numeral romano final
            v = re.sub(r'\s+(i|ii|iii|iv|v)$', '', base)
            if v != base:
                entries.append((v, m.id, m.codigo, m.nombre))
        CATALOG[carrera_code] = sorted(set(entries), key=lambda x: -len(x[0]))
    return CATALOG[carrera_code]

def match_materia(name, carrera_code):
    entries = catalog_names(carrera_code)
    nn = norm(name)
    if not nn:
        return None, None, None
    exact = [e for e in entries if e[0] == nn]
    if exact:
        return exact[0][1], exact[0][2], exact[0][3]
    best = max(((SequenceMatcher(None, nn, e[0]).ratio(), e) for e in entries), key=lambda x: x[0])
    return best[1][1], best[1][2], best[1][3]

def split_collapsed(cells, carrera_code):
    periodos = cells[1].split()
    notas = cells[3].split()
    raw = cells[2]
    nn, posmap = norm_with_map(raw)
    spans = []
    used = [False] * len(nn)
    for key, mid, cod, nombre in catalog_names(carrera_code):
        start = 0
        while True:
            i = nn.find(key, start)
            if i < 0:
                break
            j = i + len(key)
            if not any(used[i:j]):
                for k in range(i, j): used[k] = True
                spans.append((i, j, mid, cod, nombre))
                start = j
            else:
                start = i + 1
    spans.sort()
    nombres = [raw[posmap[i]:posmap[j-1]+1].strip() for i, j, *_ in spans]
    items = []
    for idx, (i, j, mid, cod, nombre) in enumerate(spans):
        p = periodos[idx] if idx < len(periodos) else '000'
        nota = notas[idx] if idx < len(notas) else None
        if nota is None or not str(nota).isdigit():
            continue
        items.append((p, nombre, int(nota), mid, cod))
    return items, len(periodos), len(notas), len(spans)

def parse_docx(path, carrera_hint):
    d = docx.Document(path)
    tables = [[[c.text.strip().replace('\n', ' ') for c in r.cells] for r in t.rows] for t in d.tables]
    alumnos = []
    i = 0
    while i < len(tables):
        t = tables[i]
        if not t or 'MATRICULA' not in t[0][0].upper() and 'MATRÍCULA' not in t[0][0].upper():
            i += 1
            continue
        header = parse_header(sum(t, []))
        i += 1
        if i >= len(tables):
            break
        grades = tables[i]
        i += 1
        rows = []
        for r in grades[2:]:
            if len(r) < 4:
                continue
            if r[1].strip().isdigit() and r[3].strip().isdigit():
                mid, cod, nombre = match_materia(r[2], carrera_hint)
                if mid:
                    rows.append((r[1].strip(), nombre, int(r[3].strip()), mid, cod))
                else:
                    UNMATCHED.append(r[2])
            elif len(r[1].split()) > 1:
                items, np, ng, ns = split_collapsed(r, carrera_hint)
                rows.extend(items)
        alumnos.append((header, rows))
    return alumnos

def parse_pdf(path, carrera_hint):
    doc = fitz.open(path)
    text = '\n'.join(p.get_text() for p in doc)
    header = parse_header([text])
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    rows = []
    for i, line in enumerate(lines):
        if re.fullmatch(r'\d{3}', line) and i + 2 < len(lines) and re.fullmatch(r'\d{1,2}', lines[i+2]):
            mid, cod, nombre = match_materia(lines[i+1], carrera_hint)
            if mid:
                rows.append((line, nombre, int(lines[i+2]), mid, cod))
    return [(header, rows)]

def split_name(full):
    parts = full.split()
    if len(parts) < 3:
        return parts[0] if parts else '', parts[1] if len(parts) > 1 else '', ''
    return parts[-1], parts[0], ' '.join(parts[1:-1])

def main():
    app = create_app()
    with app.app_context():
        global CATALOG
        files = sorted(BASE.rglob('*'))
        files = [f for f in files if f.is_file() and f.suffix.lower() in ('.docx', '.pdf')
                 and not f.name.startswith('~$')]
        if LIMIT:
            files = files[:LIMIT]
        report = ['# Importación de boletas', '', 'Regla: **no se crean ni modifican carreras ni materias**. Solo se buscan coincidencias en el catálogo existente.', '']
        groups = ['archivo;alumno;carrera;sede;cuatrimestre;activo']
        stats = {'archivos': 0, 'alumnos': 0, 'nuevos': 0, 'existentes': 0, 'calificaciones': 0, 'sin_match': 0}
        for path in files:
            carrera_hint = get_carrera(str(path.relative_to(BASE)), '')
            try:
                items = parse_pdf(path, carrera_hint) if path.suffix.lower() == '.pdf' else parse_docx(path, carrera_hint)
            except Exception as e:
                import traceback
                report.append(f'## ERROR {path.name}: {e}\n```\n{traceback.format_exc()}\n```')
                continue
            stats['archivos'] += 1
            report.append(f'## `{path.relative_to(BASE)}`')
            um_start = len(UNMATCHED)
            for header, rows in items:
                stats['alumnos'] += 1
                carrera_code = get_carrera(header['carrera_texto'], str(path.relative_to(BASE)))
                if not carrera_code or carrera_code != carrera_hint:
                    carrera_code = carrera_hint or carrera_code
                if not carrera_code:
                    report.append(f'- OMITIDO sin carrera: {header["nombre"]}')
                    continue
                if carrera_code not in [c.codigo for c in Carrera.query.all()]:
                    report.append(f'- OMITIDO carrera inexistente {carrera_code}: {header["nombre"]}')
                    continue
                carrera = Carrera.query.filter_by(codigo=carrera_code).first()
                matricula = header['matricula'] or f'BOLETA-{stats["alumnos"]:03d}'
                nombre, ap_pat, ap_mat = split_name(header['nombre'])
                activo = 'baja' not in str(path).lower()
                existe = Alumno.query.filter_by(numero_control=matricula).first()
                if not existe:
                    existe = Alumno.query.filter_by(
                        nombre=nombre or 'SinNombre', apellido_paterno=ap_pat or 'SinApellido',
                        apellido_materno=ap_mat or None).first()
                if existe:
                    stats['existentes'] += 1
                    report.append(f'- YA EXISTE `{matricula}` — {header["nombre"]} (id {existe.id})')
                    groups.append(';'.join([str(path.relative_to(BASE)), header['nombre'], carrera_code,
                                            str(get_sede(header['unidad'])), header['cuatrimestre'], str(activo)]))
                    continue
                slug = norm(f'{nombre} {ap_pat}').replace(' ', '.')
                email = f'{slug}@alumnos.felipevillanueva.edu.mx'
                idx = 1
                while Alumno.query.filter_by(email=email).first():
                    email = f'{slug}{idx}@alumnos.felipevillanueva.edu.mx'
                    idx += 1
                alumno = Alumno(
                    numero_control=matricula, nombre=nombre or 'SinNombre',
                    apellido_paterno=ap_pat or 'SinApellido', apellido_materno=ap_mat or None,
                    email=email, carrera_id=carrera.id, sede_id=get_sede(header['unidad']), activo=activo,
                )
                alumno.set_password('demo123')
                db.session.add(alumno)
                db.session.flush()
                for periodo, materia_nombre, nota, mid, cod in rows:
                    existe_cal = Calificacion.query.filter_by(
                        alumno_id=alumno.id, materia_id=mid,
                        periodo=f'Cuatrimestre {periodo}', anio=2026).first()
                    if existe_cal:
                        existe_cal.calificacion_final = nota
                    else:
                        db.session.add(Calificacion(
                            alumno_id=alumno.id, materia_id=mid,
                            periodo=f'Cuatrimestre {periodo}', anio=2026,
                            calificacion_final=nota))
                stats['nuevos'] += 1
                stats['calificaciones'] += len(rows)
                promedio = round(sum(r[2] for r in rows) / len(rows), 2) if rows else 0
                report.append(f'- NUEVO id={alumno.id} `{matricula}` {header["nombre"]} → {carrera_code}, {len(rows)} materias, promedio {promedio}' + ('' if activo else ' **[BAJA]**'))
                groups.append(';'.join([str(path.relative_to(BASE)), header['nombre'], carrera_code,
                                        str(get_sede(header['unidad'])), header['cuatrimestre'], str(activo)]))
            nuevos_sin_match = UNMATCHED[um_start:]
            if nuevos_sin_match:
                stats['sin_match'] += len(nuevos_sin_match)
                report.append(f'- SIN COINCIDENCIA ({len(nuevos_sin_match)}): ' + ', '.join(dict.fromkeys(nuevos_sin_match)))
            report.append('')
        db.session.commit()
        report.append('## Resumen')
        report.append(f"- Archivos: {stats['archivos']}")
        report.append(f"- Alumnos encontrados: {stats['alumnos']}")
        report.append(f"- Nuevos: {stats['nuevos']} | Ya existentes: {stats['existentes']}")
        report.append(f"- Calificaciones cargadas: {stats['calificaciones']}")
        report.append(f"- Carreras: {Carrera.query.count()} | Materias: {Materia.query.count()} (sin cambios)")
        report.append(f"- Asignaturas sin coincidencia: {stats['sin_match']}")
        if DO_REPORT:
            REPORT.parent.mkdir(parents=True, exist_ok=True)
            REPORT.write_text('\n'.join(report), encoding='utf-8')
            GRUPOS_CSV.write_text('\n'.join(groups), encoding='utf-8')
            print('reporte:', REPORT, '| grupos:', GRUPOS_CSV)
        print('STATS', stats)
        print('CARRERAS', Carrera.query.count(), 'MATERIAS', Materia.query.count(), 'ALUMNOS', Alumno.query.count())

if __name__ == '__main__':
    main()
