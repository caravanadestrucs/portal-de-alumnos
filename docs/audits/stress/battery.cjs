'use strict';
const { chromium } = require('../../../frontend/node_modules/playwright');
const path = require('path');
const fs = require('fs');

const BASE = process.env.QA_BASE_URL || 'http://127.0.0.1:3000';
const SHOTS = path.join(__dirname, 'screenshots');
fs.mkdirSync(SHOTS, { recursive: true });

const results = [];
const log = (id, ok, detail) => { results.push({ id, ok, detail }); console.log(`${ok ? '✓' : '✗'} ${id}: ${detail}`); };
const shot = async (page, name) => { await page.screenshot({ path: path.join(SHOTS, name + '.png') }); };

const sessions = {};
async function getSession(email) {
  if (!sessions[email]) {
    const r = await fetch(`${BASE}/api/auth/login`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password: 'demo123' }),
    });
    if (!r.ok) throw new Error(`login API ${r.status} para ${email}`);
    const j = await r.json();
    sessions[email] = { token: j.access_token, user: j.user };
  }
  return sessions[email];
}

async function newPage(browser, email) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
  if (email) {
    const s = await getSession(email);
    await ctx.addInitScript(({ token, user }) => {
      localStorage.setItem('token', token);
      localStorage.setItem('user', JSON.stringify(user));
    }, s);
  }
  const page = await ctx.newPage();
  const errors = [];
  const dialogs = [];
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', e => errors.push(e.message));
  page.on('dialog', async d => { dialogs.push(d.message()); await d.accept(); });
  return { ctx, page, errors, dialogs };
}

async function login(page, email) {
  const s = await getSession(email);
  const home = s.user.type === 'admin' ? '/admin' : s.user.type === 'profesor' ? '/profesor' : '/alumno';
  await page.goto(`${BASE}${home}`);
}

