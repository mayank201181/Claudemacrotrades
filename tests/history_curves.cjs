// Local UI and arithmetic tests. All series are generated in memory.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const {readFileSync} = require('node:fs');
const src = readFileSync(require.resolve('../site/history-curves.js'),'utf8');

function setup(t) {
  const {window:w} = new JSDOM('<main></main>', {url:'https://desk.test/',runScripts:'outside-only'});
  t.after(() => w.close());
  const charts = [], downloads = [], shown = [], loaded = [];
  w.HTMLDialogElement.prototype.showModal = function(){ this.open = true; };
  w.HTMLDialogElement.prototype.close = function(){ this.open = false; };
  w.LightweightCharts = {createChart() {
    const item = {lines:[],addSeries(){return {setData:rows => item.lines.push(rows)};},
      subscribeCrosshairMove(){},remove(){item.removed=true;},timeScale(){return {fitContent(){}};}};
    charts.push(item);
    return item;
  }};
  w.MacroDeskHistoryExport = {xlsx:rows => downloads.push(rows)};
  w.eval(src);
  const api = w.MacroDeskCurves;
  const $ = s => w.document.querySelector(s);
  const days = ['1995-02-28','1999-02-26','1999-11-29','2000-01-28','2000-02-28','2000-02-29'];
  const make = (id, unit='%', sub_class='Government curve') => ({
    id,unit,sub_class,asset_class:'Rates',first:days[0],last:days.at(-1),rows:days.length,source:'Fixture',source_url:'https://example.org/' + id,status:'ok',
  });
  const universe = [2,5,10,30].map(n => make('CRV_US_GOV_'+n+'Y',n === 2 ? 'bp' : '%'));
  universe.push(make('US2Y','bp','Government'),make('CRV_US_SWAP_2Y'),make('CRV_US_SWAP_10Y'),make('USD5YSOFR','bp','Swap'),
    make('CRV_UK_GOV_2Y'),make('CRV_US_OIS_5Y'));
  async function load(meta) {
    loaded.push(meta.id);
    const n = Number(meta.id.match(/(\d+)Y/)[1]);
    const d = days.filter(day => !(n === 5 && day === days.at(-1)));
    const c = d.map((_, i) => (n * n + i) / (meta.unit === '%' ? 100 : 1));
    const blank = d.map(() => null);
    return {meta,data:{id:meta.id,d,c,o:blank,l:blank,h:blank,rolls:[]}};
  }
  const args = {meta:universe[0],universe,load,esc:String,showDerived:v => shown.push(v)};
  return {w,$,api,args,make,charts,downloads,shown,loaded,days};
}
test('Dated curves preserve actual sessions, calendar month-end, gaps and raw workbook units',async t => {
  const {api,args,$,w,charts,downloads,loaded,days} = setup(t);
  await api.open(args);
  assert.equal(loaded.length,4);
  assert.ok(loaded.every(id => id.startsWith('CRV_US_GOV_')));
  assert.equal(charts[0].lines.length,5);
  assert.equal(charts[0].lines.at(-1)[1].value,undefined);
  assert.equal($('tbody tr:first-child td:nth-child(2)').textContent,'0.090');
  for (const day of days.filter((_,i) => i !== 4)) assert.ok($('.curve-legend').textContent.includes(day));
  $('[data-curve-xlsx]').click();
  assert.equal(downloads[0].length,4);
  assert.equal(downloads[0][0].meta.unit,'bp');
  assert.equal(downloads[0][0].data.c.at(-1),9);
  assert.equal(downloads[0][1].data.d.length,4);
  const picker = $('[data-asof]');
  picker.value = '1999-02-28';
  picker.dispatchEvent(new w.Event('change'));
  assert.equal(charts.length,2);
  assert.ok(charts[0].removed);
  assert.equal(loaded.length,4);
  assert.match($('.curve-legend').textContent,/1999-02-26/);
  api.close();
  assert.equal($('.history-curves'),null);
});
for (const [key, expected] of [['2s10s',96],['5s30s',875],['2s5s10s',-54]]) {
  test(key + ' uses common dates and normalises percent and bp with no separate fetch',async t => {
    const {api,args,$,shown,loaded,days} = setup(t);
    await api.open(args);
    $('[data-shape="'+key+'"]').click();
    const {meta,data} = shown[0];
    assert.equal(meta.unit,'bp');
    assert.ok(meta.source_url.startsWith('https://example.org/'));
    assert.ok(meta.source_note.includes('https://example.org/'));
    assert.equal(data.id,meta.id);
    assert.ok(data.o.every(x => x === null));
    assert.ok(data.c.every(x => x === expected));
    assert.equal(meta.last,key === '2s10s' ? days.at(-1) : days.at(-2));
    assert.equal(meta.stale,key === '2s10s' ? 0 : 1);
    assert.equal(loaded.length,4);
  });
}
test('A54 and DTCC tenor nodes belong to the correct floating index', t => {
  const {api,args,make} = setup(t);
  const universe = [...args.universe,make('CRV_EU_SWAP_2Y'),make('CRV_EU_SWAP6M_2Y'),
    make('EUR5YESTR','bp','Swap'),make('EUR5YEURIBOR6M','bp','Swap')];
  const ids = id => Array.from(api.members(universe.find(x => x.id === id),universe),x => x.meta.id);
  assert.deepEqual(ids('USD5YSOFR'),['CRV_US_SWAP_2Y','USD5YSOFR','CRV_US_SWAP_10Y']);
  assert.deepEqual(ids('EUR5YEURIBOR6M'),['CRV_EU_SWAP6M_2Y','EUR5YEURIBOR6M']);
  assert.deepEqual(ids('EUR5YESTR'),['CRV_EU_SWAP_2Y','EUR5YESTR']);
  assert.deepEqual(ids('US2Y'),['US2Y']);
});
test('Missing leg disables only dependent spreads and browser back tears down chart', async t => {
  const {api,args,$,w,charts} = setup(t);
  await api.open({...args,load:m => { if (m.id.endsWith('_5Y')) throw Error('down'); return args.load(m); }});
  assert.match($('[data-issue]').textContent,/5Y unavailable/);
  assert.ok($('[data-shape="2s5s10s"]').disabled);
  assert.ok(!$('[data-shape="2s10s"]').disabled);
  w.history.replaceState({},'');
  w.dispatchEvent(new w.PopStateEvent('popstate'));
  assert.ok(charts[0].removed);
  assert.equal($('.history-curves'),null);
});

