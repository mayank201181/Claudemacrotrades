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
const lag=await fs.readFile(path.join(root,'site','lag.js'),'utf8');
const errors=[], loads=[], checks=[],mobile_states=[];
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
    assert.match(rel,/^(?:hybrid|evolving|implied|implied\/rank_[1-9]\d*|(?:anchors|implied|evolving)\/[A-Za-z0-9_.^-]+_(?:up|down)|(?:pairs|evolving\/charts)\/[A-Za-z0-9_.^-]+__[A-Za-z0-9_.^-]+|evolving\/ranks\/(?:21|63|126)_(?:2Y|1Y|6M|3M)_(?:lift|conditional|excess|joint)|evolving\/attention\/(?:2Y|1Y|6M|3M))\.json$/);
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
  w.eval(lag); w.eval(source);
  return dom;
}
async function until(test,msg) {
  for(let i=0;i<1500;i++){if(test())return;await new Promise(resolve=>setTimeout(resolve,5));}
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
const excluded=(a,b)=>(data.related?.pairs?.[[a,b].sort().join('__')]||[]).length>0;
function checkbox(v){const t=doc.querySelector('[data-key="related"]');t.checked=v;t.dispatchEvent(new w.Event('change',{bubbles:true}));}
await w.MacroDeskHybrid.render(el,deps);
assert.equal(doc.querySelector('button[data-view][aria-pressed="true"]').dataset.view,'evolving');
assert.equal(doc.querySelector('[data-key="evTenor"]').value,'21');assert.equal(doc.querySelector('[data-key="evSpan"]').value,'1Y');
assert.ok(el.textContent.includes('Strengthening')&&el.textContent.includes('Breaking down'));
assert.ok(!loads.some(x=>x.startsWith('evolving/charts/')));check('Evolving default, both global lists, lazy charts');
const evfile=JSON.parse(await fs.readFile(path.join(dataRoot,'evolving.json'),'utf8'));
const g=evfile.strengthening[0]||evfile.breaking_down[0];
if(g){
 const tapped=[...doc.querySelectorAll('[data-evrow]')].find(x=>x.dataset.evrow===g.a+'|'+g.adir+'|'+g.b);assert.ok(tapped);
 assert.ok(!excluded(g.a,g.b));tapped.open=true;
 await until(()=>tapped.querySelectorAll('svg[role="img"]').length===3,'rolling chart');
 assert.ok(tapped.textContent.includes('Monthly chart values')&&tapped.textContent.includes('Entry cohort'));
 assert.ok(tapped.textContent.includes('Daily ρ')&&tapped.textContent.includes('n_eff'));
 check('real aggregate monthly joint, conditional, correlation charts and cohort table');
}
select('evMetric','joint');await until(()=>el.textContent.includes('Change in joint hit rate'),'joint evolution');check('joint ranking');
select('evMetric','excess');await until(()=>el.textContent.includes('Change in excess joint'),'excess evolution');
assert.ok(el.textContent.includes(' pp'));check('excess joint ranking');
select('evMetric','conditional');await until(()=>el.textContent.includes('Change in conditional hit rate'),'conditional evolution');
const rankedIds=()=>[...doc.querySelectorAll('[data-evrow]')].map(x=>x.dataset.evrow.split('|'));
assert.ok(rankedIds().every(([a,,b])=>!excluded(a,b)));
checkbox(true);await until(()=>el.textContent.includes('Change in conditional hit rate'),'related evolution');
checkbox(false);await until(()=>el.textContent.includes('Change in conditional hit rate'),'reset related evolution');
check('switch Evolving rank metric and include/exclude related');
select('evScope','anchor');await until(()=>el.textContent.includes('All available candidates'),'anchor drill-down');
select('evTenor',63);await until(()=>el.textContent.includes('All available candidates'),'3M anchor');
assert.deepEqual([...doc.querySelector('[data-key="evSpan"]').options].map(o=>o.value),['2Y','1Y']);
select('evTenor',21);await until(()=>el.textContent.includes('All available candidates'),'1M anchor');
select('evSpan','3M');await until(()=>el.textContent.includes('All available candidates'),'3M entry window');
assert.ok(el.textContent.includes('3M minus full'));check('one-anchor drill-down and supported entry-span controls');
select('evSpan','1Y');await until(()=>el.textContent.includes('All available candidates'),'reset entry window');
select('evScope','global');await until(()=>el.textContent.includes('Change in conditional hit rate'),'reset scope');
click('[data-view="implied"]');await until(()=>doc.querySelector('[data-key="imBasis"]'),'option summary');
assert.equal(doc.querySelector('[data-key="imBasis"]').value,'spot');
const optionDoc=JSON.parse(await fs.readFile(path.join(dataRoot,'implied.json'),'utf8'));
const allQuotes=[...(optionDoc.eligible||[])];
for(const name of optionDoc.eligible_pages||[]){const page=JSON.parse(await fs.readFile(path.join(dataRoot,name),'utf8'));allQuotes.push(...page.rows);}
const ids=r=>[r.a,r.adir,r.b,r.tenor].join('|');
function comparePremium(order){
 const eligible=allQuotes.filter(r=>r.status==='ok'&&!excluded(r.a,r.b)&&Number.isFinite(r.gap_full));
 if(!eligible.length){assert.ok(el.textContent.includes('No current priced gaps'));return;}
 const expected=(order==='high'?Math.max:Math.min)(...eligible.map(r=>r.implied_joint-r.realised_full));
 const id=doc.querySelector('[data-imrow]').dataset.imrow,actual=eligible.find(r=>ids(r)===id);
 assert.ok(actual);assert.ok(Math.abs(actual.implied_joint-actual.realised_full-expected)<1e-12);
 const vals=[...doc.querySelector('[data-imrow] summary dl').querySelectorAll('dd')].map(d=>d.textContent);
 assert.equal(vals[0],expectedRate(actual.implied_joint,1));assert.equal(vals[1],expectedRate(actual.realised_full,1));
 assert.ok(doc.querySelector('[data-imrow] summary').textContent.includes(actual.realised_end||'unavailable'));
}
comparePremium('high');select('imOrder','low');await until(()=>doc.querySelector('[data-key="imBasis"]'),'discount ranking');comparePremium('low');
select('imBasis','manual');await until(()=>el.textContent.includes('Hypothetical F/S scenario'),'manual scenario');
const scenarios=doc.querySelectorAll('[data-imrow]');
if(scenarios.length){
 const first=scenarios[0],original=allQuotes.find(r=>ids(r)===first.dataset.imrow);
 first.open=true;first.querySelector('[data-action="scenario"]').click();assert.ok(first.querySelector('output').textContent.includes('positive finite'));
 const fs=[...first.querySelectorAll('[data-forward]')];for(const input of fs)input.value='1';
 first.querySelector('[data-action="scenario"]').click();assert.ok(first.querySelector('output').textContent.includes('Hypothetical joint HR '+expectedRate(original.implied_joint,1)));
 const v=first.querySelector('output').textContent;fs[0].value=original.adir==='up'?'1.05':'0.95';first.querySelector('[data-action="scenario"]').click();assert.notEqual(first.querySelector('output').textContent,v);
}check('manual F/S scenario matches observed spot-model probability at F/S=1 and responds to drift');
select('imBasis','forward');await until(()=>el.textContent.includes('matched F/S ratios'),'forward basis');
select('imShow','anchor');
await until(()=>el.textContent.includes('Implied minus realised joint HR'),'option coverage');
assert.ok(!doc.querySelector('[data-action="retry"]'));
check('implied signed rank, honest quote coverage and observed-forward toggle');
mismatchOnce=true;click('[data-view="co"]');
await until(()=>doc.querySelector('[data-candidate]'),'scanner default');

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
const expected=rows.filter(r=>r.n>=50&&r.ti===ti&&r.ki===header.thresholds.indexOf(5)&&r.hi===hi&&!excluded(header.anchor,header.candidates[r.ci])&&r.j/r.n>=.03&&r.neffJ>=8&&r.a>0&&r.c>0)
  .sort((a,b)=>b.j*b.n/(b.a*b.c)-a.j*a.n/(a.a*a.c)||header.candidates[a.ci].localeCompare(header.candidates[b.ci]));
assert.ok(expected.length);
assert.equal(doc.querySelector('[data-candidate]').dataset.candidate,header.candidates[expected[0].ci]);
assert.ok(el.textContent.includes('Windows / n_eff'));assert.ok(el.textContent.includes('95% CI'));
for(const r of doc.querySelectorAll('[data-candidate] summary')){
 for(const label of ['P(anchor)','P(partner)','Joint','Independent','Lift','Conditional','Windows / n_eff'])assert.ok(r.textContent.includes(label));
}check('lift rank, eligibility floors, exclusions and all base rates');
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
assert.ok(el.textContent.includes('HAC effective n'));assert.equal(ciText(),shownInterval(expected[0].jlo,expected[0].jhi));check('Wilson and block intervals match expected bounds');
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
const sourceRows=Array.from(doc.querySelectorAll('.hy-sources tbody tr'));
for(const meta of data.universe){
  const row=sourceRows.find(r=>r.cells[0].textContent===meta.symbol);
  assert.ok(row,'source row '+meta.symbol);
  const sources=meta.bridge_sources||{};
  const source = meta.fx_history==='ny17-v1' ? meta.fx_coverage.latest_source || undefined : sources['bridge-yahoo']?.includes(meta.last_date)?'bridge-yahoo'
    : (sources['bridge-dukascopy']?.includes(meta.last_date)||meta.bridge_dates?.includes(meta.last_date))?'bridge-dukascopy':undefined;
  assert.equal(row.cells[2].querySelector('.md-fixing-note')?.dataset.source,source);
}
const fixingDay='2026-01-05', oldFix={bridge_dates:[fixingDay]};
const yahooFix={bridge_sources:{'bridge-yahoo':[fixingDay]}};
assert.equal(w.MacroDeskBridgeLabel('2026-01-06',oldFix,yahooFix),'');
assert.equal(w.MacroDeskBridgeLabel(fixingDay,{}),'');
assert.match(w.MacroDeskBridgeLabel(fixingDay,oldFix),/Dukascopy bid\/ask opening midpoint/);
assert.match(w.MacroDeskBridgeLabel(fixingDay,oldFix,yahooFix),/data-source="bridge-yahoo"/);
check('bridge label matches source dates and clears on replacement');
const closeMeta={fx_history:'ny17-v1',fx_coverage:{first_date:'2000-01-03',last_date:'2000-01-12',latest_source:'ny17-yahoo',h10_ranges:[['2000-01-07','2000-01-10']],rows:8,ny17_rows:6,ny17_pct:75,h10_rows:2}};
assert.match(w.MacroDeskFxCloseLabel('2000-01-10',closeMeta),/data-source="h10-noon"/);
assert.equal(w.MacroDeskFxCloseLabel('2000-01-08',closeMeta),'');
assert.equal(w.MacroDeskFxCloseLabel('2000-01-06',closeMeta),'');
assert.match(w.MacroDeskFxCloseLabel('2000-01-12',closeMeta),/17:00 NY · Yahoo/);
assert.match(w.MacroDeskFxCoverage(closeMeta),/75% at 17:00 NY · 2 H.10 noon fills \/ 8 observations/);
check('NY close, Yahoo-hourly provenance and dated H.10 exception intervals');
for(const s of data.universe.filter(x=>x.last_date&&x.first_date).slice(0,3)){assert.ok(el.textContent.includes(s.last_date));assert.ok(el.textContent.includes('From '+s.first_date));}
for(const s of data.universe.filter(x=>!x.stale&&x.error).slice(0,2))assert.ok(el.textContent.includes('History check · '+s.error));check('method and dated source coverage');
assert.ok(el.textContent.includes('Related pairs'));for(const code of Object.keys(data.related.reasons))assert.ok(el.textContent.includes(code));
for(const theme of ['light','dark']){
  doc.documentElement.dataset.theme=theme;Object.defineProperty(w,'innerWidth',{configurable:true,value:375});
  for(const [view,marker] of [['evolving','Strengthening'],['co','Joint hit rates'],['cond','Conditional hit rates'],['directional','Pattern lookup'],['implied','Implied minus realised joint HR'],['method','Method & coverage']]){
    click('[data-view="'+view+'"]');await until(()=>el.textContent.includes(marker),theme+' '+view);
    mobile_states.push({view,theme:doc.documentElement.dataset.theme,width:w.innerWidth,heading:marker});
  }
}check('all six views in both themes with 375px jsdom viewport');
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
  await until(()=>gate.window.document.querySelector('.hy-body')?.textContent.includes('Strengthening'),'public share boot');
  for(const id of ['login','nameGate','codeGate','modelSeg','signout'])assert.equal(gw.document.getElementById(id).hidden,true,id);
  assert.equal(gw.document.getElementById('view-scores').hidden,false);
  assert.deepEqual([...gw.document.querySelectorAll('#mainTabs button:not([hidden])')].map(x=>x.dataset.tab),['hybrid']);
  assert.deepEqual(errors,[]);gate.window.close();check('pinned-site share view (name gate as Countries) and isolated navigation');
}
if(process.env.A44_UI_AUDIT){
  const exports={};
  const anchors=[['USDCNH','up'],['USDCNH','down'],['USDINR','up'],['USDKRW','up'],['AUDUSD','down'],['USDJPY','down'],['EURUSD','up'],['XAUUSD','up']];
  for(const [anchor,direction] of anchors){
    const audit=fixture('<main></main>'),win=audit.window,container=win.document.querySelector('main');
    const prefs={view:'co',anchor,direction,tenor:'63',strike:'5',target:'match',rank:'joint',related:'hide'};
    win.localStorage.setItem('hybrid.filters.v2',JSON.stringify(prefs));
    await win.MacroDeskHybrid.render(container,{...deps,store:(k,v)=>v===undefined?win.localStorage.getItem(k):win.localStorage.setItem(k,v)});
    function send(key,value){const el=container.querySelector('[data-key="'+key+'"]');assert.ok(el,key);if(el.type==='checkbox')el.checked=value;else el.value=value;el.dispatchEvent(new win.Event('change',{bubbles:true}));}
    function all(){let next;while((next=container.querySelector('[data-action="more"]')))next.click();return [...container.querySelectorAll('[data-candidate]')].map(x=>x.dataset.candidate);}
    for(const [view,rank] of [['co','joint'],['cond','conditional']]){
      container.querySelector('[data-view="'+view+'"]').click();send('rank',rank);send('related',false);
      const visible=all();assert.ok(visible.every(b=>!excluded(anchor,b)));
      send('related',true);const shown_related=all();assert.ok(visible.every(b=>shown_related.includes(b)));
      exports[anchor+'_'+direction+'_'+view]={visible,shown_related,counts:{hidden:visible.length,shown:shown_related.length}};
    }
    win.close();
  }
  await fs.writeFile(process.env.A44_UI_AUDIT,JSON.stringify(exports));
  check('actual displayed scanner partner sets, eight anchor directions, both rankings, both related settings');
}
console.log(JSON.stringify({status:'PASS',checks,console_errors:errors.length,mobile_states,snapshot:data.as_of,build_id:data.build_id,assets:data.universe.length}));
