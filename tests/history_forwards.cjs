// Generated observations only. Run node --test tests/history_forwards.cjs.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');
const script = name => readFileSync(require.resolve('../site/' + name),'utf8');
const settle = () => new Promise(resolve => setImmediate(resolve));
global.window = {};
require('../site/history-forwards.js');
require('../site/history-chart.js');
require('../site/history-export.js');
const {enrich} = window.MacroDeskForwards;
const {workbook,csvFile} = window.MacroDeskHistoryExport;
const {aggregate,change} = window.MacroDeskHistoryChart;

function synthetic(pair='USDINR',tenor='1M',suffix='T') {
  const id = 'FWD_' + pair + '_' + tenor + '_' + suffix;
  const d = Array.from({length:35},(_,i) => new Date(Date.UTC(2020,0,i+1)).toISOString().slice(0,10));
  const c = d.map((_,i) => (i-17)/2);
  const spot = c.map((_,i) => 40 + i/10);
  const blank = () => c.map(() => null);
  const data = {id,d,o:blank(),h:blank(),l:blank(),c,spot,rolls:[]};
  const meta = {id,asset_class:'FX',sub_class:'TRADED',unit:'pips',bar_type:'close',
    first:d[0],last:d.at(-1),name:pair + ' ' + tenor,aliases:pair,rows:d.length,region:'Asia',source:'Test',
    source_url:'https://example.org/forward',symbol:id,stale:0,status:'ok',sha256:'b'.repeat(64)};
  return {meta,data};
}

test('Tenors, scale, annualisation, signed pips, zero crossing and weekly last-session readout', () => {
  for (const [tenor,days] of Object.entries({'1W':7,'2W':14,'1M':30,'3M':91,'6M':182,'1Y':365})) {
    for (const [pair,scale] of [['USDINR',10000],['USDJPY',100]]) {
      const item = synthetic(pair,tenor);
      const {meta,data} = item;
      const raw = data.c.slice();
      assert.equal(enrich(item),data);
      assert.deepEqual(data.c,raw);
      for (const [i,pips] of raw.entries()) {
        const price = data.spot[i] + pips/scale;
        assert.equal(data.forward[i],price);
        assert.ok(Math.abs(data.differential[i] - (price/data.spot[i]-1)*36500/days) < 1e-10);
      }
      assert.equal(change(meta,raw[0],raw.at(-1)),'+17.00 pips');
      for (const b of aggregate(data,meta.first,meta.last,'Weekly')) {
        const i = data.d.indexOf(b.time);
        assert.deepEqual(b.derived,[raw[i],data.spot[i],data.forward[i],data.differential[i]]);
      }
    }
  }
});

test('Published forwards are separate from prints and the retired series is flagged', () => {
  for (const [suffix,origin] of [['B',/BoE.*discontinued/],['O',/CFETS/],['T',/DTCC/]]) {
    const item = synthetic('USDJPY','3M',suffix);
    assert.match(enrich(item).origin,origin);
    item.meta.sub_class = 'invalid';
    assert.throws(() => enrich(item),/identity/);
  }
});

test('Source identity is enforced and missing same-session spot stays blank', () => {
  const item = synthetic();
  item.data.spot[1] = null;
  const data = enrich(item);
  assert.equal(data.forward[1],null);
  assert.equal(data.differential[1],null);
  data.spot[1] = 0;
  assert.throws(() => enrich(item),/spot/);
  data.spot.pop();
  assert.throws(() => enrich(item),/shape/);
  item.meta.id = item.data.id = 'FWD_USDINR_1M_X';
  assert.throws(() => enrich(item),/identity/);
});

