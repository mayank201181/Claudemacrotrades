/* Run from the repo root with node --test research/c07/g2/seasonality.test.cjs.
   Set C07_CACHE to the folder containing the public seasonality-data snapshot
   as seasonality/ (e24a849a113fccc015479feafc791a21d14889ac for the review). */
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const {createHash, webcrypto} = require('node:crypto');
const {resolve} = require('node:path');
const {JSDOM} = require('node:module').createRequire(resolve('tests/package.json'))('jsdom');
const script = fs.readFileSync('site/seasonality.js', 'utf8');
const dom = new JSDOM('', {runScripts:'outside-only'});
dom.window.eval(script);
const api = dom.window.MacroDeskSeasonality._test;
test.after(() => dom.window.close());

const id = 'TEST';
const cut = new Date(String(20261217).replace(/(....)(..)(..)/,'$1-$2-$3')+'T00:00Z');
const iso = d => d.toISOString().slice(0,10);
const fx = {id, name:id, scale:100, unit:'%', status:'ok', group:'FX', last:iso(cut), year_rolls:{1:0,2:0}};
const rule = {lb:5, h:5, group:'All', med:0.4, hit:100};

// Slow reference. Independently flip raw windows, recompute the median
// (including average middles), and select the largest passing date.
function brute(meta, ups, K, f) {
  const years = meta.entries.slice(0,K).map(d=>+d.slice(0,4));
  const rows = meta.series.filter(s=>f.group==='All'||s.group===f.group);
  // Enumerate the actual entry-close years. An early January target can
  // share a December close with the preceding slot, even in a 5Y grid.
  const closeYear = (s,k,i) => years[k]-1-i-(((s.year_rolls?.[k] || 0) >>> i) & 1);
  const seen = new Set();
  for (const s of rows) for (let k=0; k<K; k++) {
    const values = ups[s.id][k][meta.horizons.indexOf(f.h)].slice(0,f.lb);
    if (values.length===f.lb && values.every(Number.isFinite))
      values.forEach((_,i)=>seen.add(closeYear(s,k,i)));
  }
  const grid = [...seen].sort((a,b)=>b-a);
  const span = grid.length;
  const masks = span <= 11 ? Array.from({length:2**(span-1)},(_,i)=>i) : api.signMasks(span);
  const counts = [];
  for(const mask of masks) {
    let hits = 0;
    for (const s of rows) {
      let best = null;
      for (let k=0; k<years.length; k++) {
        const v = ups[s.id][k][meta.horizons.indexOf(f.h)].slice(0,f.lb);
        if(v.length!==f.lb || !v.every(Number.isFinite)) continue;
        const u = v.map((x,i)=>mask & 2**grid.indexOf(closeYear(s,k,i)) ? -x : x).sort((a,b)=>a-b);
        const m = (u[Math.floor((u.length-1)/2)] + u[Math.floor(u.length/2)]) / 2;
        const n = u.filter(x=>x*m>0).length;
        if(n*100 < f.hit*f.lb || Math.abs(m) < f.med*(s.unit==='bp'?10:1)*s.scale) continue;
        if(!best || Math.abs(m)>Math.abs(best.m)) best={k,m};
      }
      if(best) hits++;
    }
    counts.push(hits);
  }
  return {observed:counts[0], counts:counts.sort((a,b)=>a-b)};
}

test('G2-12 · shared calendar years across New Year, ties, gaps, median cut and one name per draw', () => {
  const rows = [fx, {...fx,id:'B',unit:'bp',scale:10,group:'Rates'}, {...fx,id:'C'}, {...fx,id:'D'}];
  const meta = {asof:fx.last, entries:[fx.last,iso(new Date(+cut+86400000)),iso(new Date(+cut+20*86400000))],
    series:rows,horizons:[5]};
  const one = [40,40,40,60,38,-20,0,50,70,20,-15,-20,10,70,40,-30,-40,-50,100,40];
  const ups = Object.fromEntries(rows.map((s,i)=>[s.id,meta.entries.map((_,k)=>
    [one.map((v,j)=>i===3 && j===2 ? null : (i===2 && j===0 ? 0 : (k+i+j)%3 ? v : -v))])]));
  for(const lb of [3,5,10,20]) for(const hit of [60,80,100]) for(const K of [1,3]){
    const f = {...rule,lb,hit};
    const expected = brute(meta,ups,K,f);
    const b = api.breadth(meta,ups,K,f);
    assert.deepEqual([...b.counts],expected.counts);
    if(lb<20) assert.equal(b.observed,expected.observed);
    assert.equal(b.eligible,3);
  }
  const masks = api.signMasks(21);
  assert.equal(new Set(masks).size,512);
  assert.deepEqual([...api.signMasks(21)],[...masks]);
  assert.ok(masks.every(m=>m>=0 && m<2**20));
});

