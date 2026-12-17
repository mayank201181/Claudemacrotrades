'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require(require.resolve('jsdom', {paths:[process.cwd() + '/tests']}));
const stamp = new Date(Date.UTC(2026,11,17,1)).toISOString();
const day = stamp.slice(0,10);
const end = new Date(Date.parse(stamp) - 3*3600000).toISOString();
const wait = () => new Promise(resolve => setImmediate(resolve));
const vote = {bull_raw:3, bear_raw:1, strength:50, available:4, net:1, bull:2, bear:1,
  bull_studies:[],bear_studies:[],fresh_studies:[],fresh:1,fresh_s1:1,fresh_s2:1,fresh_s3:1,fresh_s5:2};
async function screen(t, inputs, shard) {
  const dom = new JSDOM('<main></main>', {runScripts:'outside-only',pretendToBeVisual:true});
  t.after(() => dom.window.close());
  const w = dom.window, el = w.document.querySelector('main');
  w.Date.now = () => Date.parse(stamp);
  const assets = Object.keys(inputs).map(id => ({id, daily:day, weekly:day, status:'fresh',
    weeklyStatus:'fresh', group:'Indices', ...inputs[id].meta}));
  const votes = Object.fromEntries(assets.map(a => [a.id, inputs[a.id].confluence || vote]));
  const files = {'indicators.json':{schema:1, build_id:'test', snapshot_utc:stamp, as_of:day, assets, studies:[], confluence:{D:votes, W:votes}},
    'h4.json':{generated_utc:stamp, assets:Object.fromEntries(assets.map(({id}) =>
      [id,{id,current:true,last_bar_end_utc:end,confluence:vote,...inputs[id]}]))},
    ...shard};
  w.fetch = async url => ({ok:true, json:async()=>structuredClone(files[new URL(url).pathname.split('/').at(-1)])});
  w.eval(fs.readFileSync('site/technicals.js','utf8'));
  await w.MacroDeskTechnicals.render(el,{active:()=>true,esc:s=>String(s).replaceAll('<','&lt;').replaceAll('"','&quot;')});
  await wait();
  return {q:s=>el.querySelector(s), click:async s=>{el.querySelector(s).click(); await wait();}, w};
}

test('dated 4H anniversary, missing close, stale source and expiry', async t => {
  const year = {venue:'FX', start:'2025-12-16', end:'2026-12-16', anniversary:'2025-12-16',
    days:365, observed:247, scheduled:260, tolerance:3, direction:'bull', fixed:'bear', disagrees:true};
  const ui = await screen(t,{EURUSD:{calendar_year:year},
    N225:{calendar_year:{expected_start:day,missing:'no closing hour'}},
    SPX:{current:false,calendar_year:year}});
  await ui.click('[data-ovtf=H4]');
  const detail='[data-row=EURUSD] .ti-sensitivity';
  assert.match(ui.q(detail).textContent,/1Y Up · 1,512 Down · split/);
  await ui.click(detail + ' summary');
  assert.ok(ui.q(detail).open);
  assert.match(ui.q(detail).textContent,/2025-12-16 → 2026-12-16 · 365 days · 247\/260/);
  assert.match(ui.q('[data-row=N225]').textContent,/no closing hour/);
  assert.equal(ui.q('.ti-overview [data-row=SPX]'),null);
  ui.w.Date.now = () => Date.parse(stamp) + 4*3600000;
  await ui.click('[data-ovsort=abs]');
  assert.equal(ui.q(detail),null);
});

test('matched bar and source totals separate spot from futures and mask directionless scores', async t => {
  const full={...vote,without_family:{trend:[-1,-100],momentum:[2,100],channels:[0,0]}};
  const nil={...vote,bull_raw:0,bear_raw:0,strength:0};
  const flat={...vote,bull_raw:2,bear_raw:2,strength:0,without_family:{trend:[2,100],momentum:[-2,-100]}};
  const earlier=new Date(Date.parse(end)-4*3600000).toISOString();
  const ui=await screen(t,{GOLD_FUT:{confluence:full},XAUUSD:{confluence:full},SPX:{confluence:nil},
    N225:{confluence:flat},OTHER:{last_bar_end_utc:earlier},ALIAS:{meta:{underlying:'OTHER'},last_bar_end_utc:earlier,underlying:'OTHER'}});
  assert.equal(ui.q('.ti-tile b').textContent,'3'); // two distinct metals and one other
  await ui.click('[data-ovtf=H4]');
  assert.equal(ui.q('.ti-tile b').textContent,'1');
  assert.match(ui.q('.ti-tiles + details').textContent,/2 scored of 3 distinct markets in 4 rows/);
  assert.match(ui.q('.ti-tiles + details').textContent,/1 positive, 0 negative, 1 tied, 1 unscored/);
  const raw = id => ui.q('.ti-overview [data-row='+id+'] .ti-raw').textContent;
  assert.match(raw('GOLD_FUT'),/-1 to \+2 votes · -100 to \+100 strength · reverses without trend · flat without channels/);
  assert.match(raw('N225'),/breaks tie/);
  assert.match(raw('SPX'),/No directional votes/);
  assert.equal(ui.q('.ti-overview [data-row=SPX] .ti-net').textContent,'—');
});

test('two aliases with conflicting dates are excluded, not counted twice', async t => {
  const ui=await screen(t,{GOLD_FUT:{},XAUUSD:{last_bar_end_utc:stamp},A:{}});
  await ui.click('[data-ovtf=H4]');
  assert.match(ui.q('.ti-tiles + details').textContent,/2 rows excluded/);
  assert.equal(ui.q('.ti-tile b').textContent,'1');
});

test('retained inputs use their own clock and revision labels are escaped', async t => {
  const row = {first:end.slice(0,10),last:end.slice(0,10),full:1,close_only:0,
    sources:['<img src=unknown>'],vintage:'1958af0338664c30dbc1'};
  const all = {now:row,prior:{...row,full:0,close_only:1},first_change:row.first,
    effect:{changed:['rsi'],matched:2,availability:['ichimoku']}};
  const lineage = {stamp:end,kernel:row.vintage,windows:{D:{ALL:all}}};
  const ui = await screen(t,{US10Y:{meta:{group:'Rates',retained:true,status:'stale',daily:row.last}}},
    {'US10Y.json':{schema:1,build_id:'test',asset:'US10Y',rows:{},lineage}});
  const picker = ui.q('[data-picker]');
  picker.value = 'US10Y';
  picker.dispatchEvent(new ui.w.Event('change',{bubbles:true}));
  await wait();
  const panel = ui.q('.ti-lineage');
  assert.ok(panel);
  assert.match(panel.textContent,/Retained vintage 2026-12-16 22:00:00 UTC/);
  assert.match(panel.textContent,/Dashboard build 2026-12-17 01:00:00 UTC/);
  assert.match(panel.textContent,/1\/2 matched states changed · rsi · availability changed for ichimoku/);
  assert.match(panel.textContent,/0 full \/ 1 close-only/);
  assert.equal(panel.querySelector('img'),null);
});
