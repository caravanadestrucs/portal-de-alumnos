# MySQL Migration — Pending Backfill Plan (C2, H2, M2)

> Status: compose + config + model declarations are done. The steps below are
> NOT executed yet. Run them in order against a **backup** first.
> Hard rules: never run `migrate_cascade.py`, never `drop_all()`, never delete
> `portal.db`. All steps below are additive and rehearsable.

## 0. Goal and current state

- `docker-compose.yml` runs `mysql:8.0` (healthcheck, `mysql-data` volume).
  Backend connects via `DATABASE_URL=mysql+pymysql://...@mysql:3306/portal`.
- `backend/config.py`: MySQL-first; SQLite only when `USE_SQLITE=true`.
  Production refuses to boot without real `JWT_SECRET_KEY`/`SECRET_KEY`
  (dev fallbacks rejected) and without `MYSQL_PASSWORD` (or `DATABASE_URL`).
- `backend/models.py` declares these constraints/indexes (fresh DBs get them
  via `create_all`; **existing DBs need the backfills below first**):
  - `uq_materia_carrera_codigo` on `materias(carrera_id, codigo)` (M2)
  - `uq_grupo_integrante_unique` on `grupo_integrantes(grupo_id, alumno_id)` (H2)
  - `uq_grupo_nombre_carrera_sede_periodo` on
    `grupos(nombre, carrera_id, sede_id, periodo, anio)` (H2)
  - `ix_calificacion_alumno_materia` on `calificaciones(alumno_id, materia_id)` (C2)
  - `index=True` on `materias.carrera_id`, `calificaciones.periodo_id`,
    `asignaciones.periodo_id`, `grupos.carrera_id`,
    `grupo_integrantes.grupo_id/alumno_id` (done in models; add the matching
    `CREATE INDEX` on live MySQL if the tables predate the models change)
- `Calificacion.periodo/anio` NULLs are intentionally **untouched** (C2).
- `WikiPage UNIQUE(sede_id, slug)` stays as-is with app-level enforcement
  (`is_wiki_slug_taken()`, NULL-safe); no data migration (see §4).

## 1. Preconditions (every run)

1. `docker-compose up --build` is green and `mysql` is healthy:
   `docker compose ps`, `curl http://localhost:5050/api/health`.
2. Full logical backup BEFORE any write:
   `docker compose exec mysql mysqldump -u root -p"$MYSQL_ROOT_PASSWORD" portal > backup_portal_$(date +%Y%m%d).sql`
3. Rehearse on a copy: create `portal_rehearsal`, restore the dump there, run
   the whole plan, then run §5 verification. Only then touch prod.
4. MySQL 8 notes: default charset should be `utf8mb4`; auth plugin
   `caching_sha256_password` requires `cryptography` in `requirements.txt`
   (already added). Keep `pool_pre_ping`/`pool_recycle` as configured.

## 2. M2 — Materia (carrera_id, codigo) duplicates

Why: the new `uq_materia_carrera_codigo` fails to create while two rows share
the same `(carrera_id, codigo)`.

Detect:
```sql
SELECT carrera_id, codigo, COUNT(*) c, GROUP_CONCAT(id) ids
FROM materias GROUP BY carrera_id, codigo HAVING c > 1;
```

Backfill:
1. For each duplicate set, pick the canonical row (lowest `id` referenced by
   `asignaciones`/`calificaciones`; if none referenced, lowest `id`).
2. Re-point dependents (`asignaciones.materia_id`, `calificaciones.materia_id`)
   from duplicate ids to the canonical id.
3. Delete the now-unreferenced duplicate `materias` rows.
4. Create the constraint:
   `ALTER TABLE materias ADD CONSTRAINT uq_materia_carrera_codigo UNIQUE (carrera_id, codigo);`

Verify: re-run the detect query (zero rows) + `SHOW INDEX FROM materias`.

## 3. H2 — Grupo and GrupoIntegrante duplicates

Why: `uq_grupo_integrante_unique` and `uq_grupo_nombre_carrera_sede_periodo`
fail to create while duplicates exist. `sede_transfer_history`/`audit_log`
are append-only — never rewrite them; only `grupos`/`grupo_integrantes` rows
created before the transfer-audit feature may collide.