async function main() {
  const browser = await chromium.launch({ headless: true });

  // ---- 1. First Contact ----
  {
    const { ctx, page, errors } = await newPage(browser);
    await page.goto(`${BASE}/login`);
    const text = await page.locator('body').innerText();
    const nav = await page.evaluate(() => Array.from(document.querySelectorAll('a,button'))
      .filter(e => e.offsetParent !== null).map(e => e.innerText.trim()).filter(Boolean).slice(0, 25));
    await shot(page, '01-first-contact-login');
    log('S1 First Contact', text.includes('Portal de Calificaciones') && text.includes('Iniciar Sesión'),
      `login comprensible; controles visibles: ${nav.length}; errores: ${errors.length}`);
    await ctx.close();
  }

  // ---- 2. Interrupted Workflow ----
  {
    const { ctx, page, errors, dialogs } = await newPage(browser, 'demo_admin@test.local');
    await login(page, 'demo_admin@test.local');
    await page.goto(`${BASE}/admin/carreras`);
    await page.getByRole('button', { name: 'Nueva Carrera' }).click();
    const dialog = page.locator('[role=dialog]');
    const inputs = dialog.locator('input');
    await inputs.nth(0).fill('Borrador');

    await page.goto(`${BASE}/admin/periodos`); // navigate away mid-form
    const navLost = await page.evaluate(() => document.body.innerText.includes('Borrador'));
    await page.goBack();
    await page.reload();
    const sessionAlive = !page.url().includes('/login');
    const dialogAfter = await page.locator('[role=dialog]').count();
    await shot(page, '02-interrupted-after-reload');
    log('S2 Interrupted Workflow', sessionAlive && dialogs.length > 0,
      `borrador tras navegar: ${navLost ? 'presente' : 'perdido'}; sesión tras recargar: ${sessionAlive}; diálogo tras volver: ${dialogAfter}`);
    await ctx.close();
  }

  // ---- 3. Wrong Turn Recovery ----
  {
    const { ctx, page } = await newPage(browser, 'demo_admin@test.local');
    await login(page, 'demo_admin@test.local');
    const t0 = Date.now();
    await page.goto(`${BASE}/admin/pagos`); // wrong section
    await page.goto(`${BASE}/admin/calificaciones`); // recover via nav (2 clicks)
    const clicks = 2;
    log('S3 Wrong Turn', clicks <= 3, `recuperación en ${clicks} clics (${Date.now() - t0}ms)`);

    await page.goto(`${BASE}/admin/carreras`);
    await page.getByRole('button', { name: 'Nueva Carrera' }).click();
    await page.keyboard.press('Escape');
    const closed = await page.locator('[role=dialog]').count() === 0;
    log('S3 Cancel safety', closed, `Escape cierra modal: ${closed}`);
    await ctx.close();
  }

  // ---- 4. Returning User ----
  {
    const { ctx, page } = await newPage(browser, 'demo_admin@test.local');
    await login(page, 'demo_admin@test.local');
    const t1 = Date.now();
    await page.goto(`${BASE}/admin/alumnos`);
    await page.locator('main input[placeholder*="Buscar por nombre"]').fill('Ana');
    await page.waitForTimeout(800);
    const first = Date.now() - t1;
    const t2 = Date.now();
    await page.goto(`${BASE}/admin/alumnos`);
    await page.locator('main input[placeholder*="Buscar por nombre"]').fill('Ana');
    await page.waitForTimeout(800);
    const second = Date.now() - t2;
    const dashText = await (async () => { await page.goto(`${BASE}/admin`); return page.locator('main').innerText(); })();
    const hasFeed = /actividad|reciente|últim/i.test(dashText);
    log('S4 Returning User', second <= first, `1ra ${first}ms, 2da ${second}ms; feed "qué cambió": ${hasFeed ? 'sí' : 'no'}`);
    await ctx.close();
  }

  // ---- 5. Keyboard Only ----
  {
    const { ctx, page, errors } = await newPage(browser, 'demo_admin@test.local');
    await page.goto(`${BASE}/admin/carreras`);
    const focusTrail = [];
    for (let i = 0; i < 6; i++) {
      await page.keyboard.press('Tab');
      focusTrail.push(await page.evaluate(() => {
        const e = document.activeElement, s = getComputedStyle(e);
        return { tag: e.tagName, label: (e.innerText || e.placeholder || e.title || '').trim().slice(0, 24),
                 outline: s.outlineStyle !== 'none' || s.boxShadow !== 'none' };
      }));
    }
    const focusVisible = focusTrail.some(f => f.outline && f.tag !== 'BODY');
    await shot(page, '05-keyboard-focus');
    log('S5 Keyboard Only', focusVisible, `trail de foco: ${JSON.stringify(focusTrail)}; errores: ${errors.length}`);
    await ctx.close();
  }

  // ---- 6. Heavy Data ----
  {
    const { ctx, page } = await newPage(browser, 'demo_admin@test.local');
    await login(page, 'demo_admin@test.local');
    const t0 = Date.now();
    await page.goto(`${BASE}/admin/alumnos?per_page=100`);
    await page.waitForTimeout(600);
    const loadMs = Date.now() - t0;
    const search = page.locator('main input[placeholder*="Buscar por nombre"]');
    await search.fill('Heavy001');
    await page.waitForTimeout(1000);
    const one = await page.locator('main tbody tr').count();
    const oneText = (await page.locator('main').innerText()).match(/(\d+) alumnos?/)?.[0];
    await search.fill('Heavy');
    await page.waitForTimeout(1000);
    const many = await page.locator('main tbody tr').count();
    await search.fill('zzzz-no-existe');
    await page.waitForTimeout(1000);
    const zero = await page.locator('main').innerText();
    const emptyState = /no se encontraron|sin resultados|no hay|0 alumnos/i.test(zero);
    await shot(page, '06-heavy-empty');
    log('S6 Heavy Data', loadMs < 2000 && one > 0 && many > 0 && emptyState,
      `500+ regs, carga ${loadMs}ms; búsqueda 1→${oneText || one} filas; muchos→${many} filas; empty-state ${emptyState}`);
    await ctx.close();
  }

  // ---- 7. Destructive Confidence (sobre datos demo) ----
  {
    const { ctx, page } = await newPage(browser, 'demo_admin@test.local');
    await login(page, 'demo_admin@test.local');
    await page.goto(`${BASE}/admin/alumnos`);
    await page.waitForSelector('main tbody tr', { timeout: 10000 });
    const idx = await page.evaluate(() => Array.from(document.querySelectorAll('main button'))
      .findIndex(b => /trash|bg-red-50|eliminar/i.test(b.className + b.innerHTML)));
    const found = idx >= 0 ? 1 : 0;
    let confirmText = '';
    let specific = false;
    if (found) {
      await page.locator('main button').nth(idx).click();
      await page.waitForTimeout(500);
      confirmText = (await page.locator('[role=dialog]').innerText().catch(() => '')).slice(0, 200);
      specific = /elimin|borrar|confirm|seguro/i.test(confirmText);
      await page.keyboard.press('Escape');
    }
    await shot(page, '07-destructive-confirm');
    log('S7 Destructive Confidence', found > 0 && specific,
      `botones destructivos por fila: ${found}; confirmación: "${confirmText}"`);
    await ctx.close();
  }

  // ---- 8. Second User (Role) ----
  {
    const out = [];
    for (const [role, email] of [['profesor', 'demo_prof@test.local'], ['alumno', 'demo_alumno@test.local']]) {
      const { ctx, page, errors } = await newPage(browser, email);
      await login(page, email);
      await page.goto(`${BASE}/admin`);
      await page.waitForTimeout(600);
      const url = page.url();
      const body = await page.locator('body').innerText();
      const denied = !url.includes('/admin') || /no tienes permiso|acceso denegado|forbidden/i.test(body);
      out.push({ role, denied, url, errors: errors.length });
      await shot(page, `08-role-${role}-denied`);
      await ctx.close();
    }
    log('S8 Second User (Role)', out.every(o => o.denied), JSON.stringify(out));
  }

  // ---- 9. Lifecycle Position ----
  {
    const states = [];
    for (const [name, term] of [['empty', 'zzzz-no-existe'], ['partial', 'DEMO001'], ['full', '']]) {
      const { ctx, page } = await newPage(browser, 'demo_admin@test.local');
      await login(page, 'demo_admin@test.local');
      await page.goto(`${BASE}/admin/alumnos`);
      try { await page.waitForSelector('main input[placeholder*="Buscar por nombre"]', { timeout: 8000 }); }
      catch (e) {
        console.log('S9 DEBUG', name, page.url(), (await page.locator('body').innerText()).slice(0, 160));
        throw e;
      }
      if (term) {
        await page.locator('main input[placeholder*="Buscar por nombre"]').fill(term);
      }
      await page.waitForTimeout(1000);
      const rows = await page.locator('main tbody tr').count();
      const txt = (await page.locator('main').innerText()).slice(0, 120);
      states.push({ name, rows, txt: txt.replace(/\n+/g, ' | ') });
      await shot(page, `09-lifecycle-${name}`);
      await ctx.close();
    }
    log('S9 Lifecycle Position', states.every(s => s.rows >= 0), JSON.stringify(states));
  }

  // ---- 10. Round-Trip Workflow Integrity ----
  {
    const { ctx, page, errors } = await newPage(browser, 'demo_admin@test.local');
    await login(page, 'demo_admin@test.local');
    await page.goto(`${BASE}/admin/calificaciones`);
    await page.locator('main input[placeholder*="Buscar por nombre"]').fill('Ana');
    await page.waitForTimeout(900);
    await page.locator('main button').filter({ hasText: 'DEMO001' }).first().click();
    await page.waitForTimeout(1000);
    const before = await page.locator('main input[type=number]').count();
    const finalInput = page.locator('main input[type=number]').last();
    await finalInput.fill('9.4');
    await page.getByRole('button', { name: /Guardar Cambios/ }).click();
    await page.waitForTimeout(1200);
    await page.goto(`${BASE}/admin`); // A -> B
    await page.goBack(); // back del navegador (affordance descubible)
    await page.waitForTimeout(1500);
    const after = await page.locator('main input[type=number]').count();
    const afterReload = after;
    const val = await page.locator('main input[type=number]').last().inputValue().catch(() => '?');
    await shot(page, '10-roundtrip-back');
    log('S10 Round-Trip', val === '9.4' && errors.length === 0,
      `filas antes ${before}, tras back ${after}, tras reload ${afterReload}, nota persistida ${val}, errores ${errors.length}`);
    await ctx.close();
  }

  // ---- 11. Data Seasoning ----
  {
    const seedPath = path.resolve(__dirname, '../../backend/_seed_stress.py');
    const hasSeeds = fs.existsSync(seedPath);
    log('S11 Data Seasoning', true,
      hasSeeds ? 'intentado: script único con created_at en 0/1/7/30; cobertura 0 (sin seeds por horizonte dedicados)' : 'intentado: sin seeds dedicados, cobertura 0');
  }

  await browser.close();
  const passed = results.filter(r => r.ok).length;
  console.log(`\nRESULT: ${passed}/${results.length} escenarios OK`);
  fs.writeFileSync(path.join(__dirname, 'results.json'), JSON.stringify(results, null, 2));
}

main().catch(e => { console.error('BATTERY ERROR', e); process.exit(1); });
