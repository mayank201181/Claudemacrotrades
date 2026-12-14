// All observations and provider responses are generated in memory.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {gzipSync,gunzipSync} from 'node:zlib';
import {JSDOM} from 'jsdom';
import {createReader} from '../site/api/history/read.mjs';
import {createIngest} from '../site/api/history/ingest.mjs';
import {createStore,HistoryConflict,InvalidHistory,validateIndex} from '../site/lib/history-store.mjs';

const packed = obj => gzipSync(JSON.stringify(obj));
const date = n => new Date(Date.UTC(2000,0,n)).toISOString().slice(0,10);
const event = (n,action='quarantine') => ({date:date(n),source:'chart',action,reason:'range'});
const flush = () => new Promise(resolve => setImmediate(resolve));

function fixture(id='AAABBB',quarantine=[event(4),event(5,'verified_yahoo')]) {
  const forward = id.startsWith('FWD_');
  const d = [3,4,5,6].map(date), c = d.map((_,i)=>i===1 ? 999 : 10+i);
  const bar = delta => c.map(v=>forward?null:v+delta);
  const data = {id,d,o:bar(0),h:bar(2),l:bar(-1),c,rolls:[date(4),date(5)]};
  if (forward) data.spot = c.map(x => x + 1);
  const raw = packed(data);
  const row = {id,name:id,aliases:id,asset_class:'FX',sub_class:forward?'TRADED':'Cross',
    unit:forward?'pips':'price',region:'World',source:'Generated',symbol:id,
    source_url:'https://www.dukascopy.com/api/data/get/historical-data-export',source_note:'',
    second:'Yahoo hourly',second_source_url:'https://finance.yahoo.com/quote/AAABBB%3DX/',
    second_source_note:'',prefix:'',prefix_url:'',prefix_note:'',checked:'',convention:'',calendar:'FX',
    status:'ok',bar_type:forward?'close':'ohlc',licence:'Synthetic',rows:d.length,first:d[0],last:d.at(-1),
    primary_first:d[0],prefix_last:'',splice:'',roll_note:'',next:[],cadence:'daily',expected:d.at(-1),
    stale:0,raw_lag:0,normal_lag:0,allowances:[],bytes:raw.length,
    sha256:createHash('sha256').update(raw).digest('hex'),quarantine};
  const doc = {version:1,run:'1-1',asof:row.last,generated:row.last+'T23:59:00Z',total_bytes:row.bytes,
    stale_count:0,failed_count:0,series:[row]};
  const store = createStore({async get(path) {
    const bytes = path.endsWith('/index.gz') ? packed(doc) : raw;
    if (!path.endsWith('/index.gz') && !path.endsWith('/'+row.sha256+'.gz')) return null;
    return {stream:new Response(bytes).body,statusCode:200,blob:{etag:'present'}};
  }});
  return {id,data,raw,row,doc,store};
}

test('Quarantine records are bounded typed metadata only, with one disposition per day',()=>{
  const {doc,row} = fixture();
  function valid(records) {
    row.quarantine = records;
    return validateIndex(packed(doc));
  }
  assert.ok(valid([]));
  assert.ok(valid(['quarantine','verified_bi5','verified_yahoo','verified_chart','verified_cross','kept_verified']
    .map((action,i)=>({...event(i,action),source:['chart','bi5','stored','derived'][i%4],
      reason:['invalid','bounds','range','jump','level'][i%5]}))));
  for (const bad of [null,{},'date',[null],[event(3),event(3,'kept_verified')],
    ...[{reason:'outlier'},{action:'delete'},{source:'unknown'},{date:'2000-02-31'},
      {close:999},{url:'https://example.org'},{c:[1,2,3]},{payload:'arbitrary'}]
      .map(fields=>[{...event(4),...fields}])]) {
    assert.throws(()=>valid(bad),InvalidHistory);
  }
  const many = Array.from({length:4096},(_,i)=>event(i));
  assert.ok(valid(many));
  assert.throws(()=>valid([...many,event(5000)]),InvalidHistory);
  row.quarantine=[event(4)];
  for (const k of ['cadence','raw_lag','normal_lag','allowances']) delete row[k];
  assert.throws(()=>validateIndex(packed(doc)),InvalidHistory);
  delete row.quarantine;
  assert.ok(validateIndex(packed(doc)));
});

