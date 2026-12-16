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
  'hybrid.json':{...stamp,universe:[asset(a),asset(b)]},
  'evolving/attention/1Y.json':{...stamp,signals:alert.signals,labels:{extreme:'Extreme'},rows:[alert],totals:{unrelated:1}},
  'implied.json':{...stamp,usd_symbols:[a,b],coverage:{eligible_rows:1},eligible:[{...alert,status:'ok',implied_joint:.3,realised_full:.25}]},
};
const read = file=>process.argv[2] ? JSON.parse(fs.readFileSync(path.join(process.argv[2],file))) : testData[file];

async function render(tab, state, fetch) {
  const dom = new JSDOM('<main></main>', {runScripts:'outside-only'});
  const w=dom.window, main=w.document.querySelector('main');
  w.Response=Response;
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
  for(const key of doc.signals) {
    const option=panel.main.querySelector('[data-key="atSignal"] option[value="'+key+'"]');
    assert.ok(option.textContent.endsWith('('+rows.filter(r=>r.signals.includes(key)).length+')'));
  }
  panel.close();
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

hybrid().catch(err=>{ console.error(err); process.exitCode=1; });
