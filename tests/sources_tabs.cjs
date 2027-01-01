// Sources grouping (19 Dec 2026). Since 1 Jan 2027 (his asks) YouTube, Podcast, Deep dives, Studies, Asia flows, Health and Analytics stand in Sources, Analytics as a
// group with its own row and Movers and Watch first in it. Owner view: the row shows only while a source tab is open, Sources reopens the last one.
// Grok share link: still one visible button, no Sources group button.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');

const site = path.join(__dirname, '..', 'site');
const html = fs.readFileSync(path.join(site, 'index.html'), 'utf8').replace(/<script[^>]*><\/script>/g, '');
const app = fs.readFileSync(path.join(site, 'app.js'), 'utf8');

async function until(fn, label) {
  for (let i = 0; i < 400; i++) { if (fn()) return; await new Promise((r) => setTimeout(r, 5)); }
  throw new Error('timed out: ' + label);
}

function load(url, session, storage = {}) {
  const errors = [];
  const vc = new VirtualConsole();
  vc.on('jsdomError', (e) => errors.push(String(e)));
  const dom = new JSDOM(html, { url, runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole: vc });
  const w = dom.window, d = w.document, calls = [];
  for (const [k, v] of Object.entries(storage)) w.localStorage.setItem(k, v);
  w.matchMedia = () => ({ matches: false, addEventListener() {} });
  w.scrollTo = () => {};
  w.fetch = async () => ({ ok: false, status: 404, json: async () => null, text: async () => '' });
  w.DASH_CONFIG = { supabaseUrl: 'https://example.test', supabaseKey: 'test' };
  w.supabase = { createClient: () => ({
    rpc: async (k, v) => { calls.push([k, v]); return { data: k === 'dash_index' ? { digests: [], book: {} } : [], error: null }; },
    auth: { onAuthStateChange() {}, getSession: async () => ({ data: { session } }) },
  }) };
  w.MacroDeskTrend = { render() {} }; w.MacroDeskMiltonBerg = { render() {} };
  for (const k of ['Alt', 'Analogs', 'AsiaFlows', 'AttentionTab', 'Cftc', 'Countries', 'Drivers', 'History', 'Hybrid', 'Milton', 'Positioning', 'Seasonality', 'Studies', 'Technicals', 'Vol']) w['MacroDesk' + k] = { render() {}, unmount() {} };
  w.eval(app);
  return { dom, w, d, calls, errors };
}

const visible = (d, sel) => [...d.querySelectorAll(sel)].filter((b) => !b.hidden).map((b) => b.dataset.tab || b.dataset.group || b.id);

