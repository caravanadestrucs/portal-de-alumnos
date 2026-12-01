'use strict';
const { chromium } = require('../../frontend/node_modules/playwright');
const path = require('path');
const fs = require('fs');

const BASE_URL = process.env.QA_BASE_URL || 'http://127.0.0.1:3000';
const VIDEO_DIR = __dirname;

async function injectOverlays(page) {
  await page.evaluate(() => {
    if (!document.getElementById('demo-cursor')) {
      const cursor = document.createElement('div');
      cursor.id = 'demo-cursor';
      cursor.innerHTML = '<svg width="24" height="24" viewBox="0 0 24 24" fill="none"><path d="M5 3L19 12L12 13L9 20L5 3Z" fill="white" stroke="black" stroke-width="1.5" stroke-linejoin="round"/></svg>';
      cursor.style.cssText = 'position:fixed;z-index:999999;pointer-events:none;width:24px;height:24px;transition:left .1s,top .1s;filter:drop-shadow(1px 1px 2px rgba(0,0,0,.3));';
      document.body.appendChild(cursor);
      document.addEventListener('mousemove', e => {
        cursor.style.left = e.clientX + 'px';
        cursor.style.top = e.clientY + 'px';
      });
    }
    if (!document.getElementById('demo-subtitle')) {
      const bar = document.createElement('div');
      bar.id = 'demo-subtitle';
      bar.style.cssText = 'position:fixed;bottom:0;left:0;right:0;z-index:999998;text-align:center;padding:12px 24px;background:rgba(0,0,0,.75);color:#fff;font-family:Segoe UI,sans-serif;font-size:16px;font-weight:500;transition:opacity .3s;pointer-events:none;';
      document.body.appendChild(bar);
    }
  });
}

async function subtitle(page, text) {
  await page.evaluate(t => {
    const bar = document.getElementById('demo-subtitle');
    if (!bar) return;
    bar.textContent = t;
    bar.style.opacity = t ? '1' : '0';
  }, text);
  if (text) await page.waitForTimeout(900);
}

async function moveClick(page, locator, label, post = 700) {
  const el = locator.first();
  if (!await el.isVisible().catch(() => false)) {
    console.warn('SKIP (not visible): ' + label);
    return false;
  }
  await el.scrollIntoViewIfNeeded();
  const box = await el.boundingBox();
  if (box) {
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 10 });
    await page.waitForTimeout(300);
  }
  await el.click().catch(e => console.warn('CLICK FAIL ' + label + ': ' + e.message));
  await page.waitForTimeout(post);
  return true;
}

async function login(page, email) {
  await page.goto(BASE_URL + '/login');
  await injectOverlays(page);
  await subtitle(page, 'Paso 1 - Iniciar sesion');
  await page.fill('#login-email', email);
  await page.fill('#login-password', 'demo123');
  await page.waitForTimeout(400);
  await moveClick(page, page.locator('form button[type=submit]'), 'Boton Iniciar Sesion', 2500);
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 15000 }).catch(() => {});
  await injectOverlays(page);
}

async function recordAdmin(page) {
  await login(page, 'demo_admin@test.local');
  await subtitle(page, 'Paso 2 - Ir a Calificaciones');
  await page.goto(BASE_URL + '/admin/calificaciones');
  await injectOverlays(page);
  await page.waitForSelector('input[placeholder*="Buscar por nombre"]', { timeout: 15000 });
  await subtitle(page, 'Paso 3 - Buscar alumno demo');
  const search = page.locator('input[placeholder*="Buscar por nombre"]');
  await search.fill('Ana Estudiante');
  await page.waitForTimeout(1800);
  const suggestion = page.locator('button').filter({ hasText: 'DEMO001' }).first();
  if (await suggestion.isVisible().catch(() => false)) {
    await moveClick(page, suggestion, 'Sugerencia Ana Estudiante', 2200);
  }
  await subtitle(page, 'Paso 4 - Tabla de materias');
  await page.waitForTimeout(1500);
  const finalInputs = page.locator('input[type=number]');
  const count = await finalInputs.count();
  if (count >= 9) {
    const finalInput = finalInputs.nth(count - 1);
    await finalInput.scrollIntoViewIfNeeded();
    const fb = await finalInput.boundingBox();
    if (fb) await page.mouse.move(fb.x + fb.width / 2, fb.y + fb.height / 2, { steps: 8 });
    await finalInput.fill('9');
    await page.waitForTimeout(600);
  }
  await subtitle(page, 'Paso 5 - Guardar cambios');
  const save = page.locator('button').filter({ hasText: 'Guardar Cambios' }).first();
  if (await save.isVisible().catch(() => false)) await moveClick(page, save, 'Guardar Cambios', 1800);
  await subtitle(page, 'Fin - Calificaciones guardadas');
  await page.waitForTimeout(2000);
  await subtitle(page, '');
}

