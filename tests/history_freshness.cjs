// All observations and publication clocks are generated locally. No vendor I/O.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');
const src = file => readFileSync(require.resolve('../site/' + file), 'utf8');
const settle = () => new Promise(resolve => setImmediate(resolve));
const cutoffs = ['2001-12-24T22:00:00Z','2001-12-26T22:00:00Z','2001-12-27T22:00:00Z'];

function series(id, raw, normal, cadence = 'daily', status = 'ok', empty = false) {
  const forward = id.startsWith('FWD_');
  const days = Array.from({length:2}, (_,i) =>
    new Date(Date.UTC(2001,11,20 + i - raw)).toISOString().slice(0,10));
  return {
    id, name:id, aliases:id, asset_class:forward ? 'FX' : 'Rates', sub_class:forward ? 'TRADED' : 'Swap',
    source:'Fixture', unit:forward ? 'pips' : 'bp', bar_type:'close', region:'Test',
    last:empty ? '' : days[1], first:empty ? '' : days[0], rows:empty ? 0 : 2,
    sha256:empty ? '' : 'a'.repeat(64), status, cadence, raw_lag:raw, normal_lag:normal,
    stale:cadence === 'print' ? 0 : Math.max(0, raw - normal),
    next:cutoffs, allowances:cutoffs.map(() => normal),
  };
}

async function setup(t, rows) {
  const dom = new JSDOM('<main></main>',{url:'https://desk.test/',runScripts:'outside-only'});
  const w = dom.window;
  t.after(() => w.close());
  const $ = s => w.document.querySelector(s);
  const timers = new Set(), requests = [];
  w.setInterval = fn => { timers.add(fn); return fn; };
  w.clearInterval = fn => timers.delete(fn);
  let now = Date.parse('2001-12-23T22:00:00Z');
  w.Date.now = () => now;
  const advance = date => { now = Date.parse(date); for (const f of timers) f(); };
  w.matchMedia = () => ({matches:true});
  w.fetch = async path => {
    const id = new URL(path,w.location.href).searchParams.get('id');
    requests.push(id);
    if (!id) return {ok:true,json:async () => ({version:1,asof:'2001-12-21',series:rows})};
    const meta = rows.find(m => m.id === id);
    assert.ok(meta.rows);
    const d = meta.rows === 1 ? [meta.last] : [meta.first,meta.last], c = d.map((_,i) => i + 1);
    const blank = d.map(() => null);
    return {ok:true,json:async () => ({id,d,c,o:blank,h:blank,l:blank,rolls:[]})};
  };
  w.eval(src('history.js'));
  const fill = (selector,value) => {
    const node = $(selector);
    node.value = value;
    node.dispatchEvent(new w.Event(node.type === 'search' ? 'input' : 'change',{bubbles:true}));
  };
  const session = async () => ({user:{id:'fixture'},access_token:'fixture'});
  await w.MacroDeskHistory.render($('main'), {esc:v => String(v ?? ''), session, active:()=>true});
  return {
    $,w,advance,requests,fill,search:s => fill('input[type=search]',s),filter:s => fill('[data-status]',s),
    text:id => $('.hist-row [data-open="' + id + '"]')?.textContent,
    inspect:() => $('.hist-caption').textContent, health:() => $('[data-health]').textContent,
  };
}

