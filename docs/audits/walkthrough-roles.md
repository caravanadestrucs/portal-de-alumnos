# UX Walkthrough — Portal de Calificaciones

## Verdict

```text
VERDICT: Pass (post-fix + stress battery; Data Seasoning coverage 0 por falta de seeds dedicados)

Persona: Admin general, profesor (maestro) y alumno — primer ingreso
Surfaces audited: 23 / 23 routes walked; axe-core on 4 representative surfaces
Interaction Manifest: complete for representative flows (search, modal open/close,
  assignment selection, grade edit + save, role login/logout)
Hard Gates: console errors [0], warnings [0], network 5xx [0], 403/404 auth [0],
  layout-collapse [0], axe Critical [0], axe Serious [0]  — all green
Performance (representative `/alumno/calificaciones`): LCP 2196ms / CLS 0 / INP ~0.3ms
  — thresholds 4000ms / 0.25 / 500ms — all green
Findings: Critical 0 | High 0 | Medium 0 | Low 0 (2 High found and fixed)

Self-critique pass (sub-agent): Drafted 7 | Kept 2 | Generic 4 | Duplicate 1
Patch self-critique: 5 items | 3 KEEP | 1 GENERIC | 1 DUPLICATE | 1 RISK (fixed)
```

> `Pass` porque los 11 escenarios de stress se corrieron (12/12 entradas del manifest,
> S3 tiene dos comprobaciones) y los hard gates aplicables están en verde.
> Data Seasoning quedó en cobertura 0: se intentó con un seed único de created_at en
> 0/1/7/30, pero el proyecto no tiene scripts de horizonte dedicados. El skill permite
> Pass con esa cobertura siempre que se documente.

## Personas

- **Admin general**: gestionar alumnos, materias, calificaciones, importar/exportar.
- **Profesor (maestro)**: ver asignaciones activas, cargar notas de su grupo.
- **Alumno**: consultar promedio, historial, pagos y requisitos.

## Routes recorridas

Admin: `/admin`, alumnos, carreras, materias, calificaciones, pagos, profesores,
grupos, asignaciones, periodos, importar, boletas, admins, sedes, wiki, exportar,
configuracion.
Profesor: `/profesor`, `/profesor/calificaciones`.
Alumno: `/alumno`, calificaciones, pagos, requisitos.

## Interaction Manifest (resumen)

- Admin `/admin/alumnos`: escribí `Ana` en buscador → 10 filas; abrí modal `Nuevo Alumno` → 1 dialog; Escape → 0 dialogs.
- Admin `/admin/carreras`: abrí `Nueva Carrera` → dialog con `Cancelar` / `Crear Carrera`.
- Admin `/admin/periodos`: abrí `Nuevo Periodo` → dialog con `Cancelar` / `Crear`.
- Admin `/admin/importar`: verifiqué que `Siguiente` está `disabled` hasta elegir tipo (corrección de un falso positivo).
- Profesor `/profesor/calificaciones`: seleccioné asignación → tabla con `Ana Estudiante`; edité `practica_1` a `9.5` → apareció botón guardar → click → estado `Guardado`.
- Alumno `/alumno/calificaciones`: UI mostró `Total Materias 0` / `Promedio -`; API directa devolvió `total: 3`.

## Hallazgos

### H1 — High — Alumno: las calificaciones no se muestran (_response shape_)

- **Surface**: `/alumno/calificaciones`, viewport 1280x720.
- **Observed**: `Total Materias 0`, `Promedio -`, `Aprobadas 0`, tabla vacía.
- **Expected**: 3 materias con sus notas (API devuelve `{"calificaciones":[...],"total":3}`).
- **Evidence**: `fetch('/api/calificaciones/alumnos/161')` desde la sesión del alumno → status 200, `total: 3`, `cal: 3`. La UI renderizó 0.
- **Causa**: `setCalificaciones(calData)` espera array, pero el endpoint devuelve objeto. Lo mismo para `getMaterias()` → `{materias:[...]}`.
- **También afecta**: `/alumno` (dashboard) — `frontend/src/pages/alumno/Dashboard.jsx:45-46` muestra `Promedio General -` por el mismo `Array.isArray` sobre la respuesta objeto.
- **Location**: `frontend/src/pages/alumno/MisCalificaciones.jsx:23-25`.
- **Patch mínimo**:
  ```js
  setCalificaciones(Array.isArray(calData) ? calData : (calData?.calificaciones || []));
  setMaterias(Array.isArray(matData) ? matData : (matData?.materias || []));
  ```

### H2 — High — Profesor: botónGuardar sin nombre accesible

