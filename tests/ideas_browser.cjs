// Trade ideas tab (30 Dec 2026): sub-tabs, eight columns (seven when closed), the Why card, the stats card, filters, phone and desktop. Made-up rows.
// node tests/ideas_browser.cjs [SCREENSHOT_DIR]
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const site = path.join(__dirname, '..', 'site'), shots = process.argv[2], H = 36e5, now = Date.now(), ago = (h) => now - h * H, D = (h) => new Date(ago(h) + 8 * H).toISOString().slice(0, 10);
const long = 'A made-up reason about zebras, with <b>no</b> real market in it. '.repeat(3);
const body = (x = {}) => ({ size: 1, bet: 'Long zebras', market: 'ZEBRA', name: 'Zebra index', cls: 'Equities', dp: 0, side: 'long', until: D(-24 * 40), stop: { atr: 1.5 }, target: { atr: 3 }, odds: { target: .42, stop: .43, time: .15, time_r: .2 }, wrong: 'Rain stops.', steps: ['Start at 35%', 'Rain adds 7'],
  why: { fundamental: long, catalyst: 'Rain on Friday.', trigger: 'A close above the fence.', seasonality: 'Better in winter.' }, links: [{ t: 'Zoo weekly', u: 'https://example.test/a' }, { t: 'bad', u: 'javascript:alert(1)' }],
  base: { from: '2000-01-03', all: { n: 6000, apart: 300, target: .33, stop: .6, time: .07 }, alike: { n: 400, apart: 40, target: .4, stop: .5, time: .1 }, season: null, alike_is: 'above its 50-day average', stop_atr: 1.5, target_atr: 3, days: 28 }, ...x });
const st = (x = {}) => ({ entry: 61115, entry_at: ago(50), atr: 1200, rr: 2, ev: .44, lv: [{ at: ago(50), stop: 59315, target: 64715 }], last: 62015, last_at: ago(1), r: .5, ...x });
const row = (model, n, status, b, s, x = {}) => ({ model, n, d: D(52), round: 'morning', status, body: b, s, log: [], posted: new Date(ago(52)).toISOString(), ...x });
const fx = { market: 'OKAPIYEN', name: 'OKA/YEN', cls: 'FX', dp: 4 }, fxs = { entry: 1.0626, atr: .006, last: 1.05, lv: [{ at: 1, stop: 1.0716, target: 1.0446 }] };
const said = (model, h, b) => ({ model, d: D(h), at: new Date(ago(h)).toISOString(), body: b });
const COMMENTS = [said('fable', 1, { short: 'Zebras ran.', changed: 'I was calm, now I am not.', news: long, positions: [{ n: [4], say: 'Nothing changes, the bank is the bank.' }], macro: 'Hay is dear.', watch: [{ what: 'A close above 65,000', then: 'I would buy.' }], links: [{ t: 'bad', u: 'javascript:alert(1)' }] }),
  said('neon', 1, { short: 'A <i>quiet</i> day.' }), said('desk', 1, { title: 'Past stampedes', short: 'They end.', table: { head: ['Day', 'Hay', 'Zebra', 'Horse'], rows: [['3 Jan 2020', '+4%', '−1%', '+12.5%']], note: 'Four cases.' } }), said('fable', 80, { short: 'Old grass.' })];