test('Normal release lag is visible and only excess sessions count after a missed run', async t => {
  const daily = series('D',1,1);
  const weekly = {...series('W',3,3,'weekly'),allowances:[4,5,1]};
  const monthly = {...series('M',16,16,'monthly'),allowances:[17,18,19]};
  const {$,advance,health,text,inspect,filter} = await setup(t,[daily,weekly,monthly]);
  assert.match(text('D'),/last 2001-12-20 \(normal T\+1\).*raw lag 1 session/);
  assert.match(text('W'),/weekly/);
  assert.match(text('M'),/monthly/);
  assert.match(health(),/0 stale/);
  $('[data-table=D]').click();
  await settle();
  assert.match(inspect(),/normal T\+1/);
  advance('2001-12-24T21:59:59Z');
  assert.doesNotMatch(inspect(),/stale/);
  advance(cutoffs[0]);
  assert.match(inspect(),/raw lag 2 sessions.*stale by 1 session/);
  assert.match(text('D'),/stale by 1 session/);
  assert.match(text('W'),/normal T\+4/);
  assert.match(text('M'),/normal T\+17/);
  assert.match(health(),/1 stale/);
  advance('2001-12-25T23:00:00Z'); // No on-calendar close on the exchange holiday.
  assert.match(inspect(),/stale by 1 session/);
  advance(cutoffs[1]);
  assert.match(inspect(),/raw lag 3 sessions.*stale by 2 sessions/);
  filter('stale');
  assert.equal(text('W'),undefined);
  advance(cutoffs[2]);
  assert.match(text('W'),/stale by 5\+ sessions beyond normal T\+1/);
  assert.match(health(),/2 stale/);
  assert.equal(text('M'),undefined);
});

test('Illiquid prints move to the bottom after 60 sessions, remain searchable and never count as stale',async t => {
  const rows = [series('IV',60,0,'print'),series('SWAP',61,0,'print','failed'),
    {...series('ARCHIVE',0,0,'archive'),next:[],allowances:[]},series('FWD_USDINR_1M_T',0,0,'print','no_prints',true),
    series('THIN',0,0,'print','below_depth',true),series('BELOW',4,0,'print','below_depth')];
  const {$,advance,health,text,inspect,filter,search,requests} = await setup(t,rows);
  assert.match(health(),/0 stale · 1 failed/);
  assert.match(text('IV'),/last print .*raw lag 60 sessions/);
  assert.doesNotMatch(text('IV'),/stale|illiquid/);
  assert.match(text('BELOW'),/last print .*below print threshold/);
  assert.doesNotMatch(text('ARCHIVE'),/stale/);
  assert.match(text('SWAP'),/illiquid/);
  assert.match(text('THIN'),/below print threshold/);
  assert.match(text(rows[3].id),/no prints/);
  $('[data-table=IV]').click();
  await settle();
  advance(cutoffs[0]);
  assert.match(inspect(),/last print .*raw lag 61 sessions.*illiquid/);
  assert.doesNotMatch(inspect(),/stale/);
  assert.match(text('IV'),/illiquid/);
  search('iv');
  assert.match(text('IV'),/illiquid/);
  search('usdinr');
  assert.match(text(rows[3].id),/no prints/);
  assert.doesNotMatch(text(rows[3].id),/failed/);
  assert.equal($('.hist-row [data-table]'),null);
  search('');
  filter('failed');
  assert.match(text('SWAP'),/illiquid.*fetch failed/);
  filter('sparse');
  assert.match(text('THIN'),/below print threshold/);
  assert.match(text('BELOW'),/below print threshold/);
  filter('illiquid');
  assert.match(text('SWAP'),/illiquid/);
  assert.match(text('IV'),/illiquid/);
  assert.deepEqual(requests,[null,'IV']);
  assert.match(health(),/0 stale · 1 failed/);
});

test('Blocked publisher and true source outages stay visible even with no observations',async t => {
  const rows = [series('NZON',2,1,'daily','blocked'),series('EMPTY',0,0,'daily','blocked',true),
    series('FWD_USDMXN_3M_T',0,0,'print','failed',true),series('FX',0,0,'daily','mismatch'),
    series('FWD_USDCNY_1M_O',0,0,'daily','unavailable',true)];
  const {$,text,health,inspect,filter} = await setup(t,rows);
  assert.match(text('NZON'),/stale by 1 session.*publisher blocked \(HTTP 403\)/);
  assert.match(text('EMPTY'),/publisher blocked \(HTTP 403\)/);
  assert.match(text(rows[2].id),/fetch failed/);
  assert.match(text('FX'),/source mismatch/);
  assert.match(text(rows[4].id),/fetch failed/);
  assert.match(health(),/1 stale · 4 failed/);
  $('[data-table=NZON]').click();
  await settle();
  assert.match(inspect(),/last 2001-12-19.*publisher blocked \(HTTP 403\)/);
  filter('failed');
  assert.equal(text('FX'),undefined);
  assert.ok(text('NZON'));
  assert.ok(text(rows[4].id));
});

