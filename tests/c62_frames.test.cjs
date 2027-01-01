// Daily against weekly on Trend and Technicals. Run with node --test tests/c62_frames.test.cjs after npm ci --prefix tests.
const {test} = require('node:test');
const {strict: assert} = require('node:assert');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');
const settle = () => new Promise(r => setTimeout(r, 15));
const day = '2026-12-16', asOf = day + 'T23:00:00Z';

function dom(t, files) {
  const page = new JSDOM('<main></main>', {runScripts:'outside-only', url:'https://desk.test/'});
  const w = page.window;
  t.after(() => w.close());
  w.Date.now = () => Date.parse(asOf);
  w.matchMedia = () => ({matches:false, addEventListener() {}, removeEventListener() {}});
  w.fetch = async u => { const f = files[u.split('/').at(-1).split('?')[0]]; return {ok:!!f, json:async () => f, text:async () => JSON.stringify(f)}; };
  return {w, el:w.document.querySelector('main')};
}
const frame = (trend, mom, mom_n) => ({trend, trend_n:12, trend_turned:true, mom, mom_n, mom_turned:true, step:mom});
const two = (read, d, w, m, done = m) => ({read, basis:'high_low', week_turning:m !== done,
  daily:frame(1, d, read === 'with' || read === 'against' ? 2 : 9), done:{...frame(w, done, 4), date:'2026-12-11'},
  now:{...frame(w, m, m === done ? 5 : 1), date:day, complete:false}});

test('Trend: filters, order and missing readings', async t => {
  const reads = {EURUSD:two('with', 1, 1, 1), USDJPY:two('against', -1, 1, 1), SPX:two('both', -1, 1, -1, 1), DAX:two('agree', 1, 1, 1), BRENT:null};
  const rows = Object.entries(reads).map(([asset, frames2]) => ({asset, cls:asset.length === 6 ? 'g10_fx' : 'equities', as_of:asOf, last_bar_date:day,
    sessions_behind:0, status:'fresh', bars:900, primary:'Up', short:'Trend up', momentum:'Momentum up', read:'Trend intact', line:'x', frames2}));
  const {w, el} = dom(t, {'ta_summary.json':{schema:1, as_of:asOf, rows, n_rows:5, changes:[]},
    'labels.json':{generated_utc:asOf, run_date:day, rows:rows.map(r => ({...r, cls:'fx', last_date:day, history:[], short_days:2}))}});
  w.eval(readFileSync('site/trend.js', 'utf8'));
  w.MacroDeskTrend.render(el, {active:() => true, esc:x => String(x ?? ''), store:() => '', rpc:async () => { throw Error('none'); }});
  await settle();
  const order = () => Array.from(el.querySelectorAll('#trendDesk [data-desk-asset]'), r => r.dataset.deskAsset);
  el.querySelector('[data-view=frames]').click();
  assert.deepEqual(order(), ['EURUSD', 'USDJPY', 'SPX', 'DAX', 'BRENT']);
  assert.match(el.querySelector('[data-desk-asset=BRENT]').textContent, /No reading/);
  assert.ok(el.querySelector('[data-desk-asset=SPX] .tg-amber'));
  el.querySelector('[data-frames=against]').click();
  assert.deepEqual(order(), ['USDJPY']);
  el.querySelector('[data-frames=weekly]').click();
  assert.deepEqual(order(), ['SPX']);
  el.querySelector('#trendDesk tr.tg-row').click();
  assert.ok(el.querySelector('.tg-detail'));
  el.querySelector('[data-view=read]').click();
  assert.equal(order().length, 5);
});

