import { test as base, expect } from '@playwright/test';

const UI = 'http://127.0.0.1:3000';
const API = 'http://127.0.0.1:5000/api';
const ADMIN = { email: 'admin@universidadfv.edu.mx', password: 'admin123' };
const YEAR = new Date().getFullYear();

function tag() {
  return `E2E${Date.now().toString(36).toUpperCase()}${Math.random().toString(36).slice(2, 5).toUpperCase()}`;
}

// Tracks seeded records and removes them after each test. Only the local API is used.
const test = base.extend({
  cleanup: async ({ request }, use) => {
    const created = [];
    await use((kind, id, token) => created.push({ kind, id, token }));
    for (const { kind, id, token } of created.reverse()) {
      const response = await request.delete(`${API}/${kind}/${id}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok()) {
        console.warn(`E2E cleanup failed: DELETE ${kind}/${id} -> ${response.status()}`);
      }
    }
  },
});

async function api(request, method, path, token, data) {
  const response = await request.fetch(`${API}${path}`, {
    method,
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    data,
  });
  expect(response.status(), `${method} ${path} -> ${response.status()}`).toBeLessThan(400);
  return response.json();
}

async function adminToken(request) {
  const response = await request.post(`${API}/auth/login`, { data: ADMIN });
  expect(response.status(), `local admin login -> ${response.status()}`).toBe(200);
  return (await response.json()).access_token;
}

async function loginViaUi(page) {
  await page.goto(`${UI}/login`);
  await page.locator('#login-email').fill(ADMIN.email);
  await page.locator('#login-password').fill(ADMIN.password);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await expect(page).toHaveURL(/\/admin(?:\/|\?|$)/, { timeout: 15000 });
}

async function catalogs(request, token) {
  const [carreras, sedes] = await Promise.all([
    api(request, 'GET', '/carreras', token),
    api(request, 'GET', '/sedes', token),
  ]);
  const carrera = carreras.carreras?.find((c) => c.id) || carreras[0];
  const sede = sedes.sedes?.find((s) => s.id) || sedes[0];
  expect(carrera, 'a local carrera is required to seed data').toBeTruthy();
  expect(sede, 'a local sede is required to seed data').toBeTruthy();
  return { carreraId: carrera.id, sedeId: sede.id };
}

async function seedAlumno(request, token, carreraId, sedeId, id) {
  const payload = {
    numero_control: id,
    nombre: `${id}Nombre`,
    apellido_paterno: 'E2E',
    apellido_materno: 'Prueba',
    email: `${id.toLowerCase()}@example.com`,
    password: 'E2ePass123',
    carrera_id: carreraId,
    sede_id: sedeId,
    activo: true,
  };
  const data = await api(request, 'POST', '/alumnos', token, payload);
  return data.alumno;
}

async function fillAlumnoForm(dialog, { nombre, apellido, control, email, password, carreraId, sedeId }) {
  await dialog.getByLabel('Nombre').fill(nombre);
  await dialog.getByLabel('Apellido Paterno').fill(apellido);
  await dialog.getByLabel('Número de Control').fill(control);
  await dialog.getByLabel('Email').fill(email);
  await dialog.getByLabel('Contraseña').fill(password);
  await dialog.getByLabel('Carrera').selectOption(String(carreraId));
  await dialog.getByLabel('Sede').selectOption(String(sedeId));
}

test.describe('Regression suite for session bug fixes (local stack only)', () => {
  test('1. admin can log in and lands on /admin', async ({ page }) => {
    await loginViaUi(page);
    await expect(page).toHaveURL(/\/admin(?:\/|\?|$)/);
    await expect(page.locator('aside').first()).toBeVisible();
  });

  test('2. valid alumno appears in the table without a page reload', async ({ page, request, cleanup }) => {
    const token = await adminToken(request);
    const { carreraId, sedeId } = await catalogs(request, token);
    const control = tag().slice(0, 14);
    const email = `${control.toLowerCase()}@example.com`;

    await loginViaUi(page);
    await page.goto(`${UI}/admin/alumnos`);
    await page.getByRole('button', { name: 'Nuevo Alumno' }).click();

    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await fillAlumnoForm(dialog, {
      nombre: `${control}Nombre`,
      apellido: 'E2E',
      control,
      email,
      password: 'E2ePass123',
      carreraId,
      sedeId,
    });
    await dialog.getByRole('button', { name: 'Crear Alumno' }).click();
    await expect(dialog).toBeHidden();

    // No page.reload() is used anywhere in this test.
    await page.getByPlaceholder('Buscar por nombre, número de control o email...').fill(control);
    const row = page.locator('tr', { hasText: control });
    await expect(row).toBeVisible();
    await expect(row).toContainText(email);

    const found = await api(request, 'GET', `/alumnos?search=${encodeURIComponent(control)}`, token);
    const created = found.alumnos?.find((a) => a.numero_control === control);
    expect(created, 'alumno should exist in the local API').toBeTruthy();
    cleanup('alumnos', created.id, token);
  });

  test('3. invalid email / password / control show a message and send no POST', async ({ page, request }) => {
    const token = await adminToken(request);
    const { carreraId, sedeId } = await catalogs(request, token);
    const control = tag().slice(0, 14);

    let posts = 0;
    page.on('request', (req) => {
      if (req.method() === 'POST' && new URL(req.url()).pathname === '/api/alumnos') posts += 1;
    });

    await loginViaUi(page);
    await page.goto(`${UI}/admin/alumnos`);
    await page.getByRole('button', { name: 'Nuevo Alumno' }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await fillAlumnoForm(dialog, {
      nombre: `${control}Nombre`,
      apellido: 'E2E',
      control,
      email: `${control.toLowerCase()}@example.com`,
      password: 'E2ePass123',
      carreraId,
      sedeId,
    });

    await dialog.getByLabel('Email').fill('not-an-email');
    await dialog.getByRole('button', { name: 'Crear Alumno' }).click();
    await expect(page.getByText('Formato de email inválido', { exact: true }).first()).toBeVisible();
    expect(posts).toBe(0);

    await dialog.getByLabel('Email').fill(`${control.toLowerCase()}@example.com`);
    await dialog.getByLabel('Número de Control').fill('123');
    await dialog.getByRole('button', { name: 'Crear Alumno' }).click();
    await expect(
      page.getByText('Número de control debe tener 8-14 caracteres alfanuméricos', { exact: true }).first()
    ).toBeVisible();
    expect(posts).toBe(0);

    await dialog.getByLabel('Número de Control').fill(control);
    await dialog.getByLabel('Contraseña').fill('abc');
    await dialog.getByRole('button', { name: 'Crear Alumno' }).click();
    await expect(page.getByText('Mínimo 6 caracteres', { exact: true }).first()).toBeVisible();
    expect(posts).toBe(0);
  });

  test('4. editing an alumno saves the name and sede is disabled', async ({ page, request, cleanup }) => {
    const token = await adminToken(request);
    const { carreraId, sedeId } = await catalogs(request, token);
    const control = tag().slice(0, 14);
    const alumno = await seedAlumno(request, token, carreraId, sedeId, control);
    cleanup('alumnos', alumno.id, token);

    const newName = `${control}Editado`;
    await loginViaUi(page);
    await page.goto(`${UI}/admin/alumnos`);
    await page.getByPlaceholder('Buscar por nombre, número de control o email...').fill(control);
    const row = page.locator('tr', { hasText: control });
    await expect(row).toBeVisible();
    await row.getByRole('button', { name: /Editar alumno/ }).click();

    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog.getByRole('heading', { name: 'Editar Alumno' })).toBeVisible();
    await expect(dialog.getByLabel('Sede')).toBeDisabled();
    await dialog.getByLabel('Nombre').fill(newName);
    await dialog.getByRole('button', { name: 'Guardar Cambios' }).click();
    await expect(dialog).toBeHidden();

    await expect(page.locator('tr', { hasText: control })).toContainText(newName);
    const updated = await api(request, 'GET', `/alumnos/${alumno.id}`, token);
    expect(updated.alumno.nombre).toBe(newName);
  });

  test('5. typing into Nombre letter by letter keeps full value and focus', async ({ page }) => {
    await loginViaUi(page);
    await page.goto(`${UI}/admin/alumnos`);
    await page.getByRole('button', { name: 'Nuevo Alumno' }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();

    const nombre = dialog.getByLabel('Nombre');
    await nombre.click();
    const expected = tag();
    for (let i = 0; i < expected.length; i += 1) {
      await page.keyboard.type(expected[i]);
      await expect(nombre).toHaveValue(expected.slice(0, i + 1));
      await expect(nombre).toBeFocused();
    }
    await expect(nombre).toHaveValue(expected);
  });

  test('6. Enter inside the form submits and Escape closes the modal', async ({ page, request }) => {
    const token = await adminToken(request);
    const { carreraId, sedeId } = await catalogs(request, token);
    let posts = 0;
    await page.route(
      (url) => new URL(url).pathname === '/api/alumnos',
      async (route) => {
        if (route.request().method() === 'POST') {
          posts += 1;
          await route.fulfill({
            status: 201,
            contentType: 'application/json',
            body: JSON.stringify({ message: 'stubbed', alumno: { id: 999999999 } }),
          });
          return;
        }
        await route.continue();
      }
    );

    await loginViaUi(page);
    await page.goto(`${UI}/admin/alumnos`);
    await page.getByRole('button', { name: 'Nuevo Alumno' }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();

    const control = tag().slice(0, 14);
    await fillAlumnoForm(dialog, {
      nombre: `${control}Nombre`,
      apellido: 'E2E',
      control,
      email: `${control.toLowerCase()}@example.com`,
      password: 'E2ePass123',
      carreraId,
      sedeId,
    });
    await dialog.getByLabel('Nombre').press('Enter');
    await expect(dialog).toBeHidden();
    expect(posts, 'Enter should submit the form once').toBe(1);

    await page.getByRole('button', { name: 'Nuevo Alumno' }).click();
    await expect(dialog).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    expect(posts, 'Escape must not submit').toBe(1);
  });

  test('7. H-06: graded record wins over an ungraded duplicate', async ({ page, request, cleanup }) => {
    const token = await adminToken(request);
    const { carreraId, sedeId } = await catalogs(request, token);
    const control = tag().slice(0, 14);
    const alumno = await seedAlumno(request, token, carreraId, sedeId, control);
    cleanup('alumnos', alumno.id, token);

    const suffix = tag().slice(-6);
    const materiaData = await api(request, 'POST', '/materias', token, {
      nombre: `E2E Materia ${suffix}`,
      codigo: `E2E${suffix}`,
      creditos: 1,
      carrera_id: carreraId,
    });
    const materia = materiaData.materia;
    cleanup('materias', materia.id, token);

    // Creating the materia backfills an ungraded record. Add a graded duplicate
    // in a different period; the admin panel must show the grade, not the blank row.
    await api(request, 'POST', '/calificaciones', token, {
      alumno_id: alumno.id,
      materia_id: materia.id,
      periodo: `E2E-${suffix}`,
      anio: YEAR,
      calificacion_final: 8.75,
    });

    const records = await api(request, 'GET', `/calificaciones/alumnos/${alumno.id}`, token);
    const forMateria = records.calificaciones.filter((c) => c.materia_id === materia.id);
    expect(forMateria.length).toBeGreaterThanOrEqual(2);
    expect(forMateria.some((c) => Number(c.calificacion_final) === 0)).toBe(true);
    expect(forMateria.some((c) => Number(c.calificacion_final) === 8.75)).toBe(true);

    await loginViaUi(page);
    await page.goto(`${UI}/admin/calificaciones?alumno_id=${alumno.id}`);
    const row = page.locator('tr', { hasText: materia.nombre });
    await expect(row).toBeVisible();
    await expect(row.locator('input[type="number"]').last()).toHaveValue('8.75');
    await expect(page.getByText(/1 con calificación/)).toBeVisible();
  });

  test('8. grupo created in UI updates its integrante counter after adding a member', async ({ page, request, cleanup }) => {
    const token = await adminToken(request);
    const { carreraId, sedeId } = await catalogs(request, token);
    const control = tag().slice(0, 14);
    const alumno = await seedAlumno(request, token, carreraId, sedeId, control);
    cleanup('alumnos', alumno.id, token);

    const groupName = `E2E-GRUPO-${control}`;
    await loginViaUi(page);
    await page.goto(`${UI}/admin/grupos`);
    await page.getByRole('button', { name: 'Nuevo Grupo' }).click();
    const dialog = page.getByRole('dialog', { name: 'Nuevo grupo' });
    await expect(dialog).toBeVisible();
    await dialog.locator('input[placeholder="Ej: A, B, 1-A"]').fill(groupName);
    await dialog.getByLabel('Carrera').selectOption(String(carreraId));
    await dialog.getByLabel('Sede').selectOption(String(sedeId));
    await dialog.getByRole('button', { name: 'Crear' }).click();
    await expect(dialog).toBeHidden();

    const row = page.locator('tr', { hasText: groupName });
    await expect(row).toBeVisible();
    const counter = row.locator('td').nth(3);
    await expect(counter).toHaveText('0');

    await row.locator('button[title="Ver integrantes"]').click();
    const integrantesDialog = page.getByRole('dialog', { name: `Integrantes del grupo ${groupName}` });
    await expect(integrantesDialog).toBeVisible();
    await integrantesDialog.getByPlaceholder('Buscar por nombre, número de control o email...').fill(`${control}Nombre`);
    await integrantesDialog.getByRole('button', { name: new RegExp(control) }).click();
    await expect(integrantesDialog.getByText('Lista de integrantes (1)')).toBeVisible();
    await expect(integrantesDialog.getByText(control, { exact: false }).last()).toBeVisible();
    await integrantesDialog.getByRole('button', { name: 'Cerrar integrantes' }).click();
    await expect(integrantesDialog).toBeHidden();

    await expect(counter).toHaveText('1');
    const groups = await api(request, 'GET', '/grupos', token);
    const groupList = Array.isArray(groups) ? groups : groups.grupos || [];
    const saved = groupList.find((g) => g.nombre === groupName);
    expect(saved?.total_integrantes).toBe(1);
    cleanup('grupos', saved.id, token);
  });

  test('9. no horizontal overflow at 375px on the four admin routes', async ({ page }) => {
    await loginViaUi(page);
    await page.setViewportSize({ width: 375, height: 812 });

    for (const route of ['/admin', '/admin/alumnos', '/admin/boletas', '/admin/configuracion']) {
      await page.goto(`${UI}${route}`);
      await page.waitForLoadState('load');
      await page.waitForTimeout(200);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth
      );
      expect(overflow, `${route} should not overflow horizontally at 375px`).toBe(false);
    }
  });
});
