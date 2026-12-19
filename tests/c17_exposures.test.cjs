const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('jsdom');

const day = '2026-12-21', prior = '2026-12-14';
const due = '2026-12-23T20:30:00Z', next = '2026-12-30T20:30:00Z';
const rates = ['UST2','UST5','UST10','ULTRA10','BOND','ULTRA'];
const fx = ['EUR','JPY','GBP','CHF','CAD','AUD','NZD','MXN','BRL','ZAR','DXY'];
const map = (keys, fn) => Object.fromEntries(keys.map(k=>[k,fn(k)]));
const groups = ['lev','am','dealer','nc','cm'];
const cats = k => k === 'GOLD' ? ['mm','pm','sd','nc','cm'] : groups;
function fixture() {
  const all = [...rates,...fx,'GOLD'];
  const rows = all.map(key=>({
    key,name:key,d:day,wk_ago:prior,oi:1000,report:key==='GOLD'?'disagg':'tff',
    asset:rates.includes(key)?'Rates':fx.includes(key)?'FX':'Metals',
    grp:rates.includes(key)?'UST':'other',g:map(cats(key),()=>({net:0,chg:0}))
  }));
  const x = {
    d:day, from:prior, wedge:map(all,key=>map(cats(key),g=>({net:g==='mm'?-111:0,chg:222}))),
    ust:map(groups,g=>map([...rates,'total'],()=>({dv01:g==='lev'?-5e6:2e6,dv01_chg:6e6,ty:-4e3,ty_chg:3e3}))),
    usd:map(groups,g=>({missing:[],G10:{usd:g==='lev'?1e9:2e9,chg:0},EM:{usd:0,chg:-1e9},
      total:{usd:g==='lev'?1e9:2e9,chg:-1e9}}))
  };
  return {meta:{report_date:day,generated:due,expected_report:day,expected_release_utc:due,
    next_release_utc:next,source:'synthetic',exposures:x},rows};
}
async function draw(doc,now=Date.parse(doc.meta.generated)){
  const {window:w}=new JSDOM('<main></main>',{runScripts:'outside-only'});
  w.Date.now=()=>now;
  w.fetch=async()=>({ok:true,json:async()=>doc});
  w.eval(fs.readFileSync('site/cftc.js','utf8'));
  const el=w.document.querySelector('main'), prefs=new Map();
  w.MacroDeskCftc.render(el,{active:()=>true,esc:String,store:(k,v)=>v?prefs.set(k,v):prefs.get(k)});
  await new Promise(resolve=>setImmediate(resolve));
  return {w,el};
}
test('risk panels follow participant and asset selectors, with all five categories in every wedge',async()=>{
  const {w,el}=await draw(fixture());
  assert.match(el.querySelector('section.cf-risk').textContent,/Mon 2026-12-21 vs Mon 2026-12-14/);
  assert.equal(el.querySelectorAll('#cf-duration tbody tr').length,7);
  assert.match(el.querySelector('#cf-duration').textContent,/-5.00 Δ \+6.00.*-4.00 Δ \+3.00/s);
  assert.match(el.querySelector('#cf-usd').textContent,/G10\+1.00 Δ 0.00.*EM0.00 Δ -1.00.*DXY excluded/s);
  assert.equal(el.querySelectorAll('#cf-options tbody tr').length,5*el.querySelectorAll('tr.click').length);
  assert.match(el.querySelector('#cf-options').textContent,/Lev funds\s*0\+222.*Managed money\s*-111\+222/s);
  el.querySelector('#cf-options').open=true;
  el.querySelector('#cfS [data-v="inst"]').click();
  assert.ok(el.querySelector('#cf-options').open);
  assert.match(el.querySelector('#cf-duration').textContent,/\+2.00 Δ \+6.00/);
  assert.match(el.querySelector('#cf-usd').textContent,/G10\+2.00/);
  el.querySelector('#cfA [data-v="Metals"]').click();
  assert.equal(el.querySelector('section.cf-risk'),null);
  assert.match(el.querySelector('#cf-options .cf-picked').textContent,/Producers/);
  el.querySelector('#cfA [data-v="Rates"]').click();
  assert.equal(el.querySelector('#cf-usd'),null);
  assert.ok(el.querySelector('#cf-duration'));
  w.close();
});
test('missing spot, late futures and null wedges cannot display complete totals or become zero',async()=>{
  const doc=fixture(), x=doc.meta.exposures;
  x.usd.lev.missing=['BRL'];
  x.wedge.UST5.lev.net=null;
  doc.rows[0].d=prior;
  const {w,el}=await draw(doc);
  assert.match(el.querySelector('#cf-usd').textContent,/All ten—.*G10\+1.00.*EM—.*either date · BRL/s);
  assert.match(el.querySelector('#cf-duration').textContent,/All six—.*UST2—/s);
  const options=el.querySelectorAll('#cf-options article');
  assert.match(options[0].textContent,/late.*Lev funds\s*—/s);
  assert.match(options[1].textContent,/Lev funds\s*—/);
  w.close();
});
test('older, mismatched, premature and stale publications cannot expose risk figures',async()=>{
  for(const edit of [
    d=>delete d.meta.exposures,
    d=>d.meta.exposures.from='2026-12-16',
    d=>d.meta.exposures.d=prior,
    d=>d.meta.generated='2026-12-23T20:29:59Z',
    d=>d.meta.expected_report=prior,
    d=>d.meta.next_release_utc=due,
    d=>d.meta.generated='2026-12-23T20:30:30Z'
  ]) {
    const doc=fixture();edit(doc);
    const {el,w}=await draw(doc,Date.parse(due));
    assert.equal(el.querySelector('.cf-risk'),null);
    assert.ok(el.querySelector('tr.click'));
    w.close();
  }
  const {el,w}=await draw(fixture(),Date.parse(next));
  assert.equal(el.querySelector('.cf-risk'),null);
  assert.match(el.textContent,/withheld · stale/);
  w.close();
});
test('optional public replay includes every compared contract', {skip:!process.env.C07_COT}, async()=>{
  const doc=JSON.parse(fs.readFileSync(process.env.C07_COT));
  if(!doc.meta.exposures) return;
  const {el,w}=await draw(doc);
  assert.equal(el.querySelectorAll('#cf-options article').length,doc.rows.length);
  assert.doesNotMatch(el.textContent,/NaN|undefined|Infinity/);
  w.close();
});
