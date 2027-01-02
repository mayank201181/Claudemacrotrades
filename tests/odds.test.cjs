// Tested odds beside seasonal counts and conditional hit rates (site/odds.js). Made-up figures.
const assert=require('node:assert/strict'), fs=require('node:fs');
const {test}=require('node:test'), {JSDOM}=require('jsdom');
const CAL={season10:{9:[53,100,52]},cond:[[10,[[0,10,100,9],[50,30,100,20]]],[101,[[50,45,100,25],[60,56,100,25]]]]};
const page=()=>{const w=new JSDOM('<main></main>',{runScripts:'outside-only'}).window; w.eval(fs.readFileSync('site/odds.js','utf8')); return w;};

test('looks up by count, history and size; silent without data',async()=>{
  const O=page().MacroDeskOdds;
  assert.equal(O.season(9,10),null); assert.equal(O.conditional(.62,200),null);
  await O.load(async()=>{throw Error('not shared');}); assert.equal(O.season(9,10),null);
  await O.load(async(fn)=>{assert.equal(fn,'dash_research');return {calibration:CAL};});
  assert.equal(O.season(9,10).rate,53); assert.equal(O.season(9,20),null); assert.equal(O.season(6,10),null);
  assert.equal(O.conditional(.62,200).rate,56); assert.equal(O.conditional(.59,100).rate,30);
  assert.equal(O.conditional(.2,200),null); assert.equal(O.conditional(.7,5),null); assert.equal(O.conditional(null,200),null);
});

test('says so on every figure while it is being rechecked',async()=>{
  const O=page().MacroDeskOdds;
  await O.load(async()=>({calibration:{...CAL,recheck:'old prices.'}}));
  for(const o of [O.season(9,10),O.conditional(.62,200)]){ assert.equal(o.recheck,true); assert.match(o.title,/^Being rechecked: old prices\. In our test/); }
  const P=page().MacroDeskOdds; await P.load(async()=>({calibration:CAL}));
  assert.equal(P.season(9,10).recheck,false); assert.match(P.season(9,10).title,/^In our test/);
});

for(const share of [false,true])test('hybrid scanner '+(share?'without':'with')+' the figures',async()=>{
  const w=page(), main=w.document.querySelector('main');
  const row={ci:0,ti:0,ki:0,hi:0,n:1000,a:200,c:300,j:124,side:1,move:1,neffC:50,neffJ:50,last:20000,j1:1,a1:2,target:.5};
  const docs={'hybrid.json':{as_of:'2026-12-30',build_id:'x',universe:[{symbol:'AAA',asset_class:'fx'},{symbol:'BBB',asset_class:'fx'}],related:{},monitor_universe:[]},
    'anchors/AAA_down.json':{as_of:'2026-12-30',build_id:'x',anchor:'AAA',direction:'down',tenors:[21],thresholds:[5],targets:['match'],unit:'%',candidates:['BBB'],rows:[row]}};
  w.fetch=async url=>new Response(JSON.stringify(docs[new URL(url).pathname.split('/hybrid-data/')[1]]));
  w.eval(fs.readFileSync('site/hybrid.js','utf8'));
  await w.MacroDeskHybrid.render(main,{esc:String,active:()=>true,rpc:async()=>{if(share)throw Error('not shared');return {calibration:CAL};},store:()=>JSON.stringify({view:'cond',anchor:'AAA'})});
  assert.match(main.textContent,/Conditional62.0%/);
  (share?assert.doesNotMatch:assert.match)(main.textContent,/Came true in test≈ 56%/);
  w.close();
});

test('seasonality wires the tested odds to ten-year counts only',()=>{
  const s=fs.readFileSync('site/seasonality.js','utf8');
  assert.equal((s.match(/\$\{oddsNote\(/g)||[]).length,5);
  assert.match(s,/lookbacks\[j\] === 10 \? nextTime/);
});
