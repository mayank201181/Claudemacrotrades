// node --test research/c06/g7_tabs.cjs
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const {JSDOM} = require('../../tests/node_modules/jsdom');

function setup(iso='2026-12-16T20:31Z') {
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  w.Date.now = () => Date.parse(iso);
  w.eval(fs.readFileSync('site/cftc.js','utf8'));
  w.eval(fs.readFileSync('site/positioning.js','utf8'));
  return w;
}

test('15:30 New York and holiday moves, stale clock starts with the first missed release', () => {
  const status = setup().MacroDeskCftc.freshness;
  assert.equal(status('2026-12-08').state, 'late');
  assert.equal(status('2026-12-08', new Date('2026-12-20T12:00Z')).state, 'stale');
  assert.equal(status('2026-12-08', new Date('2026-12-23T21:00Z')).days, 7);
  assert.equal(status('2027-03-15', new Date('2027-03-17T19:30Z')).exp, '2027-03-15');
  assert.equal(status('2027-06-14', new Date('2027-06-18T21:00Z')).state, 'ok');
  assert.equal(status('2027-06-14', new Date('2027-06-21T19:30Z')).state, 'late');
  assert.equal(status('2027-11-08', new Date('2027-11-12T21:00Z')).state, 'ok');
  assert.equal(status('2027-12-27', new Date('2027-12-31T21:00Z')).state, 'ok');
  assert.equal(status('2026-12-99').state, 'unverified');
});

const flush = () => new Promise(resolve => setImmediate(resolve));
const dependencies = {esc: String, active: () => true, store: () => null};
const sample = (date, net) => {
  const g = Object.fromEntries(['lev','am','dealer','nc','cm'].map(k => [k,{net,p3y:95,fz:3}]));
  const r = {key:'UNIT', name:'Synthetic', code:'T', asset:'FX', report:'tff', d:date, oi:500, g, flow_leg:'Mon vs Tue (transition only)'};
  return {meta:{generated:date+'T21:00Z',report_date:date,source:'synthetic'},rows:[r]};
};
const series = (date,net) => ({UNIT:{d:['2026-12-01',date],oi:[400,500],
  ...Object.fromEntries(['lev','am','dealer','nc','cm'].map(k => [k,[1,net]]))}});
