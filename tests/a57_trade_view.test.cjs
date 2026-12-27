// Run with node --test tests/a57_trade_view.test.cjs. All RPCs and cards are synthetic.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

function openBook() {
  const cards = {
    trades: [
      { model: 'fable', pid: 'P11', title: 'Example', tclass: 'tactical', status: 'closed-target',
        opened: '2026-12-06', filled: '2026-12-07', closed: '2026-12-10', result_r: 2, entry: 100, stop: 95, target: 110,
        marks: [{d: '2026-12-08', mark: 98, r: -0.4}], log: [{d: '2026-12-10', text: 'Future exit'}],
        meta: {twin: 'example', twin_asof: '2026-12-10T00:00:00Z', twin_r: 3, twin_state: 'touch'} },
      { model: 'fable', pid: 'P12', title: 'Later', tclass: 'tactical', status: 'open', opened: '2026-12-09',
        filled: '2026-12-09', marks: [{d: '2026-12-09', mark: 99, r: 1.45}] },
    ],
    tested: [{d: '2026-12-08', idea: 'Test only', verdict: 'not carded', fail_code: 'd',
      outcome: {ref_d: '2026-12-08', last_d: '2026-12-16', ret5: 2.5, ret_last: 2.3}}],
  };
  const row = {dataset: {id: 'fable-P11'}};
  const nodes = {};
  const node = id => nodes[id] ||= {dataset: {}, innerHTML: '', textContent: ''};
  const document = {
    hidden: false, documentElement: node('root'), body: node('body'), querySelector: node, addEventListener() {},
    querySelectorAll: selector => selector === '#tradesBody tr.click' ? [row] : [],
    createElement: () => ({getContext: () => ({})}),
  };
  const sb = {auth: {onAuthStateChange() {}}, rpc: async fn => {
    assert.equal(fn, 'dash_trades');
    return {data: cards, error: null};
  }};
  const window = {DASH_CONFIG: {}, MD_UPKEEP_STOPPED: '', supabase: {createClient: () => sb}};
  const context = {
    window, document, location: {search: ''}, URLSearchParams, matchMedia: () => ({}),
    Date: class extends Date {static now() {return Date.parse('2026-12-10T00:10:00Z');}},
    MutationObserver: class {observe() {}}, setInterval() {}, localStorage: {getItem: () => null, setItem() {}},
  };
  const app = fs.readFileSync(path.join(__dirname, '..', 'site', 'app.js'), 'utf8');
  vm.runInNewContext(app.replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/, '\n  window.api = {state, renderTrades, bookAsOf};\n})();'), context);
  const {state, renderTrades, bookAsOf} = window.api;
  Object.assign(state, {tab: 'trades', model: 'fable', asof: '2026-12-08', sub: 'entered'});
  return {node, state, renderTrades, bookAsOf, cards, click: () => row.onclick({target: {closest: () => null}})};
}

test('expanding a past row retains the selected day and its mark', async () => {
  const {node, renderTrades, click} = openBook();
  await renderTrades();
  assert.match(node('#tradesBody').innerHTML, /-0\.40R/);
  click();
  const body = node('#tradesBody').innerHTML;
  assert.ok(body.includes('-0.40R') && body.includes('Book as it stood') && !/closed-target|P12|Future exit/.test(body));
  assert.match(node('#tradeDate').innerHTML, /value="2026-12-08" selected/);
});

test('a replay never grades a future outcome or shows later fill, log or twin data', () => {
  const {bookAsOf, cards} = openBook();
  const snapshot = bookAsOf(cards, '2026-12-08');
  assert.equal(snapshot.tested[0].outcome, null);
  assert.equal(snapshot.trades[0].log.length, 0);
  assert.equal(snapshot.trades[0].meta.twin_r, undefined);
  const pending = bookAsOf(cards, '2026-12-06').trades[0];
  assert.equal(pending.filled, null);
  assert.equal(pending.entry, null);
  assert.equal(cards.trades[0].entry, 100);
  assert.equal(cards.trades[0].meta.twin_r, 3);
  assert.equal(cards.tested[0].outcome.ret5, 2.5);
});

test('without an hourly mark the daily book cannot report a prior R as current', async () => {
  const {node, state, renderTrades} = openBook();
  state.asof = null;
  await renderTrades();
  assert.match(node('#analytics').innerHTML, /1 of 1 not marked yet/);
  assert.ok(!node('#tradesBody').innerHTML.includes('+1.45R'));
});