const DATA = { comments: COMMENTS, ideas: [
  row('fable', 5, 'waiting', body({ once: true, name: 'Hang Zebra China Enterprises index', dp: 2, order: { when: 'below', level: 7310 } }), { last: 7331.44, last_at: ago(80) }, { posted: new Date(ago(2)).toISOString() }),
  row('fable', 4, 'open', body({ ...fx, side: 'short' }), st({ ...fxs, r: 1.4, read_at: ago(50) + 12 * 6e4, lv: [...fxs.lv, { at: ago(3), stop: 1.0626, target: 1.0446 }] }), { log: [{ at: ago(3), do: 'stop', was: 1.0716, to: 1.0626, why: 'The bank blinked.' }, { at: ago(2), do: 'fix', was: { wrong: 'x' }, to: null, why: 'The date of the meeting was wrong.' }] }),
  row('neon', 3, 'open', body(), st()),
  row('neon', 2, 'open', body({ stop: undefined, target: undefined, odds: undefined, base: undefined, dp: 2, name: 'Zebra ETF', option: { quoted_at: new Date(ago(45)).toISOString(), legs: [{ cp: 'call', side: 'buy', level: 40, iv: .31 }, { cp: 'call', side: 'sell', level: 44, iv: .28 }], ends: [{ p: .5, pct: 95 }, { p: .5, pct: 112 }] } }), { entry: 40, entry_at: ago(40), entry_est: true, last_est: true, K: [{ cp: 'call', w: 1, k: 40 }, { cp: 'call', w: -1, k: 44 }], prem: 1.2, val: 1.5, vol: .3, ev: .6, r: .25, last: 41, last_at: ago(1) }),
  row('neon', 4, 'closed', body({ name: 'Zebra bonds', bet: 'Hedge of the data', hedge: { covers: 'Idea N3', cost: '0.5R', saves: 'About 2R', review: new Date(ago(20)).toISOString(), plan: 'Close after the number.' } }), st({ exit: 60000, exit_at: ago(40), exit_why: 'model', r: -.5 }), { log: [{ at: ago(41), do: 'keep', was: null, to: null, why: 'Number is late.' }] }),
  row('fable', 3, 'closed', body(), st({ exit: 64715, exit_at: ago(5), exit_why: 'target', r: 2 })), row('fable', 2, 'closed', body({ cls: 'Bonds' }), st({ exit: 59000, exit_at: ago(30), exit_why: 'stop', r: -1.2 })),
  row('neon', 1, 'closed', body({ ...fx, size: 2 }), st({ ...fxs, exit: 1.06, exit_at: ago(9), exit_why: 'model', r: -.15 })), row('fable', 1, 'void', body(), { void_why: 'the price was already past the stop' }), row('fable', 6, 'void', body(), { void_why: 'x', by: 5 })],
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
  for (const [w, h, scheme] of [[390, 844, 'light'], [375, 812, 'light'], [1280, 900, 'light'], [390, 844, 'dark']]) {
    const { p, errors } = await open(w, h, DATA, undefined, true, scheme), shot = (n, el) => shots && (el ? p.locator(el) : p).screenshot({ path: path.join(shots, `ideas_${n}_${w}_${scheme}.png`) });
    const fits = async (what, el = '.ideas-tab') => {
      assert.ok(await p.evaluate((q) => { const e = document.querySelector(q); return Math.max(document.documentElement.scrollWidth - innerWidth, e.scrollWidth - e.clientWidth); }, el) <= 0, `${what} fits ${w}px`);
      assert.doesNotMatch(await p.innerText(el), /undefined|NaN|\[object|Infinity|null/, what);
    };
    await fits('open'); await shot('open');
    assert.ok(await p.evaluate(() => [...document.querySelectorAll('.ti-table td')].every((c) => c.scrollWidth <= c.clientWidth + 1)), 'no cell runs into the next');
    assert.deepEqual(await p.$$eval('.ti-table thead th', (x) => x.map((y) => y.textContent)), ['No.', 'Trade idea', 'Entry date', 'Entry', 'Current', 'Stop', 'Take profit', 'Why']);
    assert.ok(await p.evaluate(() => [...document.querySelectorAll('.ti-table td:nth-child(n+3):nth-child(-n+7) span')].every((c) => c.getClientRects()[0].height < 1.7 * parseFloat(getComputedStyle(c).fontSize))), 'no price breaks into two lines');
    const ids = () => p.$$eval('.ti-table td:first-child', (x) => x.map((y) => y.textContent)), t = (i) => p.innerText(`.ti-table tbody tr:nth-child(${i})`);
    assert.deepEqual(await ids(), ['F5', 'F4', 'N3', 'N2']); assert.deepEqual(await p.$$eval('[data-set="who"]', (x) => x.map((y) => y.textContent)), ['Fable', 'Neon', 'Both']);
    assert.match(await t(1), /Buy at or below 7,310\.00, order good to[\s\S]*waiting[\s\S]*7,310\.0\s+order\s+7,331\.4\s+\d+ \w{3} \d\d:\d\d[\s\S]*1\.5 ATR[\s\S]*3 ATR/); assert.match(await t(2), /Short OKA\/YEN[\s\S]*\+1\.4R[\s\S]*1\.0626[\s\S]*1\.0500[\s\S]*moved/); assert.match(await t(3), /61,115\s+62,015[\s\S]*59,315\s+1\.5 ATR\s+64,715\s+3\.0 ATR/); assert.match(await t(4), /call spread 40\.00 \/ 44\.00[\s\S]*premium 1\.20\s+estimate\s+41\.00\s+premium 1\.50[\s\S]*\+2\.3R/);
    assert.match(await p.innerText('.ti-stats'), /6 entered, 1 profitable, 2 unprofitable, 3 still open, and 1 hedge/);
    await p.click('[data-why="F5"]'); await fits('once a day', '#tiSheet'); assert.match(await p.innerText('#tiSheet'), /Booked once a day\.[\s\S]*afternoon price of the first day on which that is at its level/); await shot('once'); await p.click('.ti-close');
    await p.click('[data-why="F4"]'); await fits('why', '#tiSheet'); await shot('why');
    const why = await p.innerText('#tiSheet'); assert.match(why, /Fundamental reason[\s\S]*Catalyst[\s\S]*Trigger[\s\S]*Seasonality[\s\S]*prove it wrong[\s\S]*Past, trend like now[\s\S]*no edge the target would come first 33%[\s\S]*Stop tightened from 1\.0716 to 1\.0626/); assert.match(why, /<b>no<\/b>/); assert.match(why, /On this page since[\s\S]*price feed showed 12 minutes later[\s\S]*Corrected .*The date of the meeting was wrong/);
    assert.equal(await p.locator('#tiSheet a[href^="javascript"]').count(), 0); await p.click('.ti-close');
    await p.click('[data-why="N2"]'); await fits('option', '#tiSheet'); assert.match(await p.innerText('#tiSheet'), /40\.00 at 31\.0%, 44\.00 at 28\.0%/); assert.match(await p.innerText('#tiSheet'), /estimate[\s\S]*New York was shut at that hour/); await p.click('.ti-close');
    await p.click('.ti-stats'); await fits('stats', '#tiSheet'); await shot('stats');
    const s = await p.innerText('#tiSheet'); assert.match(s, /Fable\s+Neon\s+Both\s+Entered\s+3\s+3\s+6/); assert.match(s, /Total\s+\+0\.8R\s+−0\.3R\s+\+0\.5R/); assert.match(s, /Only 3 closed/); assert.match(s, /Budget for the year\s+50\.0R\s+50\.0R\s+100\.0R[\s\S]*Still free\s+49\.0R\s+47\.2R\s+–/); assert.match(s, /Long zebras\s+1\.0R\s+2\.0R\s+3\.0R/); assert.match(s, /Hedges\s+–\s+0 of 1 won, −0\.5R/); assert.match(s, /Over 1R\s+–\s+0 of 1 won, −0\.3R/); await p.click('.ti-close');
    await p.click('[data-set="view"][data-to="closed"]'); await fits('closed'); assert.deepEqual(await ids(), ['F3', 'N1', 'F2', 'N4', 'F1']); assert.match(await t(1), /Target .* at 64,715 \+2\.0R/); assert.match(await t(5), /Not entered/); await shot('closed');
    await p.selectOption('select[data-set="sort"]', 'worst'); assert.equal((await ids())[0], 'F2');
    await p.click('[data-set="who"][data-to="neon"]'); assert.deepEqual(await ids(), ['N4', 'N1']); await p.click('[data-why="N4"]'); await fits('hedge', '#tiSheet'); assert.match(await p.innerText('#tiSheet'), /Hedge: Long Zebra bonds[\s\S]*Covers: Idea N3[\s\S]*looked at again and kept/i); await p.click('.ti-close'); await p.selectOption('select[data-set="cls"]', 'Bonds'); assert.match(await p.innerText('.ti-empty'), /No closed idea/);
    await p.click('[data-set="who"][data-to=""]'); await p.selectOption('select[data-set="cls"]', ''); await p.click('[data-set="view"][data-to="changes"]'); await fits('changes'); assert.doesNotMatch(await p.innerText('.ideas-tab'), /date of the meeting was wrong/); await shot('changes');
    const c = await p.innerText('.ideas-tab'); assert.match(c, /The bank blinked/); assert.match(c, /Fable 5\.2, New York round: no new idea, 1 changed/); assert.doesNotMatch(c, /59,000/); await p.selectOption('select[data-set="since"]', '3'); assert.match(await p.innerText('.ideas-tab'), /Stopped at 59,000, −1\.2R/);
    await p.click('[data-set="view"][data-to="comments"]'); await fits('comments'); await shot('comments');
    const m = await p.innerText('.ideas-tab'); assert.match(m, /Zebras ran\.[\s\S]*My positions\s+F4 Short OKA\/YEN[\s\S]*Nothing changes[\s\S]*Watching[\s\S]*A close above 65,000/); assert.match(m, /The desk[\s\S]*Past stampedes/); assert.match(m, /<i>quiet<\/i>/); assert.doesNotMatch(m, /An idea enters/);
    assert.equal(await p.locator('.ti-remark a[href^="javascript"]').count(), 0); assert.equal(await p.locator('.ti-bar select').count(), 0);
    const tops = await p.$$eval('.ti-remarks', (x) => [...x[0].children].map((y) => Math.round(y.getBoundingClientRect().top))); assert.equal(tops[0] === tops[1], w > 800, 'side by side only where there is room');
    await p.click('.ti-past summary'); assert.match(await p.innerText('.ti-past'), /Old grass/); await p.click('.ti-pos .ti-link'); assert.match(await p.innerText('#tiSheet'), /Short OKA/); await p.click('.ti-close');
    await p.click('[data-set="who"][data-to="neon"]'); assert.doesNotMatch(await p.innerText('.ideas-tab'), /Zebras ran/);
    assert.deepEqual(errors, []);
  }
  const old = await open(390, 844, { ideas: [row('neon', 1, 'open', body(), st({ last_at: ago(24 * 9) })), row('neon', 2, 'open', body(), st())], rounds: [] }); assert.equal(await old.p.locator('.ti-table em').count(), 2, 'in the row and on the price itself'); assert.match(await old.p.innerText('.ti-table em'), /stale by [67] days/);
  const two = await open(390, 844, { ideas: [row('neon', 2, 'open', body({ name: 'US 2s10s', kind: 'curve', dp: 1, cls: 'Rates', note: 'Equal DV01 zebra.' }), st({ entry: -1.5, last: 3, atr: 3, loss: 1.2, lv: [{ at: ago(30), stop: -4.5, target: 4.5 }] })), row('neon', 1, 'open', body({ name: 'Zebra against Horse', kind: 'ratio', dp: 6, side: 'short' }), st({ entry: 3.765432, last: 3.7, lv: [{ at: ago(30), stop: 3.8, target: 3.6 }] }))], rounds: [] });
  const tw = await two.p.innerText('.ti-table'); assert.match(tw, /US 2s10s steepener/); assert.match(tw, /-1\.5 bp/); assert.match(tw, /Short Zebra against Horse/); assert.match(tw, /3\.7654/);
  await two.p.click('[data-why="N2"]'); assert.match(await two.p.innerText('#tiSheet'), /Equal DV01 zebra[\s\S]*loses 1\.20R on average/);
  await old.p.evaluate(() => { document.querySelector('.ideas-tab').kept = 1; window.__calls.length = 0; const n = Date.now; Date.now = () => n() + 6 * 60000; window.dispatchEvent(new Event('focus')); });
  await old.p.waitForFunction(() => window.__calls.includes('dash_ideas')); await old.p.waitForTimeout(300); assert.equal(await old.p.evaluate(() => document.querySelector('.ideas-tab').kept), 1, 'read again, nothing new, page left alone');
  await old.p.evaluate(() => { const n = Date.now; Date.now = () => n() + 4 * 864e5; window.dispatchEvent(new Event('focus')); }); await old.p.waitForFunction(() => document.querySelectorAll('.ti-table em').length === 4);
  const e = await open(390, 844, { ideas: [], rounds: [] }); assert.match(await e.p.innerText('.ideas-tab'), /No idea yet[\s\S]*/); await e.p.click('.ti-stats'); assert.doesNotMatch(await e.p.innerText('#tiSheet'), /NaN|undefined|null/);
  const { p } = await open(1280, 900, DATA, 'https://desk.test/?view=all&k=' + 'k'.repeat(32), false); // the whole-dashboard link
  assert.deepEqual((await p.evaluate(() => window.__calls)).filter((c) => /ideas/.test(c)), ['dash_share_all:dash_ideas']);
  await browser.close(); console.log('trade ideas tab ok');
})().catch((e) => { console.error(e); process.exit(1); });
