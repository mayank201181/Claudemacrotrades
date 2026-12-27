// Run with node --test tests/ytd_period.test.cjs. A simulated year-end on synthetic cards (no real book data).
// Owner's ask 14 Dec 2026: ITD = cumulative; YTD = the new year alone, a trade carried over from 31 Dec counting
// only from its 31 Dec mark (dash-mark writes meta.ye<year>; the book's own daily mark stands in without one).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const { ytdView, carryOf } = require('../site/ytd.js');

const book = () => ({
  trades: [
    // closed in 2026: in ITD only
    { model: 'fable', pid: 'P01', status: 'closed-target', tclass: 'tactical', opened: '2026-11-02', filled: '2026-11-02 09:00 SGT', closed: '2026-11-20', result_r: 2, entry: 100, stop: 99, target: 102 },
    { model: 'fable', pid: 'P02', status: 'closed-stop', tclass: 'tactical', opened: '2026-12-01', filled: '2026-12-01', closed: '2026-12-31', result_r: -1, entry: 100, stop: 99, target: 102 },
    { model: 'fable', pid: 'P03', status: 'missed', tclass: 'tactical', opened: '2026-12-10', closed: '2026-12-12' },
    // carried, still open: +1.5R at 31 Dec, +2.0R now -> +0.5R this year
    { model: 'fable', pid: 'P04', status: 'open', tclass: 'tactical', opened: '2026-12-15', filled: '2026-12-15 10:00 SGT', entry: 100, stop: 98, target: 106,
      meta: { ye2026: { d: '2026-12-31', mark: 103, r: 1.5, basis: 'daily close' } }, live: { as_of: '2027-01-05T03:00:00Z', price: 104, r: 2, daily_r: 1.9 },
      marks: [{ d: '2026-12-30', mark: 102, r: 1 }, { d: '2027-01-04', mark: 103.8, r: 1.9 }] },
    // carried, closed in 2027 at the stop: -1R since inception, from +0.5R at year-end -> -1.5R this year (a loss)
    { model: 'fable', pid: 'P05', status: 'closed-stop', tclass: 'tactical', opened: '2026-12-20', filled: '2026-12-20', closed: '2027-01-03', result_r: -1, entry: 50, stop: 49, target: 53,
      meta: { ye2026: { d: '2026-12-31', mark: 50.5, r: 0.5, basis: 'daily close' } } },
    // carried, no year-end mark: the book's mark on 31 Dec stands in
    { model: 'fable', pid: 'P06', status: 'closed-target', tclass: 'tactical', opened: '2026-12-28', filled: '2026-12-28', closed: '2027-01-04', result_r: 3, entry: 10, stop: 9, target: 13,
      marks: [{ d: '2026-12-31', mark: 11, r: 1 }, { d: '2027-01-02', mark: 12, r: 2 }] },
    // carried, no mark at all: full R, flagged
    { model: 'fable', pid: 'P07', status: 'closed-target', tclass: 'tactical', opened: '2026-12-29', filled: '2026-12-29', closed: '2027-01-05', result_r: 2, entry: 10, stop: 9, target: 12 },
    // carded in 2026, filled in 2027: all of it counts
    { model: 'fable', pid: 'P08', status: 'closed-target', tclass: 'tactical', opened: '2026-12-31', filled: '2027-01-02', closed: '2027-01-06', result_r: 1.2, entry: 10, stop: 9, target: 11.2 },
    // new in 2027
    { model: 'fable', pid: 'P09', status: 'closed-stop', tclass: 'tactical', opened: '2027-01-04', filled: '2027-01-04', closed: '2027-01-06', result_r: -1, entry: 10, stop: 9, target: 12 },
    // FX filled 1 Jan 01:00 SGT, before the 31 Dec New York close: the marker wrote a year-end mark, so it is rebased
    { model: 'fable', pid: 'P11', status: 'open', tclass: 'tactical', opened: '2026-12-31', filled: '2027-01-01 01:00 SGT', entry: 1, stop: 0.99, target: 1.02,
      meta: { ye2026: { d: '2026-12-31', mark: 1.01, r: 1, basis: 'daily close' } }, live: { as_of: '2027-01-05T03:00:00Z', price: 1.015, r: 1.5 } },
    // pending across the year
    { model: 'fable', pid: 'P10', status: 'pending', tclass: 'tactical', opened: '2026-12-30', entry: 10, stop: 9, target: 12 },
    // the 3-month sleeve, carried
    { model: 'fable', pid: 'M01', status: 'open', tclass: 'macro', opened: '2026-11-16', filled: '2026-11-17 09:00 SGT', entry: 1, stop: 0.9, target: 1.3,
      meta: { ye2026: { d: '2026-12-31', mark: 1.05, r: 0.5, basis: 'daily close' } }, live: { as_of: '2027-01-05T03:00:00Z', price: 1.1, r: 1 } },
  ],
  tested: [{ d: '2026-12-20', idea: 'old', verdict: 'not carded' }, { d: '2027-01-04', idea: 'new', verdict: 'not carded' }],
});

