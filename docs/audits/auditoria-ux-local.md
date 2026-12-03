# Auditoría UX / operabilidad — BD local limpia

Fecha: 2026-12-01
Entorno: `backend/app.py` con `DATABASE_URL=sqlite:///.../clean_test.db`, `RATELIMIT_ENABLED=false`;
frontend `vite.local.config.js` en `http://127.0.0.1:3000`.
Persona: administrador del portal que da de alta alumnos, captura calificaciones y descarga reportes.
Lente adicional: usuario que entra por primera vez a una instalación nueva.

## Resultado

**Auditoría inicial: FAIL** — 3 hallazgos High, 6 Medium, 2 Low. Sin errores de consola ni
violaciones axe-core en las 17 rutas evaluadas (desktop 1440×900).

**Post-corrección: PASS (condicionado)** — los 11 hallazgos fueron corregidos y re-verificados
con una BD SQLite limpia nueva y Playwright 375×812. Ver el detalle al final.

## Cobertura

| Ítem | Resultado |
|---|---|
| Rutas recorridas | 17/17 |
| axe-core (WCAG 2.1 A/AA) | 0 violaciones Critical / Serious en todas |
| Consola (desktop) | 0 errores, 0 warnings |
| HTTP 5xx | 0 |
| Login correcto / incorrecto | OK / "Credenciales inválidas" |
| Alta de profesor | POST 201, lista se actualiza |
| Alta de carrera | OK, lista se actualiza |
| Descarga SQL | OK (`portal_fv_backup_*.sql`) |
| Búsqueda de alumno en Calificaciones | OK |
| Overflow horizontal 375px (inicial) | 17/17 rutas (+25px), 2 rutas severas |

Evidencia inicial: capturas en `%TEMP%/opencode/uxshots/` (`desktop__*.png`, `mobile__*.png`, `report.json`).

## Hallazgos

### H-01 — BD limpia no siembra sedes: imposible dar de alta alumnos
- **Superficie:** instalación nueva, `/admin/alumnos`.
- **Reproducir:** 1) BD vacía, iniciar app; 2) `GET /api/sedes` → `{"sedes":[],"total":0}`;
  3) crear alumno con `sede_id=1` → `404 {"error":"Sede not found"}`.
- **Observado:** `app.py` crea tablas y el admin, pero no sembraba TEO/HUA.
- **Esperado:** TEO y HUA existan en una instalación nueva.
- **Ubicación:** `backend/app.py:248-263`.
- **Parche aplicado:** seed idempotente inline en el bootstrap (no se llama a `seed_sedes()`
  porque esa función invoca `create_app()` y generaría recursión).

### H-02 — Alta de alumno no refresca la tabla
- **Superficie:** `/admin/alumnos`, 1440×900.
- **Reproducir:** 1) Nuevo Alumno; 2) completar y enviar; 3) observar la tabla.
- **Observado:** `POST /api/alumnos` → 201, el API devuelve 1 alumno, pero la UI seguía
  mostrando "No hay alumnos registrados" hasta cambiar de filtro/página.
- **Ubicación:** `frontend/src/pages/admin/Alumnos.jsx:305-308`.
- **Parche aplicado:** `await fetchAlumnos()` después de `createAlumno`.

### H-03 — Layout roto en móvil (375px)
- **Superficie:** todas las rutas; severo en `/admin/boletas` y `/admin/configuracion`.
- **Observado inicial:** overflow +25px en todas por el selector del header (x=400);
  Boletas +108px (tabla de 530px, botón cortado en x=483); Configuración +208px
  (input y botón fuera de la tarjeta en x=583); "Guardar configuración" partido en dos líneas.
- **Parche aplicado:** `min-w-0 flex-wrap` en header, `overflow-x-auto` en tabla de Boletas,
  acciones apiladas en Configuración (`flex-col sm:flex-row`), botones `whitespace-nowrap`.