const cache = process.env.C07_CACHE;
test('G2-12 · identical rolled closes share signs and repeated years keep both observations',()=>{
  const years = {entries:['2026-12-31','2027-01-01'],series:[{...fx,year_rolls:{1:31}}],horizons:[5]};
  const values = {[id]:[[[100,100,-100,100,100]],[[100,100,-100,100,100]]]};
  const single = api.breadth(years,values,1,rule);
  const both = api.breadth(years,values,2,rule);
  assert.deepEqual([...both.counts],[...single.counts]);
  assert.deepEqual([...both.counts],brute(years,values,2,rule).counts);
  assert.deepEqual([both.span,both.first,both.last],[5,2021,2025]);
  years.series[0].year_rolls[1]=1;
  values[id][0][0][0]=null;
  const collision=api.breadth(years,values,2,rule);
  assert.equal(collision.span,4);
  assert.equal(collision.counts.filter(x=>x===1).length,1);
  values[id][1][0][0]=-100;
  assert.ok(api.breadth(years,values,2,rule).counts.every(x=>x===0));
  delete years.series[0].year_rolls;
  assert.equal(api.breadth(years,values,2,rule),null);
});

function publicFiles(){
  const dir = resolve(cache,'seasonality');
  const load = name => fs.readFileSync(resolve(dir,name));
  const meta = JSON.parse(load('meta.json')), raw = load('upcoming.json');
  assert.equal(createHash('sha256').update(raw).digest('hex'),meta.sha256['upcoming.json']);
  return [meta, JSON.parse(raw)];
}
test('G2-12 · exact public 5Y breadth across the whole universe and full Upcoming grid', {skip:!cache}, () => {
  const [meta,ups] = publicFiles();
  for(const K of [1,meta.entries.length]){
    const b=api.breadth(meta,ups,K,rule), expected=brute(meta,ups,K,rule);
    assert.deepEqual([...b.counts],expected.counts);
    assert.equal(b.observed,expected.observed);
    assert.ok(b.eligible>0);
    console.log(meta.asof, K, 'dates', b.observed, '/', b.eligible, 'range', b.counts[0], b.counts.at(-1));
  }
});

test('G2-13 · missing slots stay in their own block and a flat year is not a vote', () => {
  const y = cut.getUTCFullYear();
  const d=api.disjoint([10,20,30,100,5000,null,10,0,-30,5,80,-60],y,5);
  assert.deepEqual(d.blocks.map(b=>b.loss).join(','),'0,1,8');
  assert.equal(d.blocks[1].same,2);
  assert.equal(d.blocks[1].x.med,2.5);
  assert.equal(d.blocks[2].from,y-20);
  assert.equal(d.blocks[2].to,y-11);
  assert.equal(d.range.min,25);
  assert.equal(d.range.max,65);
  assert.equal(d.extreme.change,35);
  assert.equal(api.disjoint([null,null,null,null,null,3],y,5).blocks[1].same,null);
  assert.equal(api.disjoint([-10,0,20],y,3).blocks[0].same,null);
  assert.equal(api.disjoint([10,20,null],y,3).range,undefined);
});

test('G2-13 · independently omit each year of every published 5Y window', {skip:!cache}, () => {
  const [meta,ups] = publicFiles();
  let n=0;
  for(const row of meta.series) for(const [k,day] of meta.entries.entries()) {
    const v = ups[row.id][k][meta.horizons.indexOf(5)];
    const d = api.disjoint(v, +day.slice(0,4),5);
    for(const [i,[a,b]] of [[0,5],[5,10],[10,20]].entries()){
      const u = v.slice(a,b).filter(Number.isFinite);
      assert.equal(d.blocks[i].loss,b-a-u.length);
      if(d.blocks[0].x?.sign) assert.equal(d.blocks[i].same,u.filter(x=>x*d.blocks[0].x.med>0).length);
    }
    if(v.slice(0,5).some(x=>x===null)) continue;
    const a=v.slice(0,5).sort((a,b)=>a-b);
    assert.equal(d.range.min,(a[1]+a[2])/2);
    assert.equal(d.range.max,(a[2]+a[3])/2);
    n++;
  }
  assert.ok(n>0);
  console.log(meta.asof,n,'leave-one-year-out ranges');
});

