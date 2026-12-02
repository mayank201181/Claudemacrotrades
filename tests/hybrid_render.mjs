/* npm ci --prefix tests && node tests/hybrid_render.mjs [sample_out] [patched-site-dir] */
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {gunzipSync} from 'node:zlib';
import {JSDOM, VirtualConsole} from 'jsdom';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const dataRoot=path.resolve(process.argv[2]||path.join(root,'sample_out'));
const siteRoot=process.argv[3] ? path.resolve(process.argv[3]) : null;
const data=JSON.parse(await fs.readFile(path.join(dataRoot,'hybrid.json'),'utf8'));
const source=await fs.readFile(path.join(root,'site','hybrid.js'),'utf8');
const errors=[], loads=[], checks=[];
let missingIndex=false, mismatchOnce=false, missingAnchorOnce=false;
function fixture(html,url='https://example.test/') {
  const vc=new VirtualConsole();
  for (const key of ['jsdomError','error']) vc.on(key,e=>errors.push(String(e)));
  const dom=new JSDOM(html,{url,runScripts:'outside-only',virtualConsole:vc});
  const w=dom.window;
  w.Response=Response;w.DecompressionStream=DecompressionStream;
  w.matchMedia=()=>({matches:false,addEventListener(){}});
  w.fetch=async (address,options)=>{
    const u=new URL(String(address));
    const base='/mayank201181/Claudemacrotrades/hybrid-data/';
    assert.equal(u.origin,'https://raw.githubusercontent.com');assert.ok(u.pathname.startsWith(base));
    const rel=decodeURIComponent(u.pathname.slice(base.length));
    assert.match(rel,/^(hybrid\.json|anchors\/[a-z0-9_.^-]+_(up|down)\.json|pairs\/[a-z0-9_.^-]+__[a-z0-9_.^-]+\.json)$/i);
    assert.equal(options.credentials,'omit');loads.push(rel);
    if(missingIndex&&rel==='hybrid.json')return new Response(null,{status:503});
    if(missingAnchorOnce&&rel==='anchors/AUDUSD_up.json'){missingAnchorOnce=false;return new Response(null,{status:404});}
    try{
      const content=await fs.readFile(path.join(dataRoot,rel));
      if(mismatchOnce&&rel==='anchors/AUDUSD_down.json'){
        mismatchOnce=false;const old=JSON.parse(content);old.build_id='previous-generation';
        return new Response(JSON.stringify(old),{status:200});
      }
      return new Response(content,{status:200});
    }
    catch{return new Response(null,{status:404});}
  };
  w.eval(source);
  return dom;
}
async function until(test,msg) {
  for(let i=0;i<200;i++){if(test())return;await new Promise(resolve=>setTimeout(resolve,5));}
  throw Error('Timed out: '+msg);
}
function check(name){checks.push(name);}
const dom=fixture('<main id="root"></main>');
const w=dom.window, doc=w.document, el=doc.querySelector('#root');
function click(sel){const target=doc.querySelector(sel);assert.ok(target,'Missing '+sel);target.click();}
function select(key,val){const t=doc.querySelector('[data-key="'+key+'"]');assert.ok(t);t.value=String(val);
  t.dispatchEvent(new w.Event('change',{bubbles:true}));}
const store=(k,v)=>v===undefined?w.localStorage.getItem(k):w.localStorage.setItem(k,v);
const deps={esc:s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])),store,active:()=>true};
mismatchOnce=true;
await w.MacroDeskHybrid.render(el,deps);
assert.equal(loads.filter(x=>x==='hybrid.json').length,2);check('mixed publication retries once with fresh index and shard');
assert.equal(doc.querySelector('[data-key="anchor"]').value,'AUDUSD');
assert.equal(doc.querySelector('[data-key="direction"]').value,'down');
assert.equal(doc.querySelector('[data-key="method"]').value,'app');
assert.deepEqual([...doc.querySelector('[data-key="method"]').options].map(o=>o.textContent),['App method · Wilson','With fixes · block CI']);
assert.equal(doc.querySelector('[data-key="tenor"]').value,'63');
assert.ok(el.textContent.includes(data.as_of));
const header=JSON.parse(await fs.readFile(path.join(dataRoot,'anchors','AUDUSD_down.json'),'utf8'));
const decoded=JSON.parse(gunzipSync(Buffer.from(header.data,'base64')));
const rows=decoded.map(r=>Object.fromEntries(header.columns.map((k,i)=>[k,r[i]])));
const ti=header.tenors.indexOf(63), hi=header.targets.indexOf('match');
assert.equal(doc.querySelector('[data-key="strike"]').value,'5');
const expected=rows.filter(r=>r.n>=50&&r.ti===ti&&r.ki===header.thresholds.indexOf(5)&&r.hi===hi)
  .sort((a,b)=>b.j/b.n-a.j/a.n||header.candidates[a.ci].localeCompare(header.candidates[b.ci]));