test('Overlay and local workbook both retain the print date and illiquid flag',async t => {
  const m = series('OLD',61,0,'print');
  const {w,$,search} = await setup(t,[m]);
  w.HTMLDialogElement.prototype.showModal = function(){this.open = true;};
  w.HTMLDialogElement.prototype.close = function(){this.open = false;};
  w.eval(src('history-chart.js'));
  search('old');
  $('[data-open=OLD]').click();
  await settle();
  const title = $('.history-chart .hist-banner').textContent;
  assert.match(title,/last print .*raw lag 61 sessions.*illiquid/);
  assert.doesNotMatch(title,/stale/);
  w.MacroDeskHistoryChart.close();
  Object.assign(w,{TextEncoder, Blob});
  w.eval(src('history-export.js'));
  const data = {id:m.id,d:[m.last],c:[1],o:[null],h:[null],l:[null]};
  const workbook = await w.MacroDeskHistoryExport.workbook([{meta:m,data}]).text();
  assert.match(workbook,/last print .*raw lag 61 sessions.*illiquid/);
  assert.doesNotMatch(workbook,/stale by/);
});

test('G. Partition before pagination and keep current first through exact search, class, region and status filters',async t => {
  const late = series('YEN',4,1);
  const records = [late,series('IV',61,0,'print'),series('UPDATE',1,1,'daily','failed'),
    series('NEVER',0,0,'print','no_prints',true),series('RARE',4,0,'print','below_depth'),
    series('CURRENT',1,1),series('PRINTED',59,0,'print'),series('CHECK',0,0,'daily','mismatch')];
  const fixtures = Array.from({length:41},(_,i)=>({...series('ROW'+i,0,0),region:'Other'}));
  const {$,w,fill,search,filter,advance} = await setup(t,[...records.map(m=>({...m,aliases:'yen'})),...fixtures]);
  const ids = () => Array.from(w.document.querySelectorAll('.hist-row [data-open]'),b=>b.dataset.open);
  const muted = () => Array.from(w.document.querySelectorAll('.hist-row[data-muted=true] [data-open]'),b=>b.dataset.open);
  assert.equal(ids().length,40);
  assert.deepEqual(muted(),[]);
  $('[data-more]').click();
  const bottom = ['YEN','IV','UPDATE','NEVER','RARE'];
  assert.deepEqual(ids().slice(-5),bottom);
  assert.deepEqual(muted(),bottom);
  assert.ok($('[data-open=NEVER]').disabled);
  assert.ok(!$('[data-open=IV]').disabled);
  assert.equal($('[data-open=CHECK] .hist-banner'),null);
  assert.equal($('[data-open=PRINTED] .hist-banner'),null);
  const order = ['CURRENT','PRINTED','CHECK',...bottom];
  search('yen');
  assert.deepEqual(ids(),order); // Exact ID is stale, other matches are current.
  const charts = [];
  w.MacroDeskHistoryChart = {open:({meta}) => charts.push(meta.id)};
  $('input[type=search]').dispatchEvent(new w.KeyboardEvent('keydown',{key:'Enter'}));
  await settle();
  assert.deepEqual(charts,['YEN']);
  $('[data-class=Rates]').click();
  assert.deepEqual(ids(),order);
  fill('[aria-label=Region]','Test');
  search('');
  assert.deepEqual(ids(),order);
  filter('attention');
  assert.deepEqual(ids(),bottom);
  filter('stale');
  assert.deepEqual(ids(),['YEN']);
  filter('all');
  advance(cutoffs[0]);
  assert.equal(ids()[0],'PRINTED');
  assert.ok(muted().includes('CURRENT'));
  assert.equal($('.hist-divider').textContent,'Needs attention');
});