async function fixture(t,files) {
  const page = new JSDOM('<main></main>', {runScripts:'outside-only'});
  t.after(()=>page.window.close());
  const w = page.window, main=w.document.querySelector('main');
  w.TextDecoder = TextDecoder;
  Object.defineProperty(w.crypto,'subtle',{value:webcrypto.subtle});
  w.fetch = async url => {
    const key=new URL(url).pathname.split('/seasonality-data/')[1];
    return new Response(JSON.stringify(files[key]),{status:files[key]?200:404});
  };
  w.eval(script);
  const until=async text=>{
    for (let i=0; i<100; i++){
      if (main.textContent.includes(text)) return;
      await new Promise(resolve=>setTimeout(resolve,10));
    }
    assert.fail(main.textContent.slice(-900));
  };
  w.MacroDeskSeasonality.render(main,{active:()=>true,esc:s=>String(s).replaceAll('<','&lt;')});
  await until('Briefing');
  main.querySelector('[data-view=briefing]').click();
  await until('no fires');
  return {main, until, click:selector=>main.querySelector(selector).click()};
}

function book(){
  const meta={asof:fx.last, entries:[fx.last,iso(new Date(+cut+20*86400000))], series:[fx],
    generated:cut.toISOString(), groups:[{name:'FX',count:1}], horizons:[5],lookbacks:[3],hits:[100],meds:[.2]};
  return {'meta.json':meta,'bt.json':{[id]:[0,0,0]},'upcoming.json':{[id]:[[[20,20,20]],[[50,40,30]]]}};
}

test('G2-13 · drawer follows the selected date into the next year and preserves nested agreement', async t=>{
  const files=book();
  const {main,click} = await fixture(t,files);
  assert.match(main.textContent,/Agree/);
  assert.match(main.textContent,/annual sign flips/);
  click('[data-compare]');
  assert.match(main.querySelector('.ss-drawer').textContent,/5 missing/);
  click('[data-compare]');
  assert.equal(main.querySelector('.ss-drawer'),null);
  click('[data-view=upcoming]');
  click('[data-compare]');
  const panel = main.querySelector('.ss-drawer').textContent;
  assert.ok(panel.includes(files['meta.json'].entries[1]));
  assert.match(panel,/\+0\.40%/);
  assert.ok(panel.includes((cut.getUTCFullYear()-4)+'–'+cut.getUTCFullYear()));
  assert.match(main.textContent,/16 sign patterns/);
});

test('G2-14 · manual local pairs, mixed samples, future exits and mixed edition rejection', async t=>{
  const files=book(), meta=files['meta.json'];
  const shift = n => iso(new Date(+cut+n*86400000));
  const a={start:shift(-365),ends:[[shift(-358),20]]};
  const b={start:shift(-364),ends:[[shift(-357),-30]]};
  const one={target:shift(-365),left:1,original:a,aligned:b};
  const years=[one, {...one,aligned:null}, {...one,original:{...a,ends:[[shift(1),20]]}}];
  const deep={id,asof:fx.last,unit:'%',scale:100,month_end:{calendar:'FX',
    entries:[{entry:fx.last,reference:fx.last,left:0,years}]}};
  const key='deep/test.json';
  files[key]=deep;
  meta.sha256=Object.fromEntries(Object.entries(files).map(([k,v])=>[k,
    createHash('sha256').update(JSON.stringify(v)).digest('hex')]));
  const {main,until,click}=await fixture(t,files);
  click('[data-compare]');
  await until('1/3 years paired');
  const panel=main.querySelector('.ss-month').textContent;
  assert.match(panel,/\+0\.20% vs matched -0\.30%/);
  assert.match(panel,/shifted \+1 calendar day/);
  assert.match(panel,/no complete pair/);
  assert.ok(panel.includes(b.start) && !panel.includes(shift(1)));
  const compare = data => api.monthEnd(data,fx,meta,0,0,[20,20,20],3,String);
  assert.match(compare({...deep,scale:10}), /withheld/);
  assert.match(compare({...deep,asof:shift(-1)}), /withheld/);
  assert.match(compare({...deep,id:'OTHER'}), /withheld/);
  assert.match(compare({...deep,month_end:{unavailable:'Unknown calendar'}}), /Unknown calendar/);
  assert.match(api.monthEnd(deep,fx,meta,0,0,[10,10,10],3,String), /0\/3 years paired/);
});

test('C17 A1 · unsupported upcoming calendar visible without opening a drawer', async t => {
  const files = book();
  files['meta.json'].month_end_unsupported = [{calendar:'FX+INR', year:'2027'}];
  const {main, click} = await fixture(t, files);
  for (const view of ['briefing', 'upcoming']) {
    click('[data-view=' + view + ']');
    assert.match(main.querySelector('[role=status]').textContent,
      /Month-end alignment unavailable · FX\+INR 2027 · unsupported calendar year/);
  }
});
