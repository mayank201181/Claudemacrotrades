// Trades tab and missing-digest banner of site/app.js, rendered in Chromium with the database stubbed.
// Run: node tests/trades_render.cjs   (needs the preinstalled `playwright`; every trade below is made up)
// TRADES_BASE_APP=/path/to/an/older/app.js also renders the unsized fixture with that file and requires the same HTML.
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { chromium } = require('playwright');

const site = path.join(__dirname, '..', 'site');
const sgt = (s) => Date.parse(s + '+08:00');
const WED = sgt('2026-12-09T10:00:00'); // a Wednesday morning, markets open
const iso = (ms) => new Date(ms).toISOString();

function book(now, o = {}) {
  const live = (r, ageH) => ({ price: 1.2345, r, as_of: iso(now - ageH * 3600000), daily_close: 1.23, daily_close_d: '2026-12-08', daily_r: r });
  const t = (pid, status, extra) => ({ model: 'fable', pid, title: 'Sample trade ' + pid, asset_class: 'FX', tclass: 'tactical', status,
    opened: '2026-12-01', filled: status === 'pending' ? null : '2026-12-02', entry: 1.2, stop: 1.1, target: 1.4, rr: 2, p: 55, ev: 0.3,
    thesis: 'made-up reason', direction: 1, marks: [], log: [], meta: {}, ...extra });
  return { trades: [
    t('T01', 'open', { live: live(0.4, o.age1 ?? 0.5), meta: o.size1 === undefined ? {} : { size: o.size1 } }),
    t('T02', 'open', { live: live(-0.2, o.age2 ?? 0.5) }),
    t('T03', 'closed-target', { closed: '2026-12-05', result_r: 1, exit_reason: 'target', meta: o.size3 === undefined ? {} : { size: o.size3 } }),
    t('T04', 'closed-stop', { closed: '2026-12-06', result_r: -1, exit_reason: 'stop' }),
    t('T05', 'pending', {}),
    t('M01', 'open', { tclass: 'macro', live: live(0.1, o.ageM ?? 0.5) }),
    ...(o.nullClose ? [t('T06', 'closed', { closed: '2026-12-07', result_r: null, exit_reason: 'dropped from the book' })] : []),
  ], tested: [], book: null };
}

async function render(browser, { now, fixture, index, appPath, stopped = '', period = 'itd' }) {
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.clock.install({ time: new Date(now) });
  await page.addInitScript(([v, p]) => { window.MD_UPKEEP_STOPPED = v; try { localStorage.setItem('period', p); } catch { /* opaque origin */ } }, [stopped, period]);
  await page.addInitScript(() => { try { localStorage.setItem('tab', 'trades'); localStorage.setItem('model', 'fable'); localStorage.setItem('sub', 'entered'); localStorage.setItem('tview', 'list'); localStorage.setItem('tfilter', 'all'); } catch { /* opaque origin */ } });
  const stub = `window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{user:{email:'t@example.com'}}}}),onAuthStateChange(){},signOut:async()=>({})},
    rpc:async(fn)=>{const d=${JSON.stringify({ dash_index: index || { digests: [], book: {} }, dash_trades: fixture })};return {data:fn in d?d[fn]:null,error:null};}})};`;
  await page.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
    const name = u.pathname === '/' ? 'index.html' : u.pathname.slice(1);
    const file = name === 'app.js' && appPath ? appPath : path.join(site, name);
    if (!fs.existsSync(file) || fs.statSync(file).isDirectory()) return route.fulfill({ status: 404, body: '' });
    return route.fulfill({ contentType: /\.html$/.test(name) ? 'text/html' : /\.css$/.test(name) ? 'text/css' : 'text/javascript', body: fs.readFileSync(file) });
  });
  await page.goto('https://desk.test/');
  await page.waitForFunction(() => document.querySelector('#tradesBody table') || document.querySelector('#tradesBody .empty'));
  const out = await page.evaluate(() => ({
    html: document.querySelector('#view-trades').innerHTML, text: document.querySelector('#view-trades').innerText,
    alert: document.querySelector('#alertBar').hidden ? '' : document.querySelector('#alertBar').textContent,
    rows: Object.fromEntries([...document.querySelectorAll('#tradesBody tr.click:not(.why-row)')].map((r) => [r.children[0].textContent, { mark: r.children[10].innerText, r: r.children[11].textContent, lag: r.querySelector('.ti-lag')?.textContent || '' }])),
    stats: Object.fromEntries([...document.querySelectorAll('#analytics .stat')].map((s) => [s.querySelector('.k').textContent, { v: s.querySelector('.v').textContent, s: s.querySelector('.s').textContent }])),
    banner: document.querySelector('#analytics .stale-marks')?.textContent || '',
  }));
  out.page = page; out.errors = errors; out.close = () => ctx.close();
  return out;
}

