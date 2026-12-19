const {test} = require('node:test');
const {strict: assert} = require('node:assert');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');

// Synthetic quotes and generated dates. No real positions or observations.
const seed = String(20261219), day = seed.slice(0,4) + '-' + seed.slice(4,6) + '-' + seed.slice(6);
const time = Date.parse(day + 'T04:00:00Z'), date = n => new Date(time-n*86400000).toISOString().slice(0,10);
const near = (a,b,tol=1e-10) => assert.ok(Math.abs(a-b)<tol, [a,b].join(' vs '));
const settle = () => new Promise(r => setImmediate(r));
function row(c,v,n=1) {
  return {c, v, i:'policy_rate', d:date(n), st:'ok', u:'% p.a.', f:'daily observations; weekly publication'};
}
function feed() {
  const rows = [row('United States', 5), row('Japan', 1), row('Euro area', 0)];
  return {fetch_utc:new Date(time).toISOString(), as_of:day, rows:rows.concat(rows.map(r=>({
    ...r, i:'last_rate_change', d:date(10), v:date(10), u:'date',
  })))};
}
function setup(t, doc=feed(), files={}) {
  const dom = new JSDOM('<main></main>',{runScripts:'outside-only',pretendToBeVisual:true});
  const w = dom.window, el = w.document.querySelector('main'), calls=[];
  t.after(()=>w.close());
  w.Date.now = () => time;
  w.fetch = async (url,opts) => {
    assert.equal(opts.credentials,'omit');
    calls.push(url);
    const path = url.split('countries-data/')[1];
    const data = path === 'countries.json' ? doc : files[path];
    return {ok:!!data, json:async()=>data};
  };
  const load = file => w.eval(readFileSync('site/'+file+'.js','utf8'));
  load('fx-carry');
  return {w, el, calls, load, fx:w.MacroDeskFXCarry};
}
function barrier(fx, side='up', k=1, mult=1.15) {
  const b = {pair:'USDJPY',side,k,h:21,rv60:8,vol_mult:mult,spot:100,last_date:date(1)};
  b.barrier = b.spot * Math.exp((side==='up'?1:-1)*k*b.rv60/100*Math.sqrt(21/252));
  b.p_adj = fx.touch(b,0);
  b.fair_per100 = 100*b.p_adj;
  b.p_model = fx.touch({...b,vol_mult:1},0);
  return b;
}

test('continuous passage matches independent integration of first-hit density, both signs and both distances', t => {
  const {fx}=setup(t);
  for (const side of ['up','down']) for (const k of [1,2]) for (const mult of [1,1.15,1.3]) {
    const b=barrier(fx,side,k,mult);
    for (const bp of [-600,-30,0,125,600]) {
      const a=k/mult, drift=(side==='up'?1:-1)*bp/1e4*Math.sqrt(21/252)/(b.rv60/100*mult);
      let total=0;
      const N=8192;
      for (let i=0;i<N;i++) {
        const x=(i+0.5)/N;
        total+=a/Math.sqrt(2*Math.PI*x**3)*Math.exp(-((a-drift*x)**2)/(2*x))/N;
      }
      near(fx.touch(b,bp),total,3e-9);
      near(fx.touch(b,bp),fx.touch({...b,side:side==='up'?'down':'up'},-bp));
    }
  }
  const b=barrier(fx);
  assert.equal(fx.touch({...b,rv60:1e-8},600),1);
  assert.equal(fx.touch({...b,rv60:1e-8},-600),0);
  for (const patch of [{side:'upper'},{k:0},{h:20},{vol_mult:0},{rv60:0},{rv60:null},{rv60:Infinity}])
    assert.equal(fx.touch({...b,...patch},400),null);
});

test('simple weekly carry uses quote direction, entry risk and the opposite sign from log drift', async t=>{
  const doc=feed();
  Object.assign(doc.rows[1],{f:'on change',prev:{date:date(15),change:0.25}});
  const {fx}=setup(t,doc), quote=await fx.open();
  const q=await quote('USDJPY',date(1)), reverse=await quote('JPYUSD',date(1));
  assert.equal(q.drift_bp,-400);
  assert.equal(q.prior_drift_bp,-425);
  assert.equal(reverse.drift_bp,400);
  assert.equal(q.comparison_date,date(8));
  const b=barrier(fx), cmp=fx.compare(b,q), down=fx.compare(barrier(fx,'down'),q);
  assert.ok(cmp.p_carry<cmp.p_zero && cmp.change_1w_pp>0);
  assert.ok(down.p_carry>down.p_zero && down.change_1w_pp<0);
  assert.equal(fx.compare(b,{...q,drift_bp:0}).p_carry,b.p_adj);
  for (const patch of [{last_date:date(2)},{spot:99},{barrier:null},{p_adj:0},{fair_per100:0},{pair:'EURJPY'}])
    assert.equal(fx.compare({...b,...patch},q),null);
  const card={asset_class:'fx',proxy:'JPY=X',direction:1,tclass:'thematic',entry:100,stop:99};
  const r=fx.forTrade(card,q);
  near(r.carry_r_week,4*7/365);
  near(r.carry_r_week_change_1w,-.25*7/365);
  // R17 planned risk governs even when the fill is a different distance from the stop.
  for (const [raw, denom] of [['2',2],['.0025',.0025],['1,250',1250],['–2',1],['−2',1],['-',1],[0,1]]) {
    const gapped=fx.forTrade({...card,meta:{risk:raw}},q);
    near(gapped.carry_r_week,4*7/365/denom);
    near(gapped.carry_r_week_change_1w,-.25*7/365/denom);
  }
  near(fx.forTrade({...card,proxy:'USDJPY=X',direction:-1,stop:101},q).carry_r_week,-r.carry_r_week);
  for (const patch of [{tclass:'convexity'},{entry:0},{stop:100},{stop:101},{stop:null},{direction:0},
    {asset_class:'rates'},{proxy:'EURUSD=X'},{proxy:'JPY=X/CAD=X'}])
    assert.equal(fx.forTrade({...card,...patch},q),null);
});