test('CSV and XLSX show separate series, units, raw points, computed columns and traded origin', async () => {
  const items = [synthetic(),synthetic('USDJPY','1M','O')];
  items.forEach(enrich);
  const csv = await csvFile(items[0]).text();
  assert.match(csv,/Traded · DTCC prints/);
  assert.match(csv,/https:\/\/example\.org\/forward/);
  const lines = csv.trimEnd().split('\r\n');
  assert.match(lines[12],/"Points \(pips\)","Spot \(price\)","Outright \(price\)","Implied yield diff\. \(% p.a.\)"/);
  const {data} = items[0];
  for (const [i,line] of lines.slice(13).entries()) {
    assert.deepEqual(line.split(','),[data.d[i],'','','',...['c','spot','forward','differential'].map(k=>String(data[k][i]))]);
  }
  assert.match(await csvFile(items[1]).text(),/CFETS/);
  const body = await workbook(items).text();
  assert.match(body,/FWD_USDJPY_1M_O \(pips\)/);
  assert.match(body,/FWD_USDINR_1M_T \(pips\)/);
  assert.match(body,/name="Closes"/);
  assert.match(body,/Traded · DTCC prints/);
  assert.ok(body.includes('<c r="G14"><v>'+ data.forward[0] +'</v>'));
  assert.ok(body.includes('<c r="H14"><v>'+ data.differential[0] +'</v>'));
});

test('Forward filter separates origins and tenors, signed changes in pips, CSV ready after a table tap', async t => {
  const dom = new JSDOM('<main></main>',{url:'https://desk.test/',runScripts:'outside-only'});
  const w = dom.window;
  t.after(() => w.close());
  const items = [synthetic(),synthetic('USDJPY','1M','O'),synthetic('USDINR','6M')];
  const rejected = [{...items[0].meta,id:'FWD_USDJPY_2W_X'},
    {...items[0].meta,id:'FWD_USDJPY_3M_T',sub_class:'invalid'},
    {...items[0].meta,id:'FWD_USDJPY_1Y_O',rows:0}];
  const $ = s => w.document.querySelector(s);
  const downloaded = [];
  w.MacroDeskHistoryExport = {csv:item => downloaded.push(item)};
  w.matchMedia = () => ({matches:true});
  w.fetch = async url => {
    const id = new URL(url,w.location.href).searchParams.get('id');
    return {ok:true,json:async() => id ? items.find(it => it.meta.id === id).data :
      {version:1,series:items.map(it => it.meta).concat(rejected)}};
  };
  w.eval(script('history-forwards.js'));
  w.eval(script('history.js'));
  await w.MacroDeskHistory.render($('main'),{esc:v => String(v ?? ''),active:() => true,
    session:async() => ({user:{id:'fixture'},access_token:'fixture'})});
  $('[data-class=Forwards]').click();
  const fill = (s,v) => {
    const field = $(s);
    field.value = v;
    field.dispatchEvent(new w.Event(field.type === 'search' ? 'input' : 'change',{bubbles:true}));
  };
  assert.equal(w.document.querySelectorAll('[data-open]').length,3);
  fill('input[type=search]','forward usdinr');
  assert.equal($('[data-open]').dataset.open,items[0].meta.id);
  fill('[aria-label="Forward origin"]','T');
  fill('[aria-label="Forward tenor"]','1M');
  assert.equal(w.document.querySelectorAll('[data-open]').length,1);
  assert.match($('.hist-row .hist-fwd-tag').textContent,/DTCC/);
  $('[data-table]').click();
  await settle();
  assert.match($('.hist-fwd-note').textContent,/DTCC/);
  assert.match($('.hist-summary dd').textContent,/pips/);

  assert.match($('.hist-view thead').textContent,/Outright/);
  assert.equal(Number($('.hist-view tr td:last-child').title),items[0].data.differential.at(-1));
  $('[data-csv]').click();
  await settle();
  assert.equal(downloaded[0].data,items[0].data);
  fill('input[type=search]','');
  fill('[aria-label="Forward origin"]','O');
  $('[data-table]').click();
  await settle();
  assert.match($('.hist-fwd-note').textContent,/CFETS/);
});
