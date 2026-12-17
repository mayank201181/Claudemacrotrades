const assert=require('node:assert/strict');
const fs=require('node:fs');
const {test}=require('node:test');
const {JSDOM}=require('jsdom');

const seed=String(20261217), end=Date.UTC(+seed.slice(0,4),+seed.slice(4,6)-1,+seed.slice(6));
const iso=n=>new Date(end-n*86400000).toISOString().slice(0,10);
const stamp={as_of:iso(0),build_id:'fixture'};
const pair={a:'US5Y',b:'US5Y30Y',adir:'up',bdir:'down',end:iso(0),tenor:21,delta:1,signal:'test'};
const clean={...pair,b:'US2Y'};
const lag={n:19,same:.3,a_leads:.6,b_leads:-.1};
const scan={...stamp,pairs:2,calendar:Array.from({length:270},(_,i)=>[iso(270-i),iso(269-i)]),
  adjustment:{first_end:iso(1),last_end:iso(0),nominal:1,bh:1,by:0,flips:1,flips_by:0},
  unrelated:[{...pair,r250:-.7,r20:.3,flip:true,p:.02,bh:.04,by:.06,lag250:{...lag,n:249},lag20:lag,
    intervals:Array.from({length:270},(_,i)=>i)}]};
const docs={
  'hybrid.json':{...stamp,universe:['US5Y','US5Y30Y','US2Y'].map(symbol=>({symbol,asset_class:'rates'})),
    related:{shared:{US5Y__US5Y30Y:['US5Y']}}},
  'evolving/attention/1Y.json':{...stamp,signals:['test'],rows:[pair,clean]},
  'evolving/ranks/21_1Y_excess.json':{...stamp,unrelated:{strengthening:[clean,pair],breaking_down:[]}},
  'evolving/corr_shift.json':scan
};

async function mount(evMode) {
  const w=new JSDOM('<main></main>',{runScripts:'outside-only'}).window, main=w.document.querySelector('main');
  w.fetch=async url=>new Response(JSON.stringify(docs[new URL(url).pathname.split('/hybrid-data/')[1]]));
  w.eval(fs.readFileSync('site/hybrid.js','utf8'));
  await w.MacroDeskHybrid.render(main,{esc:String,active:()=>true,store:()=>JSON.stringify({evMode})});
  return {w,main};
}

for(const mode of ['attention','rank'])test('optional shared spread legs in '+mode,async()=>{
  const {w,main}=await mount(mode);
  assert.match(main.textContent,/2 → 1 without shared legs/);
  assert.match(main.textContent,/Shared US5Y/);
  main.querySelector('[data-key="evExcludeShared"]').click();
  await new Promise(setImmediate);
  assert.equal(main.querySelectorAll('[data-evrow]').length,1);
  assert.doesNotMatch(main.textContent,/Shared US5Y/);
  assert.match(main.textContent,/US2Y/);
  w.close();
});

test('timing and both date windows expand lazily',async()=>{
  const {w,main}=await mount('shifts');
  assert.match(main.textContent,/sign flip/);
  assert.match(main.textContent,/BH 0.04000 · BY 0.06000/);
  const panel=main.querySelector('details[data-shift]');
  assert.equal(panel.querySelectorAll('table').length,0);
  panel.open=true;
  await new Promise(resolve=>w.setTimeout(resolve,5));
  assert.match(panel.textContent,/US5Y earlier/);
  assert.match(panel.textContent,/\+0.60/);
  assert.deepEqual([...panel.querySelectorAll('table')].map(t=>t.tBodies[0].rows.length),[2,250,20]);
  assert.ok(panel.textContent.includes(iso(270))&&panel.textContent.includes(iso(20)));
  w.close();
});
