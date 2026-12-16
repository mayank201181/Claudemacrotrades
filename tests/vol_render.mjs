/* npm ci --prefix tests; node tests/vol_render.mjs sample_out [patched-site-directory] */
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {gunzipSync} from 'node:zlib';
import {JSDOM,VirtualConsole} from 'jsdom';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const out=path.resolve(process.argv[2]||path.join(root,'sample_out')),site=process.argv[3];
const program=await fs.readFile(path.join(root,'site/vol.js'),'utf8');
const lag=await fs.readFile(path.join(root,'site/lag.js'),'utf8');
const get=async f=>JSON.parse(await fs.readFile(path.join(out,f),'utf8'));
const index=await get('vol.json'), errors=[],checks=[],mobile_states=[],requests=[];
const symbols=new Map(index.universe.map(m=>[m.symbol,m]));
let changed=false,failIndex=false;
function fixture(html,url){const vc=new VirtualConsole();for(const k of ['jsdomError','error'])vc.on(k,e=>errors.push(String(e)));
 const dom=new JSDOM(html,{url:url||'https://desk.test/',runScripts:'outside-only',virtualConsole:vc});const w=dom.window;
 Object.defineProperty(w,'innerWidth',{value:375});Object.defineProperty(w,'innerHeight',{value:812});w.Response=Response;w.DecompressionStream=DecompressionStream;w.matchMedia=()=>({matches:false,addEventListener(){}});
 w.fetch=async (address,opt)=>{const u=new URL(address),prefix='/mayank201181/Claudemacrotrades/vol-data/';assert.equal(u.origin,'https://raw.githubusercontent.com');assert.ok(u.pathname.startsWith(prefix));assert.equal(opt.credentials,'omit');const rel=u.pathname.slice(prefix.length);
  assert.match(rel,/^(vol\.json|assets\/[A-Z0-9_^.=-]+\.json|(?:snap|swap)\/(?:5|10|21|42|63|126|252)\.json|term\/(?:short|gamma|vega)\.json|ranks\/(?:5|10|21|42|63|126|252)_(?:2Y|1Y|6M|3M)\.json)$/);requests.push(rel);if(failIndex&&rel==='vol.json')return new Response(null,{status:503});
  try{const d=await get(rel);if(changed&&rel==='term/gamma.json'){d.build_id='other-generation';changed=false;}return new Response(JSON.stringify(d));}catch{return new Response(null,{status:404});}};
 w.eval(lag); w.eval(program);return dom;}
