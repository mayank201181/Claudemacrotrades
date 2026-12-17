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
  const files = {'indicators.json':{schema:1, build_id:'test', assets, studies:[], confluence:{D:votes, W:votes}},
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