async function table(fetch) {
  const w = setup(), el = w.document.querySelector('main');
  w.fetch = async url => ({ok:true,json:async()=>fetch(url.includes('hist.json'))});
  const render = () => w.MacroDeskCftc.render(el, dependencies);
  render(); await flush();
  return {el, w, render, click: async sel => {el.querySelector(sel).click(); await flush();}};
}
test('missing current category, sparse spans and lagging markets cannot make the summary', async () => {
  const latest = sample('2026-12-14',4);
  const r = latest.rows[0];
  r.g.nc.net = null; // tolerate older files with a prior percentile
  r.spans = {'3y':{reports:156,weeks:260}};
  const older = sample('2026-12-08',5).rows[0];
  older.key = 'LAG';
  latest.rows.push(older);
  const {el} = await table(() => latest);
  assert.deepEqual([...el.querySelectorAll('.stat .v')].slice(1).map(x=>x.textContent),['0','0','0']);
  assert.match(el.textContent,/156 reports in 260 weeks/);
  assert.match(el.textContent,/Incomplete groups/);
  assert.match(el.querySelector('tr[data-id=UNIT]').textContent,/2026-12-14/);
});
test('sparse flow, net/OI and OI windows do not disqualify a complete net rank', async () => {
  const latest = sample('2026-12-14',4), r = latest.rows[0];
  r.oi_spans = {'3y':{reports:156,weeks:157}};
  r.g.lev.flow_span = {reports:157,weeks:158};
  r.g.lev.poi_span = r.oi_spans['3y'];
  const {el} = await table(() => latest);
  assert.deepEqual([...el.querySelectorAll('.stat .v')].slice(1).map(x=>x.textContent),['1','1','0']);
  const text = el.querySelector('tr[data-id] td').textContent;
  assert.match(text,/Flow 156 changes from 157 reports in 158 weeks/);
  assert.match(text,/Net %OI 3y 156 reports in 157 weeks/);
  assert.match(text,/· OI 3y 156 reports in 157 weeks/);
});
test('Refresh requests a new chart and a late response cannot poison the replacement', async () => {
  let finish, count = 0;
  const {el,click} = await table(history => !history ? sample('2026-12-14',4)
    : ++count === 1 ? new Promise(done=>{ finish=done; }) : series('2026-12-14',4));
  await click('tr.click');
  await click('#cfRefresh');
  assert.ok(el.querySelector('svg[role=img]'));
  finish(series('2026-12-08',1)); await flush();
  await click('#cfO button');
  assert.ok(el.querySelector('svg[role=img]'));
  assert.equal(count,2);
});
test('same-date revision or different chart date fails closed', async () => {
  for (const date of ['2026-12-08','2026-12-14']) {
    const {el,click} = await table(history => history ? series(date,1) : sample('2026-12-14',4));
    await click('tr.click');
    assert.match(el.textContent,/Table and history differ/);
    assert.equal(el.querySelector('svg[role=img]'),null);
  }
});
test('no false chart endpoints when gross exposure or OI is unavailable', async () => {
  const doc = sample('2026-12-14',4), h = series('2026-12-14',4);
  doc.rows[0].spark = [1,2,3,null];
  doc.rows[0].g.lev.net = null;
  doc.rows[0].oi = null;
  h.UNIT.lev[1] = null;
  h.UNIT.oi = [null,null];
  const {el,click} = await table(history => history ? h : doc);
  assert.equal(el.querySelector('tr[data-id] svg'),null);
  await click('tr.click');
  assert.match(el.querySelector('svg[role=img]').textContent,/OI —/);
});
test('automatic cache expiry reloads the expanded chart', async () => {
  let count = 0;
  const {el,click,render,w} = await table(history => history ? series('2026-12-14',++count) : sample('2026-12-14',count+1));
  await click('tr.click');
  const future = w.Date.now() + 31*60000;
  w.Date.now = () => future;
  render(); await flush();
  assert.equal(count,2);
  assert.ok(el.querySelector('svg[role=img]'));
});

const cot = (d, extra={}) => ({label:'CFTC synthetic', id:'unit', kind:'spec', market:'FX_UNIT', asset:'UNIT',
  f:'W', d, v:3, pct:.94, ext:1, read:'most long UNIT in 3 years', stale:false, ...extra});