### M-01 — Etiquetas con doble asterisco
- 6 campos: Profesor/Grupo/Período (Asignaciones), Carrera/Sede (Grupos), Sede (Profesores).
- Causa: `label="X *"` más `required` (el componente `Select` ya agrega `*`).

### M-02 — Modales sin `role="dialog"`
- Formularios inline de Profesores/Grupos/Asignaciones sin `role`/`aria-modal`.

### M-03 — Botones sin nombre accesible
- `/admin/alumnos` y `/admin/configuracion`: botones de icono sin `aria-label`.

### M-04 — Input sin etiqueta en `/admin/boletas`
- Buscador de alumno sin label ni `aria-label`.

### M-05 — Detalles de implementación visibles en la UI
- Notas tipo "backend stub /config/calendario" y "usa downloadExcel(filtros)".

### M-06 — Desplegable de Calificaciones queda abierto
- Tras seleccionar alumno aparecía el detalle y "No se encontraron alumnos" a la vez.

### L-01 / L-02 — Recorte decorativo en Exportar y badge "General" críptico.

## Verificación post-corrección

BD SQLite limpia nueva (`clean_verify.db`) + Playwright 375×812 y 1440×900.

| Hallazgo | Resultado | Evidencia |
|---|---|---|
| H-01 sedes en BD limpia | FIXED | `GET /api/sedes` → `['HUA','TEO']`; `POST /api/alumnos` → 201 |
| H-02 refresh de alumnos | FIXED | alta visible en la tabla sin recargar |
| H-03 overflow móvil | FIXED | 0px en las 17 rutas (antes +25 / +108 / +208) |
| M-01 doble asterisco | FIXED | 0 ocurrencias en los 3 modales revisados |
| M-02 modales sin rol | FIXED | `role="dialog"` + `aria-modal` en los 3 modales |
| M-03 botones sin nombre | FIXED | `aria-label` agregado |
| M-04 buscador sin label | FIXED | `aria-label` agregado en Boletas |
| M-05 textos dev en UI | FIXED | 0 ocurrencias |
| M-06 desplegable Calificaciones | FIXED | se cierra al seleccionar alumno |
| L-01 / L-02 | FIXED | sin recortes; badge con texto accesible |
| Consola / red | OK | 0 errores, 0 warnings en la re-verificación |

Validación adicional: `npm run build` OK (7,70 s) y `npx vitest run` 181/181 tests.
Capturas finales: `%TEMP%/opencode/uxverify/`.

**Condición:** el alcance fue el entorno local limpio; estos cambios aún no están desplegados al sitio en la nube.

## Segunda pasada — bugs de interacción (misma sesión)

Nuevos hallazgos confirmados con Playwright sobre la BD limpia:

| ID | Bug | Causa | Estado |
|---|---|---|---|
| H-04 | Editar alumno siempre daba 400 | El PUT del frontend incluía `sede_id`; el backend lo rechaza (`TRANSFER_ONLY`) | FIXED |
| H-05 | El footer del modal salteaba la validación HTML5: se crearon alumnos con email inválido y password de 3 caracteres | El botón llama a `handleSubmit` fuera del `<form>` | FIXED (validación explícita + validación backend) |
| M-07 | El toast mostraba "Error al guardar" en vez de "El número de control ya existe" | Se leía `data.message` pero el backend responde `data.error` | FIXED |
| M-08 | Escape no cerraba los modales inline de Profesores/Grupos/Asignaciones | `role="dialog"` sin handler de teclado | FIXED |
| L-03 | Buscar sin coincidencias decía "No hay alumnos registrados" | Empty state no distinguía búsqueda activa | FIXED |

Además se detectó y corrigió una regresión del propio fix: al validar el número de control también en edición, los alumnos legacy con controles cortos dejaban de poder editarse. La validación de control ahora aplica solo al alta.

Re-verificación: editar alumno ✅, alta inválida bloqueada sin POST ✅, backend rechaza email inválido con 400 ✅, mensaje del backend visible en duplicado ✅, Escape cierra los 3 modales ✅. `npm run build` ✅ y 181/181 tests ✅.

