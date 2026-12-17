// Offline. From the audit root, pass paths to the G1 and G6 checkouts in that order.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {JSDOM} = require(require.resolve('jsdom',{paths:[path.resolve('tests')]}));
const cache = process.env.C06_CACHE || path.resolve(__dirname,'../../../../../data');
const read = p => JSON.parse(fs.readFileSync(path.join(cache,p+'.json')));
const git = (dir,...args) => execFileSync('git',['-C',dir,...args],{encoding:'utf8'}).trim();
const base='6ca027b', main=process.cwd(), hour=3600000;
const [g1,g6]=process.argv.slice(2);
const settled=()=>new Promise(r=>setImmediate(r));
const deps={esc:String, store:()=>'', active:()=>true, rpc:async()=>({})};

function page(dir,ref,files,now,replies) {
  const dom=new JSDOM('<main></main>',{url:'https://example.invalid',runScripts:'outside-only',pretendToBeVisual:true});
  const w=dom.window, el=w.document.querySelector('main'), events=new Map();
  w.Date.now=()=>now;
  let seq=0;
  function arm(fn,ms,repeat) {
    const id=++seq;
    events.set(id,{fn, due:now+ms, repeat});
    return id;
  }
  w.setInterval=(fn,ms)=>arm(fn,ms,true);
  w.setTimeout=(fn,ms)=>arm(fn,ms,false);
  w.clearInterval=w.clearTimeout=id=>events.delete(id);
  w.fetch=async url=>{
    const k=new URL(url).pathname.split('/').at(-1);
    const d=replies[k]; return {ok:!!d, json:async()=>structuredClone(d)};
  };
  for(const f of files) {
    const name='site/'+f+'.js';
    w.eval(ref?git(dir,'show',ref+':'+name):fs.readFileSync(path.join(f==='lag'?g6:dir,name),'utf8'));
  }
  return {w,el, query:s=>el.querySelector(s), count:s=>el.querySelectorAll(s).length,
    click:async s=>{el.querySelector(s)?.click();await settled();},
    set:t=>{now=t;}, advance:async t=>{
      now=t;
      // Simulate a suspended tab that resumes with a late callback.
      for(const [id,{fn,due,repeat}] of [...events]) if(due<=now) {
        if(!repeat) events.delete(id);
        fn();
      }
      w.document.dispatchEvent(new w.Event('visibilitychange'));
      await settled();
    }, close:()=>w.close()};
}
async function driver(dir, ref) {
  const d=read('drivers/drivers'), l=read('drivers/laggards'), t=Date.parse(l.built_at);
  const ui=page(dir,ref,['lag','cftc','drivers'],t,{'drivers.json':d,'laggards.json':l});
  ui.w.MacroDeskDrivers.render(ui.el,deps); await settled();
  const flags=()=>[...ui.el.querySelectorAll('table.grid b')].filter(n=>/^(?:TRIGGERED|ARMED)$/.test(n.textContent)).length;
  const out={initial_flags:flags(), before_NY_close:[]};
  for(const weeks of [0,26]) {
    const stamp=new Date(t-weeks*7*24*hour); stamp.setUTCHours(17,0,0,0);
    const prev=new Date(+stamp-24*hour).toISOString().slice(0,10);
    ui.set(+stamp);
    const badge=(...x)=>!!ui.w.MacroDeskLagLabel(prev,...x);
    out.before_NY_close.push({utc:stamp.toISOString(),VIX:badge('VIX'),VIX_and_Tokyo:badge('VIX','NKY'),
                              FX:badge('USDJPY'),SPX:badge('SPX'),Tokyo:badge('NKY')});
  }
  await ui.advance(t+31*hour);
  out.after_idle_resume=flags();
  await ui.click('[data-k="NKY"]');
  out.after_click=flags();
  ui.close();
  return out;
}
async function trend(dir,ref) {
  const h4=read('technicals-h4/h4'), labels=read('trend/labels');
  const clock=Date.parse(h4.generated_utc), t=labels.rows.find(x=>x.asset==='GOLD');
  // Get beyond the top-20 cap. Last change falls two sessions back.
  const shift=k=>new Date(clock-k*24*hour).toISOString().slice(0,10);
  const names=Array.from({length:24},(_,i)=>'SYN'+i);
  labels.rows=[...names,'GOLD'].map((asset,i)=>({...t,asset,stale:i===0,sessions_behind:i===0?1:0,
    changes:[],history:[{d:shift(3),p:1,s:-1,m:1},{d:shift(2),p:1,s:1,m:1},{d:shift(1),p:1,s:1,m:1}]}));
  const gold=h4.assets.GOLD_FUT; gold.current=true; gold.trend.s=1;
  h4.assets.SYN0=structuredClone(gold);
  const ui=page(dir,ref,['trend'],clock,{'h4.json':h4,'labels.json':labels});
  await ui.w.MacroDeskTrend.render(ui.el,deps); await settled();
  await ui.click('[data-w="2"]');
  const out={reported_changes:Number(ui.query('#tlBox .card').textContent.match(/(\d+) current markets changed/)?.[1]),
    displayed:ui.count('.tl-rev li')};
  await ui.click('[data-x4="agree"]');
  out.agreement_selection=[...ui.el.querySelectorAll('.tl-grid tbody .tl-name')].map(e=>e.dataset.full);
  await ui.advance(clock+4*hour);
  out.h4_controls_after_idle_resume=ui.count('[data-x4]');
  ui.close();
  return out;
}

