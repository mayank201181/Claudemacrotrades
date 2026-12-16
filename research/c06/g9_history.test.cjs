// Generated closes and dates only. Run with the History suite from repository root.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {createRequire} = require('node:module');
const {JSDOM} = createRequire(require.resolve('../../tests/package.json'))('jsdom');
const seed = 20261216;
const year = Math.floor(seed/10000);
const date = d => new Date(Date.UTC(year, 11, d)).toISOString().slice(0,10);
function setup(t) {
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  t.after(() => w.close());
  Object.assign(w,{TextEncoder,Blob});
  for (const file of ['history','history-curves','history-export']) {
    w.eval(readFileSync(require.resolve('../../site/'+file+'.js'),'utf8'));
  }
  return w;
}
const release = {lag:3, due:date(1), at:[[date(7)+'T12:00:00Z',4]]};
function leg(tenor, unit='%') {
  const id = 'CRV_UK_GOV_'+tenor;
  const d = [date(-120), date(-110), date(1)];
  const meta = {id,asset_class:'Rates',unit,first:d[0],last:d.at(-1),source:'Mock',
    prefix:'Alternate',prefix_last:d[1],primary_first:d[2],cadence:'daily',calendar:'GBP',
    next:[date(7)+'T18:00:00Z'],allowances:[1],normal_lag:1,raw_lag:3,release,rows:d.length};
  const c = [0.2,0,-0.2].map(x => unit==='bp' ? x*100 : x+1);
  const blank = c.map(() => null);
  return {tenor,meta,market:'UK',family:'GOV',lookup:new Map(d.map((v,i)=>[v,i])),
    data:{id,d,c,o:blank,h:blank,l:blank,rolls:[]}};
}

test('Shared release time survives the curve calculation, including a pause and a catch-up', t => {
  const w = setup(t), inputs = [leg('2Y','bp'), leg('10Y')];
  const spread = w.MacroDeskCurves.derived(inputs,'2s10s');
  assert.ok(spread.data.c.every(x => x === 100));
  assert.equal(spread.meta.stale, 0);
  const clock = w.MacroDeskHistory.timing;
  const cut = Date.parse(release.at[0][0]);
  for (const time of [cut-1, cut, cut+1]) {
    assert.equal(clock(spread.meta,time).overdue, clock(inputs[0].meta,time).overdue);
  }
  inputs[1].meta.release = undefined;
  assert.equal(w.MacroDeskCurves.derived(inputs,'2s10s').meta.release, undefined);
});

test('Curve export retains index source ranges, actual extract end and missing tenor', async t => {
  const w = setup(t), input = leg('2Y'), missing = leg('10Y');
  delete missing.data;
  delete missing.lookup;
  const {d} = input.data;
  const items = w.MacroDeskCurves.workbookItems([input,missing],[{label:'As of',day:d[1]}]);
  assert.equal(items.length, 2);
  const exporter = w.MacroDeskHistoryExport;
  const csv = await exporter.csvFile(items[0]).text();
  const xml = await exporter.workbook(items).text();
  for (const body of [csv,xml]) {
    assert.ok(body.includes(d[0]+' – '+d[1]));
    assert.ok(body.includes('Extract through '+d[1]));
  }
  assert.ok(xml.includes('Load failed') && xml.includes(missing.meta.id));
  assert.ok(xml.includes('No observations in extract'));
});

test('Sparse prints annualise only adjacent moves. Friday to Monday counts, a monthly jump does not', async t => {
  const w = setup(t);
  const input = leg('5Y','bp');
  let friday = 1;
  while (new Date(date(friday)).getUTCDay() !== 5) friday++;
  const d = [friday-30,friday,friday+3,friday+4].map(date);
  const c = [150,0,2,1], blank = d.map(() => null);
  const meta = {...input.meta, name:'Generated', aliases:'Generated', region:'Test', first:d[0],last:d.at(-1),
    cadence:'print',release:undefined,rows:d.length,bar_type:'close',status:'ok',sha256:'a'.repeat(64)};
  const data = {id:meta.id,d,c,o:blank,h:blank,l:blank,rolls:[]};
  w.matchMedia = () => ({matches:true});
  w.fetch = async path => ({ok:true,json:async () => path.includes('?') ? data : {series:[meta],version:1,asof:d.at(-1)}});
  const el = w.document.querySelector('main');
  await w.MacroDeskHistory.render(el,{esc:String, active:() => true,
    session:async () => ({user:{id:'fixture'},access_token:'fixture'})});
  el.querySelector('[data-table]').click();
  await new Promise(setImmediate);
  const label = el.querySelector('.hist-summary div:nth-child(2) dd').textContent;
  assert.ok(label.includes((3 * Math.sqrt(252/2)).toFixed(2)+' bp'));
  assert.match(label,/2 daily moves · 1 gap/);
});