async function recordProfesor(page) {
  await login(page, 'demo_prof@test.local');
  await subtitle(page, 'Paso 2 - Ir a Calificaciones');
  await page.goto(BASE_URL + '/profesor/calificaciones');
  await injectOverlays(page);
  await subtitle(page, 'Paso 3 - Seleccionar materia y grupo');
  const select = page.locator('select').filter({ has: page.locator('option', { hasText: '-- Seleccionar --' }) }).first();
  if (await select.isVisible().catch(() => false)) {
    await select.selectOption({ index: 1 });
    await page.waitForTimeout(2200);
  }
  await subtitle(page, 'Paso 4 - Editar calificacion');
  const inputs = page.locator('input[type=number]');
  if (await inputs.count() > 0) {
    await inputs.first().scrollIntoViewIfNeeded();
    await inputs.first().fill('9');
    await page.waitForTimeout(700);
  }
  await subtitle(page, 'Paso 5 - Guardar');
  const save = page.locator('button').filter({ hasText: 'Guardar' }).first();
  if (await save.isVisible().catch(() => false)) await moveClick(page, save, 'Guardar', 1600);
  await subtitle(page, 'Fin - Nota actualizada');
  await page.waitForTimeout(1800);
  await subtitle(page, '');
}

async function recordAlumno(page) {
  await login(page, 'demo_alumno@test.local');
  await subtitle(page, 'Paso 2 - Ir a Mis Calificaciones');
  await page.goto(BASE_URL + '/alumno/calificaciones');
  await injectOverlays(page);
  await page.waitForSelector('text=Detalle por Materia', { timeout: 15000 }).catch(() => {});
  await subtitle(page, 'Paso 3 - Revisar promedio y detalle');
  await page.mouse.move(640, 360, { steps: 10 });
  await page.waitForTimeout(1500);
  await page.evaluate(() => window.scrollTo({ top: 400, behavior: 'smooth' }));
  await page.waitForTimeout(1600);
  await subtitle(page, 'Fin - Historial consultado');
  await page.waitForTimeout(1800);
  await subtitle(page, '');
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  const scenarios = [
    { name: 'tutorial-admin-calificaciones.webm', fn: recordAdmin },
    { name: 'tutorial-profesor-calificaciones.webm', fn: recordProfesor },
    { name: 'tutorial-alumno-calificaciones.webm', fn: recordAlumno },
  ];
  for (const s of scenarios) {
    const context = await browser.newContext({
      recordVideo: { dir: VIDEO_DIR, size: { width: 1280, height: 720 } },
      viewport: { width: 1280, height: 720 },
    });
    const page = await context.newPage();
    try {
      await s.fn(page);
    } catch (err) {
      console.error('ERROR en ' + s.name + ': ' + err.message);
    } finally {
      await context.close();
      const video = page.video();
      if (video) {
        const src = await video.path();
        const dest = path.join(VIDEO_DIR, s.name);
        try { fs.copyFileSync(src, dest); console.log('Video guardado: ' + dest); }
        catch (e) { console.error('ERROR copiando video: ' + e.message); }
      }
    }
  }
  await browser.close();
})();
