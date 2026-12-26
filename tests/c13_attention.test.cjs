// npm ci --prefix tests && node --test tests/c13_attention.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {JSDOM} = require('jsdom');

function outcome(overrides={}) {
  const h = (n, up, median) => ({n, up, down:n-up, mean:.22, median, mfe:.8, mae:-.7,
    mean_raw:1.72, median_raw:3.04, mfe_raw:6.89, mae_raw:-4.79,
    read:n<20?'thin':'nothing', first_n:Math.floor(n/2), first_med:.25, second_med:.1});
  return {as_of:'2026-11-30',band:'60-75',role:'own',direction:-1,unit:'%',
    h2:h(19,12,.1), h5:h(44,27,.4), h10:h(20,8,-.21), ...overrides};
}
const sample = fwd => ({id:'ABC',tab:'trend',label:'ABC',score:61,signal:'EXTREME LOW',
  reason:'Two low readings',pctl:2,obs_date:'2026-12-16',age:0,stale:false,link:'?view=trend',x:{},fwd});

async function setup(t, rows, {initial, denied}={}) {
  const dom = new JSDOM('<nav id="mainTabs"><button data-tab="trend"></button></nav><main></main>',
    {url:'https://desk.invalid/',runScripts:'outside-only',pretendToBeVisual:true});
  const w=dom.window, doc=w.document, el=doc.querySelector('main'), built='2026-12-17T02:00:00Z';
  const report={built_at:built,as_of:'2026-12-17',count:rows.length,rows};
  const errors=[],jumps=[];
  const load = name => w.eval(readFileSync(path.join(__dirname,'../site/'+name+'.js'),'utf8'));
  const current=()=>true, one=s=>el.querySelector(s), all=s=>[...el.querySelectorAll(s)];
  w.fetch=async()=>({ok:true,json:()=>report});
  w.Date.now=()=>Date.parse(built);
  w.scrollTo=()=>{};
  doc.querySelector('#mainTabs button').onclick=()=>jumps.push('desk');
  w.addEventListener('error',e=>errors.push(e.message));
  if (initial) w.localStorage.setItem('macrodesk.attention.horizon',initial);
  if (denied) Object.defineProperty(w,'localStorage',{get(){throw Error('blocked');}});
  load('attention-strip');
  load('attention');
  const desk=async()=>{
    await w.MacroDeskAttentionTab.render(el,{active:current});
    el.querySelector('[data-view=desk_attention]').click();
    await new Promise(resolve=>setImmediate(resolve));
  };
  const strip=async()=>{
    w.MacroDeskAttention.create('trend',current)(el,
      [{built,read:()=>report,match:current,lag:()=>0}],r=>jumps.push(r.id));
    await new Promise(resolve=>setImmediate(resolve));
  };
  t.after(()=>{w.close(); assert.deepEqual(errors,[]);});
  return {w,el,one,all,desk,strip,jumps};
}

for (const view of ['desk','strip']) test(view+' shows only one horizon and an independent disclosure',async t=>{
  const {one,all,w,jumps,...ui}=await setup(t,[sample(outcome())]);
  await ui[view]();
  assert.equal(all('.af-switch').length,1);
  assert.deepEqual(all('.af-switch button').map(b=>b.textContent),['2d','5d','10d']);
  assert.equal(one('.af-switch [aria-pressed=true]').textContent,'5d');
  const b=one('.af-value');
  assert.equal(b.textContent,'+0.4σ med · 27↑ 17↓');
  assert.match(b.title,/n 44.*Halves \+0\.3σ \/ \+0\.1σ \(n 22 \/ 22\)/);
  assert.doesNotMatch(ui.el.innerHTML,/baseline|base_/i);
  assert.equal(b.getAttribute('aria-expanded'),'false');
  assert.ok(one('.af-panel').hidden);
  if (view==='desk') one('.af-cell').click(); else b.click();
  assert.equal(b.getAttribute('aria-expanded'),'true');
  assert.equal(b.getAttribute('aria-controls'),one('.af-panel').id);
  assert.equal(one('.af-panel').hidden,false);
  assert.equal(all('.af-period').length,3);
  assert.equal(all('.af-period [role=cell]').length,18);
  assert.deepEqual(all('.af-labels span').slice(1).map(s=>s.textContent),['Mean','Median','Up/Down','MFE','MAE','n']);
  assert.equal(one('.af-chosen .af-median').title,'+3.04%');
  assert.equal(one('.af-chosen [role=cell]:last-child').textContent,'44');
  assert.match(one('.af-note').textContent,/Down counts as favourable/);
  assert.equal(all('.af-period.af-thin').length,1);
  b.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
  all('.af-switch button')[0].click();
  assert.equal(b.textContent,'+0.1σ med · 12↑ 7↓');
  assert.ok(b.classList.contains('af-thin'));
  assert.equal(one('.af-chosen').dataset.days,'2');
  all('.af-switch button')[2].click();
  assert.equal(b.textContent,'-0.2σ med · 8↑ 12↓');
  assert.ok(!b.classList.contains('af-thin'));
  assert.equal(w.localStorage.getItem('macrodesk.attention.horizon'),'10');
  b.click();
  assert.ok(one('.af-panel').hidden);
  assert.deepEqual(jumps,[]);
  one(view==='desk'?'tr[tabindex]':'.at-row').click();
  assert.deepEqual(jumps,[view==='desk'?'desk':'ABC']);
  await ui[view==='desk'?'strip':'desk']();
  assert.equal(one('.af-switch [aria-pressed=true]').textContent,'10d');
  assert.equal(one('.af-value').textContent,b.textContent);
});

