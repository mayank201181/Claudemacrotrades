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
const fx = {id, name:id, scale:100, unit:'%', status:'ok', group:'FX', last:iso(cut)};
const rule = {lb:5, h:5, group:'All', med:0.4, hit:100};

// Slow reference. Independently flip raw windows, recompute the median
// (including average middles), and select the largest passing date.
function brute(meta, ups, K, f) {
  const years = meta.entries.slice(0,K).map(d=>+d.slice(0,4));
  const newest = Math.max(...years);
  const span = newest - Math.min(...years) + f.lb;
  const masks = span <= 11 ? Array.from({length:2**(span-1)},(_,i)=>i) : api.signMasks(span);
  const rows = meta.series.filter(s=>f.group==='All'||s.group===f.group);
  const counts = [];
  for(const mask of masks) {
    let hits = 0;
    for (const s of rows) {
      let best = null;
      for (const [k,year] of years.entries()) {
        const v = ups[s.id][k][meta.horizons.indexOf(f.h)].slice(0,f.lb);
        if(v.length!==f.lb || !v.every(Number.isFinite)) continue;
        const u = v.map((x,i)=>mask & 2**(newest-year+i) ? -x : x).sort((a,b)=>a-b);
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