## Quinta pasada — vista de alumno/profesor y calificaciones

| Ítem | Resultado |
|---|---|
| Login alumno (`/alumno`, calificaciones, pagos, requisitos) | ✅ sin errores de consola, recarga profunda conserva sesión |
| Login profesor (`/profesor`, calificaciones) | ✅ |
| Importador de notas | ✅ (escala 0–10, no 0–100) |
| Scoping sede_admin | ✅ lista filtrada y creación cross-sede 403 |
| H-06 — panel admin mostraba "Sin calificar" aunque el alumno veía 8.7 | FIXED (commit `ced692a`) |

Causa de H-06: al haber dos registros de calificación para la misma materia (uno autogenerado sin nota y otro con 8.7), el merge ordenaba por texto de periodo (`UNICO123` > `Cuatrimestre 1`) y elegía el vacío. Ahora prioriza el registro con calificación y desempata por id descendente. Verificado: el input "Final" del panel admin muestra 8.7. Build ✅, 181/181 tests ✅.

## Revisión visual manual (navegador propio, versión local)

El usuario pidió revisión manual de distribuciones, sin suites automáticas. Se recorrieron en
1272×554 y se tomaron capturas en `%TEMP%/opencode/visuallocal/`.

### H-07 — Escribir una letra movía el foco al botón "Cerrar modal" (Crítico de uso)
- **Reproducir:** abrir "Nuevo Alumno", hacer clic en Nombre, teclear `P`, `R`, `U`, `E`, `B`, `A`.
- **Observado:** solo entraba la primera letra (`P`); `document.activeElement` pasaba a
  `Cerrar modal` y el botón ✕ mostraba el anillo de foco.
- **Causa:** `Modal.jsx` tenía `useEffect(..., [isOpen, onClose])`. Como `onClose` es una
  flecha inline del padre, cada `input` cambiaba su identidad, re-ejecutaba el efecto y
  re-enfocaba `focusable[0]` (el botón ✕).
- **Fix:** `onClose` se guarda en un ref, el efecto depende solo de `isOpen`, el foco inicial
  va al primer campo (no al ✕) y la lista defocables se consulta dentro del handler de Tab.
- **Verificado en local:** `PRUEBA` entra completa, letra por letra, con foco sostenido en
  `input[name="nombre"]`. Los demás modales (Profesores, Grupos, Admins, Materias, Periodos,
  Wiki) ya mantenían el foco correctamente.
- Build ✅, 181/181 tests ✅.

## Pasada humana (navegador propio, sin suites de búsqueda de bugs)

Recorrido a mano: login, buscador escribiendo letra por letra (`PAGE` → resultados), formulario
completo de alumno con Tab campo por campo, alta, sidebar colapsado, filtro por sede,
selección múltiple, edición de alumno, paginación, edición de calificación y vista del alumno,
panel de integrantes de un grupo. Capturas en `%TEMP%/opencode/humano/`.

| Hallazgo | Estado |
|---|---|
| H-08 — Agregar/quitar integrante no actualizaba el contador de la tabla de grupos | FIXED: `loadGrupos()` tras add/remove |
| M-09 — Panel "Integrantes" sin `role="dialog"` y botón ✕ sin `aria-label` | FIXED |
| L-04 — "1 materias" en Calificaciones, Carreras y vista alumno | FIXED: singular/plural |
| Foco al escribir en buscador y en el formulario | OK |
| Orden de Tab en el formulario de alumno | OK |
| Colapsar sidebar, filtro HUA, paginación, edición de nota | OK |

Validación de los cambios: build ✅, 181/181 tests ✅.

## Mejoras de modales + flujos poco convencionales

