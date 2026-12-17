const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const crypto=require('node:crypto');
const {JSDOM}=require('../../../tests/node_modules/jsdom');
const {match,episodes}=require('../../../site/analogs-worker.js');
const seed=20261217, at=Date.parse('2026-12-17T12:00Z'), cutoff=new Date(at).toISOString();
const day=i=>new Date(at-(800-i)*86400000).toISOString().slice(0,10);

function edition(setup) {
  const files=new Map();
  function store(id,data) {
    const body=JSON.stringify({schema:1,id,cutoff,data});
    files.set(id+'.json',body);
    return crypto.createHash('sha256').update(body).digest('hex');
  }
  const universe=['SPX','US10Y','DXY'].map((symbol,k)=>{
    const rate=k===1, raw=Buffer.alloc(800*4);
    const v=i=>Math.round(3e6*Math.cos(seed+.2*i/(k+1))+1e6*Math.sin(.35*i));
    for(let i=0;i<800;i++) raw.writeInt32LE(v(i)-v(799),4*i);
    const dates={start:day(0),count:800,breaks:[],gaps:Buffer.alloc(400,17).toString('base64')};
    const history={codec:rate?'bp':'log',step:rate?1e-6:1e-8,data:raw.toString('base64')};
    const traces=Object.fromEntries([200,220,799].map(j=>[j,{past:120,legs:[{sigma:1,moves:{60:1}}]}]));
    const group=j=>({60:{n:100,refs:[[j,0,60]]}});
    const groups={120:{vol:group(200),shape:group(220)},20:{dtw:group(200)}};
    const rev=store('assets/'+symbol,{legs:[symbol],units:[rate?'bp':'%'],dates,history,groups,traces,turn:null});
    return {symbol,name:symbol,group:rate?'Rates':'Equities',packed:true,n:800,source:'Generated',rev,
      clock:'US',first:day(0),last:day(799),expected:day(800)};
  });
  const ref={label:'Reference',start:day(769),end:day(799),through:day(799),zero:1,x:[-1,0],y:[1,0]};
  const old={label:'#1 · 2025-01',start:day(100),end:day(130),through:day(161),zero:1,x:[-1,0,1],y:[1,0,2]};
  const shift={month:'2025-01',before:2,after:3};
  const state_blocks={anchor:'2026-12',as_of:day(799),pool:150,first:'2012-01',last:'2025-04',
    fields:[['IP'],['CPI'],['DXY']],excluded:['CP'],absent:[['CP']],observed:{DXY:day(798)},
    matches:[{month:'2025-01',parts:[.1,.3,.6],distance2:1}],
    omissions:Array.from({length:3},()=>({months:['2025-01'],retained:1,pool_shift:shift,list_shift:shift}))};
  const chart={id:'macro-broad-SPX',title:'Generated',unit:'%',clock:'Months from match',
    subtitle:'2026-12 · Excludes CP',source:'Generated',lines:[ref,old],state_blocks};
  setup?.(chart,universe);
  const rev=store('macro',[chart,{...chart,id:'macro-broad-DXY',state_blocks:undefined}]);
  const summary={n:0,sessions:0,as_of:day(799),cases:[],tells:[],note:''};
  files.set('index.json',JSON.stringify({schema:1,build_id:'test',cutoff,summary:{...summary,archive:summary},
    sections:{macro:{rev}},clocks:{US:[[at/1000,day(800)]]},universe}));
  return files;
}
async function view(t,setup) {
  const {window:w}=new JSDOM('<main></main>',{url:'https://fixture.invalid/',runScripts:'outside-only',pretendToBeVisual:true});
  t.after(()=>w.close());
  const files=edition(setup), q=s=>w.document.querySelector(s);
  w.TextDecoder=TextDecoder;
  w.Date.now=()=>at;
  w.ResizeObserver=class {observe(){} disconnect(){}};
  w.scrollBy=()=>{};
  Object.defineProperty(w.crypto,'subtle',{value:crypto.webcrypto.subtle});
  w.fetch=async url=>new Response(files.get(new URL(url).pathname.split('/analogs-data/')[1]));
  w.Worker=class {
    postMessage(data) {
      assert.ok(data.legs.every(l=>!('weight' in l) && !('duration' in l)));
      setImmediate(()=>this.onmessage({data:{result:data.episodes?episodes(data):match(data)}}));
    }
    terminate() {}
  };
  for (const f of ['analogs-portfolio','analogs-multi','analogs']) w.eval(fs.readFileSync('site/'+f+'.js','utf8'));
  const wait=async sel=>{
    for(let i=0;i<200 && !q(sel);i++) await new Promise(r=>setTimeout(r,2));
    assert.ok(q(sel),sel+' · '+q('main').textContent.slice(-130));
    return q(sel);
  };
  w.MacroDeskAnalogs.render(q('main'),{esc:v=>String(v??''),store:()=>'',active:()=>true});
  await wait('.ag-entry');
  return {q,wait,w};
}
test('daily repeats and overlap counts link back to the original ranked path',async t=>{
  const {q,wait}=await view(t);
  assert.match(q('.ag-episodes summary').textContent,/2 dates from 3 appearances · 1 overlapping/);
  assert.match(q('.ag-episode-list section').textContent,/2\/3 methods/);
  q('[data-episode]').click();
  await wait('.ag-entry.ag-selected');
  assert.equal(q('[data-set=method][aria-pressed=true]').dataset.value,'dtw');
  assert.equal(q('.ag-selected').dataset.line,'1');
});
test('Multi scan, rank links and covariance cards survive duration edits',async t=>{
  const {q,wait,w}=await view(t);
  q('[data-value=multi]').click();
  (await wait('.ag-episode-slot > button')).click();
  (await wait('[data-episode]')).click();
  await wait('.ag-selected');
  q('[data-ma=book]').click();
  const card=(await wait('.ag-risk-levels'));
  assert.match(card.textContent,/Historical.*Leg-rescaled.*Reference.*10.00%/);
  q('[data-ma=mode][data-v=custom]').click();
  const before=q('.ag-risk-levels').textContent, input=q('[data-field=duration]');
  input.value='3';
  input.dispatchEvent(new w.Event('input',{bubbles:true}));
  assert.notEqual(q('.ag-risk-levels').textContent,before);
  input.value='';
  input.dispatchEvent(new w.Event('input',{bubbles:true}));
  assert.equal(q('.ag-risk-levels'),null);
});
test('same block analysis across overlays, omitted block and dated inputs visible',async t=>{
  const {q,wait,w}=await view(t);
  q('[data-value=macro]').click();
  const panel=await wait('.ag-blocks');
  assert.match(panel.textContent,/Missing blocks · CP/);
  assert.match(panel.textContent,/stale by 2 days/);
  assert.match(panel.textContent,/60.0%/);
  assert.match(panel.textContent,/Largest pool rank move · 2025-01 · #2 → #3/);
  const select=q('[data-input=macro]');
  select.selectedIndex=1;
  select.dispatchEvent(new w.Event('change',{bubbles:true}));
  assert.equal((await wait('.ag-blocks')).textContent,panel.textContent);
});

test('older and updated editions separate the live state age from the age at build',async t=>{
  for (const legacy of [true,false]) {
    const {q,wait,w}=await view(t,(chart,universe)=>{
      chart.id='macro-broad-input-DXY';
      chart.subtitle='2026-11 · State stale by 17 days'+(legacy?'':' at build')+'.';
      chart.lines[0].end=chart.lines[0].through=day(783);
      chart.state_blocks.anchor='2026-11';
      chart.state_blocks.as_of=day(783);
      chart.state_blocks.observed={DXY:day(780),CP:null};
      delete universe.find(m=>m.symbol==='DXY').last;
    });
    w.Date.now=()=>at+4*86400000;
    q('[data-value=macro]').click();
    const panel=await wait('.ag-blocks');
    assert.equal(q('.ag-local>p').textContent,'2026-11 · State stale by 17 days at build.');
    assert.match(panel.textContent,/state 21d old/);
    assert.match(panel.textContent,/CP · date unavailable/);
    assert.equal(q('.ag-local .ag-ref [data-age]').dataset.close,day(780));
    assert.match(q('.ag-local .ag-ref').textContent,/stale by 20 days/);
  }
});