async function neutral(dir,ref) {
  const labels=read('trend/labels'), clock=Date.parse(labels.generated_utc);
  const sample=labels.rows.find(x=>x.asset==='UST2Y');
  labels.rows=[1,-1,0].map((p,i)=>({...sample,asset:['UP_TO_FLAT','DOWN_TO_FLAT','STILL_FLAT'][i],
    primary:'Flat',short:'Trend up',momentum:'Momentum up',read:'Trend intact',stats:null,
    changes:p?['primary trend (MA20 vs MA100) is now flat']:[],stale:false,sessions_behind:0,
    history:sample.history.slice(-2).map(({d},j)=>({d,p:j?0:p,s:1,m:1}))}));
  const ui=page(dir,ref,['trend'],clock,{'labels.json':labels});
  await ui.w.MacroDeskTrend.render(ui.el,deps); await settled();
  const out={notices:ui.count('.tl-rev li'),deltas:Object.fromEntries(
    [...ui.el.querySelectorAll('.tl-grid tbody tr')].map(row=>
      [row.querySelector('.tl-name').dataset.full,row.querySelector('.tl-chg').textContent.trim()]))};
  ui.close();
  return out;
}

// Exercise both drafts together. Use the real session helper, including the live-date floor.
async function technicals(dir,ref) {
  const h=read('technicals-h4/h4'), idx=read('technicals/indicators');
  const clock=Date.parse(h.generated_utc);
  const assets=new Map(idx.assets.map(x=>[x.id,x]));
  const ui=page(dir,ref,['lag','technicals'],clock,{'indicators.json':idx,'h4.json':h,
    'ta_comparisons.json':read('technicals/ta_comparisons')});
  await ui.w.MacroDeskTechnicals.render(ui.el,deps);
  await settled();
  const rows=()=>[...ui.el.querySelectorAll('.ti-overview tbody tr')];
  await ui.click('[data-ovtf="W"]');
  await ui.click('[data-more="overview"]');
  const out={weekly:rows().length,wrong_date:rows().filter(tr=>
    tr.querySelector('time')?.textContent!==assets.get(tr.dataset.row).weeklySession).length};
  await ui.click('[data-ovtf="H4"]');
  out.intraday=rows().length;
  out.missing_utc=rows().filter(tr=>!tr.textContent.includes(
    h.assets[tr.dataset.row].last_bar_end_utc.slice(0,16).replace('T',' ')+' UTC')).length;
  out.eligible=ui.el.querySelectorAll('.ti-tile b').item(3)?.textContent;
  await ui.advance(clock+4*hour);
  out.on_resume=rows().length;
  ui.close();
  return out;
}
(async()=>{
  const report={};
  for(const [dir,ref,fn] of [[main,base,driver],[g6,null,driver],[main,base,trend],[g1,null,trend],
                             [main,base,neutral],[g1,null,neutral],
                             [main,base,technicals],[g1,null,technicals]]) {
    const sha=git(dir,'rev-parse','--short',ref||'HEAD');
    report[fn.name+'_'+sha]=await fn(dir,ref);
  }
  console.log(JSON.stringify(report,null,2));
})().catch(err=>{console.error(err);process.exitCode=1;});
