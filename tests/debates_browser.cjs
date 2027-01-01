// Themes tab (lasting debates, 27 Dec 2026): reasons with who gives them, latest views, longest held. Made-up rows.
// node tests/debates_browser.cjs [SCREENSHOT_DIR] [DATA_JSON]
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const site = path.join(__dirname, '..', 'site'), shots = process.argv[2], real = process.argv[3];
const ago = (n) => new Date(Date.now() + 8 * 36e5 - n * 864e5).toISOString().slice(0, 10);
const v = (n, s, r, d, x = {}) => ({ n, a: 'Zoo Weekly', d, s, r, t: `${n} says so.`, u: 'https://example.test/v', since: '', was: '', ...x });
const DATA = real ? JSON.parse(fs.readFileSync(real, 'utf8')) : {
  d: ago(0), since: '2026-12-01', before: { 'zebra|a1': 1, 'zebra|a2': 1, 'zebra|b1': 1 },
  themes: [
    { k: 'quiet', name: 'Quiet', q: 'Still here?', sides: [{ t: 'Yes', why: [] }, { t: 'No', why: [] }], voices: [v('Kim', 'a', [], ago(90))] },
    { k: 'zebra', name: 'Zebra prices', q: 'Up or down?', sides: [{ t: 'Up', why: [['a2', 'Rain'], ['a1', 'Fewer zebras <b>now</b>'], ['a3', 'Nobody says this']] }, { t: 'Down', why: [['b1', 'More zebras']] }],
      voices: [v('Ann', 'a', ['a1', 'a2'], ago(7)), v('Bob', 'a', ['a1'], ago(5), { since: '2025-03-04', y: 'Saw <i>none</i> at the zoo.' }), v('Cid', 'a', ['a1'], ago(17), { was: 'down on rain', c: ago(3) }),
        ...'DEFG'.split('').map((n, i) => v(n + 'x', 'a', [], ago(26 - i), { u: 'javascript:alert(1)', y: ['', 'none', 'unread', 'Price.'][i] })), v('Zed', 'a', ['a2'], ago(40), { was: 'down' }), v('Hal', 'b', ['b1'], ago(6), { since: '2024-01-02' })] },
    { k: 'okapi', name: 'Okapi', q: 'Rare?', track: [{ t: 'Odds <i>', v: '9%', d: ago(1), u: 'https://example.test/o' }, { t: 'Herds', v: '4', d: ago(6), u: 'javascript:alert(1)' }], sides: [{ t: 'Yes', why: [] }, { t: 'No', why: [] }], voices: [v('Ida', 'a', [], ago(3)), v('Jo', 'b', [], ago(33))] },
  ],
};

