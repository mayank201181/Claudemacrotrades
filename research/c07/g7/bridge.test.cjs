const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const {JSDOM} = require('../../../tests/node_modules/jsdom');
const flush = () => new Promise(resolve => setImmediate(resolve));
const d = '2026-12-08', release = '2026-12-11', monday = '2026-12-14', tuesday = '2026-12-15';
const sample = [[d,100],[release,110],[monday,105],[tuesday,84]];

async function render({market='FX_USDJPY',label='USDJPY',date=d,px=sample,now=tuesday+'T22:00Z',
                       row={},hist={},value=1,recheck,asof=now}={}) {
  const {window:w} = new JSDOM('<main></main>',{runScripts:'outside-only', pretendToBeVisual:true});
  w.Date.now = () => Date.parse(now);
  w.eval(fs.readFileSync('site/cftc.js','utf8'));
  w.eval(fs.readFileSync('site/positioning.js','utf8'));
  const el = w.document.querySelector('main');
  const common = {id:'fixture',rates:market.startsWith('RT_'),px_lbl:label};
  const r = {...common,market,asset:label,d:date,label:'CFTC synthetic',f:'W',kind:'spec',v:value,
    move_win:1,move_since:2,...row};
  const h = {...common,px,pts:[[date,value]],...hist};
  w.MacroDeskPositioning.render(el,{active:()=>true,esc:String,store:()=>null,
    rpc:async fn=>fn==='dash_positioning'? {asof,rows:[r]} : h});
  await flush();
  el.querySelector('tr[data-series]').click();
  await flush();
  if (recheck) {
    w.Date.now = () => Date.parse(recheck);
    w.dispatchEvent(new w.Event('focus'));
    await flush();
  }
  const text = el.querySelector('.cf-timing')?.textContent;
  const original = el.querySelector('tr[data-series]').textContent;
  w.close();
  const detail = el.querySelector('tr.detail')?.textContent;
  return {text,original,detail};
}

test('FX uses the displayed USDJPY quote, noon and next trading day, retains existing since move',async () => {
  const {text,original} = await render();
  assert.match(text,/Scheduled 2026-12-11 15:30 NY · publication time unconfirmed/);
  assert.match(text,/12-08 → 2026-12-14 · \+5.00%/);
  assert.match(text,/12-14 → 2026-12-15 · -20.00%/);
  assert.match(original,/\+2.0% since/);
});
test('US cash close same day, future quote ignored',async () => {
  const {text} = await render({market:'EQ_SPX',label:'S&P 500',now:tuesday+'T20:59Z'});
  assert.match(text,/12-08 → 2026-12-11 · \+10.00%/);
  assert.match(text,/12-11 → 2026-12-14 · -4.55%/);
  assert.doesNotMatch(text,/12-15/);
});
test('a half-day close is earlier than publication and an intraday receipt cannot age into a close',async () => {
  const px = [['2026-11-24',10],['2026-11-27',11],['2026-11-30',12]];
  let result = await render({market:'EQ_NDX',label:'Nasdaq',px,date:px[0][0],now:'2026-11-30T21:01Z'});
  assert.match(result.text,/11-24 → 2026-11-30 · \+20.00%/);
  result = await render({market:'EQ_SPX',label:'S&P 500',now:release+'T20:58Z',recheck:release+'T21:01Z'});
  assert.match(result.text,/Missing first completed close/);
});
test('CMT at scheduled publication is excluded, rising yield is positive bp',async () => {
  const px = [[d,1],[release,1.5],[monday,1.03],[tuesday,.98]];
  const {text} = await render({market:'RT_UST2',label:'2y yield',px});
  assert.match(text,/12-08 → 2026-12-14 · \+3.0 bp/);
  assert.match(text,/12-14 → 2026-12-15 · -5.0 bp/);
});
test('no backfills for missing or duplicate first close, missing latest or mixed vintages',async () => {
  for (const px of [sample.filter(([s])=>s!==monday),[...sample,[monday,200]]]) {
    const {text} = await render({px});
    assert.match(text,/Missing first/);
    assert.doesNotMatch(text,/%/);
  }
  assert.match((await render({px:sample.slice(0,-1)})).text,/Missing latest/);
  assert.match((await render({hist:{px_lbl:'JPYUSD'}})).text,/unmatched series/);
  assert.match((await render({row:{px_d:monday,px:99}})).text,/differs/);
});
test('a revised starting close, duplicate position or premature board cannot be spliced in',async () => {
  const row = {px_d:tuesday,px:84,move_since:-16};
  assert.match((await render({row})).text,/First → latest/);
  assert.match((await render({row,px:[[d,105],...sample.slice(1)]})).text,/differs/);
  assert.match((await render({row,hist:{pts:[[d,2],[d,1]]}})).text,/unmatched/);
  assert.match((await render({row,asof:release+'T20:29Z'})).text,/Refresh required/);
  const bond = {market:'RT_UST2',label:'2y yield',row:{...row,px:4.2,move_since:20}};
  assert.match((await render({...bond,px:[[d,4.5],[monday,4.1],[tuesday,4.2]]})).text,/differs/);
  assert.match((await render({...bond,px:[[d,4],[monday,' '],[tuesday,4.2]]})).text,/Missing first/);
});
test('DST, Monday→Wednesday release, no premature close or unverified date',async () => {
  const px = [['2027-03-15',100],['2027-03-17',105]];
  const opts = {px,date:px[0][0],market:'EQ_SPX',label:'S&P 500'};
  assert.match((await render({...opts,now:'2027-03-17T19:31Z'})).text,/Awaiting first/);
  assert.match((await render({...opts,now:'2027-03-17T20:01Z'})).text,/\+5.00%/);
  assert.match((await render({...opts,now:'2027-03-17T19:29Z'})).text,/release pending/);
  assert.match((await render({date:'2026-12-10'})).text,/schedule unavailable/);
});

