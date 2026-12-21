// node --test tests/history_render.cjs. Local, generated bars only. No vendor I/O.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');
const source = file => readFileSync(require.resolve('../site/' + file), 'utf8');
const settle = () => new Promise(resolve => setImmediate(resolve));

const dates = Array.from({length: 400}, (_, i) =>
  new Date(Date.UTC(2000, 1, 29 + i - 399)).toISOString().slice(0, 10));
function fixture(id) {
  const c = dates.map((_, i) => 1 + i / 100);
  const range = offset => c.map((x, i) => i < 100 || id === 'DE10Y' ? null : x + offset / 100);
  return { id, d: dates, o: range(0), h: range(1), l: range(-1), c, rolls: [] };
}
const index = {
  version: 1, asof: dates.at(-1),
  series: [
    ['USDJPY', 'FX', 'yen', 'Asia'], ['DE10Y', 'Rates', 'Bund 10Y', 'Europe'],
    ['METAL', 'Commodities', 'Gold', 'Global'], ['KOSPI', 'Equities', 'Korea', 'Asia'],
  ].map(([id, asset_class, aliases, region], i) => ({
    id, asset_class, aliases, region, name: i ? id : 'Dollar / Yen', symbol: id,
    first: dates[0], last: dates.at(-1), rows: dates.length, unit: i === 1 ? '%' : 'price',
    bar_type: i === 1 ? 'close' : 'ohlc', splice: i === 1 ? '' : dates[100],
    source: 'Example', source_url: i === 2 ? 'http://example.org/' : 'https://example.org/' + id,
    source_note: 'Locate ' + id, second: 'test', second_source_url: 'https://example.org/check',
    second_source_note: 'Comparison series', prefix: 'Earlier index', prefix_url: 'https://example.org/early',
    prefix_note: 'Prefix note', primary_first: dates[80], prefix_last: i ? '' : dates[79],
    checked: i ? '' : 'test', status: 'ok', sha256: String(i).repeat(64), stale: 0,
    next: ['2000-03-01T22:00:00Z', '2000-03-02T22:00:00Z', '2000-03-03T22:00:00Z'],
  })),
};
function setup(t, path = '/') {
  const dom = new JSDOM(source('index.html'), {url: 'https://desk.test' + path, runScripts: 'outside-only'});
  const w = dom.window;
  t.after(() => w.close());
  w.matchMedia = () => ({matches: true});
  w.Date.now = () => Date.parse('2000-03-02T23:00:00Z');
  w.HTMLCanvasElement.prototype.getContext = () => ({});
  const $ = s => w.document.querySelector(s);
  const calls = [], downloads = [], charts = [];
  w.fetch = async (url, opts) => {
    calls.push(url);
    assert.equal(opts.cache, 'no-store');
    assert.equal(opts.headers.Authorization, 'Bearer test');
    const params = new URL(url, w.location.href).searchParams;
    const id = params.get('id');
    if (id) assert.equal(params.get('sha'), index.series.find(m => m.id === id).sha256);
    return {ok: true, json: async () => id ? fixture(id) : index};
  };
  w.MacroDeskHistoryChart = {open: item => charts.push(item), close(){}};
  w.MacroDeskHistoryExport = {xlsx: items => downloads.push(items), csv: item => downloads.push(item)};
  const session = async () => ({user: {id:'demo'}, access_token:'test'});
  const deps = {session, active: () => true, esc: v => String(v ?? '')};
  function fill(s, value) {
    const q = $(s);
    q.value = value;
    q.dispatchEvent(new w.Event(q.type === 'search' ? 'input' : 'change', {bubbles: true}));
  }
  w.eval(source('history.js'));
  const render = () => w.MacroDeskHistory.render($('#scoresBody'), deps);
  return {w, $, deps, session, render, fill, calls, downloads, charts};
}
test('Index only on entry, aliases and filters, missed run, calendar ranges and bounded DOM', async t => {
  const {w, $, calls, render, fill, charts} = setup(t);
  await render();
  assert.deepEqual(calls, ['/api/history/read']);
  for (const [word, id] of [['yen','USDJPY'],['bund','DE10Y'],['gold','METAL'],['kospi','KOSPI']]) {
    fill('.hist input[type=search]', word);
    assert.equal($('.hist [data-open]').dataset.open, id);
    assert.match($('.hist-row').textContent, /stale by 2 days/);
  }
  fill('.hist input[type=search]', '');
  fill('.hist-query select', 'Asia');
  $('[data-class=FX]').click();
  assert.equal(w.document.querySelectorAll('.hist-row').length, 1);
  assert.equal(calls.length, 1);
  $('[data-open=USDJPY]').click();
  await settle();
  assert.equal(charts.length, 1);
  assert.equal(charts[0].lagText, 'stale by 2 days');
  assert.equal(charts[0].from, '1999-02-28');
  assert.equal($('[data-range="1Y"]').getAttribute('aria-pressed'), 'true');
  assert.match($('.hist-view').textContent, /close only before/);
  assert.equal($('.hist tbody td').textContent, dates.at(-1));
  $('[data-range=Max]').click();
  assert.equal($('[data-from]').value, dates[0]);
  assert.equal(w.document.querySelectorAll('.hist tbody tr').length, 50);
  $('[data-page="1"]').click();
  assert.equal($('.hist tbody td').textContent, dates.at(-51));
  fill('[data-to]', dates[10]);
  assert.equal(w.document.querySelectorAll('.hist tbody tr').length, 11);
  assert.equal($('.hist tbody td:nth-child(2)').textContent, '');
  fill('[data-from]', '1980-01-01');
  assert.equal($('[data-from]').value, dates[0]);
  fill('[data-to]', '2010-01-01');
  assert.equal($('[data-to]').value, dates.at(-1));
  await render();
  $('[data-table=USDJPY]').click();
  await settle();
  assert.equal(calls.filter(c => c.includes('id=USDJPY')).length, 1);
  assert.equal(w.localStorage.length + w.sessionStorage.length, 0);
});
test('Public source links show true coverage, distinct from the first complete candle', async t => {
  const {$, render} = setup(t);
  await render();
  $('[data-table=USDJPY]').click();
  await settle();
  for (const [role, path] of [['primary','USDJPY'], ['second','check'], ['prefix','early']]) {
    const link = $('.hist-caption [data-source=' + role + ']');
    assert.equal(link.href, 'https://example.org/' + path);
    assert.equal(link.target, '_blank');
    assert.equal(link.rel, 'noopener noreferrer');
    assert.equal(link.getAttribute('referrerpolicy'), 'no-referrer');
  }
  assert.equal($('[data-source=primary]').textContent, 'Source: Example');
  assert.match($('[data-source=second]').textContent, /checked vs test/);
  assert.ok($('.hist-caption').textContent.includes(dates[80] + ' – ' + dates.at(-1)));
  assert.ok($('.hist-caption').textContent.includes(dates[0] + ' – ' + dates[79]));
  assert.ok($('.hist-note').textContent.includes(dates[100]));
  assert.match($('.hist-meta').textContent, /Prefix note/);
  $('[data-table=METAL]').click();
  await settle();
  assert.equal($('[data-source=primary]'), null);
  assert.equal($('[data-source=prefix]'), null);
  assert.match($('.hist-caption').textContent, /unchecked/);
  assert.equal($('[data-source=second]').textContent, 'Second source: test');
});
test('Range statistics use yield bp and full-history percentile; workbook fetches only when requested', async t => {
  const {$, calls, render, fill, downloads} = setup(t);
  await render();
  for (const id of ['DE10Y','METAL','KOSPI']) $('[data-add=' + id + ']').click();
  assert.equal(calls.length, 1);
  $('[data-table=DE10Y]').click();
  await settle();
  fill('[data-from]', dates[197]);
  fill('[data-to]', dates[199]);
  assert.equal($('.hist-summary dd').textContent, '+2.00 bp');
  assert.equal($('.hist-summary div:nth-child(2) dd').textContent, '0.00 bp');
  assert.equal($('.hist-summary div:nth-child(3) dd').textContent, '50.0%');
  assert.equal($('.hist tbody td:nth-child(2)').textContent, '');
  $('[data-workbook]').click();
  await settle();
  assert.equal(downloads[0].length, 3);
  assert.ok(downloads[0].every(item => item.from === dates[197] && item.to === dates[199]));
  assert.equal(calls.length, 4);
  $('[data-csv]').click();
  await settle();
  assert.equal(downloads[1].meta.id, 'DE10Y');
  assert.equal(downloads[1].to, dates[199]);
  assert.equal(calls.length, 4);
});
test('Series request failure can retry; delayed response cannot overwrite a newer selection', async t => {
  const {w, $, render} = setup(t);
  await render();
  const fetch = w.fetch;
  w.fetch = async () => ({ok:false});
  $('[data-table=METAL]').click();
  await settle();
  assert.match($('.hist-view').textContent, /Could not load/);
  let resume;
  w.fetch = (...args) => new Promise(resolve => {resume = () => resolve(fetch(...args));});
  $('[data-table=METAL]').click();
  await settle();
  w.fetch = fetch;
  $('[data-table=KOSPI]').click();
  await settle();
  resume();
  await settle();
  assert.equal($('.hist-view h2').textContent, 'KOSPI');
  w.MacroDeskHistory.unmount();
  assert.equal($('.hist'), null);
});
for (const [path, loggedIn, visible] of [
  ['/?view=history', true, true], ['/?view=history', false, false],
  ['/?view=all&k=local', true, false], ['/?view=cftc', true, false], ['/', true, false],
]) {
  test('App route ' + path + ' signed in ' + loggedIn, async t => {
    const {w, $, session, calls} = setup(t, path);
    w.localStorage.setItem('tab', 'history');
    w.localStorage.setItem('visitorName', 'test');
    w.MacroDeskCftc = {render(){}};
    w.DASH_CONFIG = {};
    w.supabase = {createClient: () => ({
      auth: {onAuthStateChange(){}, getSession: async () => ({data:{session: loggedIn ? await session() : null}})},
      rpc: async fn => ({data: fn === 'dash_all_access' ? 'approved' : {digests: []}}),
    })};
    w.eval(source('app.js'));
    await settle();
    assert.equal(!!$('.hist'), visible);
    const button = $('#analyticsTabs [data-tab=history]');
    if (!visible && path !== '/') {
      assert.equal(button.hidden, true);
      button.click();
      await settle();
      assert.equal(!!$('.hist'), false);
    }
    assert.equal(calls.length, visible ? 1 : 0);
  });
}