test('YTD keeps only this year and rebases carried trades on the 31 Dec mark', () => {
  const v = ytdView(book(), '2027-01-06');
  const by = Object.fromEntries(v.trades.map((t) => [t.pid, t]));
  assert.deepEqual(Object.keys(by).sort(), ['M01', 'P04', 'P05', 'P06', 'P07', 'P08', 'P09', 'P10', 'P11']);
  assert.equal(by.P11.live.r, 0.5);
  assert.equal(by.P04.live.r, 0.5);
  assert.equal(by.P04.live.daily_r, 0.4);
  assert.deepEqual(by.P04.marks.map((m) => [m.d, m.r]), [['2027-01-04', 0.4]]);
  assert.equal(by.P05.result_r, -1.5);
  assert.equal(by.P06.result_r, 2);
  assert.equal(by.P06.carry.src, 'book mark (no year-end mark written)');
  assert.equal(by.P07.result_r, 2);
  assert.ok(by.P07.carry.missing);
  assert.deepEqual(v.period.unmarked, ['P07']);
  assert.equal(by.P08.result_r, 1.2);
  assert.equal(by.P08.carry, undefined);
  assert.equal(by.M01.live.r, 0.5);
  assert.equal(v.period.carried, 5);
  assert.deepEqual(v.tested.map((x) => x.idea), ['new']);
  // ITD values kept, and the input untouched
  assert.equal(by.P05.itd.result_r, -1);
  assert.equal(book().trades[4].result_r, -1);
});

test('ITD = 2026 share + YTD for every carried trade', () => {
  const b = book();
  const v = ytdView(b, '2027-01-06');
  for (const t of v.trades.filter((x) => x.carry && !x.carry.missing)) {
    const orig = b.trades.find((x) => x.pid === t.pid);
    const itd = orig.result_r ?? orig.live.r, ytd = t.result_r ?? t.live.r;
    assert.ok(Math.abs(t.carry.r + ytd - itd) < 1e-9, t.pid);
  }
});

test('in 2026 nothing is carried (the book began in 2026) and a simulated year-end replays on today\'s book', () => {
  const v = ytdView(book(), '2026-12-20');
  assert.equal(v.period.carried, 0);
  const sim = ytdView(book(), '2026-12-20', { start: '2026-12-31' });
  assert.ok(!sim.trades.some((t) => t.pid === 'P01'));
  assert.equal(carryOf(book().trades[3], 2027).r, 1.5);
});

function render(period) {
  const nodes = {};
  const node = (id) => nodes[id] ||= { dataset: {}, innerHTML: '', textContent: '' };
  const document = {
    hidden: false, documentElement: node('root'), body: node('body'), querySelector: node, addEventListener() {},
    querySelectorAll: () => [], createElement: () => ({ getContext: () => ({}) }),
  };
  const sb = { auth: { onAuthStateChange() {} }, rpc: async () => ({ data: book(), error: null }) };
  const window = { DASH_CONFIG: {}, MD_UPKEEP_STOPPED: '', supabase: { createClient: () => sb } };
  const context = {
    window, document, location: { search: '' }, URLSearchParams, matchMedia: () => ({}),
    Date: class extends Date { static now() { return Date.parse('2027-01-06T04:00:00Z'); } },
    MutationObserver: class { observe() {} }, setInterval() {}, localStorage: { getItem: () => null, setItem() {} },
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '..', 'site', 'ytd.js'), 'utf8'), context);
  const app = fs.readFileSync(path.join(__dirname, '..', 'site', 'app.js'), 'utf8');
  vm.runInNewContext(app.replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/, '\n  window.api = {state, renderTrades};\n})();'), context);
  const { state, renderTrades } = window.api;
  Object.assign(state, { tab: 'trades', model: 'fable', asof: null, sub: 'entered', tfilter: 'all', period });
  return renderTrades().then(() => ({ a: node('#analytics').innerHTML, body: node('#tradesBody').innerHTML, note: node('#periodNote').innerHTML }));
}

test('the Trades tab: ITD sums the whole book, YTD the year alone', async () => {
  const itd = await render('itd');
  // ITD closed daily trades: P01 +2, P02 -1, P05 -1, P06 +3, P07 +2, P08 +1.2, P09 -1 = +5.20R, 4 wins of 7
  assert.match(itd.a, /\+5\.20R/);
  assert.match(itd.a, /<div class="v ">7<\/div><div class="s">4 wins/);
  assert.match(itd.note, /inception to date/);
  assert.match(itd.body, /P01/);
  const ytd = await render('ytd');
  // YTD: P05 -1.5, P06 +2, P07 +2 (flagged), P08 +1.2, P09 -1 = +2.70R, 3 wins of 5
  assert.match(ytd.a, /Realised 2027/);
  assert.match(ytd.a, /\+2\.70R/);
  assert.match(ytd.a, /<div class="v ">5<\/div><div class="s">3 wins/);
  assert.match(ytd.note, /2027 only · 5 trades carried in from 2026/);
  assert.match(ytd.note, /no year-end mark: P07/);
  assert.match(ytd.body, /carried from 31 Dec at 103\.00 \(\+1\.50R booked in 2026\)/);
  assert.ok(!/P01|P02|P03/.test(ytd.body));
});

test('a close stamped before 08:00 SGT on 1 Jan is last year (31 Dec New York session), later is this year', () => {
  const { ytdView } = require('../site/ytd.js');
  const mk = (pid, closed) => ({ model: 'fable', pid, status: 'closed-target', tclass: 'tactical', opened: '2026-12-20',
    filled: '2026-12-21', closed, entry: 1, stop: 0.99, target: 1.02, direction: 1, result_r: 1.5, meta: {},
    marks: [{ d: '2026-12-30', r: 0.5, mark: 1.005 }] });
  const v = ytdView({ trades: [mk('P12', '2027-01-01 01:00 SGT'), mk('P13', '2027-01-01 09:00 SGT'), mk('P14', '2027-01-02')] }, '2027-01-05');
  const by = Object.fromEntries(v.trades.map((t) => [t.pid, t]));
  assert.deepEqual(Object.keys(by).sort(), ['P13', 'P14']);
  assert.equal(by.P13.result_r, 1);
});
