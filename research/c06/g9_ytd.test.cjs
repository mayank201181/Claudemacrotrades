// Synthetic R and generated dates. No network or authentication.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {createRequire} = require('node:module');
const {JSDOM} = createRequire(require.resolve('../../tests/package.json'))('jsdom');
const ytd = require('../../site/ytd.js');
const marker = require('../../supabase/functions/_shared/yearend.ts');

const seed = 20261216, year = Math.floor(seed / 10000);
const day = offset => new Date(Date.UTC(year + 1, 0, offset)).toISOString().slice(0,10);
const stamp = h => day(1) + ' ' + h + ' SGT';
const key = marker.yeKey(day(0));
const start = marker.yeCaptureFrom(day(0));
const asOf = new Date(start + 2 * 86400000).toISOString();
const base = {pid:'SIM', status:'open', tclass:'tactical', model:'fable', opened:day(-7), filled:day(-6)};
const freeze = {r:1.5, mark:5, d:day(0)};
const view = trades => ytd.ytdView({trades}, day(3));

test('SGT year boundary includes early stamped fills and excludes early exits even before the marker writes', () => {
  for (const [time, early] of [['00:00',true], ['7:59',true], ['08:00',false], ['09:00',false]]) {
    const t = {...base, filled:stamp(time), live:{r:-1, as_of:asOf}};
    const unmarked = view([t]).period.unmarked;
    assert.equal(unmarked.length, Number(early));
    const closed = {...base, closed:stamp(time), status:'closed-stop', result_r:-1};
    assert.equal(view([closed]).trades.length, Number(!early));
    const fallback = view([{...t, marks:[freeze]}]);
    assert.equal(fallback.trades[0].live.r, early ? -2.5 : -1);
  }
  assert.equal(view([{...base, filled:day(1)}]).period.unmarked.length, 0);
});

test('A valid freeze wins. A later-dated one cannot replace the latest prior book mark', () => {
  const book = { ...base, live:{r:1.75, daily_r:1}, marks:[freeze, {r:-1,d:day(-1)}, {r:1.75,d:day(3)}] };
  const input = {...book, meta:{[key]:{r:0, d:day(0)}}};
  const untouched = structuredClone(input);
  assert.equal(view([input]).trades[0].live.r, 1.75);
  assert.deepEqual(input, untouched);
  const fallback = view([{...book, meta:{[key]:{r:3, d:day(2)}}}]);
  const [t] = fallback.trades;
  assert.equal(t.live.r, 0.25);
  assert.equal(t.live.daily_r, -0.5);
  assert.deepEqual(t.marks.map(x => x.r), [0.25]);
  assert.deepEqual(fallback.period.fallback, [base.pid]);
});

function app(t, trades) {
  const source = name => readFileSync(require.resolve('../../site/' + name), 'utf8');
  const {window:w} = new JSDOM(source('index.html'), {runScripts:'outside-only', url:'https://example.invalid/'});
  t.after(() => w.close());
  w.matchMedia = () => ({});
  w.Date.now = () => Date.parse(asOf);
  w.HTMLCanvasElement.prototype.getContext = () => ({});
  w.DASH_CONFIG = {};
  w.supabase = {createClient: () => ({auth:{onAuthStateChange(){}}, rpc:async () => ({data:{trades}})})};
  w.MacroDeskYTD = ytd;
  w.eval(source('app.js').replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/, '\n  window.api={state,renderTrades,bookAsOf,curR,twinHtml,twinStat};\n})();'));
  Object.assign(w.api.state, {tab:'trades', period:'ytd'});
  return {...w.api, w, text:id => w.document.getElementById(id).textContent};
}

test('Prior snapshots never reveal later exits or year-end marks. YTD freezes at the official mark', async t => {
  const card = {...base, status:'closed-target', tclass:'macro', closed:day(3), result_r:2,
    meta:{[key]:freeze, why:'future exit'}, marks:[{d:day(-1),r:-1}]};
  const early = {...base, pid:'EXIT', status:'closed-stop', result_r:-1, closed:stamp('07:59')};
  const book = {trades:[card,early]};
  const {state,bookAsOf,curR,renderTrades,text,w} = app(t, book.trades);
  const prior = bookAsOf(book, day(-1)).trades[0];
  assert.ok(!(key in prior.meta) && !prior.meta.why);
  const close = bookAsOf(book,day(0));
  assert.equal(curR(close.trades[0]), freeze.r);
  assert.equal(close.trades[1].status, 'closed-stop');
  const sameMorning = {...early, opened:day(1), filled:stamp('07:01')};
  assert.equal(bookAsOf({trades:[sameMorning]},day(0)).trades[0].status, early.status);
  assert.equal(bookAsOf({trades:[{...sameMorning, filled:day(1)}]},day(0)).trades.length, 0);
  assert.equal(view(book.trades).trades.length, 1);
  state.asof = day(0);
  await renderTrades();
  assert.match(text('analytics'), /-1\.00R/);
  assert.match(text('periodNote'), /08:00 SGT/);
  state.period = 'itd';
  assert.equal(bookAsOf({trades:[sameMorning]},day(0)).trades.length, 0);
  assert.equal(bookAsOf(book,day(0)).trades[1].status, 'open');
  assert.equal(card.meta.why,'future exit');
  state.period = 'ytd';
  delete w.MacroDeskYTD;
  await renderTrades();
  assert.match(text('periodNote'), /unavailable/);
  assert.equal(text('analytics'), '');
});

test('Both sides select the same last usable mark despite invalid freezes, unsorted or null rows', t => {
  const {bookAsOf, curR} = app(t, []);
  const latest = {d:day(-1),r:0};
  for (const d of [undefined, '', 'bad', year+'-02-30', day(1), day(-8), day(0)]) {
    const record = {...base, meta:{[key]:{...freeze,d}}, marks:[latest,{d:day(-3),r:-1},{d:day(0),r:null}]};
    const expected = d === day(0) ? freeze.r : latest.r;
    assert.equal(curR(bookAsOf({trades:[record]},day(0)).trades[0]), expected);
    assert.equal(view([record]).trades[0].carry.r, expected);
  }
  const missing = {...base, marks:[{d:day(0),r:null},{d:'',r:1}]};
  assert.equal(curR(bookAsOf({trades:[missing]},day(0)).trades[0]), null);
  assert.deepEqual(view([missing]).period.unmarked, [base.pid]);
});

test('Both twin comparisons use inception R, while annual R remains rebased', t => {
  const {twinHtml,twinStat} = app(t, []);
  for (const closed of [false,true]) {
    const [card] = view([{...base,status:closed?'closed-target':'open', closed:closed ? day(2) : null,
      result_r:closed ? 1 : null, live:{r:1,as_of:asOf},
      meta:{[key]:freeze,twin:'mock',twin_state:closed?'touch':'open',twin_r:2,twin_asof:asOf}}]).trades;
    assert.equal(card.live.r, -0.5);
    if (closed) assert.equal(twinStat([card]).card, 1);
    assert.match(twinHtml(card), /\+1\.00R<\/b> on the card · both since inception/);
  }
});
