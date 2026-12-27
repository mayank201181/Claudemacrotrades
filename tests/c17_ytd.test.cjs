// A5. Replay the actual Trades valuation and markup with generated cards and a fixed clock.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');

const seed = 20261219, year = Math.floor(seed / 10000);
const day = n => new Date(Date.UTC(year + 1, 0, n)).toISOString().slice(0, 10);
const at = (n, time) => day(n) + 'T' + time + ':00Z';
const key = 'ye' + year;
const freeze = {d: day(0), mark: 12, r: 1, basis: 'daily close', at: at(1, '00:07')};
const sample = (pid, overrides = {}) => ({
  model: 'fixture', pid, status: 'open', tclass: 'tactical', opened: day(-6), filled: day(-5),
  direction: 1, entry: 10, stop: 8, marks: [], meta: {[key]: freeze}, ...overrides,
});

function desk(t) {
  const read = name => readFileSync(require.resolve('../site/' + name), 'utf8');
  const {window: w} = new JSDOM(read('index.html'), {runScripts: 'outside-only', url: 'https://example.invalid/'});
  t.after(() => w.close());
  let data;
  w.DASH_CONFIG = {};
  w.MD_UPKEEP_STOPPED = '';
  w.matchMedia = () => ({});
  w.HTMLCanvasElement.prototype.getContext = () => ({});
  w.supabase = {createClient: () => ({auth: {onAuthStateChange() {}}, rpc: async () => ({data})})};
  w.eval(read('ytd.js'));
  w.eval(read('app.js').replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/,
    '\n  window.api = {state, renderTrades, bookAsOf, annualValue, curR};\n})();'));
  const {state, renderTrades, bookAsOf, annualValue, curR} = w.api;
  const text = id => w.document.querySelector(id).textContent;
  return async (trades, clock, asof = null) => {
    data = {trades};
    w.Date.now = () => Date.parse(clock);
    Object.assign(state, {tab: 'trades', period: 'ytd', sub: 'entered', asof});
    await renderTrades();
    const date = asof || new Date(w.Date.now() + 8 * 3600000).toISOString().slice(0, 10);
    const view = w.MacroDeskYTD.ytdView(asof ? bookAsOf(data, asof) : data, date, null, annualValue);
    return {r: Array.from(view.trades, curR), sleeves: view.period.bridge,
      bridge: text('#annualBridge'), rows: text('#tradesBody'), analytics: text('#analytics')};
  };
}

test('1–5 Jan 2027 · carry is flat at the verified freeze until a new observation, then rebased once', async t => {
  const replay = desk(t);
  // The last hourly bar looks like 1 Jan in Singapore. Its price must not displace the freeze.
  const cards = [sample('A', {live: {as_of: at(0, '21:00'), price: 11, r: .5}}),
    sample('B', {tclass: 'macro', marks: [{d: day(-1), mark: 11, r: .5}]}),
    sample('C', {tclass: 'convexity', meta: {[key]: {...freeze, basis: 'model value at the 22:00 UTC close'}}})];
  const original = structuredClone(cards);
  for (const n of [1, 2, 3, 4]) {
    const v = await replay(cards, at(n, '04:00'));
    assert.deepEqual(v.r, [0, 0, 0]);
    for (const s of v.sleeves) {
      assert.equal(s.total, 0);
      assert.equal(s.inception, freeze.r);
      assert.equal(s.opening, freeze.r);
      assert.equal(s.marked.dates[0], freeze.d);
      assert.equal(s.unpriced + s.stale, 0);
    }
    assert.match(v.bridge, /reconciled/);
    assert.match(v.rows, /frozen 2026-12-31/);
    assert.match(v.analytics, /Year-end freeze · 1 · \+0\.00R/);
    assert.doesNotMatch(v.analytics, /[1-9] unpriced|missing period basis · [A-C]|not marked yet/);
  }
  assert.deepEqual(cards, original);
  const hourly = [sample('A', {live: {as_of: at(4, '03:00'), price: 11, r: .5}})];
  assert.equal((await replay(hourly, at(4, '04:00'))).sleeves[0].total, -.5);
  const now = [sample('A', {live: {as_of: at(5, '03:00'), price: 13, r: 1.5,
    daily_close_d: day(4), daily_close: 12.5, daily_r: 1.25}})];
  const current = await replay(now, at(5, '04:00'));
  assert.deepEqual(current.r, [.5]);
  assert.equal(current.sleeves[0].total, .5);
  assert.doesNotMatch(current.rows, /frozen/);
});

