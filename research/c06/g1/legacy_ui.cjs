// Offline C05 verification. Locally generated bars and a stub TM1 board only.
'use strict';
const fs=require('node:fs'),path=require('node:path');
const {JSDOM}=require(require.resolve('jsdom',{paths:[path.resolve('tests')]}));
const s=String(20261216);
const anchor=Date.UTC(+s.slice(0,4),+s.slice(4,6)-1,+s.slice(6));
const day=n=>new Date(anchor-86400000*n).toISOString().slice(0,10);
const settle=()=>new Promise(r=>setImmediate(r));
const results={};
function fixture(scripts){
  const dom=new JSDOM('<main></main>',{runScripts:'outside-only',pretendToBeVisual:true});
  const w=dom.window;
  w.matchMedia=()=>({addEventListener(){},removeEventListener(){}});
  w.Date.now=()=>anchor;
  for(const file of scripts)w.eval(fs.readFileSync('site/'+file+'.js','utf8'));
  return {w,root:w.document.querySelector('main')};
}
async function chart(frame,kind){
  const {w,root}=fixture(['technical-chart-studies','technical-charts']);
  const layer=()=>({applyOptions(){},setData(){}});
  w.LightweightCharts={ColorType:{Solid:0},CrosshairMode:{Normal:0},createChart:()=>({
    addSeries:layer,addCustomSeries:layer,applyOptions(){},subscribeCrosshairMove(){},
    unsubscribeCrosshairMove(){},remove(){},timeScale:()=>({fitContent(){},subscribeVisibleLogicalRangeChange(){},
    unsubscribeVisibleLogicalRangeChange(){},getVisibleLogicalRange(){return {from:0,to:2}}})
  })};
  const delta=frame==='W'?7:1;
  const bars=[2,1].map(n=>[day(n*delta),n,n+1,n-1,n,3]);
  const file={bars,frame,asset:'DEMO',build:'a',unit:'bp',status:'stale',horizon:'6M',available:{D:['6M'],W:['6M']}};
  if(kind==='prints')file.printSessions=bars.concat([[day(0),null,null,null,null,0]]);
  if(kind==='mismatch')file.frame='W';
  if(kind==='old')file.build='b';
  const close=w.MacroDeskCharts.mount(root,{id:'DEMO',group:'Rates'},{
    load:async()=>file,sessionLag:()=>delta,frame,build:'a'
  });
  await settle();
  const state=root.querySelector('.tc-chart').dataset.state;
  const status=root.querySelector('.tc-unit').textContent;
  const quote=root.querySelector('.tc-quote').textContent;
  results[kind+frame]={state};
  if(state==='ready'){
    results[kind+frame].last_valid_date=status.includes(day(delta));
    results[kind+frame].lag_disclosed=status.includes(delta+' session');
    results[kind+frame].prior_comparison=quote.includes('Δ vs');
  }
  close();w.close();
}
async function trend(){
  const {w,root}=fixture(['trend']);
  const records=[['UST5Y','rates'],['GOLD','commodities']];
  const rows=records.map(([asset,cls])=>({asset,cls,history:[],last_date:day(1),sessions_behind:0,
    short:'Trend up',momentum:'Momentum up',primary:'Up',read:'Trend intact',changes:[]}));
  const states=records.map(([asset_id,asset_class])=>({asset_id,asset_class,state:'UP',status:'OK',
    level:2,high_52w:3,low_52w:1,px_dp:1,last_date:day(1),dist200_sig:1}));
  w.fetch=async url=>({ok:url.endsWith('labels.json'),json:async()=>({rows,generated_utc:new Date(anchor).toISOString()})});
  w.MacroDeskTrend.render(root,{rpc:async()=>({run:{run_date:day(0),n_assets:states.length,status:'OK'},states}),
    active:()=>true,store:()=>'',esc:s=>String(s??'')});
  await settle();
  results.bond_direction=Array.from(root.querySelectorAll('.tl-grid tbody tr')).some(r=>r.title.includes('bond price direction'));
  results.proxy=Array.from(root.querySelectorAll('.tl-grid tbody tr')).some(r=>r.title.includes('GLD ETF proxy'));
  root.querySelector('.tr-chip').click();
  const detail=root.querySelector('.tr-detail').textContent;
  results.relative_range=detail.includes('of prior range')&&detail.includes('σ vs 200d');
  w.close();
}
(async()=>{for(const [frame,kind] of [['D','normal'],['D','prints'],['W','prints'],['D','mismatch'],['D','old']])await chart(frame,kind);
  await trend();console.log(JSON.stringify(results,null,2));})();