test('G. Traded forwards keep sparse and failed tickers below live matches through origin and tenor filters',async t => {
  const old = 'FWD_USDINR_1M_T', fresh = 'FWD_USDKRW_1M_T', noPrints = 'FWD_USDCLP_1M_T';
  const {$,w,fill,search} = await setup(t,[series(old,61,0,'print'),series(noPrints,0,0,'print','no_prints',true),
    series('FWD_USDMXN_3M_T',0,0,'print','unavailable',true),series(fresh,0,0,'print'),series('D',0,0)]);
  $('[data-class=Forwards]').click();
  fill('[aria-label="Forward origin"]','T');
  fill('[aria-label="Forward tenor"]','1M');
  search('USD');
  assert.deepEqual(Array.from(w.document.querySelectorAll('.hist-row [data-open]'),b=>b.dataset.open),[fresh,old,noPrints]);
  assert.match($('[data-open='+noPrints+']').textContent,/no prints/);
});

test('H. One banner on search result, detail and chart matches CSV, Excel instrument and Closes cells',async t => {
  const failed = {...series('BAD',4,1,'daily','failed'),source:'Investing.com',failure_code:'http_403'};
  const current = series('CURRENT',0,0);
  const {w,$,search,advance} = await setup(t,[failed,current,series('PRINTED',2,0,'print')]);
  w.HTMLDialogElement.prototype.showModal = function(){this.open = true;};
  w.HTMLDialogElement.prototype.close = function(){this.open = false;};
  Object.assign(w,{TextEncoder, Blob});
  w.eval(src('history-chart.js'));
  w.eval(src('history-export.js'));
  search('bad');
  const note = $('.hist-row .hist-banner').textContent;
  assert.match(note,/last 2001-12-17.*raw lag 4 sessions.*stale by 3 sessions beyond normal T\+1.*fetch failed \(Investing.com http_403\)/);
  $('[data-open=BAD]').click();
  await settle();
  assert.equal($('.hist-caption .hist-banner').textContent,note);
  const banner = $('.history-chart .hist-banner');
  assert.equal(banner.textContent,note);
  assert.ok(banner.compareDocumentPosition($('.history-chart .tc-plot')) & w.Node.DOCUMENT_POSITION_FOLLOWING);
  const item = meta => ({meta,data:{id:meta.id,d:[meta.last],c:[1],o:[null],h:[null],l:[null]}});
  const xlsx = await w.MacroDeskHistoryExport.workbook([item(failed),item(current)]).text();
  assert.equal(xlsx.split(note).length,3);
  const csv = await w.MacroDeskHistoryExport.csvFile(item(failed)).text();
  assert.ok(csv.split('\r\n').find(s=>s.startsWith('"As of"')).includes(note));
  assert.doesNotMatch(await w.MacroDeskHistoryExport.csvFile(item(current)).text(),/fetch failed|stale by/);
  w.MacroDeskHistoryChart.close();
  for (const id of ['PRINTED','CURRENT']) {
    search(id);
    $('[data-open='+id+']').click();
    await settle();
    assert.equal($('.hist-row .hist-banner'),null);
    assert.equal($('.hist-caption .hist-banner'),null);
    assert.ok($('.history-chart'));
    assert.equal($('.history-chart .hist-banner'),null);
    if (id === 'CURRENT') {
      advance(cutoffs[0]);
      const note = $('.hist-row .hist-banner').textContent;
      assert.match(note,/stale by 1 session beyond normal T\+0/);
      assert.equal($('.hist-caption .hist-banner').textContent,note);
      assert.equal($('.history-chart .hist-banner').textContent,note);
    }
    w.MacroDeskHistoryChart.close();
  }
});

test('H. Retired series must reach their last expected fixing and storage failures retain their own reasons',async t => {
  const archived = {...series('ARCHIVE',2,0,'archive'),next:[],allowances:[]};
  const ok = {...series('FINISHED',0,0,'archive'),next:[],allowances:[]};
  const {$,text,advance,health} = await setup(t,[archived,ok,
    {...series('RETAINED',0,1,'daily','failed'),failure_code:'stage'}]);
  assert.match(text('ARCHIVE'),/archive through .*stale by 2 sessions beyond normal T\+0/);
  assert.equal($('[data-open=FINISHED] .hist-banner'),null);
  assert.match(text('RETAINED'),/storage failed \(stage\)/);
  assert.doesNotMatch(text('RETAINED'),/fetch failed/);
  assert.match(health(),/1 stale · 1 failed/);
  advance(cutoffs[2]);
  assert.match(text('ARCHIVE'),/stale by 2 sessions/);
  assert.equal($('[data-open=FINISHED] .hist-banner'),null);
});

