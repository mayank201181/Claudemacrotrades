// Same stored moves and expected votes as test_seasonality_signals.py.
const assert = require('node:assert/strict');
const {test} = require('node:test');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');
const cases = require('./seasonality_signals.json');
const source = readFileSync('site/seasonality.js', 'utf8');
const page = t => {
  const w = new JSDOM('<main></main>', {runScripts:'outside-only'}).window;
  w.eval(source);
  t.after(() => w.close());
  return w;
};
const holds = [3,4,5,6,7,8,9,10], lookbacks = [3,5,10,20];
const full = (v, n=20) => Array(n).fill(v);
function market(id='A') {
  const entries = Array.from({length:10}, (_, i) => '2027-01-' + (11+i));
  return {id, name:id, group:'FX', unit:'%', scale:100, last:'2026-12-29', status:'ok', cal:0,
    entries, exits:entries.map(() => holds.map(() => '2027-01-28')),
    moves:entries.map(() => holds.map(() => []))};
}
const grid = (...series) => ({version:1, part:1, asof:'2026-12-31', series, holds, lookbacks,
  placebo:{mean:1.25, lo:0, hi:2, real:2, repeats:20}});

test('shared pass rule, exact medians and default filters', t => {
  const {signalRule,signalDefaults:f,signalDefault} = page(t).MacroDeskSeasonality._test;
  assert.deepEqual(JSON.parse(JSON.stringify(f)), {group:'All', sid:'', hit:90, agree:3,
    med:{'%':0.3, bp:4, pts:1, pips:5}, holds, part:1, best:true});
  for (const c of cases) {
    const s = {unit:c.unit, scale:c.unit === 'bp' ? 10 : 100};
    const x = signalRule(c.moves, s, {...f, hit:c.hit ?? f.hit, agree:c.need ?? f.agree,
      med:{...f.med, [s.unit]:c.minimum ?? f.med[s.unit]}});
    assert.deepEqual([x.pass,x.sign,x.agree], [c.pass,c.sign,c.agree], c.case);
    const ten = x.cells[10];
    assert.deepEqual(ten && [ten.hit,ten.med], c.ten, c.case);
  }
  assert.ok(signalDefault(f));
  for (const change of [{group:'FX'},{sid:'A'},{hit:70},{agree:2},{holds:holds.slice(1)},
                        {best:false},{med:{...f.med,bp:2}}]) assert.ok(!signalDefault({...f,...change}));
});

test('best window prioritises hits before size, and table uses date then ID', t => {
  const {signalRows,signalDefaults:f} = page(t).MacroDeskSeasonality._test;
  const a=market(), b=market('B'), c=market('C'), d=grid(c,b,a);
  const winner = () => {
    const r = signalRows(d).rows.find(r => r.s.id === 'A');
    return [r.k,r.hi];
  };
  a.moves[0][0] = full(90,10);
  a.moves[1][0] = [...full(40,9),0,...full(40,10)];
  assert.deepEqual(winner(),[1,0]);
  a.moves[3][1] = [...full(35,18),0,0];
  assert.deepEqual(winner(),[3,1]);
  a.moves[4][1] = full(30);
  assert.deepEqual(winner(),[4,1]);
  a.moves[5][3] = full(-50);
  assert.deepEqual(winner(),[5,3]);
  a.moves[2][7] = a.moves[2][6] = full(50);
  assert.deepEqual(winner(),[2,6]);
  b.moves[2][1] = full(90);
  c.moves[0][0] = full(30);
  const x = signalRows(d);
  assert.equal(x.rows.map(r=>r.s.id).join(','), 'C,A,B');
  assert.deepEqual([x.total,x.covered,x.markets],[240,9,3]);
  assert.equal(signalRows(d,{...f,best:false}).rows.length,9);
  assert.equal(signalRows(d,{...f,holds:[3],sid:'A'}).total,10);
});

test('nearby uses the grid even when holds are filtered, without wrapping edges', t => {
  const {signalRows,signalNearby,signalDefaults:f} = page(t).MacroDeskSeasonality._test;
  const s=market();
  for (const day of s.moves) day.fill(full(30));
  s.moves[0][1]=full(-30);
  s.moves[1][0]=[...full(1,8),0,0];
  s.moves[1][1]=[...full(1,7),0,0,0];
  s.moves[9][7]=full(30,5);
  const rows=signalRows(grid(s), {...f,agree:2,best:false,holds:[3,5,10]}).rows;
  const nearby=(k,h)=>signalNearby(rows.find(r=>r.k===k && r.h===h));
  assert.equal(nearby(0,3),'1/3');
  assert.equal(nearby(9,3),'3/3');
  assert.equal(nearby(9,5),'5/5');
  assert.equal(nearby(5,5),'8/8');
  assert.equal(nearby(9,10),'—');
});