test('real 10Y COT and daily Treasury closes, two legs vs 11 December release',
  {skip:!(process.env.C07_COT && process.env.C07_TREASURY)}, async () => {
  const path = require('node:path');
  const cot = JSON.parse(fs.readFileSync(path.join(path.dirname(process.env.C07_COT),'hist.json'))).UST10;
  const value = cot.lev[cot.d.indexOf(d)];
  assert.ok(Number.isFinite(value));
  const [head,...rows] = fs.readFileSync(process.env.C07_TREASURY,'utf8').trim().replaceAll('"','').split(/\r?\n/);
  const col = head.split(',').indexOf('10 Yr');
  const px = rows.map(s => s.split(',')).map(parts => {
    const [m,day,y] = parts[0].split('/');
    return [`${y}-${m}-${day}`,Number(parts[col])];
  }).filter(([s])=>s>=d && s<=tuesday);
  const quotes = new Map(px);
  const {text} = await render({px,value,market:'RT_UST10',label:'UST 10y yield'});
  for (const [a,b] of [[d,monday],[monday,tuesday]]) {
    const bp = Math.round(quotes.get(b)*100) - Math.round(quotes.get(a)*100);
    assert.ok(Number.isFinite(bp));
    assert.ok(text.includes(`${a} → ${b} · ${bp>0?'+':''}${bp.toFixed(1)} bp`), text);
  }
});

test('same-week COT reports retain exact-date bridge while the weekly chart stays withdrawn',async () => {
  for (const d4 of ['2026-11-24','2026-11-17']) {
    const date = '2026-12-16';
    const {text,detail,original} = await render({market:'EQ_SPX',label:'S&P 500',date,now:'2026-12-22T22:00Z',
      row:{d4},hist:{pts:[[d,3],[monday,2],[date,1]]},
      px:[[date,100],['2026-12-18',110],['2026-12-22',121]]});
    assert.match(text,/First → latest close/);
    assert.match(original,/Mixed CFTC cadence/);
    assert.match(detail,/Chart unavailable/);
    assert.doesNotMatch(detail,/3-year range/);
  }
});
