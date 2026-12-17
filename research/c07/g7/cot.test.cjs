const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const {JSDOM} = require('../../../tests/node_modules/jsdom');

const date = '2026-12-14', prev = '2026-12-08';
const change = {from:prev,long:5,short:-3,spread:90,oi:0,net_pp:4,legs_pp:4,oi_pp:0,long_p:89,short_p:10};
const row = (key, gap, grp='US') => ({
  key,name:key,asset:'Equities',grp,d:date,prev,wk_ago:prev,oi:200,report:'tff',
  joint:{d:date,n:156,missing:0,p:{lev:0,am:gap,nc:0},gap,chg4:-5,prev_d:'2026-11-17',prev_n:156},
  g:{lev:{net:8,attribution:{n:150,last:{...change},week:{...change}}},am:{net:null}}
});
const fixture = () => ({
  meta:{report_date:date,generated:'2026-12-16T21:00Z',source:'fixture',
    nikkei:{d:date,last:prev,n:12,contracts:{
      NKY:{d:prev,n:12,reports:12,oi:200,median_oi:250,lev_p:33},
      NKY_JPY:{d:date,n:156,reports:156,covered:true,lev_p:88}}}},
  rows:[row('AAA',30),row('BBB',60),row('BOND',98,'UST')]
});
async function run(data, now=Date.parse(data.meta.generated) + 1000) {
  const {window:w} = new JSDOM('<main></main>',{runScripts:'outside-only'});
  w.Date.now = () => now;
  w.fetch = async () => ({ok:true,json:() => data});
  w.eval(fs.readFileSync('site/cftc.js','utf8'));
  const el = w.document.querySelector('main'), prefs = new Map();
  w.MacroDeskCftc.render(el,{active:()=>true,esc:String,store:(k,v)=>v ? prefs.set(k,v) : prefs.get(k)});
  await new Promise(resolve => setImmediate(resolve));
  return {el,w};
}
test('a premature edition stays unverified even after the scheduled release', async () => {
  const data = fixture();
  data.meta.generated = '2026-12-16T20:29Z';
  for (const minutes of [0,2]) {
    const {el,w} = await run(data,Date.parse(data.meta.generated)+minutes*60000);
    assert.equal(el.querySelector('.cf-compare'),null);
    assert.match(el.textContent,/unverified/i);
    w.close();
  }
});
test('reported signs, separate spreads, missing legs and changed participant', async () => {
  const data = fixture();
  data.rows[0].g.lev.attribution.last.short = null;
  const {el,w} = await run(data);
  const cards = el.querySelectorAll('#cf-legs article');
  assert.match(cards[0].textContent,/Incomplete/);
  assert.match(cards[1].textContent,/Long \+5 p89.0 · Short -3 p10.0/);
  assert.match(cards[1].textContent,/Spreading \+90/);
  el.querySelector('#cf-legs').open = true;
  el.querySelector('#cfS [data-v="inst"]').click();
  assert.ok(el.querySelector('#cf-legs').open);
  assert.doesNotMatch(el.querySelector('#cf-legs').textContent,/p89/);
  w.close();
});
test('basis gets a separate list and a missing joint week removes the rank', async () => {
  const data = fixture();
  data.rows[0].joint.n = 155;
  data.rows[0].joint.missing = 1;
  const {el,w} = await run(data);
  const cards = el.querySelectorAll('#cf-ranks article');
  assert.match(cards[0].textContent,/BBB.*Lev p0.0 · AM p60.0 · NC p0.0/s);
  assert.match(cards[1].textContent,/withheld.*155\/156 joint · 1 missing/s);
  assert.match(cards[2].textContent,/BOND/);
  w.close();
});
test('a late Nikkei contract leaves both ranks blank but availability remains visible', async () => {
  const {el,w} = await run(fixture());
  const t = el.querySelector('#cf-pair').textContent;
  assert.match(t,/12\/156 common weeks/);
  assert.match(t,/200 vs 250/);
  assert.doesNotMatch(t,/p33|p88/);
  w.close();
});
test('real replay from spot.py', {skip:!process.env.C07_COT}, async () => {
  const data = JSON.parse(fs.readFileSync(process.env.C07_COT));
  const {el,w} = await run(data);
  assert.equal(el.querySelectorAll('#cf-legs article').length,data.rows.length);
  assert.equal(el.querySelectorAll('#cf-ranks article').length,data.rows.filter(r=>r.report==='tff').length);
  assert.equal(el.querySelectorAll('#cf-pair article').length,2);
  assert.doesNotMatch(el.textContent,/NaN|undefined/);
  w.close();
});
