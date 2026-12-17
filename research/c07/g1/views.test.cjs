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
async function screen(t, inputs, shard, clock=stamp) {
  const dom = new JSDOM('<main></main>', {runScripts:'outside-only',pretendToBeVisual:true});
  t.after(() => dom.window.close());
  const w = dom.window, el = w.document.querySelector('main');
  w.Date.now = () => Date.parse(clock);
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
  return {files, q:s=>el.querySelector(s), click:async s=>{el.querySelector(s).click(); await wait();}, w};
}

test('dated 4H anniversary, missing close, stale source and expiry', async t => {
  const year = {venue:'FX', start:'2025-12-16', end:'2026-12-16', anniversary:'2025-12-16',
    days:365, observed:247, scheduled:260, tolerance:3, direction:'bull', fixed:'bear', disagrees:true};
  const ui = await screen(t,{EURUSD:{calendar_year:year},
    N225:{bars:1451,calendar_year:{expected_start:day,missing:'no closing hour'}},
    FUTURE:{last_bar_end_utc:new Date(Date.parse(stamp)+3600000).toISOString(),calendar_year:year},
    UNDATED:{last_bar_end_utc:null,calendar_year:year},SPX:{current:false,calendar_year:year}});
  await ui.click('[data-ovtf=H4]');
  const detail='[data-row=EURUSD] .ti-sensitivity';
  assert.match(ui.q(detail).textContent,/1Y Up · 1,512 Down · split/);
  await ui.click(detail + ' summary');
  assert.ok(ui.q(detail).open);
  assert.match(ui.q(detail).textContent,/2025-12-16 → 2026-12-16 · 365 days · 247\/260/);
  assert.match(ui.q('[data-row=N225]').textContent,/no closing hour.*1451 of 1,513 closes required/);
  for (const id of ['SPX','FUTURE','UNDATED']) assert.equal(ui.q('.ti-overview [data-row='+id+']'),null);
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
    LATE:{meta:{daily:new Date(Date.parse(stamp)+86400000).toISOString().slice(0,10)},confluence:full,current:false},
    N225:{confluence:flat},OTHER:{last_bar_end_utc:earlier},ALIAS:{meta:{underlying:'OTHER'},last_bar_end_utc:earlier,underlying:'OTHER'}});
  assert.equal(ui.q('.ti-overview [data-row=LATE]'),null);
  assert.equal(ui.q('.ti-tile b').textContent,'3'); // two distinct metals and one other
  assert.match(ui.q('[data-block=overview] h3').textContent,/6 current rows · 5 distinct/);
  await ui.click('[data-ovtf=H4]');
  assert.equal(ui.q('.ti-tile b').textContent,'1');
  assert.match(ui.q('[data-block=overview] h3').textContent,/6 current rows · 4 distinct/);
  assert.match(ui.q('.ti-tiles + details').textContent,/2 scored of 3 distinct markets in 4 rows/);
  assert.match(ui.q('.ti-tiles + details').textContent,/1 positive, 0 negative, 1 tied, 1 unscored/);
  const raw = id => ui.q('.ti-overview [data-row='+id+'] .ti-raw').textContent;
  assert.match(raw('GOLD_FUT'),/-1 to \+2 votes · -100 to \+100 strength · reverses without trend · flat without channels/);
  assert.match(raw('N225'),/breaks tie/);
  assert.match(raw('SPX'),/No directional votes/);
  assert.equal(ui.q('.ti-overview [data-row=SPX] .ti-net').textContent,'—');
});