const dom=fixture('<main></main>'),w=dom.window,doc=w.document,main=doc.querySelector('main');
const deps={esc:x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),store:(k,v)=>v===undefined?w.localStorage.getItem(k):w.localStorage.setItem(k,v),active:()=>true};
async function until(fn,label){for(let i=0;i<1500;i++){if(fn())return;await new Promise(r=>setTimeout(r,8));}throw Error('Timed out '+label+' '+main.textContent.slice(0,420));}
async function ready(){await until(()=>!!main.querySelector('.vd-content[aria-busy="false"]'),'view');assert.equal(main.querySelector('.vd-error'),null,main.querySelector('.vd-error')?.textContent);}
async function click(css){const c=main.querySelector(css);assert.ok(c,css);c.click();await ready();}
async function set(field,value){const c=main.querySelector('[data-field="'+field+'"]');assert.ok(c,field);c.value=String(value);c.dispatchEvent(new w.Event('change',{bubbles:true}));await ready();}
const rowSymbols=id=>[...main.querySelectorAll('table[data-table="'+id+'"] tbody tr')].map(x=>x.dataset.symbol);
const decimal=(x,p=1)=>Number.isFinite(x)?x.toLocaleString('en-GB',{minimumFractionDigits:p,maximumFractionDigits:p}):'—';
const unpack=d=>JSON.parse(gunzipSync(Buffer.from(d.data,'base64'))).map(r=>Object.fromEntries(d.columns.map((k,i)=>[k,r[i]])));
await w.MacroDeskVol.render(main,deps);await ready();assert.equal(main.querySelector('[data-view][aria-pressed=true]').dataset.view,'snapshot');
assert.ok(main.textContent.includes('NY desk date '+index.as_of));assert.deepEqual(requests,['vol.json','snap/21.json']);assert.deepEqual([...main.querySelectorAll('table[data-table="snap"] th button')].map(b=>b.dataset.sort),['symbol','ratio','ratio_p','range','range_p','iv','iv_p','rv','rv_p','ivrv','ivrv_p']);checks.push('default column order and aggregate-only lazy requests');
await click('[data-chip="usd"]');await click('[data-chip="asia"]');const filtered=rowSymbols('snap');assert.ok(filtered.length);assert.ok(filtered.every(s=>['usd','asia'].every(k=>symbols.get(s).groups.includes(k))));
await click('[data-chip="all"]');await set('look','2Y');const src=await get('snap/21.json'),rows=unpack(src).filter(r=>r.mark==='completed'&&['fx','metals'].includes(symbols.get(r.symbol)?.asset_class));
const rvIx=src.fields.indexOf('rv'),lookIx=src.histories.indexOf('2Y');
assert.ok(rvIx>=0&&lookIx>=0);
const populated=rows.filter(r=>Number.isFinite(r.values[rvIx])&&Number.isFinite(r.ranks[lookIx][rvIx]));
assert.ok(populated.length>0,'Need nonempty snapshot RV and percentile inputs');
for(const r of populated){
 const tr=main.querySelector('tr[data-symbol="'+r.symbol+'"]');
 assert.ok(tr,r.symbol);
 assert.equal(tr.cells[7].textContent,decimal(r.values[rvIx],2)+'%',r.symbol+' RV');
 assert.equal(tr.cells[8].textContent,decimal(r.ranks[lookIx][rvIx]),r.symbol+' RV rank');
}
checks.push('snapshot RV and selected historical percentile match the published columns');
for(const record of rows){
 const tr=main.querySelector('tr[data-symbol="'+record.symbol+'"]');
 if(tr){
  const meta=symbols.get(record.symbol),date=record.observed_at||record.end||meta.last_date;
  const sources=meta.bridge_sources||{};
  const c=meta.fx_coverage, weekday=new Date(date+'T00:00:00Z').getUTCDay();
  const actualNY=c && (date===c.last_date ? c.latest_source : weekday>0 && weekday<6 && c.h10_ranges.some(([lo,hi])=>lo<=date&&date<=hi) ? 'h10-noon' : undefined);
  const source=meta.fx_history==='ny17-v1'?actualNY||undefined:sources['bridge-yahoo']?.includes(date)?'bridge-yahoo'
    : (sources['bridge-dukascopy']?.includes(date)||meta.bridge_dates?.includes(date))?'bridge-dukascopy':undefined;
  assert.equal(tr.cells[0].querySelector('.md-fixing-note')?.dataset.source,source);
 }
}
checks.push('completed snapshot uses actual fixing source for the row date');
for(const record of rows){
 const cell=main.querySelector('tr[data-symbol="'+record.symbol+'"]')?.cells[5];
 if(!cell)continue;
 const last=symbols.get(record.symbol)?.dtcc_last_print?.['21'];
 if(last){
  assert.ok(cell.textContent.includes('last DTCC print '+last),record.symbol);
  assert.equal(cell.querySelector('.ti-lag'),null);
  if(record.values[src.fields.indexOf('iv')]==null)assert.ok(cell.textContent.startsWith('—'),record.symbol);
 }else assert.ok(!cell.textContent.includes('last DTCC print'),record.symbol);
}
checks.push('snapshot shows last DTCC print even when too old to price current IV');
const withIv=rows.find(r=>r.values[src.fields.indexOf('iv')]!=null);if(withIv){const tr=main.querySelector('tr[data-symbol="'+withIv.symbol+'"]'),p=withIv.ranks[src.histories.indexOf('2Y')][src.fields.indexOf('iv')];assert.ok(tr.cells[6].textContent.startsWith(decimal(p)));assert.ok(tr.cells[5].textContent.includes(withIv.iv_date));}
await click('[data-table-id="snap"][data-sort="range"]');let numRows=rowSymbols('snap').map(s=>rows.find(r=>r.symbol===s)?.values[src.fields.indexOf('range')]).filter(x=>x!=null);assert.deepEqual(numRows,[...numRows].sort((a,b)=>b-a));
await click('[data-table-id="snap"][data-sort="range"]');assert.equal(main.querySelector('[aria-sort="ascending"] button').dataset.sort,'range');checks.push('combined currency chips, period ranks and ascending/descending numerical sort');
const rowRadio=main.querySelector('[data-field="colour"][value="row"]');rowRadio.click();await ready();await set('shade','range');const tinted=[...main.querySelectorAll('[data-table="snap"] tbody tr')].find(r=>r.cells[0].getAttribute('style'));assert.ok(tinted);assert.ok([...tinted.cells].every(c=>c.getAttribute('style')===tinted.cells[0].getAttribute('style')));
main.querySelector('[data-field="colour"][value="cells"]').click();await ready();assert.ok([...main.querySelector('[data-table="snap"] tbody tr').cells].some(c=>c.getAttribute('style')!==null));
main.querySelector('[data-disclosure="columns"]').open=true;await click('[data-act="right"][data-col="ratio"]');assert.equal(main.querySelector('table thead th:nth-child(2) button').dataset.sort,'ratio_p');await click('[data-act="resetcols"]');checks.push('per-cell/whole-row percentile shading and persisted configurable column order');
await set('mark','provisional');const partial=unpack(src).filter(r=>r.mark==='provisional'&&['fx','metals'].includes(symbols.get(r.symbol)?.asset_class));assert.equal(rowSymbols('snap').length,partial.length);await set('mark','completed');await set('tenor','5');assert.ok(requests.includes('snap/5.json'));await set('tenor','21');checks.push('provisional selection uses separately published observations and all maturity controls');
await click('[data-view="cross"]');assert.ok(rowSymbols('cross').every(s=>symbols.get(s).asset_class!=='fx'));assert.ok(rowSymbols('cross').some(s=>symbols.get(s).unit==='bp'));checks.push('cross-asset includes yield basis-point units');
changed=true;await click('[data-view="gamma"]');assert.equal(requests.filter(x=>x==='vol.json').length,2);assert.ok(main.textContent.includes('Short minus long slopes'));
const gamma=await get('term/gamma.json');
assert.ok(main.textContent.includes('Annual IV, close-to-close RV and IV/RV'));
if(gamma.rv_basis!=='classic_rv'){
 const slopes=[...main.querySelectorAll('[data-table="slope_gamma"] tbody tr')];
 assert.ok(slopes.length&&slopes.every(r=>r.cells[2].textContent==='IV'));
 assert.ok(main.textContent.includes('Awaiting close-to-close RV slopes'));
}
for(const a of index.universe){
 const row=main.querySelector('table[data-table="term_gamma"] tr[data-symbol="'+a.symbol+'"]');
 if(!row)continue;
 for(const [i,t] of [21,42,63].entries()){
  const cell=row.cells[1+3*i],last=a.dtcc_last_print?.[t];
  if(last)assert.ok(cell.textContent.includes('last DTCC print '+last),a.symbol);
  else assert.ok(!cell.textContent.includes('last DTCC print'),a.symbol);
 }
}
await click('[data-view="short"]');if(index.cboe.some(x=>x.index==='VIX9D'))assert.ok(main.textContent.includes('9-calendar-day'));checks.push('mixed build is reloaded once, term slopes and native short-date IV shown');
await click('[data-view="outcomes"]');await set('asset','EUR/USD');assert.equal(main.querySelector('[data-field="asset"]').value,'EURUSD');const eur=await get('assets/EURUSD.json'),cell=eur.tenors['21'].hits.cohorts.full.terminal;assert.ok(main.querySelector('[data-table="hits"] tbody tr td:nth-child(2)').textContent.includes(decimal(cell.p*100)+'%'));assert.ok(main.textContent.includes('n_eff'));assert.ok(main.textContent.includes('Parkinson'));assert.ok(main.textContent.includes('Straddle cost / range (Ratio)'));assert.ok(main.textContent.includes(symbols.get('EURUSD').range_source));if(eur.tenors['21'].iv_info.provider?.includes('DTCC')){
 assert.ok(main.textContent.includes('Unit discount factor'));
 assert.ok(main.textContent.includes('last DTCC print '+eur.tenors['21'].iv_info.history_end));
}if(Number.isFinite(eur.tenors['21'].iv_info.n_forward))assert.ok(main.textContent.includes('same-day forward points from nearby maturities at or before execution'));checks.push('outcome definitions, both range bases, exact OHLC provenance, DTCC forward status and independently read hit n/n_eff');
await click('[data-view="signals"]');assert.ok(main.textContent.includes('sold entry IV²'));await click('[data-view="evolving"]');assert.ok(main.textContent.includes('Travelling more')&&main.textContent.includes('Travelling less'));const pick=main.querySelector('[data-table="ev_more"] tbody [data-act="asset"]');if(pick){const sym=pick.dataset.symbol;pick.click();await ready();assert.ok(main.textContent.includes(sym));assert.ok(main.querySelector('svg[role="img"]'));assert.ok(main.textContent.includes('full')&&main.textContent.includes('Monthly values'));}
await set('evUniverse','asset');await set('asset','EURUSD');await set('tenor','63');assert.deepEqual([...main.querySelector('[data-field="evSpan"]').options].map(o=>o.value),['2Y','1Y']);await set('tenor','21');await set('evSpan','3M');await set('evMetric','touch_down');assert.ok(main.textContent.includes('Down touch'));await set('evMetric','range');await set('evSpan','1Y');await set('evUniverse','all');checks.push('global travel rankings, monthly charts, full-history lines, hit metrics, span restrictions');
for(const theme of ['light','dark']){doc.documentElement.dataset.theme=theme;for(const [view,heading] of Object.entries({snapshot:'FX & metals snapshot',cross:'Cross-asset snapshot',signals:'Vol-swap signals',short:'Short-dated term structure',gamma:'Gamma term structure',vega:'Vega term structure',outcomes:'EURUSD',evolving:'Changing travel'})){
 await click('[data-view="'+view+'"]');assert.ok(main.querySelector('h2')?.textContent.includes(heading));assert.ok([...main.querySelectorAll('table th')].every(th=>th.querySelector('button[data-sort]')));mobile_states.push({view,theme:doc.documentElement.dataset.theme,width:w.innerWidth,height:w.innerHeight,heading});}}