(async () => {
  const browser = await chromium.launch();
  const page = async (width, height, url = 'https://desk.test/', session = true) => {
    const p = await (await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 })).newPage();
    const errors = []; p.on('pageerror', (e) => errors.push(String(e)));
    await p.addInitScript(() => { localStorage.setItem('tab', 'debates'); localStorage.setItem('visitorName', 'Ann'); localStorage.setItem('tradesDevice', 'd'.repeat(32)); });
    const stub = `window.__calls=[];window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:${session ? "{user:{email:'o@example.test'}}" : 'null'}}}),onAuthStateChange(){},signOut:async()=>({})},
      rpc:async(fn,a)=>{window.__calls.push(fn+(a&&a.p_fn?':'+a.p_fn:''));if(a&&a.p_fn)fn=a.p_fn;return {data:fn==='dash_debates'?${JSON.stringify(DATA).replace(/</g, '\\u003c')}:fn==='dash_index'?{digests:[],book:{}}:fn==='dash_trades'?{trades:[],book:{}}:/access$/.test(fn)?'approved':[],error:null}}})};`;
    await p.route('**/*', (route) => {
      const u = new URL(route.request().url());
      if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname.slice(1));
      if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) return route.fulfill({ status: 404, body: '' });
      return route.fulfill({ contentType: /\.html$/.test(f) ? 'text/html' : /\.css$/.test(f) ? 'text/css' : 'text/javascript', body: fs.readFileSync(f) });
    });
    await p.goto(url);
    return { p, errors };
  };
  for (const [w, h] of [[390, 844], [1280, 900]]) {
    const { p, errors } = await page(w, h);
    await p.waitForSelector('.db-theme');
    const fits = async (what) => {
      assert.ok(await p.evaluate(() => document.documentElement.scrollWidth - innerWidth) <= 0, `${what} fits ${w}px`);
      assert.doesNotMatch(await p.innerText('.debates-tab'), /undefined|NaN|\[object/);
    };
    await fits('list');
    if (shots) await p.screenshot({ path: path.join(shots, `debates_list_${w}.png`) });
    for (const t of DATA.themes) {
      await p.click(`[data-theme-key="${t.k}"]`);
      const n = await p.evaluate(() => new Set([...document.querySelectorAll('.db-why .db-voices li > div:first-child > b')].map((b) => b.textContent)).size);
      assert.equal(n, new Set(t.voices.map((x) => x.n)).size, `${t.k}: everyone stands under a reason, Other reasons or No reason found`);
      await p.evaluate(() => { document.querySelector('.db-why').open = true; });
      await fits(t.k);
      if (shots && t.k === (real ? 'dollar' : 'zebra')) await p.screenshot({ path: path.join(shots, `debates_theme_${w}.png`), fullPage: true });
      await p.evaluate(() => { document.querySelectorAll('.db-why').forEach((d) => { d.open = false; }); });
      await p.waitForTimeout(20);
      await p.click('.db-back');
    }
    if (!real) {
      const wide = (sel) => p.$$eval(sel, (x) => x.map((y) => Math.round(y.getBoundingClientRect().width)));
      const [up, down] = await wide('[data-theme-key="zebra"] .db-bar'), [okapi, none] = await wide('[data-theme-key="okapi"] .db-bar');
      assert.ok(up > 0 && Math.abs(up / down - 7) < .3 && okapi === down && none === 0, `bars as long as the people, one scale for all themes: ${[up, down, okapi, none]}`);
      assert.match(await p.innerText('[data-theme-key="zebra"]'), /7 Up\s+Fewer zebras <b>now<\/b>\s+1 Down/);
      assert.deepEqual(await p.$$eval('.db-theme', (x) => x.map((y) => y.dataset.themeKey)), ['zebra', 'okapi', 'quiet'], 'a quiet theme moves down and stays');
      await p.click('[data-theme-key="okapi"]');
      assert.match((await p.innerText('.db-track')).replace(/\s+/g, ' '), /^Tracked daily: Odds <i>: 9% \(\d+ \w+\) · Herds: 4 \(\d+ \w+, stale by 6 days\)$/);
      assert.equal(await p.locator('.db-track a').count(), 1);
      await p.click('.db-back');
      await p.click('[data-theme-key="zebra"]');
      assert.equal(await p.locator('.db-track').count(), 0, 'no such line on a theme without tracked figures');
      const why = await p.$$eval('.db-why summary', (x) => x.map((y) => y.textContent.replace(/\s+/g, ' ').trim()));
      assert.deepEqual(why, ['Fewer zebras <b>now</b> 3 people, +2 since 1 Dec', 'Rain 1 person, 1 old', 'Other reasons 1 person', 'No reason found 3 people', 'More zebras 1 person'], 'most people first, then other reasons, none last, unused reasons gone');
      assert.deepEqual((await p.$$eval('.db-why .db-bar', (x) => x.map((y) => y.style.width))), ['100%', '33.3%', '33.3%'], 'reasons on one scale for both sides, no bar where no reason was given');
      await p.click('.db-why summary');
      const said = Object.fromEntries(await p.$$eval('.db-two >> nth=1 >> li', (x) => x.map((y) => [y.querySelector('b').textContent, y.querySelector('.db-because')?.textContent ?? ''])));
      assert.deepEqual([said.Bob, said.Ann, said.Gx, said.Fx, said.Ex], ['Why: Saw <i>none</i> at the zoo.', '', 'Why: Price.', '', ''], 'a Why line only where the person gave the reason, else no line');
      assert.deepEqual(await p.$$eval('.db-why[open] li > div:first-child > b', (x) => x.map((y) => y.textContent)), ['Bob', 'Ann', 'Cid']);
      const names = (i) => p.$$eval('.db-two', (x, i) => [...x[i].querySelectorAll('section:first-child li > div:first-child > b')].map((y) => y.textContent), i);
      assert.deepEqual(await names(1), ['Cid', 'Bob', 'Ann', 'Gx', 'Fx', 'Ex'], 'a changed mind first, then the newest, six at a time');
      await p.click('[data-more="zebra|new0"]');
      assert.deepEqual((await names(1)).slice(-2), ['Dx', 'Zed'], 'an old view last, a changed mind or not');
      assert.equal(await p.locator('.db-two >> nth=1').locator('.db-old').count(), 1);
      assert.deepEqual(await p.$$eval('.db-why[open]', (x) => x.length), 1, 'the opened reason stays open');
      assert.deepEqual(await names(2), ['Bob']);
      assert.match(await p.innerText('.db-two >> nth=2'), /same view since Mar 2025/);
      assert.match(await p.innerText('.db-was >> nth=0'), /Changed\. Was: down on rain/);
      assert.equal(await p.locator('.debates-tab a[href^="javascript"]').count(), 0);
      assert.doesNotMatch(await p.innerText('.debates-tab'), /wrong if/i);
    }
    assert.deepEqual(errors, []);
  }
  // The whole-dashboard link shows the same tab (28 Dec 2026) and asks for it through its own door.
  const { p } = await page(1280, 900, 'https://desk.test/?view=all&k=' + 'k'.repeat(32), false);
  await p.waitForSelector('.db-theme');
  assert.equal(await p.isVisible('#mainTabs [data-tab="debates"].active'), true);
  assert.deepEqual((await p.evaluate(() => window.__calls)).filter((c) => /debates/.test(c)), ['dash_share_all:dash_debates']);
  await browser.close();
  console.log('debates tab ok');
})().catch((e) => { console.error(e); process.exit(1); });