assert.ok(expected.length);
assert.equal(doc.querySelector('[data-candidate]').dataset.candidate,header.candidates[expected[0].ci]);
assert.ok(el.textContent.includes('n / n_eff'));assert.ok(el.textContent.includes('95% CI'));check('default rank, sample counts and CI');
const first=doc.querySelector('[data-candidate]');first.open=true;
await until(()=>first.textContent.includes('All tenors'),'candidate expansion');
assert.ok(first.querySelector('tbody').children.length>=2);check('all-tenor expansion');
function shownInterval(lo,hi) {
  const f=x=>x.toLocaleString('en-GB',{minimumFractionDigits:1,maximumFractionDigits:1});
  return Number.isFinite(lo)&&Number.isFinite(hi)?f(100*lo)+'–'+f(100*hi)+'%':'—';
}
const x=expected[0].j,n=expected[0].n,z=1.959963984540054,z2=z*z;
const centre=(x+z2/2)/(n+z2),radius=z*Math.sqrt(x*(n-x)/n+z2/4)/(n+z2);
const ciText=()=>[...doc.querySelector('[data-candidate] summary').querySelectorAll('dd')].at(-1).textContent;
assert.equal(ciText(),shownInterval(Math.max(0,centre-radius),Math.min(1,centre+radius)));
select('method','fix');assert.equal(doc.querySelector('[data-key="method"]').value,'fix');
assert.ok(el.textContent.includes('n_eff (HAC)'));assert.equal(ciText(),shownInterval(expected[0].jlo,expected[0].jhi));check('Wilson and block intervals match expected bounds');
select('tenor',header.tenors[0]);assert.equal(doc.querySelector('[data-key="tenor"]').value,String(header.tenors[0]));
if(header.thresholds.length>1){select('strike',header.thresholds[1]);assert.equal(doc.querySelector('[data-key="strike"]').value,String(header.thresholds[1]));}
click('[data-view="cond"]');assert.ok(el.textContent.includes('Conditional hit rates'));
select('tenor',63);select('strike',header.thresholds[0]);
if(header.targets.length>1)select('target',header.targets[1]);
assert.ok(el.textContent.includes('Fitted move'));assert.ok(el.textContent.includes('Anchor hits / n_eff'));check('conditional scan and target selection');
const ciRow=doc.querySelector('[data-candidate]');ciRow.open=true;
await until(()=>ciRow.textContent.includes('Candidate move on anchor-hit windows'),'conditional quantiles');
assert.ok(ciRow.textContent.includes('Median'));check('conditional distribution');
missingAnchorOnce=true;select('direction','up');await until(()=>el.textContent.includes('Anchor data unavailable'),'missing shard');
select('anchor','USD/CNH');await until(()=>el.textContent.includes('Conditional hit rates'),'search and switch');
assert.equal(doc.querySelector('[data-key="anchor"]').value,'USDCNH');check('search, lazy load and missing-anchor recovery');
click('[data-view="directional"]');
await until(()=>el.textContent.includes('matched windows.')&&el.textContent.includes('Pattern lookup'),'pattern fetched');
assert.ok(el.textContent.includes('Best partners'));assert.ok(el.textContent.includes('Unusual now'));
assert.equal(doc.querySelector('[data-key="group"]').options.length,8);
const [a,b]=['AUDUSD','USDCNH'].sort();
const pair=JSON.parse(await fs.readFile(path.join(dataRoot,'pairs',a+'__'+b+'.json'),'utf8'));
function expectedRate(x,n){return (100*x/n).toLocaleString('en-GB',{minimumFractionDigits:1,maximumFractionDigits:1})+'%';}
const normal=pair.windows['1'];assert.ok(normal.n>0);
assert.equal(doc.querySelector('[data-pattern-result] dd').textContent,expectedRate(normal.counts[1],normal.n));
select('pa','USDCNH');assert.ok(el.textContent.includes('Choose two different assets'));
select('pb','AUDUSD');select('sa','flat');select('sb','down');
await until(()=>doc.querySelector('[data-pattern-result] dd'),'reverse pattern');
assert.equal(doc.querySelector('[data-pattern-result] dd').textContent,expectedRate(normal.counts[1],normal.n));
select('period',3);await until(()=>doc.querySelector('[data-pattern-result] dd'),'3M pattern');
assert.equal(doc.querySelector('[data-pattern-result] dd').textContent,expectedRate(pair.windows['3'].counts[1],pair.windows['3'].n));check('eight anchor tables, pattern frequencies, orientation, 3M window');
click('[data-view="method"]');assert.ok(el.textContent.includes('Source dates'));assert.ok(el.textContent.includes('Fixes'));
assert.ok(el.textContent.includes('Wilson'));assert.ok(el.textContent.includes('block-bootstrap'));
for(const s of data.universe.filter(x=>x.last_date&&x.first_date).slice(0,3)){assert.ok(el.textContent.includes(s.last_date));assert.ok(el.textContent.includes('From '+s.first_date));}
for(const s of data.universe.filter(x=>!x.stale&&x.error).slice(0,2))assert.ok(el.textContent.includes('History check · '+s.error));check('method and dated source coverage');
missingIndex=true;await w.MacroDeskHybrid.render(el,deps);assert.ok(el.textContent.includes('503'));
missingIndex=false;click('[data-action="retry"]');await until(()=>el.textContent.includes('Source dates'),'index retry');check('unavailable index and retry');
assert.ok(loads.some(x=>x.endsWith('USDCNH_up.json')));assert.deepEqual(errors,[]);dom.window.close();

