// npm ci --prefix tests && node --test tests/c15_attention.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {JSDOM} = require('jsdom');

const built = '2026-12-17T02:00:00Z';
const sample = (changes={}) => ({as_of:'2026-12-16',last_entry:'2019-12-09',known_date:'2026-12-16',regime:'VIX below 15',
  condition:'Data release',outcome:'Leg A · ABC',median:.631,n:23,dates:20,read:'reversal',...changes});
const period = median => ({n:30,up:9,down:21,mean:.2,median,mfe:.8,mae:-.4,
  mean_raw:.1,median_raw:.3,mfe_raw:.7,mae_raw:-.2});
const row = (regime, changes={}) => ({id:'ABC',tab:'trend',label:'ABC',score:82,signal:'LOW',
  reason:'Two low readings',obs_date:'2026-12-16',stale:false,link:'?view=trend',x:{},
  fwd:{as_of:'2026-11-30',direction:-1,band:'75-90',role:'own',unit:'%',
    h2:period(-.2),h5:period(.3),h10:period(.7)},regime,...changes});

async function desk(t, rows, edition={}) {
  const dom = new JSDOM('<nav id="mainTabs"><button data-tab="trend"></button></nav><main></main>',
    {url:'https://desk.invalid/',runScripts:'outside-only'});
  const w = dom.window, doc = w.document;
  const report = {built_at:built,as_of:'2026-12-17',rows,count:rows.length,...edition};
  const errors = [], jumps = [];
  t.after(()=>{ w.close(); assert.deepEqual(errors,[]); });
  w.addEventListener('error',e=>errors.push(e.message));
  w.fetch = async()=>({ok:true,json:()=>report});
  w.scrollTo = ()=>{};
  doc.querySelector('nav button').onclick = ()=>jumps.push('trend');
  let now = Date.parse(built), timer;
  w.Date.now = ()=>now;
  w.setTimeout = (fn,ms)=>(timer={fn,ms});
  w.clearTimeout = ()=>{ timer=null; };
  const next = ms=>{ assert.equal(timer.ms,ms); now+=ms; timer.fn(); };
  for (const file of ['attention-strip','attention'])
    w.eval(readFileSync(path.join(__dirname,'../site/'+file+'.js'),'utf8'));
  const main = doc.querySelector('main');
  await w.MacroDeskAttentionTab.render(main,{active:()=>true});
  return {one:s=>main.querySelector(s), all:s=>[...main.querySelectorAll(s)], next, jumps};
}

test('optional, fixed 5d history coexists with C13 disclosure, horizon changes and navigation',async t=>{
  const {one,all,jumps} = await desk(t,[row(sample()),row(),row(sample({condition:'',outcome:'XYZ',
    known_date:'2026-12-17',read:'continuation',median:-.35}),{tab:'cftc',obs_date:'2026-12-10'})]);
  const notes = all('.att-regime');
  assert.equal(notes.length,2);
  assert.equal(notes[0].parentElement.dataset.column,'Why it stands out');
  assert.deepEqual([...notes[0].children].map(e=>e.textContent),['In this regime · VIX below 15 + Data release',
    'Leg A · ABC · 5d median +0.63σ','reversal · n 23 on 20 dates','Pooled before desk filters · last entry 2019-12-09 · study through 2026-12-16']);
  assert.equal(all('td[data-column="Why it stands out"]')[1].textContent,'Two low readings');
  assert.equal(notes[1].title,'Regime known on 2026-12-17');
  assert.equal(notes[1].firstChild.textContent,'In this regime · VIX below 15');
  assert.equal(notes[1].querySelector('strong').textContent,'XYZ · 5d median -0.35σ');
  one('.af-value').click();
  for (const b of all('.af-switch button')) {
    b.click();
    assert.equal(one('.af-chosen').dataset.days+'d',b.textContent);
    assert.equal(one('.att-regime strong').textContent,'Leg A · ABC · 5d median +0.63σ');
  }
  assert.deepEqual(jumps,[]);
  notes[0].click();
  assert.deepEqual(jumps,['trend']);
});

test('missing, malformed, unsupported, stale and future data hide only the regime note',async t=>{
  const bad = [{last_entry:undefined},{last_entry:'2026-12-17'},{last_entry:'2026-02-29'},{n:19},{n:20.5},{dates:19},{dates:24},{dates:'20'},{read:'nothing'},{read:'thin'},
    {median:null},{median:'0.1'},{median:Infinity},{median:0},{median:1e7},{outcome:'  '},{condition:null},
    {condition:' '},{regime:[]},{regime:'A'.repeat(129)},{known_date:'2026-12-18'},{known_date:'2026-12-15'},
    {known_date:'2026-11-31'},{as_of:'2026-12-18'},{as_of:'2026-02-29'}];
  const rows = [row(),row(null),row('broken'),...bad.map(h=>row(sample(h))),
    ...[{stale:true},{stale:undefined},{obs_date:'2026-12-18'},{tab:'other'},
      {x:{stale_after:built}},{x:{stale_after:'2026-12-18'}}].map(r=>row(sample(),r))];
  const {one,all} = await desk(t,rows);
  assert.equal(one('.att-regime'),null);
  assert.equal(all('.af-value').length,rows.length);
  assert.equal(all('tr[tabindex]').length,rows.length);
});

test('regime, condition and outcome use text only',async t=>{
  const h = sample({regime:'<img src=x onerror=bad()>',condition:'<script>bad()</script>',outcome:'<svg onload=bad()>'});
  const {one} = await desk(t,[row(h)]);
  for (const label of [h.regime,h.condition,h.outcome]) assert.ok(one('.att-regime').textContent.includes(label));
  assert.equal(one('img,script,svg'),null);
});

test('expiry removes only affected notes without resetting the disclosure or reviving notes on filter',async t=>{
  const {one,all,next} = await desk(t,[row(sample(),{x:{stale_after:'2026-12-17T02:01:00Z'}}),row(sample())]);
  assert.equal(all('.att-regime').length,2);
  const panel = one('.af-panel');
  one('.af-value').click();
  next(60000);
  assert.equal(all('.att-regime').length,1);
  assert.equal(one('.att-regime').closest('tr').firstChild.textContent,'2');
  assert.ok(panel.isConnected && !panel.hidden);
  next(20*3600e3+1-60000);
  assert.equal(one('.att-regime'),null);
  assert.match(one('[role=status]').textContent,/STALE/);
  one('.att-filters .seg button').click();
  assert.equal(one('.att-regime'),null);
});

test('already stale or misdated editions retain the desk without regime notes',async t=>{
  for (const edition of [{as_of:undefined},{as_of:'2026-12-18'},{built_at:'2026-12-16T05:59:59Z',as_of:'2026-12-16'}]) {
    const {one} = await desk(t,[row(sample())],edition);
    assert.equal(one('.att-regime'),null);
    assert.ok(one('.af-value'));
  }
});
