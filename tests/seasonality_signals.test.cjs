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
    med:{'%':0.3, bp:4, pts:1, pips:5}, holds:[1,2,...holds], part:1, best:true, next:10, sort:'strength', research:'all', rule:'both'});
  for (const c of cases) {
    const s = {unit:c.unit, scale:c.unit === 'bp' ? 10 : 100};
    const x = signalRule(c.moves, s, {...f, hit:c.hit ?? f.hit, agree:c.need ?? f.agree,
      med:{...f.med, [s.unit]:c.minimum ?? f.med[s.unit]}});
    assert.deepEqual([x.pass,x.sign,x.agree], [c.pass,c.sign,c.agree], c.case);
    const ten = x.cells[10];
    assert.deepEqual(ten && [ten.hit,ten.med], c.ten, c.case);
  }
  assert.ok(signalDefault(f));
  assert.ok(signalDefault({...f,next:250,sort:'date'}));
  for (const change of [{group:'FX'},{sid:'A'},{hit:70},{agree:2},{holds:holds.slice(1)},
                        {best:false},{research:'yes'},{med:{...f.med,bp:2}}]) assert.ok(!signalDefault({...f,...change}));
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
  a.id='Z'; // The stronger of the two on the same date comes last alphabetically.
  b.moves[2][1] = full(90,10);
  c.moves[0][0] = full(30,10);
  assert.equal(signalRows(d).rows.map(r=>r.s.id).join(','),'Z,C,B');
  assert.equal(signalRows(d,{...f,sort:'date'}).rows.map(r=>r.s.id).join(','),'C,Z,B');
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

async function openSignals(t, docs) {
  const w=page(t), el=w.document.querySelector('main'), seen=[];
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
  const selectPart = async part => {
    const select = el.querySelector('select[data-part]');
    select.value = String(part);
    select.dispatchEvent(new w.Event('change'));
    await tick();
  };
  const set = (key,value) => click(`[data-k="${key}"] [data-v="${value}"]`);
  const rows = () => [...el.querySelectorAll('[data-signal]')];
  return {el, seen, click, set, selectPart, rows};
}