test('H. A curve keeps the selected tenor warning above the plot, and propagates failures to derived spreads',async t => {
  const bad = {...series('CRV_US_GOV_10Y',2,1,'daily','failed'),failure_code:'timeout'};
  const other = series('CRV_US_GOV_2Y',2,1);
  const {$,w} = await setup(t,[other,bad]);
  w.HTMLDialogElement.prototype.showModal = function(){this.open = true;};
  w.HTMLDialogElement.prototype.close = function(){this.open = false;};
  w.LightweightCharts = {};
  w.eval(src('history-curves.js'));
  $('[data-table=CRV_US_GOV_10Y]').click();
  await settle();
  const note = $('.hist-caption .hist-banner').textContent;
  $('[data-curve]').click();
  await settle();
  const banner = $('.history-curves .hist-banner');
  assert.ok(banner.textContent.includes(note));
  assert.ok(banner.compareDocumentPosition($('[data-curve-plot]')) & w.Node.DOCUMENT_POSITION_FOLLOWING);
  assert.equal($('[data-observed="1"]').textContent,note);
  $('[data-shape="2s10s"]').click();
  assert.match($('.hist-caption .hist-banner').textContent,/stale by 1 session beyond normal T\+1.*timeout/);
});

test('Permanent source blocks stay last, searchable and distinct from NZON and transient outages',async t => {
  const source = {...series('ZZ10Y',0,0,'daily','source_blocked',true),source:'No active feed',symbol:'771228',
    source_url:'https://www.investing.com/rates-bonds/fixture',convention:'Only fitted zero rates available.'};
  const live = {...series('CRV_ZZ_GOV_10Y',0,0),aliases:'ZZ10Y official fitted curve'};
  const nz = series('NZON',0,0,'daily','blocked',true);
  const transient = series('ERROR',1,0,'daily','failed');
  const {$,w,text,health,requests,search,filter,advance} = await setup(t,[source,nz,live,transient]);
  const hits = () => Array.from(w.document.querySelectorAll('.hist-row [data-open]'),b=>b.dataset.open);
  const enter = () => $('input[type=search]').dispatchEvent(new w.KeyboardEvent('keydown',{key:'Enter'}));
  assert.deepEqual(hits(),[live.id,nz.id,transient.id,source.id]);
  assert.equal($('.hist-head [data-health]'),null);
  assert.equal($('.hist-foot [data-health]').textContent,health());
  const link = $('[data-source=former]');
  assert.equal(link.href,source.source_url);
  assert.equal(link.target,'_blank');
  assert.match(link.rel,/noreferrer/);
  assert.match(health(),/1 stale · 2 failed/);
  assert.match(text(source.id),/Investing\.com · 771228\s+blocked: source refuses cloud IPs/);
  assert.match(text(source.id),/Only fitted zero rates available/);
  assert.doesNotMatch(text(source.id),/fetch failed|stale by/);
  assert.equal($('[data-open=ZZ10Y]').closest('.hist-row').dataset.muted,'true');
  assert.ok($('[data-open=ZZ10Y]').disabled);
  assert.equal($('[data-table=ZZ10Y]'),null);
  assert.equal($('[data-add=ZZ10Y]'),null);
  $('[data-class=Rates]').click();
  search('ZZ10Y');
  assert.deepEqual(hits(),[live.id,source.id]);
  assert.match($('[data-exact-note]').textContent,/ZZ10Y · blocked: source refuses cloud IPs/);
  enter();
  search('771228');
  assert.deepEqual(hits(),[source.id]);
  enter();
  search('source refuses cloud');
  assert.deepEqual(hits(),[source.id]);
  search('');
  filter('source_blocked');
  assert.deepEqual(hits(),[source.id]);
  advance(cutoffs[2]);
  assert.doesNotMatch(text(source.id),/stale by|fetch failed/);
  filter('failed');
  assert.deepEqual(hits(),[nz.id,transient.id]);
  filter('stale');
  search('ZZ10Y');
  assert.deepEqual(hits(),[live.id]);
  enter(); // The blocked exact ID is outside this filter. Never open the distinct fitted node.
  await settle();
  assert.deepEqual(requests,[null]);
});

