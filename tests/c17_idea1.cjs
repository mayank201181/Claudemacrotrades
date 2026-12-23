// Synthetic Technicals release. No network or market values.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');

const utc = '2026-12-18T23:00:00Z';
const tick = () => new Promise(resolve => setImmediate(resolve));
function fixture() {
  const assets = ['DFII10','T10YIE','USD5YSPREAD'].map((id,i) => {
    const tape = i === 2;
    const daily = tape ? '2026-12-17' : '2026-12-18';
    return {id, underlying:id, group:'Rates', barType:'close-only', last_bar_date:daily, daily,
      weeklyStatus:'unavailable', status:tape ? 'stale' : 'fresh', sessions_behind:+tape, as_of:utc.slice(0,10),
      rate_move:{
        as_of:daily, source:tape ? 'DTCC + US Treasury' : 'FRED',
        base_5:tape ? '2026-12-10' : '2026-12-11', change_5_bp:[-4,2,0][i],
        base_21:tape ? '2026-11-17' : '2026-11-18', change_21_bp:[0,0,5][i],
        expires_utc:tape ? '2026-12-18T22:00:00Z' : '2026-12-21T22:00:00Z',
        ...(tape ? {spread_bp:-3.75, next_tape_utc:'2026-12-19T00:00:00Z'} : {})
      }};
  });
  const empty = Object.fromEntries(assets.map(a => [a.id,{available:0,bull:0,bear:0,fresh:0}]));
  return {schema:1, build_id:'a'.repeat(20), snapshot_utc:'2026-12-18T22:30:00.123456+00:00',
    as_of:utc.slice(0,10), assets, studies:[], confluence:{D:empty,W:empty}};
}

function setup(t) {
  const {window:w} = new JSDOM('<main></main>',{url:'https://desk.test/',runScripts:'outside-only',pretendToBeVisual:true});
  t.after(() => w.close());
  Object.defineProperty(w,'innerWidth',{value:390});
  w.Date.now = () => Date.parse(utc);
  for (const file of ['lag','rate-context','drivers','technicals']) {
    w.eval(readFileSync(require.resolve('../site/'+file+'.js'),'utf8'));
  }
  const host = w.document.querySelector('main');
  const deps = {active:()=>true,esc:String,store:()=>null};
  return {w,host,deps,api:w.MacroDeskRealRates};
}

test('Drivers keeps the base regime live while optional rates arrive and roll', async t => {
  const {w,host,deps} = setup(t);
  let accept;
  w.fetch = async url => {
    if (url.includes('technicals-data')) return new Promise(resolve => {accept=resolve;});
    if (url.includes('drivers.json')) return {ok:true,json:async()=>({dollar:{regime:{tag:'Unchanged'}},built_at:utc})};
    throw Error('Optional feed unavailable');
  };
  w.MacroDeskDrivers.render(host,deps);
  await tick();
  assert.equal(host.querySelector('.dv-tag').textContent,'Unchanged');
  const text = () => host.querySelector('.dv-box [data-dv-rates]').textContent;
  assert.match(text(),/split unavailable/);
  w.MacroDeskDrivers.render(host,deps);  // Reopen the cached report before the rates request finishes.
  accept({ok:true,json:async()=>fixture()});
  await tick();
  assert.match(text(),/US 10Y nominal.*2026-12-18.*FRED/);
  assert.match(text(),/1w −2bp \(−4 TIPS real, \+2 breakeven\) vs 2026-12-11/);
  assert.match(text(),/1m 0bp \(0 TIPS real, 0 breakeven\)/);
  assert.match(text(),/USD 5Y swap spread −3.75bp.*2026-12-17.*stale by 1 trading day.*latest eligible DTCC day/);
  assert.equal(host.querySelector('.dv-tag').textContent,'Unchanged');
  w.Date.now = () => Date.parse('2026-12-19T00:00:00Z');
  w.dispatchEvent(new w.Event('focus'));
  assert.match(text(),/older than latest eligible DTCC day/);
  w.Date.now = () => Date.parse('2026-12-21T22:00:00Z');
  w.dispatchEvent(new w.Event('focus'));
  assert.match(text(),/FRED · stale by 1 trading day/);
});

test('Technicals has three dated rows even when the spread lags cash', async t => {
  const {w,host,deps} = setup(t);
  const doc = fixture();
  w.fetch = async url => ({ok:url.includes('indicators.json'),json:async()=>doc});
  await w.MacroDeskTechnicals.render(host,deps);
  host.querySelector('[data-group="Rates"]').click();
  await tick();
  const rows = host.querySelectorAll('.ti-us-rates tbody tr');
  assert.equal(rows.length,3);
  assert.equal(rows[0].querySelector('button').dataset.open,'DFII10');
  assert.match(rows[0].textContent,/10Y TIPS real yield.*−4.*2026-12-11/);
  assert.match(rows[1].textContent,/10Y breakeven.*2026-12-18/);
  assert.match(rows[2].textContent,/−3.75bp.*2026-12-17.*latest eligible DTCC day.*0vs 2026-12-10/);
  w.Date.now = () => Date.parse('2026-12-19T00:00:00Z');
  w.document.dispatchEvent(new w.Event('visibilitychange'));
  await tick();
  assert.match(host.querySelector('.ti-us-rates').textContent,/older than latest eligible DTCC day/);
});

test('Differing dates, missing baselines, malformed source and partial UTC reports fail closed', t => {
  const {api,w} = setup(t);
  for (const change of [
    {base_5:'2026-12-10'}, {change_5_bp:false}, {change_21_bp:NaN}, {source:'<script>unexpected</script>'},
    {as_of:'2026-12-19'}, {expires_utc:'2026-12-30T22:00:00Z'}
  ]) {
    const d = fixture();
    Object.assign(d.assets[1].rate_move,change);
    assert.match(api.drivers(d),/split unavailable/);
    assert.doesNotMatch(api.technicals(d),/unexpected/);
  }
  const doc = fixture();
  doc.assets[2].rate_move.change_5_bp = doc.assets[2].rate_move.change_21_bp = null;
  assert.doesNotMatch(api.drivers(doc),/3\.75/);
  assert.doesNotMatch(api.technicals(doc),/3\.75/);
  w.Date.now = () => Date.parse('2026-12-18T22:29:00Z');
  assert.match(api.drivers(doc),/split unavailable/);
  w.Date.now = () => Date.parse('2026-12-19T02:00:00Z');
  const next = fixture();
  Object.assign(next.assets[2],{daily:'2026-12-18',last_bar_date:'2026-12-18',status:'fresh',sessions_behind:0});
  Object.assign(next.assets[2].rate_move,{as_of:'2026-12-18',base_5:'2026-12-11',base_21:'2026-11-18',
    expires_utc:'2026-12-21T22:00:00Z',next_tape_utc:'2026-12-22T00:00:00Z'});
  const built = at => {
    next.snapshot_utc = at;
    next.as_of = at.slice(0,10);
    next.assets.forEach(a => {a.as_of = next.as_of;});
    return api.drivers(next);
  };
  assert.match(built('2026-12-18T23:59:59Z'),/swap spread<\/b> unavailable/);
  assert.match(built('2026-12-19T00:30:00Z'),/swap spread<\/b> −3.75bp.*2026-12-18.*latest eligible DTCC day/);
});
