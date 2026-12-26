// Trades sub-tabs read from the edition's trade block (site/trade-desk.js + site/app.js, 19 Dec 2026),
// rendered in Chromium with the database stubbed. Run: node tests/trade_desk_browser.cjs
// Every card, level and lead below is made up. TD_SHOTS=/dir also saves screenshots of each sub-tab.
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { chromium } = require('playwright');

const site = path.join(__dirname, '..', 'site');
const DAY = '2026-12-09';
const B = (s) => `<b>${s}</b>`;
const TB = [
  `<p>${B('open 2')} · pending 1 · cum +1.0R</p>`,
  `<p>${B('X07 NEW — <b style="color:#0f766e">long AAABBB</b> via AB=X')} · ref 1.000 · ${B('stop 0.990 · target 1.010')}<br>`
    + `<span style="color:#2a62c9">${B('THESIS: made-up reason.')}</span><br><b style="color:#c0392b">INVALIDATION:</b> a close under 0.990.<br>`
    + `<span style="color:#777">stop floor 1.5 ATR · hold 20<br>stack + ${B('theme (made up)')} · + flows (made up)<br>LIVE ORDER: rest a limit at 1.000</span></p>`,
  `<p>${B('STUDY LEADS: 3 tested — carded 1, not carded 2')}</p>`,
  `<p>${B('TESTED')}<br>${B('long AAABBB on news')} · long AB=X · r/r 1.0 · p 55% vs 50% · EV +0.10R · priced partly → ${B('X07')}`
    + `<br>${B('short CCC [lead ZZ-1]')} · short CC=X · r/r 1.0 · p 45% vs 50% · EV -0.10R · priced partly → ${B('not carded (c): EV_cal -0.20: made-up reason one')}`
    + `<br>${B('+ 4 more tested, in the file')} (made up)</p>`,
  `<table><tr><th>#</th></tr><tr><td>X05</td></tr><tr><td colspan="7" style="color:#555555">${B('X05 short DDD · +0.20R · HOLD')} · held 3 · next made-up event (Wed · Thu)</td></tr></table>`,
  `<p>${B('BOOK CHECK')} · ${B('BRAKE: off')} (1R off peak · made up) · BOOK: USD up 2 (X05, X07) · <span style="color:#c0392b;font-weight:bold">LOPSIDED</span>${B(': two cards need the same move')}<br>${B('COMMON SHOCK: USD+2% +1.0R')} · REGIME: made up</p>`,
  `<p>${B('CLOSED today')}<br>${B('X03 long EEE → -1.0R')} — made-up close.</p>`,
  `<p>${B('CHANGES')} · ${B('X05 filled')} at 1.0<br>${B('CONFLICT')}: lean vs X05 - made up</p>`,
  `<p>${B('ARMED')} (not cards)<br>ARMED ${B('short FFF · trigger a close below 1.234')} · expires 31 Dec<br>ARMED ${B('long GGG')} (fired 8 Dec; ${B('not carded: cap full')})<br>${B('dropped: long HHH')}</p>`,
  `<p>${B('WASHOUT WATCH')}<br>AB=X down ext -2.4 · boundary made-up date · crowding made up — ${B('X07 holds the other side')}<br>CC=X up ext +1.1 · boundary later · crowding price only · DX-Y.NYB up ext +2.0 · boundary later · crowding price only</p>`,
].join('\n');
const SECTIONS = [{ title: 'RADAR (SGT)', html: '<p>Mon 21 Dec 08:00 made-up export print</p>' }, { title: 'OPEN QUESTIONS · ODDS BOARD', html: '<table><tr><td>Q1 made-up question</td><td>40% to 55%</td></tr></table>' }, { title: 'CONDITIONAL SETUPS', html: `<p>${B('Made-up equities, seasonal window UP:')} 90% vs 50% · CLEARS PLACEBO · catalyst: &lt;orchestrator&gt;.</p><p><span style="color:#999">CFTC, made-up futures: CROWDED SHORT, pct 1 · THIN.</span></p><p style="color:#999">Scanner: made up</p>` }];
const trades = [
  { model: 'fable', pid: 'X07', title: 'long AAABBB', tclass: 'tactical', status: 'pending', opened: DAY, entry: 1, stop: 0.99, target: 1.01, marks: [], log: [], meta: {}, thesis: 'made-up reason', invalidation: 'made up' },
  { model: 'fable', pid: 'X05', title: 'short DDD', tclass: 'tactical', status: 'open', opened: '2026-12-01', filled: '2026-12-02', entry: 1, stop: 1.1, target: 0.9, marks: [], log: [], meta: {} },
];
const real = process.env.TD_REAL ? (() => { // optional local check on a real edition file; never committed
  const h = fs.readFileSync(process.env.TD_REAL, 'utf8');
  const sec = (n) => { const i = h.indexOf('>' + n); const s = h.indexOf('</h2>', i) + 5; return h.slice(s, h.indexOf('<h2', s)); };
  return { trade_block: sec('TRADE BOOK [Fable 5.2]'), sections: ['CONDITIONAL SETUPS', 'RADAR (SGT)', 'OPEN QUESTIONS · ODDS BOARD'].map((t) => ({ title: t, html: sec(t) })) };
})() : null;
const THEMES = [{ n: 1, title: 'Made-up theme', breadth: '3 of 5 feeds', lean_html: '<p><b>Lean:</b> made-up lean</p>',
  html: '<p><b>What happened.</b> made-up event</p><p style="color:#999">EXPRESSIONS (tested) made-up grey line</p>'
    + '<p style="background-color:#f7f6f2;color:#999"><b>Sources — Theme 1</b> Official/press: <a href="https://example.com/a">Made-up press</a> | '
    + 'Tweets/Substack: <a href="https://x.com/someone/status/1">@someone</a> · <a href="https://example.substack.com/p/x">A substack</a> | '
    + 'YouTube: <a href="https://www.youtube.com/watch?v=abc">A video</a> · <a href="javascript:alert(1)">bad</a> | Podcasts: <a href="https://www.youtube.com/watch?v=pod">A podcast</a> | Slack: none.</p>' }];