test('Retired tenor and numeric aliases open one canonical series, including curve, summary and download provenance',async t => {
  const official = {...series('CRV_ZZ_GOV_10Y',1,1),unit:'%',sub_class:'Government curve',
    aliases:'ZZ10Y local government 883192',source:'Official publisher',
    source_note:'Official series replaced the retired ZZ10Y benchmark (883192).'};
  const other = {...series('CRV_ZZ_GOV_2Y',1,1),unit:'%',sub_class:'Government curve'};
  const partial = {...series('ZZ10Y_OTHER',1,1),aliases:'18831923'};
  const {$,w,search,fill,requests} = await setup(t,[partial,official,other]);
  w.HTMLDialogElement.prototype.showModal = function(){this.open = true;};
  w.HTMLDialogElement.prototype.close = function(){this.open = false;};
  w.LightweightCharts = {};
  Object.assign(w,{TextEncoder,Blob});
  for (const file of ['history-chart.js','history-curves.js','history-export.js']) w.eval(src(file));
  $('[data-class=Rates]').click();
  fill('[aria-label=Region]','Test');
  for (const code of ['zz10y','883192',official.id]) {
    search(code);
    assert.equal($('.hist-row [data-open]').dataset.open,official.id);
    assert.equal(w.document.querySelectorAll('[data-open="'+official.id+'"]').length,1);
    assert.equal($('[data-open=ZZ10Y]'),null);
    const enter = new w.KeyboardEvent('keydown',{key:'Enter',cancelable:true});
    $('input[type=search]').dispatchEvent(enter);
    assert.ok(enter.defaultPrevented); // A cached chart must survive key release.
    await settle();
    assert.equal($('.hist-view h2').textContent,official.id);
    assert.equal($('.hist-summary dd').textContent,'+100.00 bp');
    assert.ok($('.hist-meta').textContent.includes(official.source_note));
    assert.equal($('.history-chart [data-locator] p').textContent,official.source_note);
    w.MacroDeskHistoryChart.close();
  }
  assert.deepEqual(requests,[null,official.id]);
  $('[data-curve]').click();
  await settle();
  assert.equal($('.history-curves tbody').children.length,2);
  assert.ok($('.history-curves details').textContent.includes(official.source_note));
  $('[data-shape="2s10s"]').click();
  assert.match($('.hist-view h2').textContent,/2S10S/);
  assert.ok($('.hist-meta').textContent.includes(official.source_note));
  assert.deepEqual(requests,[null,official.id,other.id]);
  const item = {meta:official,data:{id:official.id,d:[official.last],o:[null],h:[null],l:[null],c:[1]}};
  const {csvFile,workbook} = w.MacroDeskHistoryExport;
  assert.ok((await csvFile(item).text()).includes(official.source_note));
  assert.equal((await workbook([item]).text()).split(official.source_note).length,3);
});

test('One cash snapshot explains its limited depth without suppressing real staleness', async t => {
  const rows = ['SET','FTXIN9'].map((id,i) => {
    const s = series(id,i,0,'daily','below_depth');
    return {...s,first:s.last,rows:1,source:'Yahoo Finance',asset_class:'Equities'};
  });
  const {text,health,$} = await setup(t,rows);
  for (const s of rows) assert.match(text(s.id),/below depth .*one Yahoo cash close .*no verified daily archive/);
  assert.match(health(),/1 stale/);
  assert.doesNotMatch(health(),/failed/);
  $('[data-table=SET]').click();
  await settle();
  assert.match($('.hist-caption').textContent,/no verified daily archive/);
});