test('loads on demand, isolates controls, escapes research and limits odds to detail', async t => {
  const w=page(t), el=w.document.querySelector('main'), seen=[];
  const a=market(), b={...market('B'),unit:'bp',scale:10,group:'Rates',derived:1};
  a.moves[0][0]=[...full(-30,9),0,null,60];
  b.moves[0][0]=full(40);
  const doc=grid(a,b);
  const docs={
    'meta.json':{...doc,generated:'2026-12-31',horizons:[3,5],groups:[{name:'FX'},{name:'Rates'}]},
    'screen.json':{horizons:[3],lookbacks,bars:{},episodes:[]},
    'stories.json':{signals:{'A|DN|2027-01-11':{verdict:'<img>', mechanism:'<svg>', story:'<script>',
      sources:[{url:'javascript:alert(1)'},{url:'data:,x'},null,{title:'<b>',url:'https://example.org/?a=" onclick="x'}]}}},
    'signals_1.json':doc, 'signals_2.json':{...doc,part:2}
  };
  w.fetch=async url=>{
    const name=new URL(url).pathname.split('/').pop();
    seen.push(name);
    return new Response(JSON.stringify(docs[name]));
  };
  w.eval(readFileSync('site/odds.js','utf8'));
  w.MacroDeskSeasonality.render(el,{active:()=>true,
    rpc:async()=>({calibration:{season10:{9:[53,100,52]}}}),
    esc:v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;')});
  const tick=()=>new Promise(r=>setImmediate(r));
  const click=async sel=>{el.querySelector(sel).click();await tick();};
  await tick();
  assert.equal(el.querySelector('.ss-views .active').textContent,'Attention signals');
  assert.equal(el.querySelector('.ss-views button').dataset.view,'signals');
  assert.equal(el.querySelector('.ss-views button:nth-child(2)').dataset.view,'attention');
  assert.deepEqual([...el.querySelectorAll('thead th')].map(x=>x.textContent).slice(0,4),['Instrument','Entry','Exit','Hold']);
  assert.match(el.querySelector('[data-signal] td:nth-child(2)').textContent,/^(≈ )?\d+ Jan$/);
  assert.ok(!seen.includes('signals_2.json'));
  assert.equal(el.querySelectorAll('[data-signal]').length,doc.placebo.real);
  assert.match(el.textContent,/On random dates.*1\.25 markets \(0 to 2\).*real dates it finds 2/);
  assert.match(el.textContent,/2d behind/);
  assert.match(el.innerHTML,/Approximate dates/);
  assert.match(el.textContent,/<img> · <svg>/);
  assert.doesNotMatch(el.textContent,/next time/);
  await click('[data-signal="1"] button');
  assert.equal(el.querySelectorAll('.ss-years span').length,20);
  assert.match(el.textContent,/next time 53%/);
  assert.match(el.textContent,/Best 2015/);
  assert.match(el.textContent,/2016 —/);
  assert.ok(el.querySelector('[data-signal-deep]'));
  assert.equal(el.querySelectorAll('a').length,1);
  assert.equal(el.querySelector('a').protocol,'https:');
  assert.ok(!el.querySelector('img,svg,script,a[onclick],a b'));
  await click('[data-signal="1"]');
  await click('[data-signal="0"]');
  assert.ok(!el.querySelector('[data-signal-deep]'));
  await click('[data-k=part] [data-v="2"]');
  assert.ok(seen.includes('signals_2.json'));
  await click('[data-k=group] [data-v=Rates]');
  assert.doesNotMatch(el.textContent,/On random dates/);
  assert.equal(el.querySelectorAll('[data-unit]').length,1);
  assert.equal(el.querySelector('[data-unit]').dataset.unit,'bp');
  await click('[data-hold="3"]');
  assert.match(el.textContent,/0 matches/);
  await click('[data-hold="0"]');
  assert.match(el.textContent,/1 match/);
  await click('[data-view=attention]');
  assert.equal(el.querySelector('[data-k=group] .active').dataset.v,'FX');
});
