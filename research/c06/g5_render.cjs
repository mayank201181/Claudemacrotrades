/* node research/c06/g5_render.cjs [path to pinned hybrid data] */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM} = require(require.resolve('jsdom', {paths:[path.resolve('tests')]}));

const seed = String(20261216);
const date = [seed.slice(0,4), seed.slice(4,6), seed.slice(6)].join('-');
const stamp = {as_of:date,build_id:'test'};
const asset = symbol=>({symbol,asset_class:'fx',last_date:date});
const a='AUDUSD', b='USDJPY';
const alert = {a,b,adir:'up',bdir:'down',signal:'joint_surge',signals:['joint_surge','extreme'],end:date,tenor:21};
const testData = {
  'hybrid.json':{...stamp,universe:[asset(a),asset(b)],settings:{},monitor_universe:[a],
    best_partners:[{anchor:a,anchor_direction:'up',partner:b,pair_end:date,stale:true}]},
  'evolving/attention/1Y.json':{...stamp,signals:alert.signals,labels:{extreme:'Extreme'},rows:[alert],totals:{unrelated:1}},
  'implied.json':{...stamp,usd_symbols:[a,b],coverage:{eligible_rows:1},eligible:[{...alert,status:'ok',implied_joint:.3,realised_full:.25}]},
};
const read = file=>process.argv[2] ? JSON.parse(fs.readFileSync(path.join(process.argv[2],file))) : testData[file];

async function render(tab, state, fetch) {
  const dom = new JSDOM('<main></main>', {runScripts:'outside-only'});
  const w=dom.window, main=w.document.querySelector('main');
  w.Response=Response; w.DecompressionStream=DecompressionStream;
  w.fetch=async url=>new Response(JSON.stringify(fetch(new URL(url).pathname.split('/'+tab+'-data/')[1])));
  w.eval(fs.readFileSync('site/'+tab+'.js','utf8'));
  await w[tab==='hybrid'?'MacroDeskHybrid':'MacroDeskVol'].render(main,{
    esc:String, active:()=>true, store:()=>JSON.stringify(state)
  });
  assert.equal(main.querySelector('.hy-error,.vd-error'),null);
  return {main,close:()=>w.close()};
}

async function hybrid() {
  const doc=read('evolving/attention/1Y.json');
  const rows=doc.rows.filter(r=>r.ac!=='vol'&&r.bc!=='vol');
  const opts={evMode:'attention',atList:'all'};
  const panel=await render('hybrid',opts,read);
  const liveDates=main=>{
    const records=main.querySelectorAll('tr[data-evrow]');
    assert.ok(records.length);
    for(const row of records) {
      const front=row.cells[1].querySelector('.hy-near-date .hy-date');
      assert.match(front.textContent,/^\d{4}-\d{2}-\d{2}$/);
      assert.equal(front.textContent,row.lastElementChild.querySelector('.hy-date').textContent);
    }
  };
  liveDates(panel.main);
  for(const key of doc.signals) {
    const option=panel.main.querySelector('[data-key="atSignal"] option[value="'+key+'"]');
    assert.ok(option.textContent.endsWith('('+rows.filter(r=>r.signals.includes(key)).length+')'));
  }
  panel.close();
  if(process.argv[2]) {
    const ranks=await render('hybrid',{evMode:'ranks'},read);
    liveDates(ranks.main);
    ranks.close();
  }
  const direction=await render('hybrid',{view:'directional'},read);
  const summaries=direction.main.querySelectorAll('.hy-list .hy-row > summary');
  assert.ok(summaries.length);
  for(const s of summaries) assert.match(s.textContent,/Pair through \d{4}-\d{2}-\d{2}/);
  if(!process.argv[2])assert.ok(summaries[0].querySelector('.hy-warn'));
  direction.close();
  const filtered=await render('hybrid',{...opts,atSignal:'extreme'},read);
  const matches=rows.filter(r=>r.signals.includes('extreme'));
  assert.equal(filtered.main.querySelectorAll('[data-evrow]').length,Math.min(50,matches.length));
  filtered.close();
  const forward=await render('hybrid',{view:'implied',imBasis:'forward'},read);
  const n=read('implied.json').eligible.filter(r=>Number.isFinite(r.forward_joint)&&!r.related).length;
  assert.ok(forward.main.querySelector('.hy-section-head').textContent.includes(n+' priced directional cells'));
  forward.close();
  console.log('Hybrid filter and coverage counts PASS', {rows:rows.length,extreme:matches.length,forward:n});
}

async function vol() {
  const prior=new Date(Date.parse(date)-86400000).toISOString().slice(0,10);
  const synthetic={
    'vol.json':{...stamp,universe:[asset(a)]},
    'snap/21.json':{...stamp,histories:['full'],fields:['range','rv'],
      rows:[{symbol:a,mark:'completed',values:[2,3],ranks:[[null,0]],counts:[[0,5]]}]},
    ['assets/'+a+'.json']:{...stamp,symbol:a,date,tenors:{21:{
      current:{end:date,range:null},hits:{basis:'FIXED',breakeven:2,sigma_move:2},
      evolving:{full:{range:{n:30,end:prior},touch_either:{n:30,end:prior}}}
    }}}
  };
  const test=async (sym,source,through)=>{
    const hits=await render('vol',{view:'outcomes',asset:sym},source);
    assert.ok(hits.main.textContent.includes('Fixed terminal threshold'));
    assert.ok(!hits.main.textContent.includes('Straddle breakeven'));
    assert.ok(hits.main.textContent.includes('extremes through '+through));
    hits.close();
    const chart=await render('vol',{view:'evolving',asset:sym,evUniverse:'asset'},source);
    assert.ok(chart.main.querySelector('.vd-note').textContent.includes('through '+through));
    chart.close();
  };
  await test(a,file=>synthetic[file],prior);
  const snapshot=await render('vol',{},file=>synthetic[file]);
  assert.equal(snapshot.main.textContent.match(/No eligible history/g)?.length,1);
  snapshot.close();
  if(process.argv[3]){
    const load=file=>JSON.parse(fs.readFileSync(path.join(process.argv[3],file)));
    const meta=load('vol.json').universe.find(r=>r.symbol==='BRENT_FUT');
    await test(meta.symbol,load,meta.range_last);
    const actual=await render('vol',{},load);
    assert.equal(actual.main.textContent.match(/No eligible history/g)?.length,15);
    actual.close();
  }
  console.log('Vol fixed thresholds and range dates PASS');
}

Promise.all([hybrid(),vol()]).catch(err=>{ console.error(err); process.exitCode=1; });
