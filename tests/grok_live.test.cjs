// The Grok tab (owner's ask, 25 Dec 2026): live list, refresh, earlier mails, morning report, share link. Made-up rows only.
// Run: node tests/grok_live.test.cjs   (needs playwright; SHOTS=/some/dir also saves phone and desktop pictures)
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const site = path.join(__dirname, '..', 'site');
const at = (min) => new Date(Date.parse('2026-12-25T09:58:00Z') - min * 60000).toISOString();
const long = 'Made-up finding with enough words to run over several lines on a phone screen, as the real ones do.';
const live = (n, min, source = 'finds') => ({ gmail_id: 'm' + n, family: 'groklive', source, d: at(min).slice(0, 10), subject: `GROK FINDS · Fri 25 Dec · ${n} items`, sent_at: at(min), parsed_at: at(min),
  sections: [{ title: '', html: `<p>Intro ${n}</p><h3>Head ${n}</h3><ul><li><strong>${long}</strong> <a href="https://x.com/a/status/${n}">@a</a></li><li>${long}</li></ul>` }] });
const report = { gmail_id: 'r1', family: 'grok', source: 'grokbot', d: '2026-12-25', subject: 'Grok Bot — GROK FULL CONSOLIDATED — 25 Dec 2026', sent_at: at(659), parsed_at: at(658), sections: [] };
// A sweep that compared nothing says "0 gaps" in its subject; one that did compare keeps its count.
const missed = (n, min, html) => ({ ...live(n, min, 'missed'), subject: 'DESK INPUT — Grok missed — 25 Dec 2026 · 0 gaps', sections: [{ title: '', html }] });
const ROWS = [live(40, 0), live(39, 18, 'data_apac'), live(38, 72, 'asia_colour'), report, { ...live(103, 690, 'viral'), subject: 'VIRAL FINTWIT · FX · Fri 25 Dec 06:28 SGT · 3 posts' }, ...Array.from({ length: 35 }, (_, i) => live(37 - i, 700 + i * 30))];