test('legacy edition offers just two blocks on demand, isolates controls, escapes research and limits odds to detail', async t => {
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
  const {el,seen,click} = await openSignals(t,docs);
  assert.equal(el.querySelectorAll('[data-k=part] button').length,2);
  assert.ok(!el.querySelector('select[data-part],[data-k=next]'));
  assert.ok(!seen.includes('signals_year.json'));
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

// The selector uses plain weekdays. Local holidays put this market a week later.
const weekdays = start => Array.from({length:260}, (_, i) =>
  new Date(Date.UTC(2027,0,start+i+2*Math.floor(i/5))).toISOString().slice(0,10));
function edition() {
  const plain=weekdays(4), days=weekdays(11);
  const blocks=Array.from({length:25}, (_,i) => ({part:i+1, from:plain[i*10], to:plain[i*10+9]}));
  // Successes alternate between adjacent blocks, so summing the ranges gives a wrong answer.
  const parts=blocks.map(b => ({...b, placebo:{real:1,counts:full(0).map((_,i)=>(b.part+i)%2)}}));
  const {entries,exits,moves,...info}=market();
  const cal=blocks.map(b=>Number(b.part<25));
  const rows=blocks.flatMap(({part}) => [
    [part*10-10,0,0,3,full(50,10)], [part*10-1,7,2,3,full(40)]
  ]);
  const doc=grid();
  const year={version:1, asof:doc.asof, holds, lookbacks, hit:80, agree:3,
    parts, series:[{...info, days, cal, rows}]};
  const docs={
    'meta.json':{asof:doc.asof, generated:doc.asof, horizons:[3,5], groups:[{name:'FX'}],
      series:[info], signal_blocks:blocks},
    'stories.json':{signals:{'A|UP|2027-01-22':{verdict:'Explained'}}},
    'signals_year.json':year
  };
  for (const part of [1,3,25]) {
    const s=market(), start=(part-1)*10;
    s.cal=cal[part-1];
    s.entries=days.slice(start,start+10);
    s.exits=s.entries.map((_,i)=>holds.map(h=>days[start+i+h]));
    s.moves[0][0]=full(50,10);
    s.moves[9][7]=full(40);
    s.moves[8][7]=s.moves[8][6]=[0,0,...full(40,8)]; // Nearby, too few votes for the shortlist
    docs['signals_'+part+'.json']={...grid(s), part, placebo:{mean:0.5,lo:0,hi:1,real:1,repeats:20}};
  }
  return docs;
}

test('loads the selected block or one compact year, ranks per block and adds repeats before ranges', async t => {
  const {el,seen,set,click,selectPart,rows}=await openSignals(t,edition());
  const loads=()=>seen.filter(name=>name.startsWith('signals_'));
  assert.deepEqual(loads(),['signals_1.json']);
  assert.equal(el.querySelectorAll('select[data-part] option:not(:disabled)').length,25);
  assert.match(el.querySelector('select[data-part] [value="3"]').textContent,/21[-–]30 · 1 Feb to 12 Feb/);
  assert.match(rows()[0].textContent,/Explained/);
  assert.equal(rows()[0].cells[9].textContent,'2/3');
  await selectPart(3);
  assert.match(el.querySelector('[role=status]').textContent,/Sessions 21[-–]30/i);
  assert.equal(rows()[0].cells[1].textContent,'19 Feb');
  assert.deepEqual(loads(),['signals_1.json','signals_3.json']);
  for (const [next,count,mean,lo,hi] of [[50,5,2.5,2,3],[100,10,5,5,5],[250,25,12.5,12,13]]) {
    await set('next',next);
    assert.match(el.textContent,/Best per 10 sessions/);
    assert.equal(rows().length,count);
    const status=el.querySelector('[role=status]').textContent;
    assert.match(status,new RegExp(`${count} matches.*sessions 1[-–]${next}.*holds.*1 markets? with a match`,'is'));
    assert.ok(el.textContent.includes(`On random dates the same default filter finds about ${Math.round(mean)} market windows (${lo} to ${hi}); on the real dates it finds ${count}.`));
    assert.deepEqual(loads(),['signals_1.json','signals_3.json','signals_year.json']);
  }
  assert.equal(rows()[0].cells[1].textContent,'22 Jan');
  assert.equal(rows()[0].cells[9].textContent,'2/3');
  assert.match(rows()[0].textContent,/Explained/);
  assert.equal(rows().at(-1).cells[1].textContent,'≈ 24 Dec');
  assert.equal(rows().at(-1).cells[2].textContent,'7 Jan 28');
  await click('[data-signal="24"] button');
  assert.match(el.querySelector('.ss-drawer').textContent,/2027-12-24 → 2028-01-07 · 10D/);
  assert.ok(el.querySelector('[data-signal-deep]'));
  await set('research','yes');
  assert.equal(rows().length,1);
  assert.match(rows()[0].textContent,/Explained/);
  await set('research','no');
  assert.equal(rows().length,24); // No replacement from the first block.
  await set('research','all');
  await set('best',0);
  assert.equal(rows().length,50);
  assert.doesNotMatch(el.textContent,/On random dates/);
  assert.equal(rows()[0].cells[1].textContent,'22 Jan');
  await set('sort','date');
  assert.equal(rows()[0].cells[1].textContent,'11 Jan');
  await selectPart(25);
  assert.equal(loads().at(-1),'signals_25.json');
  assert.match(el.textContent,/Best per instrument/);
  assert.equal(el.querySelector('[data-k=sort] .active').dataset.v,'date');
  await set('next',10);
  assert.equal(el.querySelector('select[data-part]').value,'1');
  assert.equal(rows()[0].cells[1].textContent,'11 Jan');
});

test('grouped choices raise the minimum hit and agreement and explain the narrower range', async t => {
  const {el,set}=await openSignals(t,edition());
  await set('hit',70);
  await set('agree',1);
  await set('next',50);
  for (const [key,allowed] of [['hit',[80,90,100]],['agree',[3,4]]]) {
    const group=el.querySelector(`[data-k="${key}"]`);
    assert.deepEqual([...group.querySelectorAll('button')].map(b=>+b.dataset.v),allowed);
    assert.equal(+group.querySelector('.active').dataset.v,allowed[0]);
  }
  assert.match(el.textContent,/70%.*10[- ]session/i);
  assert.doesNotMatch(el.textContent,/On random dates/);
});

test('research uses the exact key or nearest matching direction within three weekdays, including detail', async t => {
  const docs=edition(), series=['A','B','C','D'].map(market);
  for (const s of series) s.moves[0][0]=full(-30); // Monday 11 Jan
  docs['signals_1.json']=grid(...series);
  docs['stories.json'].signals={
    'A|DN|2027-01-06':{verdict:'Near', story:'<script>check</script>'}, // Wednesday
    'B|DN|2027-01-05':{verdict:'Too far'}, // Tuesday
    'B|UP|2027-01-11':{verdict:'Wrong way'},
    'C|DN|2027-01-08':{verdict:'Earlier'},
    'C|DN|2027-01-11':{verdict:'Exact'},
    'D|DN|2027-01-06':{verdict:'Farther'},
    'D|DN|2027-01-12':{verdict:'Closest'}
  };
  const {el,set,click,rows}=await openSignals(t,docs);
  const why=()=>rows().map(r=>r.querySelector('.ss-why').textContent);
  assert.match(why()[0],/Near.*researched for entry 6 Jan/);
  assert.match(why()[1],/not researched yet/i);
  assert.equal(why()[2],'Exact');
  assert.match(why()[3],/Closest.*researched for entry 12 Jan/);
  await set('research','yes');
  assert.equal(rows().length,3);
  assert.doesNotMatch(el.textContent,/On random dates/);
  await click('[data-signal="0"] button');
  assert.match(el.querySelector('.ss-drawer').textContent,/Near.*researched for entry 6 Jan.*<script>check/s);
  assert.ok(!el.querySelector('script'));
  await set('research','no');
  assert.equal(rows().length,1);
  assert.equal(rows()[0].querySelector('button').textContent,'B');
  await set('research','all');
  assert.equal(rows().length,4);
});

test('weekend sessions can inherit weekday research while exact dates, direction and market still matter', async t => {
  const docs=edition(), series=['A','B','C','D'].map(market);
  for (const s of series) {
    s.entries[0]='2027-01-10'; // Sunday session
    s.moves[0][0]=full(30);
  }
  docs['signals_1.json']=grid(...series);
  docs['stories.json'].signals={
    'A|UP|2027-01-08':{verdict:'Friday'},
    'B|UP|2027-01-10':{verdict:'Sunday'},
    'B|UP|2027-01-08':{verdict:'Friday'},
    'C|DN|2027-01-10':{verdict:'Wrong direction'},
    'OTHER|UP|2027-01-10':{verdict:'Wrong market'}
  };
  const {rows,set}=await openSignals(t,docs);
  const why=rows().map(r=>r.querySelector('.ss-why').textContent);
  assert.match(why[0],/Friday.*researched for entry 8 Jan/);
  assert.equal(why[1],'Sunday');
  await set('research','no');
  assert.deepEqual(rows().map(r=>r.querySelector('button').textContent),['C','D']);
});

test('an incomplete grouped edition offers a return to the first checked block', async t => {
  const docs=edition();
  docs['signals_year.json'].parts.pop();
  const {el,rows,set,click}=await openSignals(t,docs);
  await set('next',250);
  assert.match(el.textContent,/Signals unavailable.*edition changed/i);
  assert.equal(rows().length,0);
  await click('[data-first]');
  assert.equal(rows()[0].cells[1].textContent,'22 Jan');
});

test('full match count stays visible while grouped rows expand in batches of 300', async t => {
  const docs=edition(), year=docs['signals_year.json'];
  const first=year.series[0];
  year.series=Array.from({length:13}, (_,i)=>({...first,id:'S'+i}));
  for (const part of year.parts) part.placebo.real=13;
  const {el,rows,set,click}=await openSignals(t,docs);
  await set('next',250);
  assert.equal(rows().length,300);
  assert.match(el.querySelector('[role=status]').textContent,/325 matches/);
  assert.match(el.querySelector('[data-more]').textContent,/Show 300 more/);
  await click('[data-more]');
  assert.equal(rows().length,325);
  assert.ok(!el.querySelector('[data-more]'));
  await click('[data-signal="324"] button');
  assert.match(el.querySelector('.ss-drawer').textContent,/2027-12-24 → 2028-01-07/);
});

test('a failed research download is shown as such and cannot be filtered on', async t => {
  const docs=edition(), stories=docs['stories.json'];
  delete docs['stories.json'];
  const {el,set,click,rows}=await openSignals(t,docs);
  await set('next',250);
  assert.equal(rows().length,25);
  assert.match(rows()[0].querySelector('.ss-why').textContent,/research unavailable/);
  assert.match(el.textContent,/Research unavailable/);
  assert.ok([...el.querySelectorAll('[data-k=research] button')].every(b=>b.disabled));
  docs['stories.json']=stories;
  await click('[data-retry]');
  assert.ok(!el.querySelector('[data-retry]'));
  assert.match(rows()[0].textContent,/Explained/);
  await set('research','yes');
  assert.equal(rows().length,1);
});

test('a market right in each of the last five years is listed apart, once, by either rule', async t => {
  const docs=edition(), year=docs['signals_year.json'], a=year.series[0];
  docs['meta.json'].signal_recent=3;
  const five=(v,rest=-v)=>[...Array(5).fill(v),...Array(5).fill(rest)];
  const s=(id,rows,unit='%')=>({...a, id, name:id, unit, scale:unit==='bp'?10:100, rows});
  docs['signals_recent.json']={version:1, asof:year.asof, holds:[1,2,...holds], lookbacks, series:[
    s('A',[[0,0,1,3,five(60)],[1,0,1,5,five(-60)],[25,1,2,5,five(60)]]),
    s('B',[[0,0,0,3,five(31)],[3,4,8,8,[...five(-80).slice(0,5),-10,-10,-10,10,10,...full(-10,10)]],[240,0,0,3,five(50)]]),
    s('C',[[0,0,0,3,five(29)],[1,1,0,8,[50,50,50,50]]])
  ]};
  const {el,seen,set,click,selectPart}=await openSignals(t,docs);
  const list=name=>[...el.querySelectorAll(`[data-list=${name}] [data-signal]`)].map(r=>
    r.querySelector('.ss-id').textContent+' '+r.cells[3].textContent+' '+r.cells[4].textContent);
  assert.ok(seen.includes('signals_recent.json'));
  assert.deepEqual(list('long'),['A 10D 4/4 ▲']);
  // A up is already on the long record. C misses the size filter, and has a window with only four years.
  assert.deepEqual(list('five'),['B 5D 2/4 ▼','A 1D 2/4 ▼']);
  assert.match(el.querySelector('[role=status]').textContent,/1 match on the long record \+ 2 more on the last 5 years/);
  assert.match(el.querySelector('[data-list=five] [data-signal] td:nth-child(10)').textContent,/8\/8/);
  await click('[data-list=five] [data-signal="1"] button');
  assert.match(el.querySelector('[data-list=five] .ss-drawer').textContent,/A · .*1D/);
  await click('[data-hold="1"]');
  assert.deepEqual(list('five'),['B 5D 2/4 ▼']);
  await click('[data-hold="0"]');
  await selectPart(3);
  assert.deepEqual([list('long').length,list('five').length],[1,0]);
  await set('next',250);
  assert.deepEqual([list('long').length,list('five').length],[25,3]);
  await set('rule','five');
  assert.ok(!el.querySelector('[data-list=long]'));
  assert.equal(list('five').length,3);
  await set('rule','long');
  assert.ok(!el.querySelector('[data-list=five]'));
  await set('rule','both');
  await set('best',0);
  assert.equal(list('five').length,6); // Only the exact window is left out now.
});