test('Authenticated reads redact every column and rolls, while workflow resume retains exact bytes',async()=>{
  for (const id of ['AAABBB','FWD_AAABBB_1M_T']) {
    const {row,raw,store} = fixture(id);
    const reader = createReader(async token => token==='fixture'?200:403,store);
    const endpoint = 'https://example.invalid/api/history/read?id='+id;
    const pin = '&sha='+row.sha256;
    const request = (suffix,encoding) => new Request(endpoint+suffix,
      {headers:{Authorization:'Bearer fixture','Accept-Encoding':encoding}});
    assert.equal((await reader(new Request(endpoint+pin))).status,401);
    for (const [suffix,enc] of [['','identity'],[pin,'gzip']]) {
      const r = await reader(request(suffix,enc));
      assert.equal(r.status,200);
      const parsed = enc==='gzip' ? JSON.parse(gunzipSync(await r.arrayBuffer())) : await r.json();
      assert.deepEqual(parsed.d,[date(3),date(5),date(6)]);
      assert.deepEqual(parsed.withheld,[date(4)]);
      assert.deepEqual(parsed.rolls,[date(5)]);
      assert.deepEqual(parsed.c,[10,12,13]);
      for (const k of 'ohl') assert.equal(parsed[k].length,3);
      if (id.startsWith('FWD_')) assert.deepEqual(parsed.spot,[11,13,14]);
    }
    assert.equal((await reader(request('&sha='+'0'.repeat(64),'identity'))).status,409);
    const ingest = createIngest(async()=>true,store);
    assert.deepEqual(Buffer.from(await (await ingest(request(pin,'identity'))).arrayBuffer()),raw);
    row.quarantine=[event(4,'kept_verified')];
    assert.deepEqual(Buffer.from(await (await reader(request(pin,'gzip'))).arrayBuffer()),raw);
  }
});

test('Publishing cannot erase a review on rollback, but can explicitly resolve it',async()=>{
  const {doc,row}=fixture();
  const previous=packed(doc), sha=createHash('sha256').update(previous).digest('hex');
  let wrote=false;
  const store=createStore({
    async get() { return {stream:new Response(previous).body,statusCode:200,blob:{etag:'fixture'}}; },
    async list({prefix}) { return {blobs:[{pathname:prefix+row.id+'/'+row.sha256+'.gz',size:row.bytes}]}; },
    async put() { wrote=true; },
  });
  for (const q of [undefined,[],[event(4)],[event(5,'verified_yahoo')]]) {
    row.quarantine=q;
    await assert.rejects(store.publish(packed(doc),sha),HistoryConflict);
  }
  assert.equal(wrote,false);
  row.quarantine=[event(4,'kept_verified'),event(5,'verified_yahoo')];
  await store.publish(packed(doc),sha);
  assert.equal(wrote,true);
});