async function board(snapshots, history={}, time='2026-12-16T20:31Z') {
  const w = setup(time), el = w.document.querySelector('main');
  const rpc = async name => {
    if (name !== 'dash_positioning') return history;
    const data = snapshots.shift();
    if (!data) throw new Error('fixture failure');
    return {asof:time, ...data};
  };
  w.MacroDeskPositioning.render(el, {...dependencies,rpc});
  await flush();
  return {el, click:async sel=>{el.querySelector(sel).click(); await flush();}};
}
test('a prior COT report cannot hide behind the newest date in the Positioning header', async () => {
  const {el} = await board([{rows:[cot('2026-12-08'),cot('2026-12-14',{id:'new'})]}]);
  assert.match(el.textContent,/2026-12-08 → 2026-12-14/);
  assert.match(el.querySelector('tr[data-series=unit] td').textContent,/LATE · expected 2026-12-14/);
  assert.equal(el.querySelectorAll('tr[data-jump]').length,1);
  assert.equal(el.querySelector('tr[data-jump]').dataset.jump,'new');
  assert.doesNotMatch(el.textContent,/most long UNIT|10y pct/);
  assert.match(el.textContent,/top decile over 3 years/);
});
test('four prior reports cannot span three ISO weeks or exceed the calendar capacity', async () => {
  for (const extra of [{d4:'2026-11-24'}, {n3:160}]) {
    const {el} = await board([{rows:[cot('2026-12-14',extra)]}]);
    assert.match(el.textContent,/Mixed CFTC cadence/);
    assert.doesNotMatch(el.textContent,/What stands out/);
    assert.equal(el.querySelector('tr[data-series] svg'),null);
  }
  const {el} = await board([{rows:[cot('2026-12-14',{d4:'2026-11-17',n3:156})]}]);
  assert.match(el.textContent,/What stands out/);
});
test('unverifiable or expired refresh does not replace valid rows or assert fresh counts', async () => {
  const first = {rows:[cot('2026-12-14')]};
  const {el,click} = await board([first,{asof:'bad',rows:[cot('2026-12-08')]},
    {asof:'2027-01-01T00:00Z',rows:[cot('2026-12-08')]}]);
  for (let i=0; i<2; i++) {
    await click('#posRefresh');
    assert.match(el.textContent,/previous snapshot/);
    assert.equal(el.querySelector('.stat .v').textContent,'—');
    assert.match(el.querySelector('tr[data-series]').textContent,/2026-12-14/);
    assert.doesNotMatch(el.textContent,/Invalid Date|What stands out/);
  }
  const empty = await board([]);
  assert.match(empty.el.textContent,/computation time unavailable/);
  assert.doesNotMatch(empty.el.textContent,/Invalid Date/);
  const expired = await board([{...first,asof:'2026-12-16T17:00Z'}]);
  assert.equal(expired.el.querySelector('.stat .v').textContent,'—');
});
test('US daily series do not acquire a lag at Singapore midnight, local ones still can', async () => {
  const daily = {id:'unit',market:'EQ_SPX',asset:'UNIT',kind:'sentiment',d:'2026-12-15',f:'D'};
  const snapshot = {rows:[daily,{...daily,market:'EQ_KOSPI',id:'kr'}]};
  const {el} = await board([snapshot],{},'2026-12-16T17:30Z');
  assert.doesNotMatch(el.querySelector('tr[data-series=unit]').textContent,/stale by/);
  assert.match(el.querySelector('tr[data-series=kr]').textContent,/stale by 1 day/);
  const after = await board([snapshot],{},'2026-12-16T21:30Z');
  assert.match(after.el.querySelector('tr[data-series=unit]').textContent,/stale by 1 day/);
});
test('Positioning does not chart a same-day revision or two observations in the same week', async () => {
  for (const points of [[['2026-12-08',1],['2026-12-14',2]],
    [['2026-12-07',1],['2026-12-08',2],['2026-12-14',3]]]) {
    const {el,click} = await board([{rows:[cot('2026-12-14')]}],{pts:points});
    await click('tr[data-series]');
    assert.match(el.textContent,/Chart unavailable/);
    assert.equal(el.querySelector('svg[role=img]'),null);
  }
});

// No second render() call. Advance either the visible tab's own timer or a
// suspended tab's visibility event, including across a release inside the TTL.
function heldOpen(start) {
  const w = setup(start), el = w.document.querySelector('main'), timers = new Map();
  let hidden = false, seq = 0, active = true;
  Object.defineProperty(w.document,'hidden',{get:()=>hidden});
  w.setTimeout = fn => { timers.set(++seq,fn); return seq; };
  w.clearTimeout = id => timers.delete(id);
  async function advance(ms, visibility) {
    const now = w.Date.now() + ms;
    w.Date.now = () => now;
    if (visibility !== undefined) {
      hidden = !visibility;
      w.document.dispatchEvent(new w.Event('visibilitychange'));
    } else for (const [id,fn] of [...timers]) { timers.delete(id); fn(); }
    await flush();
    assert.ok(timers.size <= 1);
  }
  return {w, el, advance, deps:{...dependencies,active:()=>active},
    leave:async()=>{active=false;await advance(60000);assert.equal(timers.size,0);w.close();}};
}

