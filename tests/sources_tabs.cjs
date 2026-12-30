// Sources grouping (19 Dec 2026; Grok left it on 25 Dec): YouTube, Podcast, Substack, Voices and Review sit under one Sources tab
// with a sub-tab row. Owner view: the row shows only while a source tab is open, Sources reopens the last one.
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
    'positioning', 'cftc', 'trend', 'hybrid', 'vol', 'technicals', 'drivers', 'seasonality', 'trades', 'deepdive', 'altdata', 'countries']) assert.ok(!top.includes(t), t + ' left the top bar');
  // His order of 25 Dec 2026, with Movers out of Attention as a tab of its own; Attention next to Movers since 26 Dec 2026;
  // the same night Asia flows then Search went after Watch, and Countries into Sources.
  assert.deepEqual(top, ['themes', 'grok', 'debates', 'tradeideas', 'movers', 'attention', 'asiaflows', 'searchBtn', 'sources', 'analytics', 'research', 'health', 'admin']);
  // Its main button is Watch (his word, 26 Dec 2026); the tab id stays `attention`, so old links and tags keep working.
  // The daily page is News and the lasting debates are Themes since 27 Dec 2026 (his words); the News tab id stays `themes`.
  assert.equal(d.querySelector('#mainTabs [data-tab="themes"]').textContent, 'News');
  assert.equal(d.querySelector('#mainTabs [data-tab="debates"]').textContent, 'Themes');
  assert.equal(d.querySelector('#mainTabs [data-tab="attention"]').textContent, 'Watch');
  for (const r of ['#sourceTabs', '#analyticsTabs', '#researchTabs']) assert.ok(d.querySelector(r).hidden, r + ' hidden on Themes');

  let drawn = 0;
  o.w.MacroDeskMoves = { tab(el, deps) { drawn += 1; assert.equal(el.id, 'scoresBody'); assert.ok(deps.active()); } };
  d.querySelector('#mainTabs [data-tab="movers"]').click();
  assert.equal(drawn, 1);
  assert.equal(d.querySelector('#view-scores').hidden, false);
  assert.ok(d.querySelector('#modelSeg').hidden, 'no edition buttons on Movers');

  // Analytics opens its first visible tab, Research its own row; each row shows only with its group.
  d.querySelector('#mainTabs [data-group="analytics"]').click();
  assert.equal(d.querySelector('#analyticsTabs').hidden, false);
  assert.ok(d.querySelector('#analyticsTabs [data-tab="positioning"]').classList.contains('active'));
  assert.ok(d.querySelector('#mainTabs [data-group="analytics"]').classList.contains('active'));
  d.querySelector('#analyticsTabs [data-tab="vol"]').click();
  assert.equal(o.w.localStorage.getItem('analyticsTab'), 'vol');
  d.querySelector('#mainTabs [data-group="research"]').click();
  assert.ok(d.querySelector('#analyticsTabs').hidden && !d.querySelector('#researchTabs').hidden);
  assert.ok(d.querySelector('#researchTabs [data-tab="research"]').classList.contains('active'));
  d.querySelector('#researchTabs [data-tab="deepdive"]').click();
  assert.ok(d.querySelector('#researchTabs [data-tab="deepdive"]').classList.contains('active'));
  d.querySelector('#mainTabs [data-group="analytics"]').click();
  assert.ok(d.querySelector('#analyticsTabs [data-tab="vol"]').classList.contains('active'), 'Analytics reopens the last tab');

  // A warning on a tab in a row shows on its group button.
  d.querySelector('#analyticsTabs [data-tab="trend"]').textContent = 'Trend ⚠';
  await until(() => /⚠/.test(d.querySelector('#mainTabs [data-group="analytics"]').textContent), 'group warning');
  d.querySelector('#analyticsTabs [data-tab="trend"]').textContent = 'Trend';
  await until(() => !/⚠/.test(d.querySelector('#mainTabs [data-group="analytics"]').textContent), 'group warning cleared');
  d.querySelector('#mainTabs [data-tab="themes"]').click();

  d.querySelector('#mainTabs [data-group="sources"]').click();
  assert.equal(d.querySelector('#sourceTabs').hidden, false);
  assert.ok(d.querySelector('#mainTabs [data-group="sources"]').classList.contains('active'));
  assert.ok(d.querySelector('#sourceTabs [data-tab="youtube"]').classList.contains('active'), 'YouTube first time');
  assert.equal(d.querySelector('[data-tab="next48"]'), null, 'Next 48h left Sources, 26 Dec 2026');
  d.querySelector('#sourceTabs [data-tab="youtube"]').click();
  assert.equal(d.querySelector('#view-feed').hidden, false, 'feed view shown');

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

  d.querySelector('#mainTabs [data-group="analytics"]').click();
  assert.ok(d.querySelector('#sourceTabs').hidden, 'row hides on an analytics tab');
  assert.ok(!d.querySelector('#mainTabs [data-group="sources"]').classList.contains('active'));

  d.querySelector('#mainTabs [data-group="sources"]').click();
  assert.ok(d.querySelector('#sourceTabs [data-tab="voices"]').classList.contains('active'), 'Sources reopens the last source tab');


  // Reload straight onto a stored source tab: row open, Sources active.
  const r = load('https://desk.test/', { user: { email: 'owner@example.test' } }, { tab: 'youtube', sourceTab: 'grok' });
  await until(() => !r.d.querySelector('#app').hidden, 'reload app');
  assert.equal(r.d.querySelector('#sourceTabs').hidden, false);
  assert.ok(r.d.querySelector('#mainTabs [data-group="sources"]').classList.contains('active'));
  assert.ok(r.d.querySelector('#sourceTabs [data-tab="youtube"]').classList.contains('active'));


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


  const errs = [...o.errors, ...r.errors, ...g.errors, ...c.errors].filter((e) => !/Not implemented/.test(e));
  assert.deepEqual(errs, []);
  console.log('sources tabs: owner grouping, last-source memory, analytics row hide, reload, Grok share scope OK');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