test('historical 1–4 Jan excludes later marks, then uses the first dated mark', async t => {
  const replay = desk(t);
  const cards = [sample('A', {marks: [{d: day(-1), r: -.5}, {d: day(4), r: 1.25}]}),
    sample('P', {status: 'pending', filled: null, opened: day(2), meta: {}})];
  const prior = await replay(cards, at(5, '04:00'), day(2));
  assert.equal(prior.sleeves[0].total, 0);
  assert.match(prior.rows, /frozen 2026-12-31/);
  const marked = await replay(cards, at(5, '04:00'), day(4));
  assert.equal(marked.sleeves[0].total, .25);
  assert.doesNotMatch(marked.rows, /frozen/);
});

test('invalid, early, provisional and missing freezes never manufacture a paired zero', async t => {
  const replay = desk(t);
  for (const card of [sample('A', {meta: {}}), sample('B', {meta: {}, marks: [freeze]}),
      sample('C', {meta: {[key]: {...freeze, r: -1}}}), sample('D', {filled: day(1) + ' 08:00 SGT'}),
      sample('E', {meta: {[key]: {...freeze, at: at(2, '00:07')}}}), sample('F', {status: 'closed', closed: day(1)})]) {
    const v = await replay([card], at(1, '04:00'));
    assert.equal(v.sleeves[0].total, null);
    assert.doesNotMatch(v.rows, /frozen/);
  }
  const early = await replay([sample('G')], at(1, '00:06'));
  assert.equal(early.sleeves[0].total, null);
  assert.doesNotMatch(early.rows, /frozen/);
});

test('after the first NY close show the dated zero as stale, never hide an overdue feed or a stale January price', async t => {
  const replay = desk(t);
  const unmarked = [sample('A')];
  assert.equal((await replay(unmarked, at(4, '21:59'))).sleeves[0].total, 0);
  const late = await replay(unmarked, at(4, '22:00'));
  assert.deepEqual(late.r, [0]);
  assert.match(late.rows, /frozen 2026-12-31 · stale by 5 days\s*\+0\.00R/);
  assert.equal(late.sleeves[0].total, null);
  assert.equal(late.sleeves[0].stale, 1);
  assert.equal(late.sleeves[0].unpriced, 0);
  const stale = await replay([sample('A', {live: {as_of: at(4, '00:00'), r: .25}})], at(5, '04:00'));
  assert.deepEqual(stale.r, [-.75]);
  assert.equal(stale.sleeves[0].total, null);
  assert.doesNotMatch(stale.rows, /frozen/);
});

test('a January book mark beats the old December hourly, never masquerading as a live quote', async t => {
  const replay = desk(t);
  const old = {as_of: at(0, '21:00'), price: 11, r: .5};
  const marks = [{d: day(4), mark: 13, r: 1.5}, {d: day(1), mark: 9, r: -.5}];
  const v = await replay([sample('A', {live: old, marks}), sample('B', {marks}),
    sample('C', {tclass: 'macro', marks, live: old})], at(5, '04:00'));
  assert.deepEqual(v.r, [.5, .5, .5]);
  assert.equal(v.sleeves[0].stale, 2);
  assert.equal(v.sleeves[0].total, null);
  assert.equal(v.sleeves[1].total, .5);
  assert.match(v.rows, /book 2027-01-04 · stale/);
  assert.doesNotMatch(v.rows, /frozen/);
  const invalid = await replay([sample('X', {marks: [{d: day(2), r: null}, {d: day(2), r: ' '},
    {d: day(6), r: -3}, {d: 'invalid', r: 1}]})], at(2, '03:00'));
  assert.equal(invalid.sleeves[0].total, 0);
  const malformedFill = await replay([sample('M', {filled: day(-3) + ' 30:00 SGT'})], at(1, '04:00'));
  assert.deepEqual(malformedFill.r, [null]);
  assert.doesNotMatch(malformedFill.rows, /frozen/);
});

test('an empty hourly response has no valuation and cannot displace a verified opening', async t => {
  const replay = desk(t);
  for (const live of [{}, {as_of: at(1,'02:00'), r: null}, {as_of: at(1,'02:00'), r:' '}]) {
    const v = await replay([sample('A', {live})], at(2,'03:00'));
    assert.deepEqual(v.r, [0]);
    assert.equal(v.sleeves[0].total, 0);
    assert.match(v.rows, /frozen 2026-12-31/);
  }
});