const digest = real ? { model: 'fable', d: DAY, ...real } : { model: 'fable', d: DAY, trade_block: TB, sections: SECTIONS, themes: THEMES, sixty: ['made-up news'] };

async function open(browser, sub, tab = 'trades', share = '') {
  const ctx = await browser.newContext({ viewport: { width: 1100, height: 900 } });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.clock.install({ time: new Date(Date.parse(DAY + 'T10:00:00+08:00')) });
  await page.addInitScript(([t, s]) => { localStorage.setItem('tab', t); localStorage.setItem('model', 'fable'); localStorage.setItem('sub', s); localStorage.setItem('tfilter', 'all'); localStorage.setItem('tview', s === 'entered' ? 'list' : 'others'); }, [tab, sub]);
  const data = { dash_index: { digests: [{ model: 'fable', d: DAY }], book: {} }, dash_trades: { trades: real ? [] : trades, tested: [], book: null } };
  if (share) Object.assign(data, { dash_trades_access: 'approved', dash_share_trades: data.dash_trades });
  const stub = `window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{user:{email:'t@example.com'}}}}),onAuthStateChange(){},signOut:async()=>({})},
    rpc:async(fn,a)=>{const d=${JSON.stringify(data)};if(fn==='dash_digest')return {data:a.p_d===${JSON.stringify(DAY)}?${JSON.stringify(digest)}:null,error:null};return {data:fn in d?d[fn]:null,error:null};}})};`;
  await page.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname === 'raw.githubusercontent.com' && u.pathname.endsWith('/seasonality-data/meta.json'))
      return route.fulfill({ json: { asof: DAY, generated: DAY + 'T01:00:00Z', series: [], groups: [] } });
    if (u.hostname === 'raw.githubusercontent.com' && u.pathname.endsWith('/seasonality-data/upcoming.json'))
      return route.fulfill({ json: [] });
    if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
    const name = u.pathname === '/' ? 'index.html' : u.pathname.slice(1);
    const file = path.join(site, name);
    if (!fs.existsSync(file) || fs.statSync(file).isDirectory()) return route.fulfill({ status: 404, body: '' });
    return route.fulfill({ contentType: /\.html$/.test(name) ? 'text/html' : /\.css$/.test(name) ? 'text/css' : 'text/javascript', body: fs.readFileSync(file) });
  });
  await page.goto('https://desk.test/' + share);
  return { page, errors, close: () => ctx.close() };
}

