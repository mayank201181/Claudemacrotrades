// Trade ideas tab (30 Dec 2026): sub-tabs, seven columns, the Why card, the stats card, filters, phone and desktop. Made-up rows.
// node tests/ideas_browser.cjs [SCREENSHOT_DIR]
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const site = path.join(__dirname, '..', 'site'), shots = process.argv[2], H = 36e5, now = Date.now(), ago = (h) => now - h * H, D = (h) => new Date(ago(h) + 8 * H).toISOString().slice(0, 10);
const long = 'A made-up reason about zebras, with <b>no</b> real market in it. '.repeat(3);
const body = (x = {}) => ({ market: 'ZEBRA', name: 'Zebra index', cls: 'Equities', dp: 0, side: 'long', until: D(-24 * 40), stop: { atr: 1.5 }, target: { atr: 3 }, odds: { target: .42, stop: .43, time: .15, time_r: .2 }, wrong: 'Rain stops.', steps: ['Start at 35%', 'Rain adds 7'],
  why: { fundamental: long, catalyst: 'Rain on Friday.', trigger: 'A close above the fence.', seasonality: 'Better in winter.' }, links: [{ t: 'Zoo weekly', u: 'https://example.test/a' }, { t: 'bad', u: 'javascript:alert(1)' }],
  base: { from: '2000-01-03', all: { n: 6000, apart: 300, target: .33, stop: .6, time: .07 }, alike: { n: 400, apart: 40, target: .4, stop: .5, time: .1 }, season: null, alike_is: 'above its 50-day average', stop_atr: 1.5, target_atr: 3, days: 28 }, ...x });
const st = (x = {}) => ({ entry: 61115, entry_at: ago(50), atr: 1200, rr: 2, ev: .44, lv: [{ at: ago(50), stop: 59315, target: 64715 }], last: 62015, last_at: ago(1), r: .5, ...x });
const row = (model, n, status, b, s, x = {}) => ({ model, n, d: D(52), round: 'morning', status, body: b, s, log: [], posted: new Date(ago(52)).toISOString(), ...x });
const fx = { market: 'OKAPIYEN', name: 'OKA/YEN', cls: 'FX', dp: 4 }, fxs = { entry: 1.0626, atr: .006, last: 1.05, lv: [{ at: 1, stop: 1.0716, target: 1.0446 }] };
const DATA = { ideas: [
  row('fable', 5, 'waiting', body({ name: 'Hang Zebra China Enterprises index' }), {}, { posted: new Date(ago(2)).toISOString() }),
  row('fable', 4, 'open', body({ ...fx, side: 'short' }), st({ ...fxs, r: 1.4, lv: [...fxs.lv, { at: ago(3), stop: 1.0626, target: 1.0446 }] }), { log: [{ at: ago(3), do: 'stop', was: 1.0716, to: 1.0626, why: 'The bank blinked.' }] }),
  row('neon', 3, 'open', body(), st()),
  row('neon', 2, 'open', body({ stop: undefined, target: undefined, odds: undefined, base: undefined, dp: 2, name: 'Zebra ETF', option: { legs: [{ cp: 'call', side: 'buy', pct: 100 }, { cp: 'call', side: 'sell', pct: 110 }], ends: [{ p: .5, pct: 95 }, { p: .5, pct: 112 }] } }), { entry: 40, entry_at: ago(40), K: [{ cp: 'call', w: 1, k: 40 }, { cp: 'call', w: -1, k: 44 }], prem: 1.2, val: 1.5, vol: .3, ev: .6, r: .25, last: 41, last_at: ago(1) }),
  row('fable', 3, 'closed', body(), st({ exit: 64715, exit_at: ago(5), exit_why: 'target', r: 2 })), row('fable', 2, 'closed', body({ cls: 'Bonds' }), st({ exit: 59000, exit_at: ago(30), exit_why: 'stop', r: -1.2 })),
  row('neon', 1, 'closed', body(fx), st({ ...fxs, exit: 1.06, exit_at: ago(9), exit_why: 'model', r: -.3 })), row('fable', 1, 'void', body(), { void_why: 'the price was already past the stop' })],
  rounds: [{ model: 'fable', round: 'night', at: new Date(ago(2)).toISOString(), fresh: 0, changed: 1, note: 'Nothing worth it.' }] };