(async () => {
  const browser = await chromium.launch();
  async function open(url, { session = true, width = 390, scale = 1 } = {}) {
    const page = await (await browser.newContext({ viewport: { width, height: 844 }, deviceScaleFactor: scale })).newPage();
    const errors = []; page.on('pageerror', (e) => errors.push(String(e)));
    await page.clock.setFixedTime(new Date('2026-12-25T10:05:00Z'));
    await page.addInitScript(() => { localStorage.setItem('tab', 'grok'); localStorage.setItem('visitorName', 'Ann'); });
    const stub = `window.__rows=${JSON.stringify(ROWS)};window.__calls=[];window.__fail=false;window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:${session ? "{user:{email:'o@example.test'}}" : 'null'}}}),onAuthStateChange(){},signOut:async()=>({})},
      rpc:async(fn,a)=>{window.__calls.push(fn);
        if(fn==='dash_grok_live'){if(window.__fail)return{data:null,error:{message:'no'}};return{data:window.__rows.filter(r=>!a.p_before||r.sent_at<a.p_before).slice(0,a.p_limit),error:null};}
        if(/feed_index$/.test(fn))return{data:a.p_family==='grok'?[{d:'2026-12-25',sources:['grokbot']}]:[],error:null};
        if(/_feed$/.test(fn))return{data:a.p_family==='grok'?[{gmail_id:'r1',family:'grok',source:'grokbot',d:a.p_d,subject:'s',sent_at:'2026-12-24T22:59:00Z',intro:'',sections:[{title:'NETWORK PULSE A',html:'<p>Morning text</p>'}]}]:[],error:null};
        return{data:fn==='dash_index'?{digests:[],book:{}}:[],error:null};}})};`;
    await page.route('**/*', (route) => {
      const u = new URL(route.request().url());
      if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname.slice(1));
      if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) return route.fulfill({ status: 404, body: '' });
      return route.fulfill({ contentType: /\.html$/.test(f) ? 'text/html' : /\.css$/.test(f) ? 'text/css' : 'text/javascript', body: fs.readFileSync(f) });
    });
    await page.goto(url);
    return { page, errors };
  }
  try {
    const { page, errors } = await open('https://desk.test/');
    const heads = () => page.$$eval('#gkList .card', (x) => x.map((c) => (c.querySelector('summary') || c).textContent.replace(/\s+/g, ' ').trim()));
    await page.waitForSelector('#gkList .card');
    let h = await heads();
    assert.equal(h.length, 25);
    assert.deepEqual(h.slice(0, 5), ['17:58 · Finds 40 items', '17:40 · Data · Asia 39 items', '16:46 · Asia colour 38 items', '06:59 · Morning report Open', '06:28 · Viral posts · FX 3 posts']);
    assert.match(await page.textContent('#gkList h2'), /Today, Fri 25 Dec/);
    assert.match(await page.textContent('#grokNote'), /Last email 7m ago · checked 18:05 SGT/);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'no sideways scroll');
    // The next mail goes on top; a mail he closed stays closed; earlier ones follow on request.
    await page.click('#gkList summary');
    await page.evaluate((r) => { window.__rows.unshift(r); }, live(41, -5));
    await page.click('#mainTabs [data-tab="grok"]');
    await page.waitForFunction(() => document.querySelectorAll('#gkList .card').length === 26);
    h = await heads(); assert.equal(h[0], '18:03 · Finds 41 items'); assert.equal(h[1], '17:58 · Finds 40 items');
    assert.deepEqual(await page.$$eval('#gkList details', (x) => x.slice(0, 3).map((d) => d.open)), [true, false, true]);
    await page.click('#gkMore');
    await page.waitForFunction(() => document.querySelectorAll('#gkList .card').length === 41);
    assert.equal(await page.isVisible('#gkMore'), false);
    assert.equal(new Set(await page.$$eval('#gkList > div', (x) => x.map((d) => d.dataset.id))).size, await page.$$eval('#gkList > div', (x) => x.length));
    // Ten new ones at once are more than a repeat check asks for: the list starts again, with no gap.
    await page.evaluate((r) => { window.__rows.unshift(...r); }, Array.from({ length: 10 }, (_, i) => live(60 - i, -30 + i)));
    await page.click('#mainTabs [data-tab="grok"]');
    await page.waitForFunction(() => /60 items/.test(document.querySelector('#gkList .card').textContent));
    h = await heads(); assert.equal(h.length, 25); assert.ok(/51 items/.test(h[9]) && /41 items/.test(h[10]), h[10]);
    await page.evaluate((r) => { window.__rows.unshift(...r); }, [missed(71, -45, '<p>Page not here, so no comparison was run.</p>'), missed(70, -40, '<p>Compared with the page.</p>')]);
    await page.click('#mainTabs [data-tab="grok"]');
    await page.waitForFunction(() => /Missed by the page/.test(document.querySelector('#gkList .card').textContent));
    h = await heads(); assert.match(h[0], /Missed by the page no comparison run$/); assert.match(h[1], /Missed by the page 0 gaps$/);
    await page.evaluate(() => { window.__rows.splice(0, 2); });
    // A failed check leaves the list and says so.
    await page.evaluate(() => { window.__fail = true; }); await page.click('#mainTabs [data-tab="grok"]');
    await page.waitForFunction(() => /Could not check/.test(document.querySelector('#grokNote').textContent));
    assert.equal((await heads()).length, 27); await page.evaluate(() => { window.__fail = false; });
    // The morning report opens from its line and from the button; the tab goes back to the list.
    await page.click('#gkList [data-report]');
    await page.waitForFunction(() => /Morning text/.test(document.querySelector('#feedBody').textContent));
    assert.equal(await page.isVisible('#view-scores'), false); assert.equal(await page.isVisible('#feedDate'), true);
    await page.click('#grokBar [data-g="live"]'); assert.equal(await page.isVisible('#gkList'), true); assert.equal(await page.isVisible('#view-feed'), false);
    await page.click('#mainTabs [data-tab="themes"]'); assert.equal(await page.isVisible('#grokBar'), false);
    assert.deepEqual(errors, []);
    // The Grok share link keeps the report and never asks for the live list.
    const s = await open('https://desk.test/?view=grok&k=' + 'k'.repeat(32), { session: false });
    await s.page.waitForFunction(() => /Morning text/.test(document.querySelector('#feedBody').textContent));
    assert.equal(await s.page.isVisible('#grokBar'), false);
    assert.equal((await s.page.evaluate(() => window.__calls)).includes('dash_grok_live'), false);
    assert.deepEqual(s.errors, []);
    if (process.env.SHOTS) for (const [name, width] of [['phone', 390], ['desktop', 1280]]) {
      const p = (await open('https://desk.test/', { width })).page; await p.waitForSelector('#gkList .card');
      await p.screenshot({ path: path.join(process.env.SHOTS, `grok_${name}.png`) });
    }
    console.log('grok live tab: all checks passed');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