test('zero, unknown, duplicate, delayed, future, malformed and pending policy rows are distinct', async t=>{
  const doc=feed(), {fx,w,calls}=setup(t,doc), q=await fx.open();
  assert.equal((await q('EURUSD',date(1))).drift_bp,500);
  for (const p of ['USDSGD','USDCNH']) assert.match((await q(p,date(1))).reason,/no short rate/);
  assert.equal(calls.length,1);
  w.Date.now=()=>time+37*3600000;
  assert.match((await q('EURUSD',date(1))).reason,/stale policy/);
  w.Date.now=()=>time-1;
  assert.match((await q('EURUSD',date(1))).reason,/future policy/);
  w.Date.now=()=>time;
  for (const patch of [{v:null},{v:'0'},{u:'bp'},{f:'monthly'},{st:'retained'},{pending:date(1)},
    {policy_check:date(1)},{lag:'late'},{d:date(-1)},{d:date(9)},{d:day.slice(0,8)+'32'}]) {
    doc.rows[0]={...feed().rows[0],...patch};
    assert.ok((await (await fx.open())('USDJPY',date(1))).reason);
  }
  doc.rows=feed().rows;
  doc.rows.push({...doc.rows[0]});
  assert.match((await (await fx.open())('USDJPY',date(1))).reason,/missing/);
});

test('a recent policy move needs matched prior history and never leaks a later effective day', async t=>{
  const doc=feed(), hist={p:[[date(8),3],[date(1),4],[day,5]],u:'% p.a.'};
  doc.rows[0].d=day;
  doc.rows[3].v=doc.rows[3].d=day;
  const {fx,calls}=setup(t,doc,{'hist/united_states.json':{policy_rate:hist}});
  const quote=await fx.open(), q=await quote('USDJPY',date(1));
  assert.equal(q.drift_bp,-300);
  assert.equal(q.prior_drift_bp,-200);
  await quote('EURUSD',date(1));
  assert.equal(calls.length,2);
  const good=hist.p;
  for (const p of [good.slice(1),good.slice(0,-1),[...good,good.at(-1)],[[date(8),4],[day,6]]]) {
    hist.p=p;
    assert.ok((await (await fx.open())('USDJPY',date(1))).reason);
  }
  doc.rows[0].sj=date(12);
  hist.p=[[date(12),5],[day,5]];
  assert.equal((await (await fx.open())('USDJPY',date(1))).drift_bp,-400);
  hist.p.splice(1,0,[date(6),4]);
  assert.ok((await (await fx.open())('USDJPY',date(1))).reason);
});

async function render(t,{doc,archive,lag,patch={},late,missing,fallback}={}) {
  const ctx=setup(t,doc===undefined ? feed() : doc), {w,el,fx,load}=ctx;
  load('lag');
  if (!missing) load('trend');
  const bars=['up','down'].flatMap(side=>[1,2].map(k=>barrier(fx,side,k)));
  const state={asset_id:'USDJPY',asset_class:'fx',status:'OK',bar_final:'Y',last_date:date(1),
    px_dp:3,level:100,rv60:8,state:'UP',...patch};
  const base={run:{run_date:date(late?1:0),run_utc:new Date(time-3600000).toISOString(),
      status:'OK',n_assets:1,n_events:0,params_version:'TM1',fetch_errors:lag?{_lag_USDJPY:'late'}:fallback?{USDJPY:'17:00 New York close failed (time), Yahoo daily bars used'}:{}},
    events:[],states:[state],barriers:bars};
  const snapshot=JSON.stringify(base);
  let selected=archive?date(1):'';
  const deps={active:()=>true, esc:x=>String(x??''), store:(k,v)=>v===undefined?selected:(selected=v),
    rpc:async()=>base};
  if (missing) { delete w.MacroDeskFXCarry; load('trend'); }
  w.MacroDeskTrend.render(el,deps);
  await settle();
  assert.equal(JSON.stringify(base),snapshot);
  ctx.text=selector=>el.querySelector(selector)?.textContent;
  ctx.probs=()=>Array.from(el.querySelectorAll('[data-tr-prob]'),e=>e.textContent);
  return ctx;
}

