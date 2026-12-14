// Generated observations and private response fixtures only. No provider calls.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');
const source = file => readFileSync(require.resolve('../site/' + file),'utf8');
const flush = () => new Promise(resolve => setImmediate(resolve));
const day = n => new Date(Date.UTC(2000,0,n)).toISOString().slice(0,10);
const sample = (status='pass',params={}) => ({
  status, n:3, worst:0, date:'', unit:'count', reason:'', failures:status==='fail'?1:0,
  confirmed:0, rolls:0, ...params,
});
const pass = Object.fromEntries(['integrity','calendar','coverage','gaps','jumps','secondary'].map(k=>[k,sample()]));
const audit = (checks=pass,extras={}) => ({checks,gaps:0,scope:'full',from:day(3),through:day(5),...extras});
const row = (id,accuracy) => ({
  id, name:id, aliases:id, asset_class:'Rates', sub_class:'Government curve',region:'Example',unit:'%',
  bar_type:'close',source:'Official',source_url:'https://example.org/official',
  second:'Alternate',checked:'Alternate',second_source_url:'https://example.org/second',
  first:day(3),last:day(5),rows:3,status:'ok',cadence:'daily',raw_lag:0,normal_lag:0,allowances:[],next:[],
  sha256:'a'.repeat(64),...(accuracy ? {accuracy} : {}),
});
function item(meta) {
  const d = Array.from({length:3},(_,i)=>day(i+3)), blank = d.map(()=>null);
  return {meta,data:{id:meta.id,d,o:blank,l:blank,h:blank,c:d.map((_,i)=>i+1),rolls:[]}};
}
async function setup(t,rows,report) {
  const dom = new JSDOM('<button data-tab="history">History</button><main></main>',{
    url:'https://example.test/',runScripts:'outside-only'});
  const w = dom.window;
  const $ = s=>w.document.querySelector(s);
  t.after(()=>w.close());
  w.matchMedia = () => ({matches:true});
  w.HTMLDialogElement.prototype.showModal = function(){this.open=true;};
  w.HTMLDialogElement.prototype.close = function(){this.open=false;};
  const requests=[];
  w.fetch = async url => {
    const id = new URL(url,w.location.href).searchParams.get('id');
    requests.push(id);
    return {ok:true,json:async()=>id ? item(rows.find(m=>m.id===id)).data :
      {version:1,asof:day(5),series:rows,accuracy_report:report}};
  };
  Object.assign(w,{TextEncoder,Blob,LightweightCharts:{}});
  for (const f of ['history.js','history-chart.js','history-curves.js','history-export.js']) w.eval(source(f));
  const session = async()=>({user:{id:'fixture'},access_token:'fixture'});
  const esc = v=>String(v ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;');
  await w.MacroDeskHistory.render($('main'),{esc,session,active:()=>true});
  const ids = () => Array.from(w.document.querySelectorAll('.hist-row [data-open]'),e=>e.dataset.open);
  function filter(status) {
    $('[data-status]').value=status;
    $('[data-status]').dispatchEvent(new w.Event('change',{bubbles:true}));
  }
  const open = async (id,chart=false) => {
    $('[data-'+(chart?'open':'table')+'="'+id+'"]').click();
    await flush();
  };
  return {w,$,requests,filter,open,ids};
}

test('Six passes, named sources, scope, confirmed moves and rolls are visible without a warning',async t=>{
  const ref={name:'Independent',url:'https://example.org/reference'};
  const clean=row('CLEAN',audit({...pass,jumps:sample('pass',{confirmed:2,rolls:1})},{reference:ref}));
  const {w,$,requests,open}=await setup(t,[clean]);
  assert.deepEqual(requests,[null]);
  await open(clean.id);
  assert.equal($('.hist-checks summary').textContent,'Checks: 6 of 6 passed');
  assert.equal($('.hist-banner'),null);
  assert.equal($('.hist-foot [data-accuracy]').textContent,'accuracy checks: 0 series flagged');
  const text=$('.hist-checks').textContent;
  assert.match(text,/Full history/);
  assert.match(text,/3 sessions.*2 confirmed moves.*1 roll/);
  for(const [k,url] of [['primary',clean.source_url],['second',clean.second_source_url],['accuracy',ref.url]]) {
    const a=$('.hist-caption [data-source='+k+']');
    assert.equal(a.href,url);
    assert.equal(a.target,'_blank');
    assert.match(a.rel,/noopener/);
  }
  const csv=await w.MacroDeskHistoryExport.csvFile(item(clean)).text();
  assert.ok(csv.includes(ref.url));
  assert.match(csv,/Checks: 6 of 6 passed/);
});

test('Accuracy failures go last under filters, count once and carry one dated warning through chart and both downloads',async t=>{
  const breach=sample('fail',{date:day(4),unit:'bp',worst:4.25,reason:'above_tolerance',failures:2});
  const bad=row('BAD',audit({integrity:sample(),benchmark_curve:breach,
    fx_triangle_close:sample('fail',{unit:'%',date:day(3),worst:0.75,reason:'outside_band'}),
    swap_spread:sample('skip',{reason:'no_matching_tenor',n:0})},{scope:'recent',gaps:1}));
  const clean=row('CURRENT',audit());
  const {w,$,filter,open,ids}=await setup(t,[bad,clean]);
  assert.deepEqual(ids(),['CURRENT','BAD']);
  assert.equal($('[data-open=BAD]').closest('.hist-row').dataset.muted,'true');
  assert.match($('.hist-foot [data-health]').textContent,/0 stale$/);
  assert.equal($('.hist-foot [data-accuracy]').textContent,'accuracy checks: 1 series flagged');
  assert.equal($('[data-tab=history]').textContent,'History');
  for(const status of ['failed','stale']) {filter(status); assert.deepEqual(ids(),[]);}
  for(const status of ['attention','accuracy']) {filter(status); assert.deepEqual(ids(),['BAD']);}
  const note=$('.hist-row .hist-banner').textContent;
  assert.match(note,/Checks: 1 of 3 passed · 1 skipped/);
  assert.match(note,/Benchmark versus curve failed.*4\.25 bp.*above tolerance/);
  assert.ok(note.includes(day(4)));
  assert.match(note,/FX closing triangle failed.*0\.75%.*outside band/);
  await open('BAD',true);
  assert.equal($('.hist-caption .hist-banner').textContent,note);
  assert.equal($('.history-chart .hist-banner').textContent,note);
  assert.match($('.hist-checks').textContent,/Recent sessions.*1 gap/);
  assert.match($('.hist-checks').textContent,/Swap spread skipped.*no matching tenor/);
  const {csvFile,workbook}=w.MacroDeskHistoryExport;
  assert.ok((await csvFile(item(bad)).text()).split('\r\n').find(s=>s.startsWith('"As of"')).includes(note));
  const xml=await workbook([item(bad),item(clean)]).text();
  assert.equal(xml.split(note).length,3); // series and aligned Closes sheet
  assert.equal(xml.split('Checks: 6 of 6 passed').length,3);
  w.MacroDeskHistoryChart.close();
});

test('Unresolved earlier breaches survive a skipped rerun without duplicate series or repeated breaches',async t=>{
  const fail=sample('fail',{date:day(1),unit:'pips',worst:9,reason:'wrong_sign'});
  const prior={fwd_sign:fail};
  const old=row('PRIOR',audit({fwd_sign:sample('skip',{n:0,reason:'no_overlap'})},{scope:'recent',prior}));
  const repeated=row('BOTH',audit({fwd_sign:fail},{prior}));
  const {w,$,open}=await setup(t,[old,repeated]);
  assert.match($('.hist-foot').textContent,/accuracy checks: 2 series flagged/);
  assert.equal($('[data-open=BOTH] .hist-banner').textContent.split('wrong sign').length,2);
  await open(old.id);
  const message=$('.hist-caption .hist-banner').textContent;
  assert.match(message,/none run.*1 skipped.*Earlier breach unresolved.*9 pips.*wrong sign/);
  assert.ok(message.includes(day(1)));
  assert.ok((await w.MacroDeskHistoryExport.csvFile(item(old)).text()).includes(message));
});

test('Skipped checks never imply a pass and legacy metadata does not invent a result',async t=>{
  const legacy=row('LEGACY');
  const first=await setup(t,[legacy]);
  await first.open(legacy.id);
  assert.equal(first.$('.hist-checks'),null);
  assert.equal(first.$('[data-accuracy]'),null);
  assert.equal(first.$('.hist-report'),null);
  assert.doesNotMatch(await first.w.MacroDeskHistoryExport.csvFile(item(legacy)).text(),/Checks:/);
  const skipped=row('SKIPPED',audit({publisher_sample:sample('skip',{n:0,reason:'publisher_unavailable'})},
    {reference:{name:'Invalid',url:'javascript:void(0)'}}));
  const {$,open}=await setup(t,[skipped]);
  await open(skipped.id);
  assert.match($('.hist-checks summary').textContent,/Checks: none run · 1 skipped/);
  assert.doesNotMatch($('.hist-checks').textContent,/passed/);
  assert.match($('.hist-checks').textContent,/publisher unavailable/);
  assert.equal($('.hist-caption [data-source=accuracy]'),null);
  assert.equal($('.hist-banner'),null);
});

test('A flagged tenor carries through its curve and derived spread without inflating the footer',async t=>{
  const bad=row('CRV_US_GOV_2Y',audit({curve_kink:sample('fail',{date:day(4),unit:'bp',worst:20})}));
  const live=row('CRV_US_GOV_10Y',audit());
  const {$,open}=await setup(t,[bad,live]);
  await open(bad.id);
  $('[data-curve]').click();
  await flush();
  assert.match($('.history-curves .hist-banner').textContent,/Curve kink failed/);
  assert.match($('[data-observed="0"]').textContent,/Curve kink failed/);
  $('[data-shape="2s10s"]').click();
  assert.match($('.hist-caption .hist-banner').textContent,/CRV_US_GOV_2Y.*Curve kink failed/);
  assert.match($('.hist-foot').textContent,/accuracy checks: 1 series flagged/);
});

test('Numeric units and failed or skipped FX, rates and volatility checks have readable explanations',async t=>{
  const issue=(reason,unit='bp')=>sample('fail',{reason,unit,date:day(3),worst:2});
  const cases={fx_inputs:issue('missing_leg','count'),rate_inputs:issue('leg_mismatch'),
    duplicate:issue('duplicate_rounding'),iv_band:issue('iv_range','vol_pt'),
    iv_triangle:issue('iv_inconsistent','rho'),fx_triangle_close:issue('g10_spread'),
    fx_triangle_open:issue('ndf_spread'),fx_computed:issue('other_spread')};
  const {$,open}=await setup(t,[row('DETAIL',audit(cases))]);
  await open('DETAIL');
  const text=$('.hist-checks').textContent;
  assert.doesNotMatch(text,/_/);
  for (const phrase of ['required leg unavailable','value differs from its legs','beyond rounding',
    '2 vol points','implied correlation outside','G10 spread','NDF spread','FX spread']) assert.ok(text.includes(phrase));
  assert.equal($('.hist-foot [data-accuracy]').textContent,'accuracy checks: 1 series flagged');
});

for (const span of ['full','append']) {
  test('Private '+span+' report opens on demand, shows both windows and makes no new requests',async t=>{
    const fx=Array.from({length:12},(_,i)=>({
      pair:'ABCCDE',date:day(i+1),bp:i*(i%2?-1:1),reason:i%2?'ndf_spread':'other_spread',
    }));
    const report={window:span,counts:{secondary:{covered:3,pass:2,fail:1,skip:4,sessions:17}},
      recent:{fx_triangle_close:{covered:2,pass:2,sessions:6},fwd_term:{skip:3}},
      fx,recent_fx:[{pair:'DEFFED',date:day(1),bp:1.5,reason:'g10_spread'}]};
    const {$,w,requests}=await setup(t,[row('A',audit())],report);
    const panel=$('.hist-foot details.hist-report');
    assert.ok(panel);
    assert.equal(panel.open,false);
    assert.equal(panel.querySelector('table'),null);
    panel.open=true;
    panel.dispatchEvent(new w.Event('toggle'));
    const picker=$('[aria-label="Accuracy window"]');
    assert.equal(picker.options[0].textContent,span==='full'?'Full history':'Append window');
    assert.equal(picker.options[1].textContent,'Last 20 sessions');
    const numbers = i => Array.from($('[data-coverage] tbody').rows[i].cells).slice(1).map(c=>c.textContent);
    assert.deepEqual(numbers(0),['3','2','1','4']);
    assert.equal($('[data-coverage] small').textContent,'17 sessions');
    const top = $('[data-fx-gaps] tbody');
    assert.equal(top.rows.length,10);
    assert.equal(top.rows[0].cells[1].textContent,day(12));
    assert.equal(top.rows[0].cells[2].textContent,'-11');
    assert.equal(top.rows[9].cells[2].textContent,'2');
    assert.match(top.textContent,/NDF.*Other FX/s);
    assert.match(panel.textContent,/possible explanations are unconfirmed/i);
    picker.value='recent';
    picker.dispatchEvent(new w.Event('change',{bubbles:true}));
    assert.deepEqual(numbers(0),['2','2','0','0']);
    assert.deepEqual(numbers(1),['0','0','0','3']);
    assert.equal($('[data-fx-gaps] tbody').rows.length,1);
    assert.match($('[data-fx-gaps] tbody').textContent,/DEFFED.*G10/s);
    assert.equal($('[data-tab=history]').textContent,'History');
    assert.deepEqual(requests,[null]);
  });
}


test('Identifies the suspect leg and labels an eligible supplemental source',async t=>{
  const m=row('CROSS',audit({...pass,fx_triangle_close:sample('fail',{
    reason:'base_leg_gap',unit:'bp',date:day(3),worst:20})},
    {reference:{name:'Independent',url:'https://example.org/reference'}}));
  m.checked=m.second='';
  const {$,open}=await setup(t,[m]);
  await open('CROSS');
  assert.match($('.hist-banner').textContent,/base currency’s USD leg/);
  assert.match($('.hist-caption [data-source=accuracy]').textContent,/checked vs Independent/);
  assert.doesNotMatch($('.hist-caption').textContent,/unchecked/);
});


test('Last full report remains accessible after daily refresh',async t=>{
  const report={window:'append',counts:{},recent:{},fx:[],recent_fx:[],
    baseline:{asof:day(2),counts:{jumps:{covered:1,fail:1,sessions:10}},fx:[]}};
  const {$,requests}=await setup(t,[row('REPORT',audit())],report);
  const panel=$('.hist-report');
  panel.open=true;
  panel.ontoggle();
  const picker=$('[aria-label="Accuracy window"]');
  assert.match(picker.options[2].textContent,/Last full history/);
  picker.value='baseline';
  picker.onchange();
  assert.match($('[data-coverage]').textContent,/Unusual moves/);
  assert.deepEqual(requests,[null]);
});

test('FX CSV has both cut distributions for every pair and needs only the signed-in index', async t=>{
  const close={n:19,carry:1,median:1,p90:2,max:7,before:2,flagged:1,confirmed:1,extension:2.1234,cause:'review_gap'};
  const open={n:0,carry:0,median:null,p90:null,max:null,before:0,flagged:0,confirmed:0,extension:0,cause:'no_overlap'};
  const fx_review=Array.from({length:67},(_,i)=>{
    const code=String.fromCharCode(65+Math.floor(i/26),65+i%26,65);
    return {pair:code+'BBB',left:code+'USD',right:'USDBBB',base:5,basis:'bid',open,close};
  });
  const report={window:'append',counts:{},recent:{},fx:[],recent_fx:[],fx_review};
  const ids=new Set(fx_review.flatMap(r=>[r.pair,r.left,r.right]));
  const {$,w,requests}=await setup(t,[...ids].map(id=>({...row(id,audit()),asset_class:'FX',unit:'price'})),report);
  let file, filename;
  w.URL.createObjectURL=blob=>{file=blob; return 'blob:local';};
  w.HTMLAnchorElement.prototype.click=function(){filename=this.download;};
  const panel=$('.hist-foot details.hist-report');
  assert.equal($('[data-fx-review]'),null);
  panel.open=true;
  panel.dispatchEvent(new w.Event('toggle'));
  assert.match($('[data-fx-review]').textContent,/67 pairs/);
  assert.match(panel.textContent,/latest 20 expected sessions/);
  assert.match(panel.textContent,/3 bp at close or 5 bp at open/);
  const picker=panel.querySelector('select');
  picker.value='recent';
  picker.dispatchEvent(new w.Event('change'));
  $('[data-fx-review]').click();
  assert.equal(filename,'History_FX_gaps_20_sessions_'+day(5)+'.csv');
  const csv=await file.text();
  const lines=csv.split('\r\n');
  assert.equal(lines.length,1+67*2);
  assert.match(lines[0],/Median abs gap.*P90 abs gap.*Max abs gap/);
  assert.match(lines[1],/"AAABBB","AAAUSD","USDBBB","Dukascopy bid","close","17:00",19,1,1,2,7,5,2,1,2.1234,1,"review_gap"/);
  assert.match(lines[2],/"open","Previous day 17:00",0,0,,,,5,0,0,0,0,"no_overlap"/);
  assert.equal($('[data-tab=history]').textContent,'History');
  assert.deepEqual(requests,[null]);
});

const finding=(check,verdict,reason,...dates)=>({check,verdict,reason,dates:dates.map(day)});
function reviewed(id,groups,extra={}) {
  const checks={};
  for(const g of groups) {
    const isFixed=g.verdict==='FIXED';
    if (!checks[g.check] || !isFixed)
      checks[g.check]=isFixed ? sample() : sample('fail',{date:g.dates[0],reason:'close_mismatch'});
  }
  return {...row(id,audit(checks,{verdicts:{since:day(3),groups}})),...extra};
}
const reviewReport={window:'append',counts:{},recent:{},fx:[],recent_fx:[]};
const countsFor=($,side)=>Array.from($(`[data-accuracy] [data-side="${side}"]`).cells).slice(1).map(c=>Number(c.textContent));

test('Only unresolved findings defer a ticker. Recent and older filters, alerts and exports agree',async t=>{
  const current=reviewed('CLEAR',[finding('secondary','EXPLAINED','fx_roll',3)],{status:'mismatch'});
  const fixed=reviewed('REPAIRED',[finding('integrity','FIXED','verified_repair',1)]);
  const old=reviewed('OLD',[finding('jumps','UNRESOLVED','unconfirmed_move',1,2)]);
  const both=reviewed('BOTH',[
    finding('secondary','EXPLAINED','fx_roll',2),
    finding('secondary','UNRESOLVED','fx_stale_primary',3,4),
    finding('fx_triangle_close','UNRESOLVED','fx_direct',1),
  ]);
  const late=reviewed('LATE',[finding('secondary','EXPLAINED','fx_roll',1)],{raw_lag:1});
  const {$,w,filter,open,ids}=await setup(t,[old,both,current,fixed,late],reviewReport);
  assert.deepEqual(ids(),['CLEAR','REPAIRED','BOTH','OLD','LATE']);
  assert.equal($('[data-open=CLEAR] .hist-banner'),null);
  assert.equal($('[data-open=REPAIRED] .hist-banner'),null);
  assert.doesNotMatch($('[data-open=CLEAR]').textContent,/mismatch/i);
  assert.match($('[data-open=LATE] .hist-banner').textContent,/stale/);
  assert.deepEqual(countsFor($,'close'),[1,2]);
  assert.deepEqual(countsFor($,'range'),[0,0]);
  assert.doesNotMatch($('[data-accuracy]').textContent,/explained|fixed/i);
  assert.equal($('[data-tab=history]').outerHTML,'<button data-tab="history">History</button>');
  filter('attention'); assert.deepEqual(ids(),['BOTH','OLD','LATE']);
  filter('accuracy'); assert.deepEqual(ids(),['BOTH','OLD']);
  filter('accuracy_older'); assert.deepEqual(ids(),['OLD','BOTH']);
  assert.match($('.hist-divider').textContent,/older history/);
  filter('accuracy_recent'); assert.deepEqual(ids(),['BOTH']);
  const banner=$('.hist-row .hist-banner').textContent;
  assert.match(banner,/Unresolved.*Last 20 sessions.*Second source comparison.*Older history.*FX closing triangle/);
  assert.ok(banner.includes(day(4)) && banner.includes(day(1)));
  assert.ok(!banner.includes(day(2)));
  await open(both.id,true);
  assert.equal($('.hist-caption .hist-banner').textContent,banner);
  assert.equal($('.history-chart .hist-banner').textContent,banner);
  assert.match($('.hist-checks').textContent,/EXPLAINED.*Second source comparison.*New York roll/);
  assert.match($('.hist-checks').textContent,/UNRESOLVED.*primary FX quote may be stale/);
  const {csvFile,workbook}=w.MacroDeskHistoryExport;
  assert.ok((await csvFile(item(both)).text()).includes(banner));
  assert.ok((await workbook([item(both)]).text()).includes(banner));
  w.MacroDeskHistoryChart.close();
});

test('Private verdict report counts distinct series by severity and downloads only the unresolved dates',async t=>{
  const both=reviewed('SEVERAL',[
    finding('secondary','UNRESOLVED','fx_stale_primary',1,3,4),
    finding('secondary','FIXED','verified_restore',2),
    finding('secondary','EXPLAINED','fx_roll',5),
    finding('jumps','UNRESOLVED','unconfirmed_move',1),
  ]);
  const resolved=reviewed('TWO',[
    finding('secondary','EXPLAINED','fx_roll',2,3,4),
    finding('secondary','FIXED','verified_restore',1),
  ]);
  const fixed=reviewed('FIXED',[finding('secondary','FIXED','verified_restore',3)]);
  const {$,w,requests}=await setup(t,[both,resolved,fixed],reviewReport);
  let file, filename;
  w.URL.createObjectURL=blob=>{file=blob;return 'blob:local';};
  w.HTMLAnchorElement.prototype.click=function(){filename=this.download;};
  const panel=$('.hist-report');
  assert.equal($('[data-verdicts]'),null);
  panel.open=true;
  panel.ontoggle();
  const picker=$('[aria-label="Verdict window"]');
  const numbers=()=>{
    const row=Array.from($('[data-verdicts] tbody').rows).find(r=>r.textContent.includes('Second source'));
    return Array.from(row.cells).slice(1).map(c=>c.textContent);
  };
  assert.deepEqual(numbers(),['1','1','1']);
  const ev=$('.hist-evidence');
  ev.open=true; ev.ontoggle();
  assert.match($('[data-evidence]').textContent,/SEVERAL.*Official.*Alternate.*UNRESOLVED/s);
  picker.value='older'; picker.onchange();
  assert.deepEqual(numbers(),['0','1','1']);
  picker.value='full'; picker.onchange();
  assert.deepEqual(numbers(),['0','2','1']);
  $('[data-unresolved]').click();
  assert.equal(filename,'History_unresolved_'+day(5)+'.csv');
  const lines=(await file.text()).split('\r\n');
  assert.equal(lines[0],'"id","check","date"');
  assert.deepEqual(lines.slice(1),[
    ...[1,3,4].map(n=>'"SEVERAL","secondary","'+day(n)+'"'),
    '"SEVERAL","jumps","'+day(1)+'"'].sort());
  assert.deepEqual(requests,[null]);
});

test('Review with an unknown session boundary does not fabricate a recent finding',async t=>{
  const missing=reviewed('UNKNOWN',[finding('coverage','UNRESOLVED','evidence_missing',1)]);
  missing.accuracy.verdicts.since='';
  const {$,open}=await setup(t,[missing],reviewReport);
  assert.deepEqual(countsFor($,'close'),[0,1]);
  await open(missing.id);
  assert.match($('.hist-checks').textContent,/Session boundary unavailable/);
});

test('The field tested determines the side, including roll-only gaps, mixed tickers and overlapping windows',async t=>{
  const mixed=reviewed('MIXED',[
    finding('fx_triangle_close','UNRESOLVED','fx_roll_only',2,3,4),
    finding('fx_triangle_open','UNRESOLVED','fx_direct',3),
    finding('secondary','UNRESOLVED','fx_primary',3),
    finding('jumps','UNRESOLVED','unconfirmed_move',3,4),
    finding('jumps','EXPLAINED','related_move',5),
    finding('intraday_range','UNRESOLVED','extreme_range',1),
  ]);
  const close=reviewed('CLOSE',[
    finding('secondary','UNRESOLVED','fx_roll_only',3),
    finding('fx_triangle_close','UNRESOLVED','fx_direct',5),
    finding('intraday_range','EXPLAINED','checked_range',4),
    finding('integrity','FIXED','verified_repair',5),
  ]);
  const range=reviewed('RANGE',[
    finding('intraday_range','UNRESOLVED','extreme_range',4),
    finding('fx_triangle_open','UNRESOLVED','fx_roll_only',1,3),
    finding('jumps','EXPLAINED','official_move',3),
  ]);
  const {$,w,filter,ids,requests}=await setup(t,[mixed,close,range],reviewReport);
  assert.deepEqual(countsFor($,'close'),[2,1]);
  assert.deepEqual(countsFor($,'range'),[2,2]);
  assert.deepEqual(countsFor($,'both'),[1,1]);
  filter('accuracy_recent_close'); assert.deepEqual(ids(),['MIXED','CLOSE']);
  filter('accuracy_recent_range'); assert.deepEqual(ids(),['MIXED','RANGE']);
  filter('accuracy_older_close'); assert.deepEqual(ids(),['MIXED']);
  assert.match($('.hist-divider').textContent,/older history/);
  filter('accuracy_older_range'); assert.deepEqual(ids(),['MIXED','RANGE']);
  filter('attention'); assert.deepEqual(ids(),['MIXED','CLOSE','RANGE']);
  let file,filename;
  w.URL.createObjectURL=blob=>{file=blob;return 'blob:local';};
  w.HTMLAnchorElement.prototype.click=function(){filename=this.download;};
  const panel=$('.hist-report');
  panel.open=true;
  panel.ontoggle();
  assert.match($('[data-jump-review]').textContent,/2 confirmed moves in 2 series · 2 unresolved moves in 1 series/);
  async function csv(subset,period) {
    const picker=$('[aria-label="Verdict window"]');
    picker.value=period; picker.onchange();
    $('[aria-label="Finding dates"]').value=subset;
    $('[data-period-csv]').click();
    const scope=subset==='confirmed'?'confirmed_jumps':'unresolved_'+subset;
    assert.equal(filename,`History_${scope}_${period}_${day(5)}.csv`);
    const [header,...lines]=(await file.text()).split('\r\n');
    assert.equal(header,'"id","check","date"');
    return lines;
  }
  const line=(id,check,n)=>`"${id}","${check}","${day(n)}"`;
  const primary=[line('CLOSE','fx_triangle_close',5),line('MIXED','secondary',3)];
  const jumps=[3,4].map(n=>line('MIXED','jumps',n));
  const recent=[...primary,...jumps,line('CLOSE','secondary',3),
    ...[3,4].map(n=>line('MIXED','fx_triangle_close',n))];
  const older=[line('MIXED','fx_triangle_close',2)];
  assert.deepEqual(await csv('primary','recent'),primary);
  assert.deepEqual(await csv('jumps','recent'),jumps);
  assert.deepEqual(await csv('confirmed','recent'),[line('MIXED','jumps',5),line('RANGE','jumps',3)]);
  assert.deepEqual(await csv('close','recent'),recent.sort());
  assert.deepEqual(await csv('close','older'),older);
  assert.deepEqual(await csv('close','full'),[...recent,...older].sort());
  assert.deepEqual(await csv('range','older'),[line('MIXED','intraday_range',1),line('RANGE','fx_triangle_open',1)]);
  assert.match($('[data-jump-review]').textContent,/0 confirmed moves in 0 series · 0 unresolved moves in 0 series/);
  assert.deepEqual(requests,[null]);
});


test('Forward timing and print evidence describes the inversion without clearing it',async t=>{
  const reasons=['fwd_opposite','fwd_printed','fwd_divergent','fwd_async','fwd_bucket'];
  const fwd=reviewed('POINTS',reasons.map((why,i)=>finding('fwd_term','UNRESOLVED',why,i+1)));
  const {$,requests}=await setup(t,[fwd],reviewReport);
  assert.deepEqual(countsFor($,'close'),[1,1]);
  assert.match($('[data-open=POINTS] .hist-banner').textContent,/Forward term structure/);
  const panel=$('.hist-report');
  panel.open=true; panel.ontoggle();
  const picker=$('[aria-label="Verdict window"]');
  picker.value='full'; picker.onchange();
  const evidence=$('.hist-evidence');
  evidence.open=true; evidence.ontoggle();
  const text=$('[data-evidence]').textContent;
  assert.equal(text.match(/UNRESOLVED/g).length,reasons.length);
  for (const phrase of ['signs differ','also show an inversion','disagree','hourly spot fixes','expiries vary'])
    assert.ok(text.includes(phrase));
  assert.deepEqual(requests,[null]);
});

test('Reviewed checks preserve pass and skip counts without an alarm',async t=>{
  const clear=row('CLEAN',audit({...pass,fx_inputs:sample('skip',{n:0})},
    {verdicts:{since:day(3),groups:[]}}));
  const {$,open,filter,ids}=await setup(t,[clear],reviewReport);
  await open(clear.id);
  assert.equal($('.hist-checks summary').textContent,'Checks: 6 of 6 passed · 1 skipped');
  assert.equal($('.hist-banner'),null);
  assert.equal($('[data-accuracy].warn'),null);
  filter('attention'); assert.deepEqual(ids(),[]);
});