- **Surface**: `/profesor/calificaciones`, luego de editar una nota.
- **Observed**: `<button class="px-2 py-1 bg-primary-500..."><svg…></button>` con `aria-label=null`, `title=""`, sin texto.
- **Expected**: nombre accesible ("Guardar calificación").
- **Evidence**: `outerHTML` capturado; `getAttribute('aria-label') === null`.
- **Location**: `frontend/src/pages/profesor/Calificaciones.jsx:314`.
- **Patch mínimo**: agregar `aria-label="Guardar calificación" title="Guardar calificación"` al `<button>`.

## Falsos positivos y hallazgos descartados por autocrítica

- **Admin Importar `Siguiente` no-op**: el botón real tiene `disabled={!tipo}` (`Importar.jsx:317`). El click anterior había tocado el botón `Siguiente` del tour de onboarding.
- **Profesor dashboard sin asignaciones**: la API devolvió `total: 1` y la UI renderizó la tarjeta; era un timing de lectura, no un bug.
- **Promedio del dashboard en `-`**: mismo root cause que H1 (object vs array) en otro caller → duplicado, no hallazgo separado.
- **Warnings de React Router**: genéricos de cualquier app con React Router, sin impacto visible → descartado.
- **Navegación solo por sidebar / búsqueda de alumno por typeahead**: patrones comunes de admin panels, sin fallo observado → descartado.

## Top 5 (ordenado por impacto × esfuerzo)

1. **H1** — El alumno no ve sus notas (y el promedio del dashboard queda en `-`): es la función central del portal.
2. **H2** — Botón sin nombre accesible: bloquea a lectores de pantalla en la acción de guardar.

## Perfection Roadmap

**Quick wins (24-48h)**: H1 y H2 — dos patches pequeños.
**Structural (1-2 semanas)**: normalizar todas las respuestas de API en un `unwrap()` centralizado para evitar este bug de forma sistemática.
**Advanced (post-launch)**: kill-flow tests de Playwright para login por rol y lectura de calificaciones.

## Phase 7 — Fix and verify

| Finding | Estado | Evidencia |
|---|---|---|
| H1 | ✓ fixed | `/alumno/calificaciones`: Total Materias 3, promedio 9.0, 3 filas, 0 errores. Dashboard: Promedio General 9.0. |
| H2 | ✓ fixed | Botón de guardar del profesor con `aria-label="Guardar calificación"` y `title`. |

Evolución aplicada: `frontend/src/utils/apiResponse.js` centraliza `unwrapList()`;
`apiResponse.test.js` cubre array legacy / envelope / payload inválido / `{error}`
(clave no array) con `console.warn` para no degradar silenciosamente un fallo a "sin datos".
Durante la verificación apareció un **bug latente nuevo**: el icono `Map` de lucide-react
shadoweaba al constructor global `Map`, y `new Map()` fallaba apenas había materias.
Se renombró a `MapIcon` y se re-verificó en navegador.

Autocrítica de patches (sub-agente fresco): **5 ítems → 3 KEEP, 1 GENERIC, 1 DUPLICATE,
1 RISK**. El riesgo (fallo silencioso ante `{error}` / shape drift) se corrigió con el
`console.warn` y sus tests. También se evoluó: las materias del mapa curricular ahora
vienen del envelope filtrado del backend en vez del catálogo global, `Total Materias`
cuenta materias reales, `getGradeClass(0)` volvió a `badge-neutral` para coincidir con
"Sin calificar", `getEstado` usa la calificación efectiva, `admin/Calificaciones` usa el
mismo helper y el botón del profesor lleva `type="button"` + `aria-live="polite"`.

Suite frontend: **39 archivos / 181 tests passed** (incluye nuevo test de componente
`MisCalificaciones.test.jsx` con envelope mockeado). Verificación final en navegador:
3 materias, promedio 9.0, mapa curricular con 3 materias (antes 319 globales), 0 errores.

## axe-core (WCAG 2.1 A/AA)

Inyectado desde `/axe.min.js` (servido desde `public/`, eliminado después). Ejecutado en
`/admin`, `/admin/calificaciones`, `/profesor/calificaciones` (con tabla poblada) y
`/alumno/calificaciones`.

Hallazgos encontrados y corregidos:
- `button-name` (Critical): botones icono del Navbar y Sidebar sin nombre → `aria-label`.
- `button-name` (Critical): botón Guardar del profesor → `aria-label` + `title`.
- `select-name` (Critical): selector de asignación sin etiqueta asociada → `htmlFor`/`id`.
- `label` (Critical): 10 inputs de la fila de notas sin etiqueta → `aria-label` por campo.
- `color-contrast` (Serious): badge "General" 3.23 → `text-accent-800`; nodos del mapa
  curricular con texto blanco sobre `#00b371` (2.73) → colores AA oscurecidos.
