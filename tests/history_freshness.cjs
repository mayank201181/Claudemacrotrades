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
    const d = [meta.first,meta.last], c = d.map((_,i) => i + 1);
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
    $,w,advance,requests,search:s => fill('input[type=search]',s),filter:s => fill('[data-status]',s),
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
  assert.match(inspect(),/raw lag 2 sessions.*stale by 1 day/);
  assert.match(text('D'),/stale by 1 day/);
  assert.match(text('W'),/normal T\+4/);
  assert.match(text('M'),/normal T\+17/);
  assert.match(health(),/1 stale/);
  advance('2001-12-25T23:00:00Z'); // No on-calendar close on the exchange holiday.
  assert.match(inspect(),/stale by 1 day/);
  advance(cutoffs[1]);
  assert.match(inspect(),/raw lag 3 sessions.*stale by 2 days/);
  filter('stale');
  assert.equal(text('W'),undefined);
  advance(cutoffs[2]);
  assert.match(text('W'),/normal T\+1.*stale by 5\+ days/);
  assert.match(health(),/2 stale/);
  assert.equal(text('M'),undefined);
});

test('Illiquid prints age out only after 60 sessions, remain searchable and never count as stale',async t => {
  const rows = [series('IV',60,0,'print'),series('SWAP',61,0,'print','failed'),
    series('ARCHIVE',700,0,'archive'),series('FWD_USDINR_1M_T',0,0,'print','no_prints',true),
    series('THIN',0,0,'print','below_depth',true),series('BELOW',4,0,'print','below_depth')];
  const {$,advance,health,text,inspect,filter,search,requests} = await setup(t,rows);
  assert.match(health(),/0 stale · 1 failed/);
  assert.match(text('IV'),/last print .*raw lag 60 sessions/);
  assert.doesNotMatch(text('IV'),/stale|illiquid/);
  assert.match(text('BELOW'),/last print .*below print threshold/);
  assert.doesNotMatch(text('ARCHIVE'),/stale/);
  assert.equal(text('SWAP'),undefined);
  assert.equal(text('THIN'),undefined);
  assert.equal(text(rows[3].id),undefined);
  $('[data-table=IV]').click();
  await settle();
  advance(cutoffs[0]);
  assert.match(inspect(),/last print .*raw lag 61 sessions.*illiquid/);
  assert.doesNotMatch(inspect(),/stale/);
  assert.equal(text('IV'),undefined);
  search('iv');
  assert.match(text('IV'),/illiquid/);
  search('usdinr');
  assert.match(text(rows[3].id),/no prints/);
  assert.doesNotMatch(text(rows[3].id),/failed/);
  assert.equal($('.hist-row [data-table]'),null);
  search('');
  filter('failed');
  assert.match(text('SWAP'),/illiquid.*update failed/);
  filter('sparse');
  assert.match(text('THIN'),/below print threshold/);
  assert.equal(text('BELOW'),undefined);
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
  assert.match(text('NZON'),/stale by 1 day.*publisher blocked \(HTTP 403\)/);
  assert.match(text('EMPTY'),/publisher blocked \(HTTP 403\)/);
  assert.match(text(rows[2].id),/update failed/);
  assert.match(text('FX'),/source mismatch/);
  assert.match(text(rows[4].id),/update failed · unavailable/);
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
  const title = $('.history-chart .tc-heading p').textContent;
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
