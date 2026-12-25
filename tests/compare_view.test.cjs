// Comparison button on Themes (22 Dec 2026): Fable against Opus, day by day. Made-up rows only; no digest text here.
// Run: cd tests && npm ci && node compare_view.test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');
const site = path.join(__dirname, '..', 'site');
const html = fs.readFileSync(path.join(site, 'index.html'), 'utf8').replace(/<script[^>]*><\/script>/g, '');
const read = (f) => fs.readFileSync(path.join(site, f), 'utf8');
const ROWS = [
  { d: '2026-12-20', read: ['Four runs.'], sections: [
    { title: 'Score', note: 'A note.', cols: ['', 'One <b>', 'Two'], rows: [['Caught', 61, '58'], ['Share', '9.5%', 'none']] },
    { title: 'Errors', fold: true, items: [{ title: 'Wrong <i>date</i>', imp: 'High', what: 'w' }] }, { note: 'no title' }] },
  { d: '2026-12-21', edge: 'Even', read: ['Older day.'], fable: { built: '07:40 SGT', themes: 7 }, opus: { built: '07:50 SGT', themes: 8 }, fable_only: [{ title: 'Old item', imp: 'High' }], opus_only: [] },
  { d: '2026-12-22', built_at: '2026-12-22T01:45:00Z', edge: 'Opus', read: ['Newer day.'], fable: { built: '07:43 SGT', themes: 7 }, opus: { built: '10:40 SGT', themes: 8 },
    differs: [{ title: 'Topic', fable: 'up', opus: 'down' }],
    fable_only: [{ title: 'Low one', imp: 'Low' }, { title: '<img src=x>', imp: 'High', what: 'w', so: 's', where: 'Theme 1' }],
    opus_only: [{ title: 'Big one', big: true, imp: 'High', other: 'one line' }, { title: 'Fresh news', imp: 'High', late: '09:00 SGT' }] },
];
async function until(fn, label) { for (let i = 0; i < 400; i++) { if (fn()) return; await new Promise((r) => setTimeout(r, 5)); } throw new Error('timed out: ' + label); }
function load(url, storage = {}, fail = false) {
  const dom = new JSDOM(html, { url, runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole: new VirtualConsole() });
  const w = dom.window, calls = [];
  const world = { w, d: w.document, calls, fail };
  for (const [k, v] of Object.entries(storage)) w.localStorage.setItem(k, v);
  w.matchMedia = () => ({ matches: false, addEventListener() {} });
  w.scrollTo = () => {};
  w.fetch = async () => ({ ok: false, status: 404, json: async () => null, text: async () => '' });
  w.DASH_CONFIG = { supabaseUrl: 'https://example.test', supabaseKey: 'test' };
  w.supabase = { createClient: () => ({
    rpc: async (k) => { calls.push(k);
      if (k === 'dash_edition_compare') return world.fail ? { data: null, error: new Error('down') } : { data: ROWS, error: null };
      return { data: k === 'dash_index' ? { digests: [], book: {} } : [], error: null }; },
    auth: { onAuthStateChange() {}, getSession: async () => ({ data: { session: { user: { email: 'owner@example.test' } } } }) },
  }) };
  w.eval(read('compare.js')); w.eval(read('app.js'));
  return world;
}
(async () => {
  const o = load('https://desk.test/'), { d } = o;
  await until(() => !d.querySelector('#app').hidden, 'owner app');
  const b = d.querySelector('#sourceTabs button:last-child');
  assert.equal(b.dataset.tab, 'comparison', 'last sub-tab of Sources');
  assert.equal(b.hidden, false);
  b.click();
  await until(() => d.querySelector('.cmp-cols'), 'comparison drawn');
  const body = d.querySelector('#themesBody'), col = (s) => d.querySelector(`.cmp-col[data-side="${s}"]`);
  assert.equal(d.querySelector('#view-themes').hidden, false);
  assert.equal(d.querySelector('#dateSel').value, '2026-12-22', 'newest day first');
  assert.match(body.textContent, /Newer day\./);
  assert.equal(body.querySelector('img'), null, 'text is escaped');
  assert.ok(col('fable').textContent.indexOf('<img') < col('fable').textContent.indexOf('Low one'), 'High before Low');
  assert.match(col('fable').textContent, /Every big Fable theme has a match in Opus/);
  assert.ok(col('opus').querySelector('details').textContent.includes('Fresh news'), 'late news listed apart');
  const nums = (tr) => [...tr.querySelectorAll('td.num')].map((x) => +x.textContent);
  const tr = [...body.querySelectorAll('.cmp-tally tbody tr')];
  assert.deepEqual(nums(tr[0]), [0, 2, 1, 0, 1, 0, 1, 1], 'late items are not counted as misses');
  assert.deepEqual(nums(tr[2]), [0, 3, 2, 0, 1, 0, 1, 1], 'total of both days');
  d.querySelector('#prevDay').click();
  await until(() => /Older day\./.test(body.textContent), 'previous day');
  // A day with more than two runs draws its own tables and lists, and stays out of the day-by-day count.
  d.querySelector('#prevDay').click();
  await until(() => /Four runs\./.test(body.textContent), 'a day with four runs');
  assert.equal(body.querySelector('.cmp-tally'), null);
  assert.deepEqual([...body.querySelectorAll('.cmp-many th')].map((x) => x.textContent), ['', 'One <b>', 'Two']);
  assert.deepEqual([...body.querySelectorAll('.cmp-many td')].map((x) => `${x.textContent}${x.className}`), ['Caught', '61num', '58num', 'Share', '9.5%num', 'none']);
  assert.match(body.querySelector('details.card .cmp-list').textContent, /Wrong <i>date<\/i>/);
  assert.equal(body.querySelectorAll('.cmp-runs > *').length, 3, 'a part without a title is left out');
  assert.equal(d.querySelector('#modelSeg').hidden, true); assert.ok(d.querySelector('#mainTabs [data-group="sources"]').classList.contains('active'));
  // Leaving it falls back to Fable.
  d.querySelector('#analyticsTabs [data-tab="trades"]').click();
  assert.ok(d.querySelector('#modelSeg [data-model="fable"]').classList.contains('active'));
  // A failed read offers a retry and keeps the app up.
  const x = load('https://desk.test/', { tab: 'comparison' }, true);
  await until(() => x.d.querySelector('#retry-themes'), 'retry');
  x.fail = false; x.d.querySelector('#retry-themes').click();
  await until(() => x.d.querySelector('.cmp-cols'), 'retry works');
  // Share links never show it or ask for it, even with it saved as the last model.
  for (const u of ['https://desk.test/?view=themes&k=abc', 'https://desk.test/?view=all&k=abc']) {
    const s = load(u, { model: 'compare', tab: 'comparison' });
    await new Promise((r) => setTimeout(r, 60));
    if (/all/.test(u)) assert.ok(s.d.querySelector('#sourceTabs [data-tab="comparison"]').hidden, u);
    assert.ok(s.d.querySelector('#sourceTabs').hidden, u);
    assert.ok(!s.calls.includes('dash_edition_compare'), u);
  }
  console.log('compare view: all checks passed');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
