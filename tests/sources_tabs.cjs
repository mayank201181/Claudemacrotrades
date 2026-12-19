// Sources grouping (19 Dec 2026): YouTube, Podcast, Grok, Substack, Voices and Review sit under one Sources tab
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
  w.eval(app);
  return { dom, w, d, calls, errors };
}

const visible = (d, sel) => [...d.querySelectorAll(sel)].filter((b) => !b.hidden).map((b) => b.dataset.tab || b.dataset.group);

(async () => {
  // Owner view.
  const o = load('https://desk.test/', { user: { email: 'owner@example.test' } });
  const { d } = o;
  await until(() => !d.querySelector('#app').hidden, 'owner app');
  const top = visible(d, '#mainTabs button');
  for (const t of ['youtube', 'podcast', 'grok', 'substack', 'voices', 'review', 'questions', 'miltonberg']) assert.ok(!top.includes(t), t + ' left the top bar');
  assert.ok(top.includes('sources') && top.includes('trend') && top.includes('seasonality') && top.includes('health'));
  assert.ok(d.querySelector('#sourceTabs').hidden, 'sub-tab row hidden on Themes');

  d.querySelector('#mainTabs [data-group="sources"]').click();
  assert.equal(d.querySelector('#sourceTabs').hidden, false);
  assert.ok(d.querySelector('#mainTabs [data-group="sources"]').classList.contains('active'));
  assert.ok(d.querySelector('#sourceTabs [data-tab="youtube"]').classList.contains('active'), 'YouTube first time');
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

  d.querySelector('#mainTabs [data-tab="trend"]').click();
  assert.ok(d.querySelector('#sourceTabs').hidden, 'row hides on an analytics tab');
  assert.ok(!d.querySelector('#mainTabs [data-group="sources"]').classList.contains('active'));

  d.querySelector('#mainTabs [data-group="sources"]').click();
  assert.ok(d.querySelector('#sourceTabs [data-tab="voices"]').classList.contains('active'), 'Sources reopens the last source tab');


  // Reload straight onto a stored source tab: row open, Sources active.
  const r = load('https://desk.test/', { user: { email: 'owner@example.test' } }, { tab: 'grok' });
  await until(() => !r.d.querySelector('#app').hidden, 'reload app');
  assert.equal(r.d.querySelector('#sourceTabs').hidden, false);
  assert.ok(r.d.querySelector('#mainTabs [data-group="sources"]').classList.contains('active'));
  assert.ok(r.d.querySelector('#sourceTabs [data-tab="grok"]').classList.contains('active'));


  // Grok share link: one visible button, the Grok one.
  const g = load('https://desk.test/?view=grok&k=abc', null);
  await until(() => !g.d.querySelector('#nameGate').hidden, 'name gate');
  g.d.querySelector('#visitorName').value = 'Desk Reader';
  g.d.querySelector('#nameForm').dispatchEvent(new g.w.Event('submit', { bubbles: true, cancelable: true }));
  await until(() => visible(g.d, '#mainTabs button, #sourceTabs button').length === 1, 'single tab');
  assert.deepEqual(visible(g.d, '#mainTabs button, #sourceTabs button'), ['grok']);


  const errs = [...o.errors, ...r.errors, ...g.errors].filter((e) => !/Not implemented/.test(e));
  assert.deepEqual(errs, []);
  console.log('sources tabs: owner grouping, last-source memory, analytics row hide, reload, Grok share scope OK');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
