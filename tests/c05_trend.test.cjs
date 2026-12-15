// Offline Trend release gates. Run with node --test tests/c05_trend.test.cjs after npm ci --prefix tests.
const {test} = require('node:test');
const {strict: assert} = require('node:assert');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');
const seed = String(20261215);
const day = [seed.slice(0,4),seed.slice(4,6),seed.slice(6,8)].join('-');
const asOf = day+'T23:00:00Z';
const date = offset => new Date(Date.parse(asOf) - offset*86400000).toISOString().slice(0,10);
const settle = () => new Promise(resolve=>setImmediate(resolve));

async function render(t, mode='normal') {
  const dom = new JSDOM('<main></main>', {runScripts:'outside-only'});
  const w = dom.window, el = w.document.querySelector('main'), hits = [];
  t.after(()=>w.close());
  w.Date.now = ()=>Date.parse(asOf);
  const clocks = {as_of:asOf, last_bar_date:day, sessions_behind:0};
  const rows = ['USDJPY','EURUSD','SPX'].map((asset,i)=>({
    asset, cls:i===2?'equities':'g10_fx', ...clocks, status:'fresh', bars:seed.length,
    primary:'Up', short:'Trend up', momentum:'Momentum up', read:'Trend intact', agreement:{daily:1},
    extension:{20:{pct:i*30}}, line:'Example comparison', ...(!i?{last_bar_date:date(1),sessions_behind:1,status:'stale'}:{}),
  }));
  const summary = {schema:1,as_of:asOf,rows,n_rows:rows.length,changes:rows.map((r,i)=>({
    ...clocks,asset:r.asset,cls:r.cls,last_bar_date:r.last_bar_date,rank:i+1,line:'Short trend down to up',
  })),context:{as_of:asOf,definitions_sha256:'grid'}};
  const labels = {generated_utc:asOf,run_date:day,rows:rows.map(r=>({
    ...r, cls:r.cls==='equities'?r.cls:'fx', last_date:r.last_bar_date, history:[], short_days:2,
  }))};
  if(mode==='mixed') summary.as_of = date(1)+'T23:00:00Z';
  if(mode==='duplicates') rows[2].asset = rows[0].asset;
  const files = {'labels.json':labels,'ta_summary.json':summary,'ta_context.json':{as_of:asOf,definitions_sha256:'other'}};
  w.fetch = async (u,opts)=>{
    assert.equal(opts.credentials,'omit');
    const name = u.split('/').at(-1);
    hits.push(name);
    return {ok:!!files[name],json:async()=>files[name]};
  };
  w.eval(readFileSync('site/trend.js','utf8'));
  let stored = mode==='archive'?date(1):'';
  w.MacroDeskTrend.render(el,{
    active:()=>true,esc:x=>String(x??''),store:(k,v)=>v===undefined?stored:(stored=v),
    rpc:async()=>{throw Error('No stored run in the fixture');},
  });
  await settle();
  return {el,hits,query:selector=>el.querySelector(selector)};
}

test('the live scan survives a missing TM1 run, sorts and cannot promote delayed changes',async t=>{
  const {el,query,hits} = await render(t);
  const order = ()=>Array.from(el.querySelectorAll('.dr-row'),r=>r.dataset.deskAsset);
  assert.deepEqual(order(),['EURUSD','SPX','USDJPY']);
  assert.equal(query('.dr-delayed').dataset.deskAsset,'USDJPY');
  assert.doesNotMatch(query('.dr-events').textContent,/USDJPY/);
  assert.match(query('.dr-events').textContent,/EURUSD/);
  query('[data-class=equities]').click();
  assert.deepEqual(order(),['SPX']);
  query('[data-class=all]').click();
  const sort = query('.dr-tools select');
  sort.value='ext';
  sort.dispatchEvent(new el.ownerDocument.defaultView.Event('change'));
  assert.deepEqual(order(),['SPX','EURUSD','USDJPY']);
  assert.deepEqual(hits,['labels.json','ta_summary.json']);
  query('.dr-row').open=true;
  await new Promise(r=>setTimeout(r,10));
  query('[data-context]').open=true;
  await new Promise(r=>setTimeout(r,10));
  assert.equal(hits.filter(x=>x==='ta_context.json').length,1);
  assert.match(query('[data-context]').textContent,/No matching state context/);
});

for(const mode of ['mixed','duplicates']) test(mode+' summary keeps the original TL1 table',async t=>{
  const {query} = await render(t,mode);
  assert.match(query('#trendDesk').textContent,/Desk read unavailable/);
  assert.ok(query('#tlBox table'));
  assert.equal(query('.dr-row'),null);
});

test('a stored run never requests the live summary',async t=>{
  const {hits,el} = await render(t,'archive');
  assert.deepEqual(hits,[]);
  assert.match(el.textContent,/Stored TM1 run/);
});
