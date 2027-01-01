// Search (owner's ask, 25 Dec 2026): hits by tab, dates, the way to a hit, the phone bar, share links. Made-up rows only.
// Run: node tests/search.test.cjs   (needs playwright; SHOTS=/some/dir also saves phone and desktop pictures)
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const site = path.join(__dirname, '..', 'site');
const feedRow = (family, source, d, html, id) => ({ gmail_id: id || `${family}${source}${d}`, family, source, d, subject: `${source} ${d}`, sent_at: `${d}T00:10:00Z`, parsed_at: `${d}T00:11:00Z`, intro: '', sections: [{ title: 'Takeaways', html }] });
const filler = Array.from({ length: 40 }, (_, i) => `<p>Filler line ${i} about nothing.</p>`).join('');
const page = (word) => `<h2>Themes of the day</h2><h3>New (1)</h3><p><b>1. First headline</b> text on ${word}<br>small line</p><h3>Second day (1)</h3><p><b>2. Older headline</b> zebra intervention near 160 in USD/JPY<br>small line</p>`;
const FEEDS = [
  feedRow('youtube', 'opus', '2026-12-25', `${filler}<ul><li>Zebra strategist sees gold higher.</li></ul>`), feedRow('youtube', 'opus', '2026-12-24', '<ul><li>Old zebra call on copper.</li></ul>'),
  feedRow('podcast', 'opus', '2026-12-25', '<p>USDJPY talk &lt;img src=x onerror=boom()&gt; zebra</p>'), feedRow('substack', 'claude', '2026-12-20', '<p>zebra from Substack</p>'),
  feedRow('deepdive', 'opus', '2026-12-24', '<p>Deep zebra dive</p>'), feedRow('grok', 'grokbot', '2026-12-25', '<p>Morning zebra report</p>'),
  { ...feedRow('takeaways', 'opus_writer', '2026-12-25', page('giraffe')), sections: [{ title: '', html: page('giraffe') }] },
  { ...feedRow('takeaways', 'antigravity_opus_writer', '2026-12-24', ''), sections: [{ title: '', html: '<h2>Themes of the day</h2><h3>New (1)</h3><p><b>1. Okapi headline</b> from Hybrid<br>small line</p>' }] },
];
const GROK = Array.from({ length: 60 }, (_, i) => ({ gmail_id: 'g' + i, family: 'groklive', source: 'finds', d: '2026-12-25', subject: `GROK FINDS · Fri 25 Dec · ${i} items`,
  sent_at: new Date(Date.parse('2026-12-25T09:58:00Z') - i * 600000).toISOString(), parsed_at: '2026-12-25T10:00:00Z', sections: [{ title: '', html: `<p>Mail ${i}${i === 40 ? ' zebra far down' : ''}</p>` }] }));
const MOVES = { version: 1, asof: '2026-12-23', built_at: '2026-12-25T00:00:00Z', horizons: [1, 2, 5, 10, 20], rows: [...Array.from({ length: 50 }, (_, i) => ({ name: 'Market ' + i, group: 'FX', last: '2026-12-24', unit: '%', move: [5, 5, 5, 5, 5], sigma: [3, 3, 3, 3, 3] })),
  { name: 'ZEBRA/JPY', group: 'FX crosses', last: '2026-12-24', unit: '%', move: [.1, .1, .1, .1, .1], sigma: [.1, .1, .1, .1, .1], behind: 2 }] };
const COUNTRIES = { as_of: '2026-12-25', fetch_utc: '2026-12-25T00:00:00Z', ok: 1, total: 1, sessions: {}, cal: [{ c: 'Japan', d: '2026-12-29', t: '07:50', k: 'data', ev: 'Zebra output', per: 'Nov', i: [], src: '' }],
  rows: [{ c: 'Japan', b: 'inflation', i: 'cpi_yoy', v: 2.9, u: '%', d: '2026-11-30', age: 25, dir: 'up', chg: .1, pct: 80, pcts: { 10: 80 }, st: 'ok', f: 'Daily', ag: 'x', src: 'https://example.test/' }] };