checks.push('eight views and sortable table headers at 375×812 in both themes');
failIndex=true;await w.MacroDeskVol.render(main,deps);assert.ok(main.textContent.includes('503'));failIndex=false;await click('[data-act="retry"]');checks.push('index outage retry and frozen publication recovery');dom.window.close();
if(site){const patched=await fs.readFile(path.join(site,'index.html'),'utf8');assert.match(patched,/data-tab="hybrid">Hybrid<\/button>\s*<button data-tab="vol"/);
 const gate=fixture(patched,'https://desk.test/?view=vol'),q=gate.window;const seen=[];q.HTMLCanvasElement.prototype.getContext=()=>({fillStyle:'#000'});q.supabase={createClient:()=>({rpc:async(name,args)=>{seen.push([name,args]);return {data:null,error:null};},auth:{onAuthStateChange(){},getSession:async()=>({data:{session:null}})}})};q.DASH_CONFIG={supabaseUrl:'https://example.test',supabaseKey:'test'};q.eval(await fs.readFile(path.join(site,'app.js'),'utf8'));
 await until(()=>!q.document.querySelector('#nameGate').hidden,'name gate');assert.ok(q.document.querySelector('#login').hidden);assert.equal(q.document.querySelector('.vd'),null);q.document.querySelector('#visitorName').value='Reader';q.document.querySelector('#nameForm').dispatchEvent(new q.Event('submit',{bubbles:true,cancelable:true}));await until(()=>q.document.querySelector('[data-table="snap"]'),'share route');assert.ok(q.document.querySelector('#modelSeg').hidden);assert.equal(q.document.querySelector('#view-scores').hidden,false);
 assert.deepEqual([...q.document.querySelectorAll('#mainTabs button:not([hidden])')].map(b=>b.dataset.tab),['vol']);assert.ok(seen.some(([k,v])=>k==='dash_country_visit'&&v.p_name.includes('Vol')));gate.window.close();checks.push('patched ?view=vol name gate, tagged visit and isolated shared view');}
assert.deepEqual(errors,[]);console.log(JSON.stringify({status:'PASS',engine:'jsdom',build_id:index.build_id,snapshot:index.as_of,console_errors:errors.length,assets:index.universe.length,checks,mobile_states}));