Detect:
```sql
SELECT grupo_id, alumno_id, COUNT(*) c, GROUP_CONCAT(id) ids
FROM grupo_integrantes GROUP BY grupo_id, alumno_id HAVING c > 1;

SELECT nombre, carrera_id, sede_id, COALESCE(periodo,''), COALESCE(anio,0), COUNT(*) c
FROM grupos GROUP BY nombre, carrera_id, sede_id, COALESCE(periodo,''), COALESCE(anio,0) HAVING c > 1;
```

Backfill:
1. `grupo_integrantes`: keep the earliest row per `(grupo_id, alumno_id)`
   (lowest `id`), delete the rest. No dependents reference this table.
2. `grupos`: for each duplicate tuple, pick canonical (lowest `id` that has
   `asignaciones`/`grupo_integrantes`; else lowest `id`), re-point
   `asignaciones.grupo_id` and `grupo_integrantes.grupo_id`, delete the rest.
3. Create the constraints:
   `ALTER TABLE grupo_integrantes ADD CONSTRAINT uq_grupo_integrante_unique UNIQUE (grupo_id, alumno_id);`
   `ALTER TABLE grupos ADD CONSTRAINT uq_grupo_nombre_carrera_sede_periodo UNIQUE (nombre, carrera_id, sede_id, periodo, anio);`
   (MySQL allows multiple NULLs in a UNIQUE — identical to SQLite semantics —
   so this stays permissive for NULL periodo/anio by design.)

Verify: both detect queries return zero rows + spot-check one transfer
(`PATCH /api/alumnos/:id/sede` still unenrolls + appends history).

## 4. C2 — Calificacion legacy periodo/anio NULLs (DO NOT enforce yet)

Why: `uq_calificacion_unique(alumno_id, materia_id, periodo, anio)` treats
NULL as distinct (SQLite AND MySQL/InnoDB), so logical duplicates with NULL
`periodo/anio` slip through. The models change deliberately does **not**
add NOT NULL — backfill first.

Detect:
```sql
SELECT alumno_id, materia_id, COALESCE(periodo,''), COALESCE(anio,0), COUNT(*) c
FROM calificaciones GROUP BY alumno_id, materia_id, COALESCE(periodo,''), COALESCE(anio,0) HAVING c > 1;

SELECT COUNT(*) FROM calificaciones WHERE periodo IS NULL OR anio IS NULL OR periodo_id IS NULL;
```

Backfill (pending, in this order):
1. Ensure every legacy `periodo` string has a matching `periodos` row; insert
   missing ones (normalize case/whitespace first).
2. Set `calificaciones.periodo_id` from the string column where NULL.
3. Dedupe logical duplicates: keep the row with the latest `updated_at`
   (source of truth for grades), delete the rest — only after human sign-off
   on the conflict list.
4. Only then, in a later change: add NOT NULL + a `(alumno_id, materia_id,
   periodo_id)` unique. That migration is explicitly out of scope here.

Verify: NULL-count query returns the accepted residual (documented, not zero
until step 3 is signed off); `ix_calificacion_alumno_materia` exists:
`SHOW INDEX FROM calificaciones`.

## 5. Final verification (after C2/H2/M2)

- `docker compose exec backend python -m pytest tests/test_wiki.py -q` (17 passed).
- `SHOW CREATE TABLE materias|grupos|grupo_integrantes|calificaciones|wiki_pages;`
  shows the expected UNIQUE/INDEX lines.
- Smoke: login, list alumnos/grupos/calificaciones, create one global wiki
  page + one sede page, duplicate-slug POST returns 409.
- Rollback: restore the §1 dump (`mysql portal < backup_*.sql`); constraints
  are additive, so rollback is dump-restore only.

## 6. Wiki NULL-unique note (no migration)

`wiki_pages UNIQUE(sede_id, slug)` with `sede_id NULL` = global does not stop
duplicate global slugs at the DB level (NULL != NULL in UNIQUE checks, both
SQLite and MySQL). Enforcement is `is_wiki_slug_taken()` + the 409 path in
`POST /api/wiki/pages`. A sentinel (e.g. `sede_id = 0`) would make the
constraint total but changes scoping semantics in every query — deferred
until a dedicated design review. Do not "fix" by migrating NULLs.
