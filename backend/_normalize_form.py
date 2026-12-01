"""Normaliza el formulario: sin duplicados, texto consistente. NO carga nada a la BD."""
import csv, io, re, unicodedata
from pathlib import Path

SRC = Path('../boletas/Formulario sin título.csv')
OUT = Path('../boletas/Formulario_sin_titulo_normalizado.csv')

def strip_accents(s):
    s = unicodedata.normalize('NFKD', s or '')
    return ''.join(c for c in s if not unicodedata.combining(c))

def norm_text(s):
    return re.sub(r'\s+', ' ', strip_accents(s or '').strip()).upper()

def norm_email(s):
    e = (s or '').strip().lower()
    if '@' in e:
        local, domain = e.split('@', 1)
        # quitar "0" final accidental en el local (xochitl0@ -> xochitl@)
        local = re.sub(r'0+$', '', local)
        e = f'{local}@{domain}'
    return e

def parse_ts(s):
    m = re.match(r'(\d{4})/(\d{2})/(\d{2})\s+(\d{1,2}):(\d{2}):(\d{2})\s+([ap])\.m\.', s or '')
    if not m:
        return 0
    y, mo, d, h, mi, se, ap = m.groups()
    h = int(h) % 12
    if ap.lower() == 'p':
        h += 12
    import datetime
    return datetime.datetime(int(y), int(mo), int(d), h, int(mi), int(se)).timestamp()

def norm_control(s):
    d = re.sub(r'\D', '', s or '')
    return '' if d in ('', '0') else d

CARRERA_CODES = [
    ('sistemas', 'ISC', 'Ingeniería en Sistemas Computacionales'),
    ('enfermer', 'ENF', 'Licenciatura en Enfermería'),
    ('contadur', 'CON', 'Licenciatura en Contaduría'),
    ('contabilidad', 'CON', 'Licenciatura en Contaduría'),
    ('derecho', 'DER', 'Licenciatura en Derecho'),
    ('pedagog', 'PED', 'Licenciatura en Pedagogía'),
    ('deporte', 'DEP', 'Licenciatura en Ciencias del Deporte'),
    ('psicolog', 'PSI', 'Licenciatura en Psicología'),
]

def norm_carrera(s):
    t = strip_accents(s or '').lower()
    for key, code, nombre in CARRERA_CODES:
        if key in t:
            return code, nombre
    return '', ''

text = SRC.read_bytes().decode('utf-8-sig')
raw = list(csv.DictReader(io.StringIO(text)))

normalized = []
for r in raw:
    ap_pat = norm_text(r['Apellido paterno '])
    ap_mat = norm_text(r['Apellido materno'])
    nombres = norm_text(r['Nombres'])
    correo = norm_email(r['Correo '])
    control = norm_control(r['Número de control'])
    password = (r['Contraseña (anotela y guardela)'] or '').strip()
    code, carrera = norm_carrera(r['Carrera'])
    normalized.append({
        'timestamp': (r['Marca temporal'] or '').strip(),
        'ap_pat': ap_pat, 'ap_mat': ap_mat, 'nombres': nombres,
        'correo': correo, 'control': control, 'password': password,
        'carrera_codigo': code, 'carrera': carrera,
    })

# dedupe: email normalizado, o nombre completo si no hay email
by_key = {}
for r in normalized:
    key = r['correo'] or (r['nombres'] + ' ' + r['ap_pat'] + ' ' + r['ap_mat'])
    if key not in by_key:
        by_key[key] = r
        continue
    actual = by_key[key]
    # conservar la respuesta MÁS RECIENTE (la password final que el alumno quiere usar)
    def score(x):
        return (parse_ts(x['timestamp']), bool(x['control']))
    if score(r) > score(actual):
        by_key[key] = r

final = sorted(by_key.values(), key=lambda r: (r['carrera_codigo'], r['ap_pat'], r['ap_mat'], r['nombres']))

conflictos = 0
for key, group in __import__('collections').defaultdict(list).items():
    pass
# contar passwords distintos por mismo email (sin mostrarlos)
from collections import defaultdict
pw = defaultdict(set)
for r in normalized:
    pw[r['correo'] or (r['nombres'] + ' ' + r['ap_pat'] + ' ' + r['ap_mat'])].add(r['password'])
conflictos = sum(1 for v in pw.values() if len(v) > 1)

headers = ['Marca temporal','Apellido paterno','Apellido materno','Nombres','Correo',
           'Numero de control','Contrasena','Carrera codigo','Carrera']
with OUT.open('w', encoding='utf-8', newline='') as f:
    w = csv.writer(f)
    w.writerow(headers)
    for r in final:
        w.writerow([r['timestamp'], r['ap_pat'], r['ap_mat'], r['nombres'], r['correo'],
                    r['control'], r['password'], r['carrera_codigo'], r['carrera']])

print({
    'filas_originales': len(raw),
    'filas_normalizadas': len(final),
    'duplicados_eliminados': len(raw) - len(final),
    'passwords_en_conflicto_mismo_email': conflictos,
    'sin_correo': sum(1 for r in final if not r['correo']),
    'sin_control': sum(1 for r in final if not r['control']),
    'sin_carrera': sum(1 for r in final if not r['carrera_codigo']),
    'salida': str(OUT),
})