if(siteRoot){
  const patched=await fs.readFile(path.join(siteRoot,'index.html'),'utf8');
  assert.match(patched,/data-tab="countries".*\n\s*<button data-tab="hybrid"/);
  assert.match(patched,/src="countries.js"><\/script>\s*<script src="hybrid.js"/);
  const gate=fixture(patched,'https://example.test/?view=hybrid'),gw=gate.window;
  // Same gate as ?view=countries: a saved visitor name skips the name box; the visit log RPC is stubbed.
  gw.HTMLCanvasElement.prototype.getContext=()=>({fillStyle:'#000'});
  gw.localStorage.setItem('visitorName','Test');
  gw.supabase={createClient(){return {rpc:async()=>({data:null,error:null}),auth:{onAuthStateChange(){},getSession:async()=>({data:{session:null}})}};}};
  gw.DASH_CONFIG={supabaseUrl:'https://example.test',supabaseKey:'unused'};
  gw.eval(await fs.readFile(path.join(siteRoot,'app.js'),'utf8'));
  await until(()=>gate.window.document.querySelector('[data-candidate]'),'public share boot');
  for(const id of ['login','nameGate','codeGate','modelSeg','signout'])assert.equal(gw.document.getElementById(id).hidden,true,id);
  assert.equal(gw.document.getElementById('view-scores').hidden,false);
  assert.deepEqual([...gw.document.querySelectorAll('#mainTabs button:not([hidden])')].map(x=>x.dataset.tab),['hybrid']);
  assert.deepEqual(errors,[]);gate.window.close();check('pinned-site share view (name gate as Countries) and isolated navigation');
}
console.log(JSON.stringify({status:'PASS',checks,console_errors:errors.length,snapshot:data.as_of,build_id:data.build_id,assets:data.universe.length}));