test('latest TM1 keeps all stored probabilities, drift dates, changes and mobile labels across redraw', async t=>{
  const {el,text,probs,calls}=await render(t);
  assert.match(text('[data-tr-drift]'),/-400\.0 bp/);
  assert.ok(text('[data-tr-drift]').includes(date(1)));
  assert.equal(el.querySelector('[data-tr-drift]').parentElement.dataset.field,'Fwd drift');
  const first=probs();
  assert.equal(first.length,4);
  for (const [i,e] of Array.from(el.querySelectorAll('[data-tr-prob]')).entries()) {
    const zero=Number(e.previousElementSibling.textContent);
    assert.ok(zero>0 && (i<2 ? +e.textContent < zero : +e.textContent > zero));
    assert.match(e.nextElementSibling.textContent,/1w 0\.00 pp/);
  }
  el.querySelector('.tr-chip').click();
  await settle();
  assert.deepEqual(probs(),first);
  assert.equal(calls.filter(u=>u.endsWith('/countries.json')).length,1);
  assert.ok(!calls.some(u=>u.includes('USDJPY')));
});

test('no live policy reads on archived, late, unconfirmed, stale or mismatched runs',async t=>{
  for (const opts of [{archive:true},{late:true},{lag:true},{fallback:true},{missing:true},{patch:{bar_final:'N'}},
    {patch:{status:'STALE'}},{patch:{status:'SUSPECT'}},{patch:{last_date:date(2)}},{patch:{level:101}}]) {
    const {probs,calls,text}=await render(t,opts);
    assert.deepEqual(probs(),Array(4).fill('—'));
    assert.doesNotMatch(text('[data-tr-drift]'),/Loading/);
    assert.equal(calls.filter(u=>u.includes('countries-data')).length,0);
  }
});

test('an unavailable policy source does not cost a barrier or a zero-drift value',async t=>{
  const {el,text,probs}=await render(t,{doc:null});
  assert.match(text('[data-tr-drift]'),/policy unavailable/);
  assert.deepEqual(probs(),Array(4).fill('—'));
  for (const e of el.querySelectorAll('[data-tr-prob]')) assert.ok(Number(e.previousElementSibling.textContent)>0);
});

test('a cached pre-decision feed and its reusable R/week field expire at the scheduled Singapore minute',async t=>{
  const doc=feed();
  doc.cal=[{c:'Japan',d:day,t:'12:01',k:'cb'}];
  const {fx,w}=setup(t,doc), quote=await fx.open();
  const before=await quote('USDJPY',date(1));
  const tfx={asset_class:'fx',proxy:'JPY=X',direction:1,tclass:'linear',entry:100,stop:99};
  assert.ok(fx.forTrade(tfx,before));
  assert.equal(fx.forTrade(tfx,{...before,rate_dates:[date(1),day]}),null);
  assert.equal(fx.forTrade(tfx,{...before,comparison_date:date(3)}),null);
  w.Date.now=()=>time+60000;
  assert.equal(fx.forTrade(tfx,before),null);
  assert.match((await quote('USDJPY',date(1))).reason,/decision/);
  assert.equal((await quote('EURUSD',date(1))).drift_bp,500);
});

test('cached card and board rates expire at the next NY17 close across both UTC offsets and the January holiday', async t=>{
  const year=Number(day.slice(0,4));
  const card={asset_class:'fx',proxy:'JPY=X',direction:1,tclass:'linear',entry:100,stop:99};
  for (const [month,hour] of [[6,21],[11,22],[0,22]]) {
    let end = Date.UTC(year,month,14,hour);
    while (new Date(end).getUTCDay()!==3) end+=86400000;
    if (!month) end=Date.UTC(year+1,0,4,hour);
    const d=n=>new Date(end-n*86400000).toISOString().slice(0,10);
    const doc=feed();
    doc.fetch_utc=new Date(end-3600000).toISOString();
    doc.as_of=d(-1);
    const stamp=d(month?1:4);
    for (const r of doc.rows) {
      r.d=stamp;
      if (r.i==='last_rate_change') r.d=r.v=d(15);
    }
    const {fx,w}=setup(t,doc);
    w.Date.now=()=>end-1;
    const quote=await fx.open(), q=await quote('USDJPY',stamp);
    assert.equal(q.valid_until,end);
    assert.ok(fx.forTrade(card,q));
    assert.ok((await quote('USDJPY',d(0))).reason);
    w.Date.now=()=>end;
    assert.equal(fx.forTrade(card,q),null);
    assert.equal(fx.compare({...barrier(fx),last_date:stamp},q),null);
    assert.ok((await quote('USDJPY',stamp)).reason);
  }
});
