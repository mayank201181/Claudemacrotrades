// Synthetic public snapshots only. Run node --test research/c06/g1/views.test.cjs from the repo root.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM} = require(require.resolve('jsdom',{paths:[path.resolve('tests')]}));
const seed = String(20261216);
const HOUR = 3600000;
const utc = Date.UTC(+seed.slice(0,4),+seed.slice(4,6)-1,+seed.slice(6),15);
const iso = (hours=0)=>new Date(utc-hours*HOUR).toISOString();
const day = n=>iso(24*n).slice(0,10);
const stamp = s=>s.slice(0,16).replace('T',' ');
const settle = ()=>new Promise(r=>setImmediate(r));

async function fixture(t,tab,fail=false,editRows) {
  const dom=new JSDOM('<main></main>',{runScripts:'outside-only',pretendToBeVisual:true,url:'https://example.invalid/'});
  t.after(()=>dom.window.close());
  const w=dom.window, root=w.document.querySelector('main');
  let clock=utc, hits=0;
  w.Date.now=()=>clock;
  const v={available:3,net:1,bull:1,bear:0,fresh:1,bull_studies:[],bear_studies:[],fresh_studies:[],
    bull_raw:2,bear_raw:0,strength:100,fresh_s1:1,fresh_s2:1,fresh_s3:1,fresh_s5:1};
  const names=['GOLD_FUT','SILVER_FUT','N225','ASX200','TAIEX','EURUSD'];
  const assets=names.map(id=>({id,group:id==='EURUSD'?'FX G10':'Indices',daily:day(1),weekly:day(5),
    weeklySession:day(5),status:'fresh',weeklyStatus:'fresh'}));
  const votes=Object.fromEntries(names.map(s=>[s,v]));
  const idx={schema:1,build_id:'fixture',assets,studies:[],confluence:{D:votes,W:votes}};
  const h4={generated_utc:iso(),assets:Object.fromEntries(names.map(id=>[id,{id,current:true,confluence:v,
    last_bar_end_utc:iso(1),trend:{s:1,s_bars:4,momentum:'Momentum up',spread_atr:1}}]))};
  const rows=['GOLD','SILVER','NKY','AS51','TWSE','EURUSD'].map((asset,i)=>({
    asset,last_date:day(1),sessions_behind:i===5?1:0,stale:i===5,cls:'equities',short:'Trend up',primary:'Up',
    short_days:2,momentum:'Momentum up',read:'Trend intact',changes:[],source:'fixture',
    history:[{d:day(3),s:-1,p:1,m:1},{d:day(2),s:1,p:1,m:1},{d:day(1),s:1,p:1,m:1}]}));
  editRows?.(rows);
  const files={'indicators.json':idx,'h4.json':h4,'labels.json':{rows,generated_utc:iso()}};
  w.fetch=async(url,opts)=>{
    assert.equal(opts.credentials,'omit');
    const id=new URL(url).pathname.split('/').at(-1);
    if(id==='h4.json'){
      hits++;
      if(fail){
        if(hits>2)return new Promise(()=>{}); // bound a regression that retries on every draw
        return {ok:false,status:503};
      }
    }
    return {ok:!!files[id],json:async()=>structuredClone(files[id])};
  };
  w.eval(fs.readFileSync('site/'+tab+'.js','utf8'));
  const deps={active:()=>true,esc:s=>String(s??'').replace(/[<>&"]/g,''),store:()=>'',rpc:async()=>({})};
  await w[tab==='trend'?'MacroDeskTrend':'MacroDeskTechnicals'].render(root,deps);
  await settle();
  return {all:s=>Array.from(root.querySelectorAll(s)),q:s=>root.querySelector(s),hits:()=>hits,
    click:async s=>{root.querySelector(s).click();await settle();},
    later:()=>{clock+=4*HOUR;},recover:()=>{fail=false;}};
}

test('overview weekly and H4 clocks follow the local selector and expire during use',async t=>{
  const ui=await fixture(t,'technicals');
  const row='.ti-overview tbody tr';
  await ui.click('[data-ovtf=W]');
  assert.equal(ui.q(row+' time').textContent,day(5));
  await ui.click('[data-ovtf=H4]');
  assert.ok(ui.q(row).textContent.includes(stamp(iso(1))));
  assert.doesNotMatch(ui.q('[data-block=overview]').textContent,/Flipped last bar|not since reversed/);
  assert.match(ui.q('[data-block=overview]').textContent,/1,512 bars/);
  ui.later();
  await ui.click('[data-ovsort=name]');
  assert.equal(ui.all(row).length,0);
  assert.match(ui.q('[data-block=overview]').textContent,/stale/i);
});

test('failed H4 request is retried only on demand',async t=>{
  const ui=await fixture(t,'technicals',true);
  await ui.click('[data-ovtf=H4]');
  assert.equal(ui.hits(),1);
  ui.recover();
  await ui.click('[data-retry-h4]');
  assert.equal(ui.hits(),2);
  assert.ok(ui.q('.ti-overview'));
});

test('A primary tie shows Flat without adding directional points. An unchanged cell stays blank.',async t=>{
  const ui=await fixture(t,'trend',false,([r])=>{
    r.history.at(-1).p=0;
    r.primary='Flat';
    r.changes=['primary trend (MA20 vs MA100) is now flat'];
  });
  const delta=id=>ui.all('.tl-grid tbody tr').find(row=>row.querySelector('.tl-name').dataset.full===id)
    .querySelector('.tl-chg').textContent.trim();
  assert.match(ui.q('.tl-rev').textContent,/GOLD.*primary flat/);
  assert.equal(delta('GOLD'),'Flat');
  assert.equal(delta('SILVER'),'');
  await ui.click('[data-w="2"]');
  assert.equal(delta('GOLD'),'+3');
});

test('Trend counts selected sessions, matches aliases and excludes late daily comparisons',async t=>{
  const ui=await fixture(t,'trend');
  await ui.click('[data-w="2"]');
  assert.match(ui.q('#tlBox .card').textContent,/5 current markets changed/);
  await ui.click('[data-x4=agree]');
  assert.equal(ui.all('.tl-grid tbody tr').length,5);
  for(const row of ui.all('.tl-grid tbody tr'))assert.ok(row.textContent.includes(stamp(iso(1))));
  ui.later();
  await ui.click('[data-w="3"]');
  assert.equal(ui.all('.tl-grid tbody time').length,0);
  await ui.click('#trRefresh');
  assert.equal(ui.hits(),2);
  assert.match(ui.q('#tlBox').textContent,/stale/i);
});