(async () => {
  // Owner view.
  const o = load('https://desk.test/', { user: { email: 'owner@example.test' } });
  const { d } = o;
  await until(() => !d.querySelector('#app').hidden, 'owner app');
  const top = visible(d, '#mainTabs button');
  for (const t of ['youtube', 'podcast', 'substack', 'voices', 'review', 'questions', 'miltonberg',
    'positioning', 'cftc', 'trend', 'hybrid', 'vol', 'technicals', 'drivers', 'seasonality', 'trades', 'altdata', 'countries']) assert.ok(!top.includes(t), t + ' left the top bar');
  // His order of 25 Dec 2026, with Movers out of Attention as a tab of its own; Attention next to Movers since 26 Dec 2026;
  // the same night Asia flows then Search went after Watch, and Countries into Sources. The first six are his words of 30 Dec 2026.
  assert.deepEqual(top, ['themes', 'grok', 'tradeideas', 'debates', 'searchBtn', 'sources', 'admin']);
  assert.deepEqual(visible(d, '#sourceTabs button').slice(0, 8), ['analytics', 'deepdive', 'research', 'asiaflows', 'youtube', 'podcast', 'altdata', 'substack']);
  assert.equal(visible(d, '#sourceTabs button').at(-1), 'health', 'Health stands last in Sources');
  // Movers and Watch stand in Analytics since 31 Dec 2026, in his order.
  assert.deepEqual([...d.querySelectorAll('#analyticsTabs button')].map((b) => b.dataset.tab), ['movers', 'attention', 'seasonality', 'trend', 'cftc', 'technicals', 'positioning', 'history', 'hybrid', 'vol', 'maps', 'analogs', 'drivers', 'trades']);
  // Its button is Watch (his word, 26 Dec 2026); the tab id stays `attention`, so old links and tags keep working.
  // The daily page is News and the lasting debates are Themes since 27 Dec 2026 (his words); the News tab id stays `themes`.
  assert.equal(d.querySelector('#mainTabs [data-tab="themes"]').textContent, 'Brief');
  assert.equal(d.querySelector('#mainTabs [data-tab="debates"]').textContent, 'Themes');
  assert.equal(d.querySelector('#analyticsTabs [data-tab="attention"]').textContent, 'Watch');
  for (const r of ['#sourceTabs', '#analyticsTabs']) assert.ok(d.querySelector(r).hidden, r + ' hidden on Themes');

  let drawn = 0;
  o.w.MacroDeskMoves = { tab(el, deps) { drawn += 1; assert.equal(el.id, 'scoresBody'); assert.ok(deps.active()); } };
  d.querySelector('#analyticsTabs [data-tab="movers"]').click();
  assert.equal(drawn, 1);
  assert.equal(d.querySelector('#view-scores').hidden, false);
  assert.ok(d.querySelector('#modelSeg').hidden, 'no edition buttons on Movers');

  const press = (sel) => d.querySelector(sel).click(), on = (sel) => d.querySelector(sel).classList.contains('active');
  const rows = () => [...d.querySelectorAll('.subtabs')].filter((x) => !x.hidden).map((x) => x.id);
  // Movers opened from a link: both rows show and both buttons are lit.
  assert.deepEqual(rows(), ['sourceTabs', 'analyticsTabs']);
  assert.ok(on('#mainTabs [data-group="sources"]') && on('#sourceTabs [data-group="analytics"]'));
  press('#mainTabs [data-group="sources"]');
  assert.ok(on('#analyticsTabs [data-tab="movers"]'), 'Sources pressed inside itself leaves the tab');
  // Sources opens its first tab the first time, then the tab used last in either row.
  o.w.localStorage.removeItem('sourceTab');
  press('#mainTabs [data-tab="themes"]');
  press('#mainTabs [data-group="sources"]');
  assert.deepEqual(rows(), ['sourceTabs']);
  assert.ok(on('#sourceTabs [data-tab="deepdive"]') && on('#mainTabs [data-group="sources"]'));
  press('#sourceTabs [data-group="analytics"]');
  assert.deepEqual(rows(), ['sourceTabs', 'analyticsTabs']);
  assert.ok(on('#analyticsTabs [data-tab="movers"]') && on('#sourceTabs [data-group="analytics"]') && on('#mainTabs [data-group="sources"]'));
  press('#analyticsTabs [data-tab="vol"]');
  assert.equal(o.w.localStorage.getItem('analyticsTab'), 'vol');
  press('#sourceTabs [data-group="analytics"]');
  assert.ok(on('#analyticsTabs [data-tab="vol"]'), 'Analytics pressed inside itself leaves the tab');
  press('#mainTabs [data-tab="themes"]');
  assert.deepEqual(rows(), []);
  press('#mainTabs [data-group="sources"]');
  assert.ok(on('#analyticsTabs [data-tab="vol"]'), 'Sources reopens the tab used last in the Analytics row');
  press('#sourceTabs [data-tab="youtube"]');
  assert.deepEqual(rows(), ['sourceTabs']);
  press('#sourceTabs [data-group="analytics"]');
  assert.ok(on('#analyticsTabs [data-tab="vol"]'), 'Analytics reopens the last tab');

  // A warning on a tab in a row in the Analytics row shows on Analytics and on Sources, by name, and the watcher settles.
  const main = '#mainTabs [data-group="sources"]', inner = '#sourceTabs [data-group="analytics"]';
  d.querySelector('#analyticsTabs [data-tab="trend"]').textContent = 'Trend ⚠';
  await until(() => /⚠/.test(d.querySelector(inner).textContent), 'group warning');
  assert.equal(d.querySelector(inner).textContent, 'Analytics ⚠');
  assert.equal(d.querySelector(inner).title, 'Behind: Trend');
  assert.equal(d.querySelector(main).textContent, 'Sources ⚠');
  assert.equal(d.querySelector(main).title, 'Behind: Trend');
  let writes = 0; const seen = new o.w.MutationObserver((m) => { writes += m.length; });
  seen.observe(d.querySelector('.topbar'), { subtree: true, childList: true, characterData: true });
  await new Promise((res) => setTimeout(res, 60)); seen.disconnect();
  assert.equal(writes, 0, 'no endless rewriting of the buttons');
  d.querySelector('#analyticsTabs [data-tab="trend"]').textContent = 'Trend';
  await until(() => !/⚠/.test(d.querySelector(main).textContent + d.querySelector(inner).textContent), 'group warning cleared');

  // Deep dives, Studies and Asia flows stand in the Sources row since 1 Jan 2027, and a warning on them shows on Sources.
  for (const t of ['deepdive', 'research', 'asiaflows']) {
    press(`#sourceTabs [data-tab="${t}"]`);
    assert.deepEqual(rows(), ['sourceTabs']);
    assert.ok(on(`#sourceTabs [data-tab="${t}"]`) && on(main) && !on(inner));
    const b = d.querySelector(`#sourceTabs [data-tab="${t}"]`), was = b.textContent; b.textContent = was + ' ⚠';
    await until(() => d.querySelector(main).title === 'Behind: ' + was, 'warning from ' + t);
    assert.equal(d.querySelector(inner).textContent, 'Analytics');
    b.textContent = was; await until(() => d.querySelector(main).textContent === 'Sources', 'warning cleared');
    assert.equal(d.querySelector('#view-feed').hidden, t !== 'deepdive', 'feed view shown');
  }
  // Health's own warning stays on its button and never lights Sources (1 Jan 2027); another tab's still does.
  const h = d.querySelector('#sourceTabs [data-tab="health"]'); h.textContent = 'Health ⚠';
  d.querySelector('#sourceTabs [data-tab="altdata"]').textContent = 'Alt data ⚠';
  await until(() => d.querySelector(main).textContent === 'Sources ⚠', 'warning beside Health');
  assert.equal(d.querySelector(main).title, 'Behind: Alt data');
  d.querySelector('#sourceTabs [data-tab="altdata"]').textContent = 'Alt data';
  await until(() => d.querySelector(main).textContent === 'Sources', 'Health alone leaves Sources quiet');
  assert.equal(h.textContent, 'Health ⚠'); h.textContent = 'Health';
  // YouTube and Podcast stand in Sources again since 1 Jan 2027 (his ask).
  for (const t of ['youtube', 'podcast']) {
    press(`#sourceTabs [data-tab="${t}"]`);
    assert.deepEqual(rows(), ['sourceTabs']);
    assert.ok(on(`#sourceTabs [data-tab="${t}"]`) && on(main));
    assert.equal(d.querySelector('#view-feed').hidden, false, 'feed view shown');
  }
  assert.equal(d.querySelector('[data-tab="next48"]'), null, 'Next 48h left Sources, 26 Dec 2026');
  press(main);

  d.querySelector('#sourceTabs [data-tab="voices"]').click();
  assert.ok(d.querySelector('#sourceTabs [data-tab="voices"]').classList.contains('active'));
  assert.equal(d.querySelector('#view-scores').hidden, false, 'Voices uses the scores view');
  assert.equal(o.w.localStorage.getItem('sourceTab'), 'voices');

  // Questions keeps the Fable/Opus/Gemini switch; Gemini shows the Gemini editions feed.
  d.querySelector('#sourceTabs [data-tab="questions"]').click();
  assert.equal(d.querySelector('#modelSeg').hidden, false, 'book switch on Questions');
  d.querySelector('#modelSeg [data-model="gemini"]').click();
  assert.equal(d.querySelector('#view-feed').hidden, false, 'Gemini editions on Questions');
  d.querySelector('#modelSeg [data-model="fable"]').click();
  assert.equal(d.querySelector('#view-scores').hidden, false);
  d.querySelector('#sourceTabs [data-tab="voices"]').click();

  // Search is no tab: pressing it leaves the open one as it is.
  d.querySelector('#searchBtn').click();
  assert.ok(d.querySelector('#sourceTabs [data-tab="voices"]').classList.contains('active'), 'Search leaves the tab open');

  // Countries opens inside Sources.
  d.querySelector('#sourceTabs [data-tab="countries"]').click();
  assert.equal(d.querySelector('#view-scores').hidden, false);
  assert.ok(d.querySelector('#mainTabs [data-group="sources"]').classList.contains('active'));
  d.querySelector('#sourceTabs [data-tab="voices"]').click();

  press('#mainTabs [data-tab="themes"]');
  assert.ok(d.querySelector('#sourceTabs').hidden, 'row hides on a main tab');
  assert.ok(!d.querySelector('#mainTabs [data-group="sources"]').classList.contains('active'));

  d.querySelector('#mainTabs [data-group="sources"]').click();
  assert.ok(d.querySelector('#sourceTabs [data-tab="voices"]').classList.contains('active'), 'Sources reopens the last source tab');


  // Reload onto YouTube, kept from the days it was a main tab: it opens in its row.
  const r = load('https://desk.test/', { user: { email: 'owner@example.test' } }, { tab: 'youtube', sourceTab: 'voices' });
  await until(() => !r.d.querySelector('#app').hidden, 'reload app');
  assert.equal(r.d.querySelector('#sourceTabs').hidden, false);
  assert.ok(r.d.querySelector('#sourceTabs [data-tab="youtube"]').classList.contains('active') && r.d.querySelector('#mainTabs [data-group="sources"]').classList.contains('active'));

  // An old link to a tab that moved inside opens it with its row.
  const l = load('https://desk.test/?tab=vol', { user: { email: 'owner@example.test' } });
  await until(() => !l.d.querySelector('#app').hidden, 'link app');
  assert.ok(l.d.querySelector('#analyticsTabs [data-tab="vol"]').classList.contains('active') && !l.d.querySelector('#sourceTabs').hidden && !l.d.querySelector('#analyticsTabs').hidden);

  // Grok share link: one visible button, the Grok one.
  const g = load('https://desk.test/?view=grok&k=abc', null);
  await until(() => !g.d.querySelector('#nameGate').hidden, 'name gate');
  g.d.querySelector('#visitorName').value = 'Desk Reader';
  g.d.querySelector('#nameForm').dispatchEvent(new g.w.Event('submit', { bubbles: true, cancelable: true }));
  await until(() => visible(g.d, '#mainTabs button, #sourceTabs button').length === 1, 'single tab');
  assert.deepEqual(visible(g.d, '#mainTabs button, #sourceTabs button'), ['grok']);
  assert.equal(g.d.querySelector('#mainTabs').nextElementSibling.id, 'searchBtn', 'Search after the one tab');

  // Countries share link: its one tab stands on the top row, with no sub-tab row under it.
  const c = load('https://desk.test/?view=countries', null, { visitorName: 'Desk Reader' });
  await until(() => c.d.querySelector('#mainTabs [data-tab="countries"]'), 'countries link');
  assert.deepEqual(visible(c.d, '#mainTabs button, .subtabs button'), ['countries']);
  for (const x of c.d.querySelectorAll('.subtabs')) assert.ok(x.hidden, x.id);


  const errs = [...o.errors, ...r.errors, ...l.errors, ...g.errors, ...c.errors].filter((e) => !/Not implemented/.test(e));
  assert.deepEqual(errs, []);
  console.log('sources tabs: owner grouping, last-source memory, analytics row hide, reload, Grok share scope OK');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
