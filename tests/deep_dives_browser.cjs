// Deep dives tab: call log closed on top with its record, every day in the list under its headline, the summary in plain sight,
// the note closed under it; older notes without IN SHORT keep their form. Made-up rows, no network.
// node tests/deep_dives_browser.cjs [SCREENSHOT_DIR] [ROWS_JSON]
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const site = path.join(__dirname, '..', 'site'), shots = process.argv[2], real = process.argv[3];
const row = (d, subject, sections) => ({ d, family: 'deepdive', source: 'opus', gmail_id: d, subject, sent_at: `${d}T08:50:00Z`, intro: '', sections });
const ROWS = real ? JSON.parse(fs.readFileSync(real, 'utf8')) : [
  row('2026-12-10', 'DEEP DIVE — Zebra flow: no signal [Opus]', [
    { title: 'IN SHORT', html: '<p><b>The zebra reset is <i>no</i> signal &amp; okapi is the wrong place.</b></p><ul><li><b>Tested:</b> 4 of 9.</li></ul>' },
    { title: 'ANSWER', html: '<p>Zebra answer.</p>' }, { title: 'TESTED MODEL', html: '<p>Zebra model.</p>' },
    { title: 'CALL LOG', html: '<table><tr><td>Zebra</td><td>OPEN</td></tr><tr><td colspan="2">Record: 2 right, 1 wrong, 4 open</td></tr></table>' }]),
  row('2026-12-07', 'DEEP DIVE — Lion: flat [Opus]', [{ title: 'ANSWER', html: '<p>Lion answer.</p>' }, { title: 'CALL LOG', html: '<p>old log</p>' }]),
  row('2026-12-03', 'DEEP DIVE — Giraffe [Opus]', [{ title: 'IN SHORT', html: '<p><b>Giraffes are tall.</b></p><ul><li>Yes.</li></ul>' }, { title: '', html: '<p>Whole giraffe note.</p>' }]),
];

(async () => {
  const browser = await chromium.launch();
  for (const [w, h] of [[390, 844], [1280, 900]]) {
    const p = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage();
    const errors = []; p.on('pageerror', (e) => errors.push(String(e)));
    const stub = `const R=${JSON.stringify(ROWS).replace(/</g, '\\u003c')};window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{user:{email:'o@example.test'}}}}),onAuthStateChange(){},signOut:async()=>({})},
      rpc:async(fn,a)=>({data:fn==='dash_index'?{digests:[],book:{}}:a?.p_family!=='deepdive'?[]:fn==='dash_feed_index'?R.map(r=>({d:r.d,sources:['opus'],sent_at:r.sent_at})):fn==='dash_feed'?R.filter(r=>r.d===a.p_d):[],error:null})})};`;
    await p.route('**/*', (route) => {
      const u = new URL(route.request().url());
      if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname.slice(1));
      if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) return route.fulfill({ status: 404, body: '' });
      return route.fulfill({ contentType: /\.html$/.test(f) ? 'text/html' : /\.css$/.test(f) ? 'text/css' : 'text/javascript', body: fs.readFileSync(f) });
    });
    await p.goto('https://desk.test/');
    await p.click('#mainTabs [data-group="sources"]'); await p.click('#sourceTabs [data-tab="deepdive"]');
    await p.waitForSelector('#feedBody > .card');
    if (shots) await p.screenshot({ path: path.join(shots, `deepdives_${w}.png`) });
    const cards = await p.$$eval('#feedBody > .card > details', (x) => x.map((d) => ({ open: d.open, line: d.querySelector('summary').textContent, inner: [...d.querySelectorAll('details')].map((y) => [y.querySelector('summary').textContent, y.open]) })));
    assert.equal(cards.length, ROWS.length + 1);
    assert.deepEqual(cards.map((c) => c.open), cards.map((c, i) => i === 1), 'only the newest note is open, the call log is closed');
    if (!real) {
      assert.match(cards[0].line, /^Call log every call .* · 2 right, 1 wrong, 4 open · as of Thu, 10 Dec/);
      assert.equal(cards[1].line, 'Thu, 10 Dec · The zebra reset is no signal & okapi is the wrong place.');
      assert.deepEqual(cards[1].inner, [['ANSWER', false], ['TESTED MODEL', false]]);
      assert.equal(cards[2].line, 'Mon, 07 Dec · Lion: flat');
      assert.deepEqual(cards[2].inner, [['ANSWER', true]]);
      assert.deepEqual(cards[3].inner, [['The full note', false]]);
      assert.match(await p.innerText('#feedBody'), /Tested: 4 of 9/);
      await p.click('#feedBody > .card:nth-child(4) > details > summary');
      assert.ok(await p.isVisible('text=Yes.'));
      await p.click('#feedBody > .card:nth-child(1) > details > summary');
      assert.ok(await p.isVisible('#feedBody >> text=OPEN'));
    }
    await p.evaluate(() => document.querySelectorAll('#feedBody details').forEach((d) => { d.open = true; }));
    assert.ok(await p.evaluate(() => document.documentElement.scrollWidth - innerWidth) <= 0, `fits ${w}px`);
    assert.deepEqual(errors, []);
  }
  await browser.close();
  console.log('deep dives: log closed, days by headline, summary in sight, note closed OK');
})().catch((e) => { console.error(e); process.exit(1); });