test('Technicals: reads, running week and a snapshot without the fields', async t => {
  const vote = strength => ({net:1, bull:1, bear:0, fresh:0, fresh1:0, fresh3:0, fresh5:0, bull_studies:[], bear_studies:[], fresh_studies:[],
    available:1, without_family:{}, bull_raw:strength > 0 ? 1 : 0, bear_raw:strength < 0 ? 1 : 0, strength, fresh_s1:0, fresh_s2:0, fresh_s3:0, fresh_s5:0});
  const spec = {EURUSD:[100, 2, 100, 100], USDJPY:[-100, 1, 100, 100], SPX:[-100, 8, -100, 100], DAX:[100, 9, 100, 100], NDX:[100, 7, 0, 100]};
  const assets = Object.keys(spec).map(id => ({id, name:id, group:id.length === 6 ? 'FX G10' : 'Indices', daily:day, weekly:'2026-12-11',
    weeklySession:'2026-12-11', status:'fresh', weeklyStatus:'fresh', barType:'ohlc', as_of:day, last_bar_date:day, sessions_behind:0, underlying:id}));
  const side = Math.sign, item = extra => ({net:1, prior_date:null, change_1:0, change_5:0, new:[], ranks:{}, extension20:[null, 0], ...extra});
  const index = {schema:1, build_id:'b'.repeat(20), as_of:day, snapshot_utc:asOf, studies:[], assets,
    confluence:{D:Object.fromEntries(Object.entries(spec).map(([k, v]) => [k, vote(v[0])])), W:Object.fromEntries(Object.entries(spec).map(([k, v]) => [k, vote(v[3])]))}, leaders:{}};
  const rows = Object.fromEntries(Object.entries(spec).map(([k, [d, n, now, done]]) => [k, {as_of:asOf, last_bar_date:day, sessions_behind:0, status:'fresh', D:item({side:side(d), side_age:n}),
    W:item({side:side(done), side_age:5, now:{side:side(now), side_age:now === done ? 6 : 1, strength:now, done, through:day, complete:false, missing:0}})}]));
  const extra = {schema:1, build_id:index.build_id, as_of:asOf, rows};
  const {w, el} = dom(t, {'indicators.json':index, 'ta_comparisons.json':extra});
  w.eval(readFileSync('site/technicals.js', 'utf8'));
  await w.MacroDeskTechnicals.render(el, {esc:x => String(x ?? ''), active:() => true});
  await settle();
  const click = async s => { el.querySelector(s).click(); await settle(); };
  const got = () => Array.from(el.querySelectorAll('[data-frame=DW] tbody tr[data-row]'), r => r.dataset.row + ':' + r.cells[1].textContent);
  await click('[data-ovtf=DW]');
  assert.deepEqual(got(), ['EURUSD:Turned with weekly', 'USDJPY:Turned against weekly', 'SPX:Agree', 'DAX:Agree', 'NDX:Vote tied']);
  await click('[data-dwfilter=tie]');
  assert.deepEqual(got(), ['NDX:Vote tied']);
  await click('[data-dwfilter=weekly]');
  assert.deepEqual(got(), ['SPX:Agree', 'NDX:Vote tied']);
  assert.match(el.querySelector('tr[data-row=SPX]').textContent, /turning/);
  for (const r of Object.values(rows)) { delete r.W.now; delete r.D.side; }
  await w.MacroDeskTechnicals.render(el, {esc:x => String(x ?? ''), active:() => true});
  await settle();
  await click('[data-ovtf=DW]');
  assert.match(el.textContent, /No daily against weekly comparison in this snapshot/);
});

test('Technicals: a currency week with 25 December says which week it shows', async t => {
  const now = '2026-12-31T09:16:00Z', vote = {net:1, bull:1, bear:0, fresh:0, fresh1:0, fresh3:0, fresh5:0, bull_studies:[], bear_studies:[], fresh_studies:[],
    available:1, without_family:{}, bull_raw:1, bear_raw:0, strength:100, fresh_s1:0, fresh_s2:0, fresh_s3:0, fresh_s5:0};
  const asset = (id, group, weekly) => ({id, name:id, group, daily:'2026-12-30', weekly, weeklySession:weekly === '2026-12-25' ? '2026-12-24' : weekly, status:'fresh', weeklyStatus:'fresh',
    barType:'ohlc', as_of:'2026-12-31', last_bar_date:'2026-12-30', sessions_behind:0, underlying:id});
  const assets = [asset('EURUSD', 'FX G10', '2026-12-18'), asset('SPX', 'Indices', '2026-12-25')];
  const index = {schema:1, build_id:'c'.repeat(20), as_of:'2026-12-31', snapshot_utc:now, studies:[], assets, leaders:{},
    confluence:{D:{EURUSD:vote, SPX:vote}, W:{EURUSD:vote, SPX:vote}}};
  const {w, el} = dom(t, {'indicators.json':index});
  w.Date.now = () => Date.parse(now);
  w.eval(readFileSync('site/technicals.js', 'utf8'));
  await w.MacroDeskTechnicals.render(el, {esc:x => String(x ?? ''), active:() => true});
  await settle();
  assert.doesNotMatch(el.textContent, /closes ago/);
  el.querySelector('[data-ovtf=W]').click(); await settle();
  assert.match(el.textContent, /Currencies: week to 2026-12-18, 7 closes ago/);
  assert.match(el.querySelector('tr[data-row=EURUSD]').textContent, /holiday week left out, 7 closes since/);
  assert.doesNotMatch(el.querySelector('tr[data-row=SPX]').textContent, /holiday week/);
});