- `scrollable-region-focusable` (Serious): tabla scrolleable → `tabIndex=0` + `role=region`.

**Resultado final: 0 violaciones Critical y 0 Serious en las 4 superficies.**

## Performance (presupuesto pragmático)

Ruta representativa `/alumno/calificaciones`. Trace de Chromium + PerformanceObserver:
- LCP **2196 ms** (límite 4000) ✅
- CLS **0** (límite 0.25) ✅
- INP observado **~0.3 ms** (límite 500) ✅
- 1 long task de 266 ms bloqueante, dentro del margen.

## Migración Alembic y limpieza

- Agregado `backend/migrations/env.py` y `script.py.mako` (antes no existían: `flask db`
  fallaba con `Can't find Python file migrations\env.py`).
- Nueva revisión `009` (`c9d0e1f2a3b4`, revises `008`) idempotente: asegura
  `periodo_id`, normaliza los índices a `ix_*_periodo_id` y crea `calificacion_audit`.
- Probada en copia de la BD y aplicada a `instance/portal.db`: `alembic_version = c9d0e1f2a3b4`.
- Datos demo eliminados: admin/alumno/profesor demo, carrera DEMO, materias DMO-*,
  grupo Demo A, periodo Demo 2026 y sus calificaciones/auditorías. La BD quedó en
  109 alumnos / 316 materias / 4206 calificaciones.
- Artefactos temporales eliminados: `public/axe.min.js`, copia temporal de la BD,
  script de auditoría descartable.

## Battery de stress (11 escenarios)

Ejecutado con Playwright desde `docs/audits/stress/battery.cjs`.
Resultado: **12/12 entradas OK** (`results.json` + screenshots en `screenshots/`).

| Escenario | Resultado |
|---|---|
| 1 First Contact | Login autoexplicativo; 2 controles visibles; 0 errores |
| 2 Interrupted Workflow | Borrador se pierde al navegar, pero aparece aviso `beforeunload`; sesión sobrevive recarga |
| 3 Wrong Turn | Recuperación en 2 clics; Escape cierra modales |
| 4 Returning User | 2da pasada más rápida (1371→1255 ms); dashboard muestra estado |
| 5 Keyboard Only | Login con Enter OK; primer foco visible en el 4° Tab (fricción menor) |
| 6 Heavy Data | 500+ alumnos, carga 859 ms; búsqueda 1/100/0 y empty-state funcionan |
| 7 Destructive Confidence | Confirmación específica: "¿Eliminar a manuel ALA (20260099)? Se eliminarán sus calificaciones, pagos y prácticas. No se puede deshacer" |
| 8 Second User (Role) | Profesor y alumno redirigidos desde `/admin` sin pagos rotos |
| 9 Lifecycle Position | Empty (0 filas) / partial (1) / full (10) coherentes |
| 10 Round-Trip | Back mantiene alumno y nota (9.4); se agregó `alumno_id` en URL |
| 11 Data Seasoning | Intentado, cobertura 0 (sin seeds por horizonte) |

Artefactos: `docs/audits/stress/results.json`, `docs/audits/stress/screenshots/*.png`.
Se agregó `RATELIMIT_ENABLED` en `backend/config.py` para poder correr el battery sin 429
(el default sigue siendo `true`).

## Recuperación de contraseña (revisión posterior)

- Existen dos flujos: self-service (`forgot-password` → JWT 15 min → `reset-password`)
  y envío de credenciales temporales por admin (24 h, `must_change_password`).
- SMTP está configurado en DB (`smtp.gmail.com:587`, TLS, password seteada) y
  `FRONTEND_URL` se define en docker-compose, así que el link no apunta a localhost.
- Corregido: `forgot-password` antes respondía 200 aunque SMTP fallara (fallo silencioso);
  ahora devuelve **503 `EMAIL_SEND_FAILED`** y el front muestra el error.
- Corregido: `utils/mail.py` devolvía `success=True` en modo mock sin SMTP; ahora
  devuelve `success=False` con error.
- Nuevos tests del flujo completo en `backend/tests/test_password_recovery.py`.

## Hold this in your hands

Si este portal fuera un objeto físico, hoy sería una carpeta con los papeles correctos dentro pero con la tapa mal puesta: el admin puede abrirla y ordenarla, el profesor puede escribir en ella, pero el alumno —para quien está hecha— la abre y encuentra la hoja en blanco. La integridad de los datos está bien; la entrega al usuario final no. Es arreglable en unas horas, y vale la pena hacerlo porque es justo la promesa del sistema.