const DEBATES = { d: '2026-12-25', themes: [{ k: 'zoo', name: 'Zoo prices', q: 'Up or down?', sides: [{ t: 'Up', why: [['a1', 'Fewer animals']] }, { t: 'Down', why: [] }],
  voices: [{ n: 'Ann Keeper', a: 'Zoo Weekly', d: '2026-12-23', s: 'a', r: ['a1'], t: 'Zebra shortage lasts into spring.', u: '', since: '', was: '' }] }] };
const TRADES = { trades: [{ model: 'opus', pid: 'P9', title: 'Long zebra', status: 'closed-target', opened: '2026-12-01', closed: '2026-12-10', entry: 1, stop: .9, target: 1.2, marks: [], meta: {} }], book: {} };

(async () => {
  const browser = await chromium.launch();
  async function open(url, { session = true, width = 390, tab = 'themes', scale = 1 } = {}) {
    const p = await (await browser.newContext({ viewport: { width, height: 844 }, deviceScaleFactor: scale })).newPage();
    const errors = []; p.on('pageerror', (e) => errors.push(String(e)));
    await p.clock.install({ time: new Date('2026-12-25T10:05:00Z') });
    await p.addInitScript((t) => { localStorage.setItem('tab', t); sessionStorage.setItem('page', 'opus_writer ' + new Date(Date.now() + 288e5).toISOString().slice(0, 10)); localStorage.setItem('visitorName', 'Ann'); localStorage.setItem('tradesDevice', 'd'.repeat(32)); }, tab);
    const stub = `window.__calls=[];(()=>{const F=${JSON.stringify(FEEDS)},G=${JSON.stringify(GROK)},T=${JSON.stringify(TRADES)};
      const read=(fn,a)=>fn==='dash_grok_live'?G.filter(r=>!a.p_before||r.sent_at<a.p_before).slice(0,a.p_limit)
        :fn==='dash_feed_index'||fn==='dash_share_feed_index'?[...new Set(F.filter(r=>r.family===a.p_family).map(r=>r.d))].map(d=>({d,sources:F.filter(r=>r.family===a.p_family&&r.d===d).map(r=>r.source)}))
        :fn==='dash_feed_of'?F.filter(r=>r.family===a.p_family&&r.d===a.p_d&&a.p_sources.includes(r.source))
        :fn==='dash_feed'||fn==='dash_share_feed'?F.filter(r=>r.family===a.p_family&&r.d===a.p_d)
        :fn==='dash_index'?{digests:[],book:{}}:fn==='dash_trades'?(a.p_model==='opus'?T:{trades:[],book:{}}):fn==='dash_research'?{runs:[],scans:[]}:fn==='dash_ideas'?{ideas:[],rounds:[]}:fn==='dash_debates'?${JSON.stringify(DEBATES)}:/access$/.test(fn)?'approved':[];
      window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:${session ? "{user:{email:'o@example.test'}}" : 'null'}}}),onAuthStateChange(){},signOut:async()=>({})},
        rpc:async(fn,a)=>{if(fn==='dash_share_all'){fn=a.p_fn;a=a.p_args;window.__calls.push('all:'+fn);if(!/^dash_(index|digest|trades|feed_index|feed|feed_of|questions|voices?|review|drivers|debates|ideas|grok_live|source_lists?|theme_pages?|edition_compare|research)$/.test(fn))return{data:null,error:{message:'no'}};}else window.__calls.push(fn);return{data:read(fn,a||{}),error:null};}})};})();`;
    await p.route('**/*', (route) => {
      const u = new URL(route.request().url());
      const json = (x) => route.fulfill({ contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: JSON.stringify(x) });
      if (/moves\.json/.test(u.pathname)) return json(MOVES);
      if (/countries-data\/countries\.json/.test(u.pathname)) return json(COUNTRIES);
      if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname.slice(1));
      if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) return route.fulfill({ status: 404, body: '' });
      return route.fulfill({ contentType: /\.html$/.test(f) ? 'text/html' : /\.css$/.test(f) ? 'text/css' : 'text/javascript', body: fs.readFileSync(f) });
    });
    await p.goto(url);
    await p.waitForSelector('#searchBtn');
    return { p, errors };
  }
  const settled = (p) => p.waitForFunction(() => !/Still loading/.test(document.querySelector('#searchFoot').textContent) && document.querySelector('#searchFoot').textContent);
  const ask = async (p, q) => { await p.click('#searchBtn'); await p.fill('#searchBox input', q); await settled(p); await p.waitForTimeout(300); };
  const groups = (p) => p.$$eval('#searchOut section', (x) => x.map((s) => [s.querySelector('h3').textContent.trim(), [...s.querySelectorAll('.sr-hit')].map((h) => h.textContent)]));
  const tapped = async (p, text, seen) => { await p.locator('.sr-hit', { hasText: text }).first().click(); await p.waitForFunction((t) => { const e = document.querySelector('.at-target'); if (!e || !e.textContent.includes(t)) return false; const r = e.getBoundingClientRect(); return r.height > 0 && r.top >= 0 && r.top < innerHeight; }, seen); };
  try {
    const { p, errors } = await open('https://desk.test/');
    await p.waitForSelector('#themesBody .tt-item, #feedBody .tt-item');
    // The icon adds no row to the phone's top bar.
    const bar = () => p.$eval('.topbar', (x) => x.offsetHeight);
    await p.setViewportSize({ width: 440, height: 844 }); // his phone
    const withIcon = await bar(); await p.$eval('#searchBtn', (b) => { b.hidden = true; }); assert.equal(await bar(), withIcon); await p.$eval('#searchBtn', (b) => { b.hidden = false; });
    assert.equal((await p.evaluate(() => window.__calls)).includes('dash_grok_live'), false, 'nothing loads before the box opens');
    await ask(p, 'zebra');
    let g = await groups(p);
    assert.match(g[0][0], /^Brief this tab/); assert.equal(g[0][1].length, 1, 'the line on screen and in the index is one hit');
    const by = Object.fromEntries(g.map(([k, v]) => [k.replace(/ .*$/, ''), v]));
    assert.deepEqual(Object.keys(by), ['Brief', 'Themes', 'Movers', 'Grok', 'YouTube', 'Podcast', 'Substack', 'Old', 'Deep', 'Countries']);
    assert.match(by.Movers[0], /stale by 2 sessions.*STALE by 1d, Thu 24 Dec close is out/); assert.match(by.YouTube[0], /^Today/); assert.match(by.YouTube[1], /^Thu,? 24 Dec/); assert.match(by.Substack[0], /^Sun,? 20 Dec/);
    assert.equal(await p.locator('#searchOut img').count(), 0, 'page text is never markup');
    // A hit under another age tab of the same page.
    await tapped(p, 'intervention', 'zebra intervention'); assert.equal(await p.isVisible('#searchBox'), false);
    // USDJPY finds USD/JPY; part of a word does not count.
    await ask(p, 'usdjpy'); g = await groups(p); assert.ok(g.some(([k, v]) => /Brief/.test(k) && /USD\/JPY/.test(v[0]))); assert.ok(g.some(([k]) => /Podcast/.test(k)));
    await p.fill('#searchBox input', 'ebra'); await p.waitForTimeout(300); assert.match(await p.textContent('#searchOut'), /Nothing found/);
    await p.keyboard.press('Escape'); assert.equal(await p.isVisible('#searchBox'), false);
    for (const [hit, seen, tab] of [['Old zebra', 'Old zebra call', 'youtube'], ['gold higher', 'Zebra strategist', 'youtube'], ['zebra far down', 'Mail 40', 'grok'], ['Morning zebra', 'Morning zebra', 'grok'], ['ZEBRA/JPY', 'ZEBRA/JPY', 'movers'],
      ['Zebra shortage', 'Zebra shortage', 'debates'], ['Zebra output', 'Zebra output', 'countries'], ['Long zebra', 'Long zebra', 'trades'], ['Deep zebra', 'Deep zebra', 'deepdive'], ['intervention', 'zebra intervention', 'themes']]) {
      await ask(p, 'zebra');
      for (const b of await p.$$('[data-wide]')) await b.click();
      await tapped(p, hit, seen).catch((e) => { throw new Error(`${hit}: ${e.message}`); });
      assert.equal(await p.evaluate(() => localStorage.getItem('tab')), tab, hit);
    }
    // The words stay on screen, marked, when what stands above the line grows after the jump, until he touches the page.
    await p.evaluate(() => { document.querySelector('#feedBody').style.paddingBottom = '2000px'; });
    await ask(p, 'intervention'); await tapped(p, 'intervention', 'zebra intervention');
    const word = () => p.evaluate(() => { const r = [...(CSS.highlights.get('search-hit') || [])][0]; return r && { s: String(r), y: Math.round(r.getBoundingClientRect().top), end: innerHeight }; });
    const was = await word(); assert.equal(was.s, 'intervention'); assert.ok(was.y > 0 && was.y < was.end);
    const grow = () => p.evaluate(() => { const b = document.createElement('div'); b.className = 'late'; b.style.cssText = 'height:900px;overflow-anchor:none'; document.documentElement.style.overflowAnchor = 'none'; document.querySelector('.at-target').closest('section,.card').before(b); });
    await grow(); await p.waitForTimeout(400); assert.ok(Math.abs((await word()).y - was.y) <= 2, 'held in place');
    await p.mouse.wheel(0, 10); await p.waitForTimeout(100); await grow(); await p.waitForTimeout(400); assert.ok((await word()).y > was.y + 500, 'his own move lets go');
    // A word inside a folded part opens it, and a long block opens at the word, not at its top.
    await p.evaluate(() => { document.querySelectorAll('.late').forEach((x) => x.remove()); document.querySelector('.tt-item').insertAdjacentHTML('beforeend', `<details id="fold"><summary>Sources</summary><p>${'Long text. '.repeat(900)}</p><p>quagga note</p></details>`); });
    await ask(p, 'quagga'); await p.locator('.sr-hit', { hasText: 'quagga' }).first().click(); await p.waitForFunction(() => document.querySelector('#fold').open); await p.waitForTimeout(300);
    const deep = await word(); assert.equal(deep.s, 'quagga'); assert.ok(deep.y > 0 && deep.y < deep.end, 'the word itself is on screen');
    // A page of Hybrid, which left News on 28 Dec 2026, opens under Sources, Older pages.
    await ask(p, 'okapi'); await tapped(p, 'Okapi', 'Okapi headline'); assert.equal(await p.evaluate(() => localStorage.getItem('tab')), 'olderpages');
    await ask(p, 'japan cpi'); assert.match(await p.textContent('#searchOut'), /2\.9.*old|2\.9.*stale/i, 'a late line says so');
    await tapped(p, 'CPI', 'CPI');
    await ask(p, 'vol'); await p.click('[data-tab-go="vol"]'); assert.equal(await p.evaluate(() => localStorage.getItem('tab')), 'vol');
    // This tab or Everything: one switch, remembered; the other tabs are not read; a list on the tab can be picked from.
    const say = (q) => p.evaluate(([q, t]) => window.MacroDeskSearch._test.matcher(q).test(t), q);
    for (const [q, t, want] of [['yen', 'ZEBRA/JPY', true], ['yen', 'USDJPY 1M', true], ['yen', 'JPYXYZ', false], ['sterling', 'EUR/GBP', true], ['gold', 'XAUUSD', true], ['bund', 'Germany 10Y yield', true], ['bund 10y', 'DE10Y', true], ['bund', 'the deal', false], ['won', 'USD/KRW', true], ['yuan', 'USDCNH', true]]) assert.equal(await say([q, t]), want, `${q} in ${t}`);
    const youtube = async () => { await p.evaluate(() => document.querySelector('[data-tab="youtube"]').click()); await p.waitForFunction(() => /gold higher/.test(document.querySelector('#feedBody').textContent)); };
    await youtube();
    await p.evaluate(() => { window.__calls.length = 0; });
    await p.click('#searchBtn'); await p.click('[data-in="tab"]'); await p.fill('#searchBox input', 'zebra'); await settled(p); await p.waitForTimeout(300);
    assert.match(await p.textContent('#searchIn [aria-pressed="true"]'), /This tab: YouTube/);
    g = await groups(p); assert.deepEqual(g.map(([k, v]) => [k.replace(/ .*$/, ''), v.length]), [['YouTube', 2]]);
    await p.fill('#searchBox input', 'far down'); await p.waitForTimeout(300); assert.match(await p.textContent('#searchOut'), /Nothing found on YouTube/);
    await p.keyboard.press('Escape'); await p.reload(); await p.waitForSelector('.tt-item'); await youtube();
    await p.evaluate(() => { const s = document.querySelector('main > section:not([hidden])'); s.insertAdjacentHTML('beforeend', '<select id="mk"><option value="">Choose</option><option value="A">AUD/USD</option><option value="J">USD/JPY</option></select><button id="wipe">JPY wipe</button>');
      window.__got = []; s.querySelector('#mk').onchange = (e) => __got.push(e.target.value); s.querySelector('#wipe').onclick = () => __got.push('pressed'); });
    await ask(p, 'yen'); assert.match(await p.textContent('#searchIn [aria-pressed="true"]'), /This tab/, 'remembered');
    await p.locator('.sr-hit', { hasText: 'JPY wipe' }).click(); await ask(p, 'yen'); await p.locator('.sr-hit', { hasText: 'USD/JPY' }).click();
    assert.deepEqual(await p.evaluate(() => __got), ['J'], 'a list is picked from, a button is only shown');
    assert.equal((await p.evaluate(() => window.__calls)).some((c) => /grok_live|trades|research/.test(c)), false, 'only the open tab is read');
    await ask(p, 'far down'); await p.click('#searchOut [data-in="all"]'); await settled(p); await p.waitForTimeout(300); assert.ok((await groups(p)).some(([k]) => /Grok/.test(k)));
    await p.keyboard.press('Escape');
    assert.deepEqual(errors, []);
    // The whole-dashboard link searches what the signed-in view searches (28 Dec 2026), every read through its own door.
    const a = await open('https://desk.test/?view=all&k=' + 'k'.repeat(32), { session: false, width: 1280 });
    await a.p.waitForSelector('#app:not([hidden])'); await ask(a.p, 'zebra');
    const asked = await a.p.evaluate(() => window.__calls);
    for (const c of ['grok_live', 'theme_pages', 'feed_of', 'debates', 'research']) assert.ok(asked.includes('all:dash_' + c), c);
    assert.deepEqual(asked.filter((c) => !/^all:|access$/.test(c)), []);
    for (const k of [/^Brief/, /^Themes/, /^Grok/, /YouTube/]) assert.ok((await groups(a.p)).some(([g]) => k.test(g)), String(k)); assert.deepEqual(a.errors, []);
    // A one-tab link searches its page and reads nothing more.
    const s = await open('https://desk.test/?view=grok&k=' + 'k'.repeat(32), { session: false });
    await s.p.waitForFunction(() => /Morning zebra/.test(document.querySelector('#feedBody').textContent));
    await s.p.click('#searchBtn'); assert.equal(await s.p.isVisible('#searchIn'), false); await s.p.keyboard.press('Escape');
    const before = (await s.p.evaluate(() => window.__calls)).length; await ask(s.p, 'zebra');
    assert.deepEqual((await groups(s.p)).map(([k, v]) => [/^Grok/.test(k), v.length]), [[true, 1]]);
    assert.equal((await s.p.evaluate(() => window.__calls)).length, before); assert.deepEqual(s.errors, []);
    if (process.env.SHOTS) for (const [name, width] of [['phone', 390], ['desktop', 1280]]) {
      const x = (await open('https://desk.test/', { width })).p; await x.waitForSelector('.tt-item');
      await x.screenshot({ path: path.join(process.env.SHOTS, `bar_${name}.png`) }); await ask(x, 'zebra'); await x.screenshot({ path: path.join(process.env.SHOTS, `search_${name}.png`) });
    }
    console.log('search: all checks passed');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