test('conflicting dates, family scores and calendar checks exclude both aliases', async t => {
  for (const XAUUSD of [{last_bar_end_utc:stamp},{calendar_year:{disagrees:true}},
    {confluence:{...vote,without_family:{trend:[0,0]}}}]) {
    const ui=await screen(t,{GOLD_FUT:{},XAUUSD,A:{},GAP:{calendar_year:{blocked:true,missing:'end missing'}}});
    await ui.click('[data-ovtf=H4]');
    assert.match(ui.q('.ti-tiles + details').textContent,/2 rows excluded/);
    assert.match(ui.q('[data-block=overview]').textContent,/stale · end missing/);
    assert.equal(ui.q('.ti-tile b').textContent,'1');
  }
  const future=await screen(t,{A:{}},{},new Date(Date.parse(stamp)-60000).toISOString());
  assert.equal(future.q('.ti-tile'),null);
  assert.match(future.q('[data-block=overview]').textContent,/Future or invalid/);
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

if (process.env.C07_PHONE) test('expanded overview details and provenance wrap on a phone', async t => {
  const year = {venue:'FX',start:'2025-12-16',end:'2026-12-16',anniversary:'2025-12-16',
    days:365,observed:247,scheduled:260,tolerance:3,direction:'bull',fixed:'bear',fixed_start_utc:'2025-12-26T22:00:00Z',disagrees:true};
  const score = {...vote, without_family:{trend:[-1,-100],momentum:[2,100],channels:[0,0],'bar patterns':[2,50]}};
  const stat = {first:year.start,last:year.end,full:239,close_only:10,
    sources:['Investing benchmark','US Treasury par curve'],vintage:'1958af0338664c30dbc1'};
  const w = {now:stat,prior:stat,first_change:stat.last,effect:{matched:22,changed:['rsi'],availability:[]}};
  const lineage = {stamp:end,kernel:stat.vintage,windows:{D:{ALL:w,'1Y':w}}};
  const {files} = await screen(t,{EURUSD:{meta:{group:'FX G10'},confluence:score,calendar_year:year},
      US10Y:{meta:{group:'Rates',retained:true,daily:stat.last}}},
    {'US10Y.json':{schema:1,build_id:'test',asset:'US10Y',rows:{},lineage}});
  const browser = await require('playwright').chromium.launch({headless:true});
  t.after(() => browser.close());
  for (const width of [320,390,1366]) {
    const page = await browser.newPage({offline:true,viewport:{width,height:844}});
    await page.route('**/*',route => route.abort());
    await page.setContent('<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><main id="scoresBody"></main>');
    await page.addStyleTag({path:'site/style.css'});
    await page.addScriptTag({path:'site/technicals.js'});
    await page.evaluate(async db => {
      Date.now = () => Date.parse(db['h4.json'].generated_utc);
      window.fetch = async url => ({ok:true,json:async()=>structuredClone(db[new URL(url).pathname.split('/').at(-1)])});
      await window.MacroDeskTechnicals.render(document.querySelector('main'),{active:()=>true,esc:String});
    }, files);
    async function check(selector) {
      const overflow = await page.evaluate(s => Math.max(document.body.scrollWidth-innerWidth,
        ...[...document.querySelectorAll(s)].map(n=>n.scrollWidth-n.clientWidth)), selector);
      assert.ok(overflow <= 1, width+'px '+selector+' overflows by '+overflow+' px');
      if (process.env.C07_SCREEN_DIR && width === 390) {
        const el = page.locator(selector.split(',')[0]).first();
        await el.screenshot({path:process.env.C07_SCREEN_DIR+'/'+(selector.includes('lineage')?'lineage':'overview')+'.png'});
      }
    }
    await page.click('[data-ovtf=H4]');
    await page.click('.ti-overview th .ti-sensitivity > summary');
    await page.click('.ti-overview td .ti-sensitivity > summary');
    assert.equal(await page.locator('.ti-overview details[open]').count(), 2);
    await check('.ti-overview tbody tr,.ti-overview td,.ti-ov-wrap,.ti-sensitivity');
    await page.selectOption('[data-picker]','US10Y');
    await page.click('.ti-lineage > summary');
    await check('.ti-lineage,.ti-lineage p,.ti-lineage summary');
    await page.close();
  }
});