(async () => {
  const browser = await chromium.launch();
  let n = 0; const ok = (what) => { n++; console.log('ok ' + what); };
  try {
    // ---- change 3: an unsized book renders exactly as before; size null and size 1 are the same as no size ----
    const base = await render(browser, { now: WED, fixture: book(WED) });
    assert.deepStrictEqual(base.errors, []);
    assert.strictEqual(base.rows.T01.r, '+0.40R'); assert.strictEqual(base.rows.T03.r, '+1.00R');
    assert.strictEqual(base.stats.Closed.v, '2'); assert.strictEqual(base.stats.Realised.v, '+0.00R');
    assert.strictEqual(base.stats.Realised.s, 'sum of closed trades, 1R each');
    assert.strictEqual(base.stats.Open.s, 'the other 2 marked +0.20R now');
    assert.ok(!/sized|size |stale|no result/.test(base.text), base.text); assert.strictEqual(base.banner, '');
    for (const v of [null, 1, '1']) {
      const same = await render(browser, { now: WED, fixture: book(WED, { size1: v, size3: v }) });
      assert.strictEqual(same.html, base.html, 'size ' + JSON.stringify(v)); await same.close();
    }
    ok('size absent, null or 1: identical HTML');
    if (process.env.TRADES_BASE_APP) {
      const old = await render(browser, { now: WED, fixture: book(WED), appPath: process.env.TRADES_BASE_APP });
      assert.deepStrictEqual(old.errors, []);
      assert.strictEqual(base.html, old.html); await old.close();
      ok('unsized, fresh book: HTML identical to ' + process.env.TRADES_BASE_APP);
    }
    const sized = await render(browser, { now: WED, fixture: book(WED, { size1: 0.5, size3: 0.5 }) });
    assert.strictEqual(sized.rows.T01.r, '+0.40R (size 0.5: +0.20R)');
    assert.strictEqual(sized.rows.T03.r, '+1.00R (size 0.5: +0.50R)');
    assert.strictEqual(sized.rows.T02.r, '-0.20R');
    assert.strictEqual(sized.stats.Realised.v, '+0.00R');
    assert.strictEqual(sized.stats.Realised.s, 'sum of closed trades, 1R each · sized -0.50R'); // 1 × 0.5 − 1
    assert.strictEqual(sized.stats.Open.s, 'the other 2 marked +0.20R now · sized +0.00R'); // 0.4 × 0.5 − 0.2
    assert.deepStrictEqual(sized.errors, []); await sized.close();
    ok('size 0.5: sized R on the row and sized totals beside the unit totals');

    // ---- change 2: stale marks ----
    const label = (a, b) => base.page.evaluate(([x, y]) => window.MacroDeskAppPure.markAgeLabel(x, y), [a, b]);
    assert.strictEqual(await label(WED - 1.9 * 3600000, WED), '');                       // fresh
    assert.strictEqual(await label(WED - 2 * 3600000, WED), 'stale by 2 h');             // weekday, stale
    assert.strictEqual(await label(WED - 5.5 * 3600000, WED), 'stale by 5 h');
    assert.strictEqual(await label(WED - 30 * 3600000, WED), 'stale by 30 h');
    const SUN = sgt('2026-12-13T12:00:00'), SAT0459 = sgt('2026-12-12T04:59:00'), SAT0500 = sgt('2026-12-12T05:00:00');
    assert.strictEqual(await label(SUN - 30 * 3600000, SUN), '');                        // weekend: never stale
    assert.strictEqual(await label(SAT0459 - 3 * 3600000, SAT0459), 'stale by 3 h');     // still Friday's session
    assert.strictEqual(await label(SAT0500 - 3 * 3600000, SAT0500), '');
    assert.strictEqual(await label(sgt('2026-12-14T04:59:00') - 60 * 3600000, sgt('2026-12-14T04:59:00')), '');
    // Monday 06:30 with Saturday 04:30's last mark: 50 clock hours but 2 market hours.
    assert.strictEqual(await label(sgt('2026-12-12T04:30:00'), sgt('2026-12-14T06:30:00')), 'stale by 2 h');
    assert.strictEqual(await label(sgt('2026-12-12T04:30:00'), sgt('2026-12-14T06:00:00')), '');
    assert.strictEqual(await label(NaN, WED), '');
    ok('markAgeLabel: fresh, weekday stale, weekend not stale, weekend hours not counted');

    const one = await render(browser, { now: WED, fixture: book(WED, { age2: 5.2 }) });
    assert.strictEqual(one.rows.T02.lag, 'stale by 5 h'); assert.strictEqual(one.rows.T01.lag, '');
    assert.strictEqual(one.stats.Open.s, 'the other 2 marked +0.40R now (1 stale excluded)');
    assert.strictEqual(one.banner, '', 'the newest mark is fresh'); await one.close();
    const allStale = await render(browser, { now: WED, fixture: book(WED, { age1: 3, age2: 4, ageM: 6 }) });
    assert.strictEqual(allStale.rows.T01.lag, 'stale by 3 h'); assert.strictEqual(allStale.rows.M01.lag, 'stale by 6 h');
    assert.strictEqual(allStale.stats.Open.s, 'the other 2 marked — now (2 stale excluded)');
    assert.match(allStale.banner, /^Hourly marks are stale by 3 h: the newest mark on any open trade is 2026-12-09 07:00 SGT\./);
    assert.strictEqual(await allStale.page.locator('#view-trades .stale-marks').count(), 1);
    const colour = await allStale.page.evaluate(() => getComputedStyle(document.querySelector('.stale-marks')).color);
    assert.match(colour, /^rgb\((1[5-9]\d|2\d\d), \d{1,3}, \d{1,3}\)$/, colour); // red
    assert.deepStrictEqual(allStale.errors, []); await allStale.close();
    const wk = await render(browser, { now: SUN, fixture: book(SUN, { age1: 31, age2: 31, ageM: 31 }) });
    assert.strictEqual(wk.banner, ''); assert.strictEqual(wk.rows.T01.lag, '');
    assert.strictEqual(wk.stats.Open.s, 'the other 2 marked +0.20R now'); await wk.close();
    ok('stale mark: red label on the row, left out of the now total, one banner when every mark is old, none at the weekend');

    // ---- change 4: a closed trade with no result ----
    const nr = await render(browser, { now: WED, fixture: book(WED, { nullClose: true }) });
    assert.strictEqual(nr.rows.T06.r, 'no result');
    assert.strictEqual(nr.stats.Closed.v, '2'); assert.strictEqual(nr.stats.Closed.s, '1 win · 0 missed · 1 no result, not counted');
    assert.strictEqual(nr.stats.Realised.v, '+0.00R'); assert.deepStrictEqual(nr.errors, []); await nr.close();
    ok('closed with a null result: "no result", outside the sum and the count');

    // ---- change 1: missing-digest banner ----
    const al = (digests, at) => base.page.evaluate(([i, t]) => window.MacroDeskAppPure.digestAlert(i, t), [{ digests }, sgt(at)]);
    const d = (model, day) => ({ model, d: day });
    const both = [d('fable', '2026-12-09'), d('opus', '2026-12-09'), d('fable', '2026-12-08'), d('opus', '2026-12-08')];
    assert.strictEqual(await al([], '2026-12-09T09:59:00'), '');
    assert.strictEqual(await al(both, '2026-12-09T10:00:00'), '');
    assert.strictEqual(await al(both.slice(1), '2026-12-09T10:00:00'), 'No Fable Macro Takeaways for Wed 9 Dec in the dashboard (checked 10:00 SGT). Latest: Tue 8 Dec.');
    assert.strictEqual(await al([both[0], both[2], both[3]], '2026-12-09T10:05:00'), 'No Opus Macro Takeaways for Wed 9 Dec in the dashboard (checked 10:05 SGT). Latest: Tue 8 Dec.');
    assert.strictEqual(await al([both[2]], '2026-12-09T12:00:00'), 'No Fable or Opus Macro Takeaways for Wed 9 Dec in the dashboard (checked 12:00 SGT). Latest: Fable Tue 8 Dec, Opus none.');
    assert.strictEqual(await al([{ model: 'fable', d: '2026-12-09T00:00:00' }, d('opus', '2026-12-09'), d('gemini', '2026-12-08')], '2026-12-09T23:59:00'), '');
    const await0959 = await al([both[0], both[2], both[3]], '2026-12-09T09:59:00'); // Opus is due by 10:00
    await base.close();
    assert.strictEqual(await0959, '');
    const T1005 = sgt('2026-12-09T10:05:00');
    const shown = await render(browser, { now: T1005, fixture: book(T1005), index: { digests: [d('fable', '2026-12-09')], book: {} } });
    assert.strictEqual(shown.alert, 'No Opus Macro Takeaways for Wed 9 Dec in the dashboard (checked 10:05 SGT). Latest: none.'); await shown.close();
    // Links with one tab stay quiet: the call site is `ONE ? '' : digestAlert(...)`.
    assert.match(fs.readFileSync(path.join(site, 'app.js'), 'utf8'), /const al = ONE \? '' : digestAlert\(\{ digests: editionList\(\), feeds: feedIndex \}, Date\.now\(\)\);/);
    ok('digestAlert: Fable from 10:00, Opus from 10:00, names Fable, Opus or both, shown in the bar');
    // ---- trade upkeep stopped (27 Dec 2026): dates of the last price, no age, no lag alarm, totals kept ----
    const old = { age1: 31, age2: 55, ageM: 200 }, stopped = '2026-12-08';
    const off = await render(browser, { now: WED, fixture: book(WED, old), stopped });
    assert.deepStrictEqual(off.errors, []);
    assert.match(off.rows.T01.mark, /last price Tue 8 Dec$/); assert.match(off.rows.T02.mark, /last price Mon 7 Dec$/);
    assert.strictEqual(off.rows.T01.lag + off.rows.T02.lag + off.rows.M01.lag, '');
    assert.strictEqual(off.stats.Open.s, 'the other 2 marked +0.20R at the last prices');
    assert.strictEqual(off.banner, ''); assert.ok(!/stale by|h ago|d ago/.test(off.text), off.text);
    assert.match(off.text, /Not live\. Pricing and closing of trades stopped on Tue 8 Dec\. The last prices are from Tue 1 Dec to Tue 8 Dec; each row shows its own\./);
    if (process.env.SHOT) await off.page.screenshot({ path: process.env.SHOT, fullPage: true });
    await off.close();
    const JAN = sgt('2027-01-06T10:00:00'); // the next year: the trade starts it at its last price, so the year's R is nil
    const jan = await render(browser, { now: JAN, fixture: book(WED, old), stopped, period: 'ytd' });
    assert.deepStrictEqual(jan.errors, []); assert.strictEqual(jan.rows.T01.r, '+0.00R'); assert.ok(!/full R/.test(jan.text), jan.text);
    if (process.env.SHOT) await jan.page.screenshot({ path: process.env.SHOT + '.jan.png', fullPage: true });
    await jan.close();
    ok('upkeep stopped: every row names the day of its last price, one plain note, no lag alarm, the new year starts at the last price');
    console.log('trades_render: all ' + n + ' checks passed');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
