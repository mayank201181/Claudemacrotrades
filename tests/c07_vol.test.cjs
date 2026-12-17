const assert=require('node:assert/strict');
const fs=require('node:fs');
const {test}=require('node:test');
const {JSDOM}=require('jsdom');

const seed=String(20261217), end=Date.UTC(+seed.slice(0,4),+seed.slice(4,6)-1,+seed.slice(6));
const day=n=>new Date(end+n*86400000).toISOString().slice(0,10);
const stamp={as_of:day(0),build_id:'fixture'};
const mark=n=>({date:day(n),dte:30,n:4,dates:[day(n)],expiry_min:day(n+29),expiry_max:day(n+32),mad:.2,forward_share:.75});
const cell={state:'observed',n:4,prior_n:4,sample:mark(-1),reference:mark(-8),matched:3,move:-.55,stale:false};
const compare={matched:1,report_date:day(-1),due_date:day(0),prior_date:day(-8)};

async function mount(view, sample=cell) {
  const w=new JSDOM('<main></main>',{runScripts:'outside-only'}).window, main=w.document.querySelector('main');
  Object.defineProperty(w,'innerWidth',{value:390});
  const universe=Object.entries({EURUSD:sample,USDJPY:{state:'none',n:0},USDKRW:{state:'thin',n:2},
    USDDKK:{state:'unsupported'},NZDUSD:{state:'unverified'},AUDUSD:{...cell,stale:true}})
    .map(([symbol,x])=>({symbol,asset_class:'fx',dtcc_samples:{21:x},dtcc_last_print:x.sample?{21:x.sample.date}:{}}));
  const rows=universe.map(({symbol,dtcc_samples})=>({symbol,mark:'completed',
    values:[dtcc_samples[21].sample?8:null],levels:[[null,null,null,null,null,[]]],slopes:[]}));
  const docs={
    'vol.json':{...stamp,universe,brief:{dtcc_compare:compare}},
    'snap/21.json':{...stamp,rows,histories:['full'],fields:['iv']},
    'term/gamma.json':{...stamp,rows,histories:['full'],group:'gamma',tenors:[21]},
    'assets/EURUSD.json':{...stamp,symbol:'EURUSD',tenors:{21:{current:{},iv_info:{provider:'DTCC CFTC FX cumulative',date:day(-1)}}}}
  };
  w.fetch=async url=>new Response(JSON.stringify(docs[new URL(url).pathname.split('/vol-data/')[1]]));
  w.eval(fs.readFileSync('site/vol.js','utf8'));
  await w.MacroDeskVol.render(main,{esc:s=>s.replaceAll('<','&lt;'),active:()=>true,store:()=>JSON.stringify({view})});
  assert.equal(main.querySelector('.vd-error'),null);
  return main;
}

for(const view of ['snapshot','gamma','outcomes']){
  test(view+' dates, units, dispersion and verified support',async()=>{
    const root=await mount(view);
    const row=s=>root.querySelector('tbody tr[data-symbol="'+s+'"]').textContent;
    const text=view==='outcomes'?root.textContent:row('EURUSD');
    for(const phrase of ['1W -0.55 vol pts · n 3',day(-1)+' vs '+day(-8),'30d DTE','75% fwd','MAD 0.20',
      'Expiry '+day(28)+' to '+day(31),'Pool '+day(-1)])assert.ok(text.includes(phrase),phrase);
    assert.match(root.textContent,/Report lag/);
    assert.match(root.textContent,/No skew or risk reversal/);
    if(view==='outcomes')return;
    assert.match(row('USDDKK'),/Unsupported spot route/);
    assert.match(row('USDJPY'),/No eligible trade/);
    assert.match(row('USDKRW'),/Insufficient prints/);
    assert.match(row('NZDUSD'),/Report or spot unverified/);
    assert.match(row('AUDUSD'),/Stale IV/);
    assert.doesNotMatch(row('AUDUSD'),/-0.55/);
  });
}

test('never label mixed or unsupported weekly moves as valid',async()=>{
  for(const override of [{matched:2},{reference:mark(-7)},{state:'pooled'},{state:'unverified'}]){
    const root=await mount('gamma',{...cell,...override});
    const text=root.querySelector('tbody tr[data-symbol="EURUSD"]').textContent;
    assert.match(text,/1W unavailable/);
    assert.doesNotMatch(text,/-0.55/);
  }
});