(async () => {
  const browser = await chromium.launch();
  const shots = process.env.TD_SHOTS;
  try {
    for (const [sub, want] of [['odds', /made-up question/], ['leads', /made-up reason one/], ['armed', /a close below 1\.234/], ['washout', /DXY|DX-Y/], ['book', /LOPSIDED/]]) {
      const { page, errors, close } = await open(browser, sub);
      await page.waitForFunction(() => /edition of|Open questions and how/.test(document.querySelector('#tradesBody').textContent) || document.querySelector('#tradesBody .empty'));
      const txt = await page.evaluate(() => document.querySelector('#tradesBody').innerText);
      if (!real) {
        assert.match(txt, want, sub);
        assert.doesNotMatch(await page.evaluate(() => document.querySelector('#tradesBody').innerHTML), /<script|onerror|color: rgb\(119, 119, 119\)/, sub + ' sanitised, grey dropped');
      }
      if (!real && sub === 'book') assert.match(txt, /X05 \(short DDD\)/, 'cards named on first mention');
      if (!real && sub === 'leads') assert.match(txt, /\(c\) expectancy not positive/);
      if (!real && sub === 'washout') assert.equal((txt.match(/price only/g) || []).length, 2, 'two markets on one line split');
      if (shots) await page.screenshot({ path: path.join(shots, `trades_${sub}.png`), fullPage: true });
      assert.deepEqual(errors, [], sub + ' page errors');
      await close();
    }
    if (!real) { // the full card under a trade
      const { page, errors, close } = await open(browser, 'entered');
      await page.waitForSelector('#tradesBody tr.click');
      await page.click('#tradesBody tr.click:not(.why-row)[data-id="fable-X07"]');
      await page.waitForFunction(() => /The card in full/.test(document.querySelector('#tradesBody').textContent));
      const txt = await page.evaluate(() => document.querySelector('.cardextra').innerText);
      assert.match(txt, /stop floor 1\.5 ATR/); assert.match(txt, /LIVE ORDER/);
      await page.click('#tradesBody tr.click:not(.why-row)[data-id="fable-X05"]');
      await page.waitForFunction(() => /Latest note/.test([...document.querySelectorAll('.cardextra')].map((e) => e.textContent).join(' ')));
      if (shots) await page.screenshot({ path: path.join(shots, 'trades_detail.png'), fullPage: true });
      assert.deepEqual(errors, []);
      await close();
    }
    for (const tab of ['cftc', 'seasonality']) {
      const { page, errors, close } = await open(browser, 'entered', tab);
      // Seasonality moved the edition lines to Commentary. CFTC still uses the scanner box.
      if (tab === 'seasonality') await page.click('.ss-views [data-view=commentary]');
      const box = page.locator(tab === 'cftc' ? '#scanBox' : '#ssBody');
      await box.locator('li').first().waitFor({ timeout: 8000 });
      const txt = await box.innerText();
      assert.match(txt, tab === 'cftc' ? /CFTC crowding in today's Takeaways/ : /The seasonal windows each Fable Takeaways edition wrote/);
      if (!real) assert.match(txt, tab === 'cftc' ? /CROWDED SHORT/ : /Made-up equities, seasonal window UP/);
      assert.doesNotMatch(txt, /orchestrator|Scanner:/);
      if (shots) await page.screenshot({ path: path.join(shots, `${tab}_box.png`) });
      await close();
      void errors; // the tab itself fetches public branches, aborted here
    }
    if (!real) { // Fable themes under Sources: source links on the card, full theme opens in place, grey made readable
      const { page, errors, close } = await open(browser, 'entered', 'olderpages');
      await page.waitForSelector('#themesBody .theme');
      const r = await page.evaluate(() => ({
        chips: [...document.querySelectorAll('#themesBody .theme a.tl')].map((a) => a.className.replace('tl ', '') + ':' + a.textContent),
        hrefs: [...document.querySelectorAll('#themesBody .theme a.tl')].map((a) => a.getAttribute('href')),
        bodyHasSources: /Sources — Theme/.test(document.querySelector('#themesBody details.tfull').textContent),
        grey: document.querySelector('#themesBody details.tfull').innerHTML.includes('#999'),
        open: document.querySelector('#themesBody details.tfull').open,
      }));
      assert.deepEqual(r.chips, ['k-press:Made-up press', 'k-x:@someone', 'k-sub:A substack', 'k-yt:A video', 'k-pod:A podcast']);
      assert.ok(r.hrefs.every((h) => h.startsWith('https://')), 'only https links');
      assert.equal(r.bodyHasSources, false);
      assert.equal(r.grey, false);
      assert.equal(r.open, false);
      await page.click('#themesExpand');
      assert.equal(await page.evaluate(() => document.querySelector('#themesBody details.tfull').open), true);
      if (shots) await page.screenshot({ path: path.join(shots, 'themes.png'), fullPage: true });
      assert.deepEqual(errors, []);
      await close();
    }
    { // the standalone Trades share link has no digest access: the five sub-tabs stay hidden
      const { page, close } = await open(browser, 'armed', 'trades', '?view=trades&k=test');
      await page.waitForSelector('#app:not([hidden]) #tradeSeg [data-sub=tested]');
      const hidden = await page.evaluate(() => [...document.querySelectorAll('#tradeSeg button')].filter((b) => b.hidden).map((b) => b.dataset.sub));
      assert.deepEqual(hidden.sort(), ['armed', 'book', 'leads', 'odds', 'washout']);
      await close();
    }
    console.log('trade desk browser: all checks passed');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