| Hallazgo | Estado |
|---|---|
| H-09 — En una ventana baja (1272×554) el modal se salía del viewport: el footer quedaba en y=832 | FIXED. El wrapper `animate-fadeIn` de `Layout.jsx` conservaba un `transform` y rompía el `position:fixed`; se cambió por `animate-pageIn` (solo opacidad). Además `min-h-0` en el área scrolleable y footer `shrink-0`. Ahora el footer queda en y=512. |
| M-10 — Enter dentro del formulario de alumno no enviaba | FIXED: `onKeyDown` en el `<form>` llama a `handleSubmit` |
| M-11 — Clic accidental en el backdrop cerraba el modal y perdía lo escrito | FIXED: confirma "¿Descartar los cambios?" si hay campos con valor |
| Mejora — `document.body.style.overflow` se restauraba a `unset` | Ahora restaura el valor previo |

Flujos raros revisados en navegador propio: doble clic en Crear (1 solo POST), Shift+Tab desde el primer campo (va a "Cerrar modal"), Escape con un `<select>` abierto (cierra el dropdown, no el modal), texto de 190 caracteres con apóstrofo (aceptado), email de 200 caracteres (sin 5xx), panel de Sedes y de Asignaciones (abren/cierran con Escape). Capturas en `%TEMP%/opencode/humanoraro/` y `%TEMP%/opencode/humanomas/`.

Validación: build ✅, 181/181 tests ✅.

## Camino a 9.5 — verificación de producción

| Ítem | Estado |
|---|---|
| Datos en nube | ✅ 7 carreras, 324 materias, 114 alumnos, 26 grupos; `/api/health` 200 |
| Deploy real | ❌ detectado: el sitio servía **Vite dev** (`/@vite/client`, `/src/main.jsx`). De ahí venían los errores de proxy y el panel en 0. |
| Fix deploy | Commit `68c5866`: Dockerfile multi-stage + nginx en puerto 3000, `try_files` SPA y proxy `/api` → `backend:5000`. Falta que la plataforma reconstruya la imagen. |
| Duplicados de notas | En nube hay **137** pares alumno+materia con dos registros. Causa: el upsert incluía `periodo`/`anio` en la clave. Fix en `backend/routes/imports.py` (commit `68c5866`). La limpieza de los 137 existentes requiere consentimiento (backup en `%TEMP%/opencode/cloud_export_backup.json`). |
| Rate limit del dashboard | Fix en `backend/extensions.py`: GET/HEAD/OPTIONS exentos del límite global; escrituras conservan sus límites. Verificado: 60 GET seguidos → 60×200. |
| Recuperar contraseña | Bloqueante de configuración: `smtp_host` está vacío en la nube → 503. Necesita credenciales SMTP del dueño. |
| Regresión E2E | 9 tests en `frontend/e2e/critical-flows.spec.js` cubren los bugs corregidos; 9/9 pasan contra el stack local. |

Nota: el auto-deploy todavía no tomó el cambio de Dockerfile; al momento de cerrar esta pasada el sitio seguía sirviendo Vite dev.

### Cierre del intento de 9.5 (decisiones del dueño)

- **No se eliminaron datos de la nube.** El dueño pidió expresamente no borrar alumnos, materias
  ni calificaciones en producción. Los 137 duplicados actuales quedan; la prevención ya está
  aplicada en el importador y cubierta por `backend/tests/test_import_calificaciones_upsert.py`.
- **SMTP queda pendiente** (el dueño eligió verlo después): sin `smtp_host` el reset da 503.
- **Rendimiento sobre build de producción local** (`vite preview` en 4173, 1440×900):
  `/admin` LCP 156 ms, CLS 0, INP 0; `/admin/alumnos` LCP 272 ms, CLS 0, INP 0. Ambos dentro
  del presupuesto pragmático (4 s / 0.25 / 500 ms).
- Suite backend: 187 tests ✅. Vitest: 181 ✅. Playwright E2E: 9 ✅.
- Se agregó `preview` con proxy a `vite.local.config.js` para medir el build de producción en local.

Pendiente exclusivamente externo: que la plataforma reconstruya la imagen del frontend y que se
configure SMTP. Con eso, y sin tocar datos, la plataforma quedaría en el 9.5 evaluado.