test('a second outcome retains the horizon, uses bp and identifies direction-free excursions', async t=>{
  const f=outcome({role:'fx',others:[outcome({role:'equity'}),outcome({role:'yield',unit:'bp',direction:0})]});
  const {w,one,desk}=await setup(t,[sample(f)],{initial:'2'});
  await desk();
  one('.af-value').click();
  const pick=one('select.af-pick');
  assert.equal(pick.options.length,3);
  pick.selectedIndex=2;
  pick.dispatchEvent(new w.Event('change',{bubbles:true}));
  assert.equal(one('.af-chosen').dataset.days,'2');
  assert.equal(one('.af-chosen .af-median').title,'+3.04 bp');
  assert.match(one('.af-note').textContent,/Direction-free, up counts as favourable/);
});

test('joint and both legs are disclosed as text with no untrusted HTML',async t=>{
  const f=outcome({role:'joint',unit:'% strike',others:[outcome({role:'leg_a'}),outcome({role:'leg_b'})]});
  f.h5.hits=6;
  const row=sample(f);
  row.x={a:'<img onerror="danger">',b:'<script>danger</script>'};
  const {one,desk}=await setup(t,[row]);
  await desk();
  one('.af-value').click();
  assert.match(one('.af-note').textContent,/Both hit at 100%/);
  assert.equal(one('.af-chosen .af-median').title,'+3.04% strike');
  assert.match(one('.af-pick').textContent,/img onerror/);
  assert.equal(one('img,script'),null);
});

test('empty samples and optional, malformed or future payloads preserve working jumps',async t=>{
  const malformed=outcome();
  malformed.h10.mean_raw='<script>';
  const rows=[undefined,malformed,outcome({as_of:'2027-01-01'}),outcome({h5:{n:0,up:0,down:0}})]
    .map((f,i)=>({...sample(f),id:'ID'+i}));
  const {one,all,strip,jumps}=await setup(t,rows,{denied:true});
  await strip();
  assert.equal(all('.af-empty').length,3);
  assert.equal(one('.af-value').textContent,'No matches');
  one('.af-value').click();
  assert.equal(one('.af-chosen .af-median').textContent,'—');
  all('.af-switch button')[0].click();
  assert.equal(one('.af-value').textContent,'+0.1σ med · 12↑ 7↓');
  one('.at-row').click();
  assert.deepEqual(jumps,['ID0']);
});

test('the desk ignores a wrong band and survives an older cached strip',async t=>{
  const rows=[sample(outcome()),{...sample(outcome()),id:'other',score:75}];
  const {w,one,all,desk,jumps}=await setup(t,rows);
  await desk();
  assert.equal(all('.af-value').length,1);
  assert.equal(all('.af-empty').length,1);
  w.MacroDeskAttention={};
  await desk();
  assert.equal(all('tr[tabindex]').length,2);
  assert.equal(one('.af-value'),null);
  one('tr[tabindex]').click();
  assert.deepEqual(jumps,['desk']);
});

test('the desk row keeps its percentile in the opened details only',async t=>{
  const x=await setup(t,[sample(outcome())]);
  await x.desk();
  assert.doesNotMatch([...x.all('.att-table th')].map(h=>h.textContent).join(),/Pctl/);
  assert.equal(x.one('.att-pctl'),null);
  const button=x.one('.af-cell button');
  for (let i=0;i<3;i++) button.click();
  assert.equal(x.all('.att-pctl').length,1);
  assert.match(x.one('.att-pctl').textContent,/own past: 2\.0 /);
});
