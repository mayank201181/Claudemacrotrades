// Studies tab: three makers, plain summaries, full findings, runs with no summary yet, search. Made-up rows, no network.
// node tests/studies_browser.cjs [SCREENSHOT_DIR] [DATA_JSON]
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const site = path.join(__dirname, '..', 'site'), shots = process.argv[2], real = process.argv[3];
const DATA = real ? JSON.parse(fs.readFileSync(real, 'utf8')) : {
  generated_utc: '2026-12-27T00:00Z',
  runs: [
    { id: 'C90', date: '2026-12-20', title: 'C90 zebra futures', pr: [7], items: ['Zebra futures rose 4 of 9 <b>times</b>.'] },
    { id: 'C91', date: '2026-12-21', title: 'C91 not summarised', pr: [], items: ['Okapi line.'] },
    { id: null, date: '2026-12-19', title: 'Giraffe check (Claude desk checks)', pr: [], items: ['Giraffe line.'] },
  ],
  scans: [
    { run: 'D90', date: '2026-12-20', topic: 'Zebra', headline: 'Zebra up after rain', n: 5, assets: ['ZBR'], caveat: 'thin' },
    { run: 'D91', date: '2026-12-22', topic: 'Lion', headline: 'Lion flat', n: null, assets: [], caveat: '' },
  ],
  studies: [
    { id: 'C90', by: 'codex', d: '2026-12-20', title: 'Do zebra futures trend?', what: 'Nine rainy weeks.', take: 'No particular relationship.', tag: 'No link', runs: ['C90', 'D90'] },
    { id: 'G1', by: 'gemini', d: '2026-12-22', title: 'Zebra supply', what: 'Web reading.', take: 'Supply is tight.', tag: 'Web research', links: [{ t: 'Read', u: 'https://example.test/d' }, { t: 'Bad', u: 'javascript:alert(1)' }] },
    { id: 'O1', by: 'opus', d: '2026-12-18', title: 'Giraffe', what: 'Two tests.', take: 'Weak.', tag: 'Weak lead', runs: ['Giraffe check'] },
  ],
};

(async () => {
  const browser = await chromium.launch();
  const page = async (width, height) => {
    const p = await (await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 })).newPage();
    const errors = []; p.on('pageerror', (e) => errors.push(String(e)));
    await p.addInitScript(() => localStorage.setItem('tab', 'research'));
    const stub = `window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{user:{email:'o@example.test'}}}}),onAuthStateChange(){},signOut:async()=>({})},
      rpc:async(fn)=>({data:fn==='dash_research'?${JSON.stringify(DATA).replace(/</g, '\\u003c')}:fn==='dash_index'?{digests:[],book:{}}:fn==='dash_trades'?{trades:[],book:{}}:[],error:null})})};`;
    await p.route('**/*', (route) => {
      const u = new URL(route.request().url());
      if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname.slice(1));
      if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) return route.fulfill({ status: 404, body: '' });
      return route.fulfill({ contentType: /\.html$/.test(f) ? 'text/html' : /\.css$/.test(f) ? 'text/css' : 'text/javascript', body: fs.readFileSync(f) });
    });
    await p.goto('https://desk.test/');
    await p.waitForSelector('.studies-tab .st-card');
    return { p, errors };
  };
  for (const [w, h] of [[390, 844], [1280, 900]]) {
    const { p, errors } = await page(w, h);
    const wide = () => p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    for (const by of ['codex', 'gemini', 'opus']) {
      await p.click(`#stBy [data-by="${by}"]`);
      if (shots) await p.screenshot({ path: path.join(shots, `studies_${by}_${w}.png`) });
      await p.evaluate(() => document.querySelectorAll('.st-card details').forEach((d) => { d.open = true; }));
      assert.ok(await wide() <= 0, `${by} fits ${w}px`);
      assert.doesNotMatch(await p.innerText('.studies-tab'), /undefined|NaN|\[object/);
    }
    if (!real) {
      const titles = () => p.$$eval('.st-card h3', (x) => x.map((y) => y.textContent));
      await p.click('#stBy [data-by="codex"]');
      assert.deepEqual(await titles(), ['D91 daily scan', 'C91 not summarised', 'Do zebra futures trend?']);
      assert.match(await p.innerText('[data-study="codex|C90"]'), /Studied: Nine rainy weeks\.[\s\S]*Takeaway: No particular relationship\.[\s\S]*4 of 9 <b>times<\/b>[\s\S]*Zebra up after rain n 5 ZBR Caveat: thin[\s\S]*files #7/);
      assert.match(await p.innerText('[data-study="codex|C91"]'), /not written yet[\s\S]*Okapi line/);
      await p.click('#stTags [data-tag="No link"]');
      assert.deepEqual(await titles(), ['Do zebra futures trend?']);
      await p.fill('#stQ', 'zebra');
      assert.deepEqual(await p.$$eval('#stBy small', (x) => x.map((y) => y.textContent)), ['1', '1', '0']);
      await p.click('#stBy [data-by="gemini"]');
      assert.deepEqual(await p.$$eval('.st-links a', (x) => x.map((y) => y.href)), ['https://example.test/d']);
      await p.fill('#stQ', 'two tests');
      assert.equal(await p.getAttribute('#stBy [data-by="opus"]', 'aria-selected'), 'true', 'a search goes to the button that has the hit');
      await p.fill('#stQ', '');
      await p.click('#stBy [data-by="opus"]');
      assert.match(await p.innerText('.st-card'), /Takeaway: Weak\.[\s\S]*Giraffe line/);
      // The dashboard search lands on a line inside closed findings, on the right maker's tab.
      await p.click('#searchBtn');
      await p.fill('#searchBox input', 'up after rain');
      await p.click('#searchOut >> text=up after rain');
      await p.waitForFunction(() => document.querySelector('[data-study="codex|C90"] details')?.open);
      assert.equal(await p.getAttribute('#stBy [data-by="codex"]', 'aria-selected'), 'true');
    }
    assert.deepEqual(errors, []);
    await p.context().close();
  }
  await browser.close();
  console.log('ok');
})().catch((e) => { console.error(e); process.exit(1); });
