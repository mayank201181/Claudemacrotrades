// Isolated synthetic editions. Run node --test research/c06/g3/views.test.cjs.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM} = require(require.resolve('jsdom',{paths:[path.resolve('tests')]}));

const seed = String(20261216);
const now = Date.UTC(+seed.slice(0,4),+seed.slice(4,6)-1,+seed.slice(6),12);
const date = days=>new Date(now-days*86400000).toISOString().slice(0,10);
const stamp = d=>new Date(d).toLocaleDateString('en-GB',{timeZone:'UTC',day:'numeric',month:'short',year:'numeric'});
const cutoff = new Date(now).toISOString();
const upcoming = {n:0,sessions:0,as_of:date(0),cases:[],tells:[],note:''};
const ref = {label:'Reference',start:date(30),end:date(0),through:date(0),zero:1,x:[-1,0],y:[1,0],note:''};
const past = {label:'One',start:date(500),end:date(480),through:date(450),zero:1,x:[-1,0,1],y:[1,0,2]};
const page = {id:'macro-broad-input-Oil',clock:'Months from match',title:'Example',subtitle:date(0).slice(0,7),unit:'pp',source:'fixture',lines:[ref,past]};

async function view(t, key, data) {
  const dom = new JSDOM('<main></main>',{url:'https://example.invalid/',runScripts:'outside-only',pretendToBeVisual:true});
  t.after(()=>dom.window.close());
  const w = dom.window;
  w.Date.now=()=>now;
  w.TextDecoder=TextDecoder;
  w.ResizeObserver=class{observe(){} disconnect(){}};
  Object.defineProperty(w.crypto,'subtle',{value:crypto.webcrypto.subtle});
  const content = JSON.stringify({schema:1,id:key,cutoff,data:[data]});
  const rev = crypto.createHash('sha256').update(content).digest('hex');
  const index = {schema:1,build_id:'fixture',cutoff,summary:{...upcoming,archive:upcoming},sections:{[key]:{rev}},
    clocks:{US:[[now/1000,date(0)]]},universe:['SPX','WTI','US10Y'].map(symbol=>({
      symbol,group:'Equities',name:symbol,clock:'US',last:date(1),expected:date(0)
    }))};
  w.fetch=async url=>{
    const file=new URL(url).pathname.split('/').at(-1);
    assert.ok(['index.json',key+'.json'].includes(file));
    return new Response(file==='index.json'?JSON.stringify(index):content);
  };
  const q=s=>w.document.querySelector(s);
  const waitFor=async s=>{
    for(let i=0;i<100 && !q(s);i++)await new Promise(resolve=>setTimeout(resolve,1));
    assert.ok(q(s),s);
    return q(s);
  };
  w.eval(fs.readFileSync('site/analogs.js','utf8'));
  w.MacroDeskAnalogs.render(q('main'),{esc:x=>String(x??''),active:()=>true,store:()=>''});
  (await waitFor('[data-set=view][data-value="'+key+'"]')).click();
  await waitFor('.ag-entry');
  return q;
}

test('a daily close is distinct from its state date on new and old editions',async t=>{
  for(const current of [false,true]){
    const d=current?date(2):date(1);
    const source=current?{...ref,observation:d}:ref;
    const q=await view(t,'macro',{...page,lines:[source,past]});
    const text=q('.ag-local .ag-ref').textContent;
    assert.ok(text.includes('State · '+stamp(date(0))));
    assert.ok(text.includes('WTI through '+stamp(d)));
    assert.ok(!q('.ag-local [data-age=WTI]').hidden);
    assert.equal(q('.ag-local [data-age=WTI]').dataset.close,d);
  }
});

test('an old H.15 panel never borrows the state or the Treasury observation date',async t=>{
  const q=await view(t,'macro',{...page,id:'macro-broad-input-TIPS'});
  assert.match(q('.ag-local .ag-ref').textContent,/input date unavailable/);
  assert.equal(q('.ag-local [data-age]'),null);
});

test('same-day filings retain distinct names and percentage-point changes',async t=>{
  const firm={...past,x:[-12,0,12],y:[4,6,8]};
  const q=await view(t,'capex',{...page,id:'capex-demo',unit:'%',clock:'Months from period end',
    fixed:true,lines:[{...ref,x:[-12,0]},firm,{...firm,label:'Two',y:[2,4,1]}]});
  assert.match(q('.ag-joint thead').textContent,/One.*Two/s);
  assert.equal(q('.ag-joint td small').textContent,'+2.00 pp');
  assert.equal(q('.ag-joint td:last-child small').textContent,'-3.00 pp');
});