test('an open COT table loses its current label on release and picks up the report after cache expiry', async () => {
  const {w,el,advance,deps,leave} = heldOpen('2026-12-16T20:29Z');
  let reads=0;
  w.fetch=async()=>({ok:true,json:async()=>sample(++reads<3?'2026-12-08':'2026-12-14',1)});
  w.MacroDeskCftc.render(el,deps);await flush();
  assert.match(el.querySelector('.stat .s').textContent,/current/);
  await advance(60000);
  assert.equal(reads,2);
  assert.match(el.querySelector('.stat .s').textContent,/LATE/);
  assert.equal(el.querySelectorAll('.stat .v')[1].textContent,'—');
  await advance(60000,false);
  await advance(31*60000);
  assert.equal(reads,2);
  await advance(0,true);
  assert.equal(reads,3);
  assert.match(el.querySelector('.stat .s').textContent,/current/);
  await leave();
});

test('Positioning on resume checks the release. Expiry hides old counts even inside a fresh client cache', async () => {
  const {w,el,advance,deps,leave} = heldOpen('2026-12-16T20:29Z');
  let reads=0;
  const rpc=async()=>({asof:new Date(w.Date.now()-89*60000).toISOString(),
    rows:[cot(++reads===1?'2026-12-08':'2026-12-14')]});
  w.MacroDeskPositioning.render(el,{...deps,rpc});await flush();
  assert.ok(el.querySelector('[data-jump]'));
  await advance(0,false);
  await advance(2*60000,true);
  assert.equal(reads,2);
  assert.match(el.querySelector('[data-jump]').textContent,/2026-12-14/);
  await advance(2*60000);
  assert.equal(reads,2);
  assert.equal(el.querySelector('.stat .v').textContent,'—');
  assert.equal(el.querySelector('[data-jump]'),null);
  await leave();
});

test('matching history can prove duplicate weeks outside the last four lags. A new snapshot can clear them', async () => {
  const w = setup('2027-01-22T21:30Z'), el = w.document.querySelector('main');
  let version=0;
  const row=cot('2027-01-20',{n3:126,d4:'2026-12-23'});
  function series() {
    const first=Date.parse('2026-12-14'), end=Date.parse(row.d);
    const dates=Array.from({length:row.n3},(_,i)=>end-(row.n3-1-i)*7*86400000)
      .map(t=>t<first?t-86400000:t);
    if (!version) dates[0]=first;
    return dates.sort((a,b)=>a-b).map((t,i)=>[new Date(t).toISOString().slice(0,10),
      i<117?0:i===117||i===dates.length-1?row.v:row.v+1]);
  }
  const rpc=async name=>name==='dash_positioning' ?
    {rows:[row],asof:new Date(w.Date.now()-(1-version)*60000).toISOString()} :
    {id:row.id,pts:series()};
  w.MacroDeskPositioning.render(el,{...dependencies,rpc});await flush();
  assert.ok(el.querySelector('[data-jump]'));
  el.querySelector('tr[data-series]').click();await flush();
  assert.equal(el.querySelector('[data-jump]'),null);
  assert.match(el.querySelector('tr[data-series]').textContent,/Mixed CFTC cadence/);
  assert.equal(el.querySelector('.stat .v').textContent,'0');
  el.querySelector('#posRefresh').click();await flush();
  assert.equal(el.querySelector('[data-jump]'),null);
  version++;
  el.querySelector('#posRefresh').click();await flush();
  assert.ok(el.querySelector('[data-jump]'));
  assert.ok(el.querySelector('svg[role=img]'));
});

test('unrelated history cannot disqualify an otherwise eligible cached signal', async () => {
  const row=cot('2026-12-14',{n3:126});
  for (const history of [{id:'other'}, {id:row.id}]) {
    const {el,click}=await board([{rows:[row]}],{...history,
      pts:[['2026-12-07',1],['2026-12-08',2],[row.d,row.v]]});
    await click('tr[data-series]');
    assert.match(el.textContent,/Chart unavailable/);
    assert.ok(el.querySelector('[data-jump]'));
  }
});