(async () => {
  const browser = await chromium.launch();
  const open = async (width, height, data, url = 'https://desk.test/', session = true, scheme = 'light') => {
    const p = await (await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, colorScheme: scheme })).newPage(), errors = []; p.on('pageerror', (e) => errors.push(String(e)));
    await p.addInitScript(() => { localStorage.setItem('tab', 'tradeideas'); localStorage.setItem('visitorName', 'Ann'); localStorage.setItem('tradesDevice', 'd'.repeat(32)); });
    const stub = `window.__calls=[];window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:${session ? "{user:{email:'o@example.test'}}" : 'null'}}}),onAuthStateChange(){},signOut:async()=>({})},
      rpc:async(fn,a)=>{window.__calls.push(fn+(a&&a.p_fn?':'+a.p_fn:''));if(a&&a.p_fn)fn=a.p_fn;return {data:fn==='dash_ideas'?${JSON.stringify(data).replace(/</g, '\\u003c')}:fn==='dash_index'?{digests:[],book:{}}:fn==='dash_trades'?{trades:[],book:{}}:/access$/.test(fn)?'approved':[],error:null}}})};`;
    await p.route('**/*', (route) => {
      const u = new URL(route.request().url());
      if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname.slice(1));
      if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) return route.fulfill({ status: 404, body: '' });
      return route.fulfill({ contentType: /\.html$/.test(f) ? 'text/html' : /\.css$/.test(f) ? 'text/css' : 'text/javascript', body: fs.readFileSync(f) });
    });
    await p.goto(url); await p.waitForSelector('.ideas-tab');
    return { p, errors };
  };
  for (const [w, h, scheme] of [[390, 844, 'light'], [1280, 900, 'light'], [390, 844, 'dark']]) {
    const { p, errors } = await open(w, h, DATA, undefined, true, scheme), shot = (n, el) => shots && (el ? p.locator(el) : p).screenshot({ path: path.join(shots, `ideas_${n}_${w}_${scheme}.png`) });
    const fits = async (what, el = '.ideas-tab') => {
      assert.ok(await p.evaluate((q) => { const e = document.querySelector(q); return Math.max(document.documentElement.scrollWidth - innerWidth, e.scrollWidth - e.clientWidth); }, el) <= 0, `${what} fits ${w}px`);
      assert.doesNotMatch(await p.innerText(el), /undefined|NaN|\[object|Infinity|null/, what);
    };
    await fits('open'); await shot('open');
    assert.equal(await p.locator('.ti-table th').count(), 7);
    assert.ok(await p.evaluate(() => [...document.querySelectorAll('.ti-table td')].every((c) => c.scrollWidth <= c.clientWidth + 1)), 'no cell runs into the next');
    const ids = () => p.$$eval('.ti-table td:first-child', (x) => x.map((y) => y.textContent)), t = (i) => p.innerText(`.ti-table tbody tr:nth-child(${i})`);
    assert.deepEqual(await ids(), ['F5', 'F4', 'N3', 'N2']);
    assert.match(await t(1), /next open[\s\S]*1\.5 ATR[\s\S]*3 ATR/); assert.match(await t(2), /Short OKA\/YEN[\s\S]*\+1\.4R[\s\S]*1\.0626[\s\S]*moved/); assert.match(await t(3), /59,315\s+1\.5 ATR\s+64,715\s+3\.0 ATR/); assert.match(await t(4), /call spread 40\.00 \/ 44\.00[\s\S]*premium 1\.20[\s\S]*\+2\.3R/);
    assert.match(await p.innerText('.ti-stats'), /6 entered, 1 profitable, 2 unprofitable, 3 still open/);
    await p.click('[data-why="F4"]'); await fits('why', '#tiSheet'); await shot('why');
    const why = await p.innerText('#tiSheet'); assert.match(why, /Fundamental reason[\s\S]*Catalyst[\s\S]*Trigger[\s\S]*Seasonality[\s\S]*prove it wrong[\s\S]*Past, trend like now[\s\S]*no edge the target would come first 33%[\s\S]*Stop tightened from 1\.0716 to 1\.0626/); assert.match(why, /<b>no<\/b>/);
    assert.equal(await p.locator('#tiSheet a[href^="javascript"]').count(), 0); await p.click('.ti-close');
    await p.click('[data-why="N2"]'); await fits('option', '#tiSheet'); assert.match(await p.innerText('#tiSheet'), /not a dealer quote/); await p.click('.ti-close');
    await p.click('.ti-stats'); await fits('stats', '#tiSheet'); await shot('stats');
    const s = await p.innerText('#tiSheet'); assert.match(s, /Entered\s+6\s+3\s+3/); assert.match(s, /Total\s+\+0\.5R\s+\+0\.8R\s+−0\.3R/); assert.match(s, /Only 3 closed/); await p.click('.ti-close');
    await p.click('[data-set="view"][data-to="closed"]'); await fits('closed'); assert.deepEqual(await ids(), ['F3', 'N1', 'F2', 'F1']); assert.match(await t(1), /Target .* at 64,715 \+2\.0R/); assert.match(await t(4), /Not entered/); await shot('closed');
    await p.selectOption('select[data-set="sort"]', 'worst'); assert.equal((await ids())[0], 'F2');
    await p.click('[data-set="who"][data-to="neon"]'); assert.deepEqual(await ids(), ['N1']); await p.selectOption('select[data-set="cls"]', 'Bonds'); assert.match(await p.innerText('.ti-empty'), /No closed idea/);
    await p.click('[data-set="who"][data-to=""]'); await p.selectOption('select[data-set="cls"]', ''); await p.click('[data-set="view"][data-to="changes"]'); await fits('changes'); await shot('changes');
    const c = await p.innerText('.ideas-tab'); assert.match(c, /The bank blinked/); assert.match(c, /Fable 5\.2, New York round: no new idea, 1 changed/); assert.doesNotMatch(c, /59,000/); await p.selectOption('select[data-set="since"]', '3'); assert.match(await p.innerText('.ideas-tab'), /Stopped at 59,000, −1\.2R/);
    assert.deepEqual(errors, []);
  }
  const e = await open(390, 844, { ideas: [], rounds: [] }); assert.match(await e.p.innerText('.ideas-tab'), /No idea yet[\s\S]*/); await e.p.click('.ti-stats'); assert.doesNotMatch(await e.p.innerText('#tiSheet'), /NaN|undefined|null/);
  const { p } = await open(1280, 900, DATA, 'https://desk.test/?view=all&k=' + 'k'.repeat(32), false); // the whole-dashboard link
  assert.deepEqual((await p.evaluate(() => window.__calls)).filter((c) => /ideas/.test(c)), ['dash_share_all:dash_ideas']);
  await browser.close(); console.log('trade ideas tab ok');
})().catch((e) => { console.error(e); process.exit(1); });