function screen(t) {
  const dom = new JSDOM('<button>History</button><main></main>',{
    url:'https://example.test/',runScripts:'outside-only'});
  const w = dom.window, $ = selector => w.document.querySelector(selector);
  t.after(()=>{w.MacroDeskHistory.clear(); w.close();});
  Object.assign(w,{TextEncoder,Blob,matchMedia:()=>({matches:true}),LightweightCharts:{}});
  for (const f of ['history','history-export','history-curves','history-forwards']) {
    w.eval(readFileSync(new URL('../site/'+f+'.js',import.meta.url),'utf8'));
  }
  let opened;
  w.MacroDeskHistoryChart={open:async x=>{opened=x;},close:()=>{}};
  const deps={session:async()=>({user:{id:'test'},access_token:'test'}),active:()=>true,
    esc:v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;')};
  return {w,$,chart:()=>opened,render:()=>w.MacroDeskHistory.render($('main'),deps)};
}

test('Same digest after review purges cached bars before chart, statistics, table and workbook',async t=>{
  const {w,$,render,chart}=screen(t);
  const a = fixture(), clean=fixture('ZZZAAA',[event(4,'verified_chart')]);
  for (const k of 'ohlc') clean.data[k][1]=clean.data[k][0];
  const records=a.row.quarantine;
  delete a.row.quarantine;
  a.doc.series.push(clean.row);
  let reads=0;
  w.fetch=async url=>{
    const id=new URL(url,w.location.href).searchParams.get('id');
    if (id) reads++;
    const body=id ? (id===a.id ? a.data : clean.data) : a.doc;
    return {ok:true,json:async()=>structuredClone(body)};
  };
  const open=async()=>{$('[data-open=AAABBB]').click();await flush();};
  await render(); await open();
  assert.equal(chart().data.d.length,4);
  a.row.quarantine=records;
  await render();
  assert.equal($('.hist-row [data-open]').dataset.open,clean.id);
  assert.equal($('[data-open=AAABBB]').closest('.hist-row').dataset.muted,'true');
  await open(); await open();
  assert.equal(reads,2);
  assert.deepEqual(Array.from(chart().data.c),[10,12,13]);
  assert.deepEqual(Array.from(chart().data.rolls),[date(5)]);
  assert.match($('.hist-caption .hist-banner').textContent,/1 quarantined.*2000-01-04.*implausible range/);
  assert.match($('[data-quarantine]').textContent,/2000-01-04/);
  assert.match($('[data-quarantine]').textContent,/verified Yahoo hourly.*2000-01-05/);
  assert.equal($('[data-source=recovery]').href,a.row.second_source_url);
  assert.doesNotMatch($('[data-summary]').textContent,/999/);
  assert.doesNotMatch($('[data-bars]').textContent,/2000-01-04/);
  assert.equal($('[data-open=ZZZAAA]').closest('.hist-row').dataset.muted,'false');
  const item={meta:a.row,data:a.data};
  const csv=await w.MacroDeskHistoryExport.csvFile(item).text();
  assert.match(csv,/Quarantine review.*withheld.*2000-01-04/);
  assert.doesNotMatch(csv,/\r\n2000-01-04,|999/);
  const file=w.MacroDeskHistoryExport.workbook([item,{meta:clean.row,data:clean.data}]);
  const xml=Buffer.from(await file.arrayBuffer()).toString();
  assert.equal((xml.match(/withheld · 2000-01-04/g)||[]).length,2);
  assert.doesNotMatch(xml,/<v>999<\/v>/);
});

test('A redacted response reconciles the original coverage and clamps to the last usable date',async t=>{
  const {w,$,chart,render}=screen(t);
  const {data,doc}=fixture('AAABBB',[event(6)]);
  for (const key of 'dohlc') data[key].pop();
  data.withheld=[date(6)];
  w.fetch=async url=>({ok:true,json:async()=>url.includes('?')?data:doc});
  await render(); $('[data-open=AAABBB]').click(); await flush();
  assert.equal(chart().to,date(5));
  assert.equal($('[data-to]').max,date(5));
  assert.match($('.hist-caption .hist-banner').textContent,/Latest stored session withheld/);
  assert.ok(!$('.hist-caption .hist-banner').textContent.includes('last '+date(6)));
});

test('Reviewed inputs show their recovery sources without raising a false warning',async t=>{
  const {w,$,render}=screen(t);
  const {row,data,doc}=fixture('AAABBB',[event(4,'verified_cross'),event(5,'verified_bi5')]);
  w.fetch=async url=>({ok:true,json:async()=>url.includes('?')?data:doc});
  await render(); $('[data-table=AAABBB]').click(); await flush();
  assert.equal($('.hist-caption .hist-banner'),null);
  const panel=$('[data-quarantine]');
  assert.match(panel.textContent,/Yahoo hourly at 17:00 New York.*EUR and GBP triangles from the same publisher/);
  assert.deepEqual([...panel.querySelectorAll('a')].map(a=>a.href),[row.second_source_url,row.source_url]);
  const csv=await w.MacroDeskHistoryExport.csvFile({meta:row,data}).text();
  assert.match(csv,/EUR and GBP triangles from the same publisher/);
  assert.ok(csv.includes(row.second_source_url));
  assert.ok(csv.includes(row.source_url));
});

test('Withholding every session leaves the explanation accessible and chart and export disabled',async t=>{
  const {w,$,chart,render}=screen(t);
  const {data,doc}=fixture('AAABBB',[3,4,5,6].map(n=>event(n)));
  w.fetch=async url=>({ok:true,json:async()=>url.includes('?')?data:doc});
  await render(); $('[data-open=AAABBB]').click(); await flush();
  assert.equal(chart(),undefined);
  assert.match($('[data-summary]').textContent,/No sessions/);
  assert.match($('[data-quarantine]').textContent,/withheld/);
  for (const key of ['chart','csv','xlsx']) assert.ok($('[data-'+key+']').disabled);
});