test('Legacy real and inflation entry points use the labelled official family and retain the earlier date',async t => {
  const {api,args,$,w,make,days,shown} = setup(t);
  const universe = [...args.universe,make('DFII10','bp','US rates'),make('T10YIE','bp','US rates'),
    make('UKREAL10Y','bp','UK rates'),make('UKBE10Y','bp','UK rates')];
  for (const cc of ['US','UK']) for (const kind of ['REAL','BE']) {
    universe.push(...[5,10,20,cc==='US' ? 30 : 25].map(n=>make('CRV_'+cc+'_'+kind+'_'+n+'Y')));
  }
  for (const [id,family] of [['DFII10','US_REAL'],['T10YIE','US_BE'],['UKREAL10Y','UK_REAL'],['UKBE10Y','UK_BE']]) {
    const group = api.members(universe.find(m => m.id === id),universe);
    assert.deepEqual(Array.from(group,m=>m.meta.id),[5,10,20,family.startsWith('US_') ? 30 : 25].map(n=>'CRV_'+family+'_'+n+'Y'));
  }
  await api.open({...args,universe,meta:universe.find(m=>m.id==='UKBE10Y'),asOf:'1990-01-01'});
  assert.match($('[data-convention]').textContent,/RPI-linked.*spot/);
  assert.equal($('[data-asof]').value,'1990-01-01');
  assert.match($('[data-issue]').textContent,/No observed nodes/);
  assert.doesNotMatch($('.curve-legend').textContent,/1995-02-28/);
  assert.equal($('[data-shape="5s30s"]').disabled,true);
  api.close();
  await api.open({...args,universe,meta:universe.find(m=>m.id==='DFII10'),asOf:'1990-01-01'});
  assert.equal($('[data-shape="5s30s"]').disabled,true);
  $('[data-asof]').value = days[3];
  $('[data-asof]').dispatchEvent(new w.Event('change'));
  $('[data-shape="5s30s"]').click();
  assert.equal(shown[0].data.d.at(-1),days[3]);
});
