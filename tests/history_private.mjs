// npm ci --prefix site && node --test tests/history_private.mjs
// Synthetic daily data, signing keys, auth server and private store live only in memory.
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {createHash,createSecretKey,randomBytes} from 'node:crypto';
import {gzipSync,gunzipSync} from 'node:zlib';
import {pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
import {matchesWorkflow} from '../site/api/technicals/chart-ingest.mjs';
import {createAuthorizer} from '../site/lib/chart-read.mjs';
import reader,{createReader} from '../site/api/history/read.mjs';
import ingest,{createIngest} from '../site/api/history/ingest.mjs';
import {createStore,InvalidHistory,LIMIT,validateIndex,validateSeries} from '../site/lib/history-store.mjs';

const fromSite = createRequire(new URL('../site/package.json',import.meta.url));
const {SignJWT,jwtVerify} = await import(pathToFileURL(fromSite.resolve('jose')));
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const pack = obj => gzipSync(JSON.stringify(obj));
const date = i => new Date(Date.UTC(1990,0,i+1)).toISOString().slice(0,10);
const uri = 'https://desk.invalid/api/history/';
const oidc = 'Bearer workflow-fixture';

function snapshot(n = 30) {
  const id = 'A.test-1';
  const d = Array.from({length:n},(_,i) => date(i));
  const c = d.map((_,i) => i + Math.cos(i/10));
  const column = offset => c.map((v,i) => i ? v+offset : null);
  const bars = {id,d,c,o:column(0),h:column(1),l:column(-1),rolls:d.slice(-1)};
  const body = pack(bars);
  const row = {id,name:'Fixture',aliases:'test',asset_class:'FX',sub_class:'Synthetic',
    region:'Global',unit:'price',bar_type:'ohlc',source:'Generated',symbol:'Synthetic',second:'',
    source_url:'https://finance.yahoo.com/quote/AUDUSD%3DX/',source_note:'Synthetic URL test',
    second_source_url:'',second_source_note:'',prefix_url:'https://fred.stlouisfed.org/series/DEXUSAL',
    prefix_note:'Earlier noon fixing',primary_first:d[1],prefix_last:d[0],
    convention:'',calendar:'FX',roll_note:'Test',licence:'Fixture',first:d[0],last:d.at(-1),rows:n,
    splice:d[1],checked:'',stale:0,bytes:body.length,status:'ok',sha256:digest(body),
    expected:d.at(-1),prefix:'Synthetic',next:[date(n)+'T22:00:00Z']};
  const meta = {version:1,asof:row.last,generated:row.last+'T23:00:00Z',run:n+'-1',
    stale_count:0,failed_count:0,total_bytes:body.length,series:[row]};
  return {bars,body,meta,row,query:'?id='+id+'&sha='+row.sha256};
}

function fixtures() {
  const files = new Map();
  const blob = {
    async put(path,bytes,options) {
      assert.equal(options.access,'private');
      assert.equal(options.addRandomSuffix,false);
      const old = files.get(path);
      if (old) { assert.equal(options.ifMatch,old.etag); assert.equal(options.allowOverwrite,true); }
      else assert.equal(options.allowOverwrite,false);
      files.set(path,{pathname:path,bytes,uploadedAt:new Date(),size:bytes.length,etag:digest(bytes)});
    },
    async get(path,options) {
      assert.equal(options.access,'private');
      if (path.endsWith('/index.gz')) assert.equal(options.useCache,false);
      const file = files.get(path);
      return file ? {stream:new Response(file.bytes).body,statusCode:200,blob:file} : null;
    },
    async list({prefix,cursor}) {
      const entries = [...files.values()].filter(f => f.pathname.startsWith(prefix));
      const i = Number(cursor || 0);
      return {blobs:entries.slice(i,i+1),cursor:String(i+1),hasMore:i+1<entries.length};
    },
    async del(paths) { for (const path of paths) files.delete(path); },
  };
  const store = createStore(blob);
  const writer = createIngest(async (jwt,workflow,audience) => {
    assert.equal(workflow,'history');
    assert.equal(audience,'macro-desk:history:write');
    return 'Bearer ' + jwt === oidc;
  },store);
  const call = (query='',body,auth=oidc) => writer(new Request(uri+'ingest'+query,{
    method:body?'PUT':'GET',headers:{Authorization:auth},body,
  }));
  async function stage(s) {
    assert.equal((await call(s.query,s.body)).status,204);
    assert.equal((await call('?receipt='+s.meta.run,pack({run:s.meta.run}))).status,204);
  }
  const activate = (s,prev='empty') => call('?previous='+prev,pack(s.meta));
  return {call,stage,activate,store,files};
}

test('anonymous and share requests are denied by the actual route, including on a warm process',async () => {
  for (const suffix of ['','?id=Y','?name=fixture&key='+'q'.repeat(32)+'&device='+'x'.repeat(32)]) {
    assert.equal((await reader.fetch(new Request(uri+'read'+suffix))).status,401);
    assert.equal((await ingest.fetch(new Request(uri+'ingest'+suffix))).status,401);
  }
  assert.equal((await reader.fetch(new Request(uri+'read',{method:'POST'}))).status,405);
});

test('signed Supabase fixture requires confirmed user and existing desk membership on every request',async () => {
  const {stage,activate,store} = fixtures(), s = snapshot();
  await stage(s);
  assert.equal((await activate(s)).status,204);
  const config = {supabaseUrl:'https://auth.invalid',supabaseKey:'fixture'};
  const key = createSecretKey(randomBytes(32));
  const token = await new SignJWT({email_confirmed_at:new Date().toISOString()})
    .setProtectedHeader({alg:'HS256'}).setIssuer(config.supabaseUrl+'/auth/v1')
    .setSubject('fixture').setAudience('authenticated').setIssuedAt().setExpirationTime('2m').sign(key);
  let entitled = true, calls = 0;
  const gate = async (url,options) => {
    ++calls;
    const jwt = options.headers.Authorization.split(' ')[1];
    let payload;
    try {
      ({payload} = await jwtVerify(jwt,key,{algorithms:['HS256'],audience:'authenticated',
        issuer:config.supabaseUrl+'/auth/v1'}));
    } catch { return Response.json({},{status:401}); }
    if (url === config.supabaseUrl+'/auth/v1/user')
      return Response.json({...payload,id:payload.sub});
    assert.equal(url,config.supabaseUrl+'/rest/v1/rpc/dash_feed_index');
    return Response.json([],{status:entitled?200:403});
  };
  const auth = createAuthorizer(config,gate,{},false);
  const read = createReader(auth,store);
  const ask = (q='',jwt=token,encoding='gzip') => read(new Request(uri+'read'+q,
    {headers:{Authorization:'Bearer '+jwt,'Accept-Encoding':encoding}}));
  const meta = await ask();
  assert.equal(meta.status,200);
  assert.match(meta.headers.get('cache-control'),/private, no-store/);
  for (const h of ['CDN-Cache-Control','Vercel-CDN-Cache-Control']) assert.equal(meta.headers.get(h),'no-store');
  assert.equal(meta.headers.get('content-encoding'),'gzip');
  const parsed = JSON.parse(gunzipSync(await meta.arrayBuffer()));
  assert.deepEqual(parsed,s.meta);
  for (const prop of ['o','h','l','c','close','prices','bars','returns']) assert.ok(!(prop in parsed.series[0]));
  assert.deepEqual(await (await ask(s.query,token,'gzip;q=0, br')).json(),s.bars);
  assert.deepEqual(await (await ask('?id='+s.row.id,token,'identity')).json(),s.bars);
  assert.equal(calls,6);
  assert.equal((await ask(s.query,token+'bad')).status,401);
  assert.equal((await ask('?id=../other')).status,400);
  assert.equal((await ask('?receipt='+s.meta.run)).status,400);
  entitled = false;
  assert.equal((await ask(s.query)).status,403);
});

test('A52 workflow identity is bound to main history.yml and the dedicated audience',async () => {
  const repo = 'mayank201181/Claudemacrotrades', ref='refs/heads/main';
  const claims = {repository:repo,repository_id:'1405340550',repository_owner_id:'266407286',ref,
    sub:'repo:mayank201181@266407286/Claudemacrotrades@1405340550:ref:'+ref,
    workflow_ref:repo+'/.github/workflows/history.yml@'+ref,event_name:'workflow_dispatch'};
  assert.ok(matchesWorkflow(claims,'history'));
  for (const field of ['repository_id','repository','ref','sub','workflow_ref','event_name'])
    assert.ok(!matchesWorkflow({...claims,[field]:'different'},'history'));
  const {call} = fixtures();
  assert.equal((await call('',undefined,'Bearer other')).status,403);
  assert.equal((await call()).status,404);
  assert.equal((await call('?receipt=1-1',Buffer.alloc(LIMIT+1))).status,413);
});

test('mismatched bytes, malformed bars, stale snapshots and price-bearing indices fail closed',async () => {
  const {call,stage,activate} = fixtures(), s = snapshot();
  assert.equal((await call(s.query,pack({}))).status,400);
  const bad = pack({...s.bars,o:[]});
  assert.equal((await call('?id='+s.row.id+'&sha='+digest(bad),bad)).status,400);
  assert.equal((await activate(s)).status,409);
  assert.equal((await call(s.query,s.body)).status,204);
  assert.equal((await activate(s)).status,409); // Missing receipt.
  await stage(s); // Idempotent retry.
  for (const [key,value] of [['close',s.bars.c],['prices','unexpected'],['next',s.bars.c],['aliases',s.bars.c]]) {
    const copy = structuredClone(s);
    copy.meta.series[0][key] = value;
    assert.equal((await activate(copy)).status,400);
  }
  assert.equal((await activate(s)).status,204);
  assert.equal((await activate(s)).status,204);
  const indexBytes = Buffer.from(await (await call()).arrayBuffer());
  assert.deepEqual(indexBytes,pack(s.meta));
  assert.deepEqual(Buffer.from(await (await call(s.query)).arrayBuffer()),s.body);
  const previous = digest(indexBytes);
  const older = snapshot(25), newer = snapshot(31);
  await stage(older); await stage(newer);
  assert.equal((await activate(older,previous)).status,409);
  assert.equal((await activate(newer)).status,409);
  assert.equal((await activate(newer,previous)).status,204);
  assert.deepEqual(Buffer.from(await (await call()).arrayBuffer()),pack(newer.meta));
});

test('all provenance fields are required, with unsigned public URLs and calendar dates only',() => {
  const s = snapshot();
  const valid = row => validateIndex(pack({...s.meta,series:[{...s.row,...row}]}));
  assert.doesNotThrow(() => valid({
    source_url:'https://finance.yahoo.com/quote/CL%3DF/history/',
    second_source_url:'https://api.statistiken.bundesbank.de/rest/data/BBSSY/test?format=csv',
    prefix_url:'https://stooq.com/q/d/?s=%5Espx',
  }));
  assert.doesNotThrow(() => valid({source_url:'',prefix_url:'',prefix_last:'',primary_first:''}));
  for (const key of ['primary_first','prefix_last']) {
    for (const stamp of ['2025-02-29','2024-12-32',null,42,undefined])
      assert.throws(() => valid({[key]:stamp}),InvalidHistory);
  }
  for (const key of ['source_note','second_source_note','prefix_note'])
    assert.throws(() => valid({[key]:undefined}),InvalidHistory);
  for (const field of ['source_url','second_source_url','prefix_url']) {
    for (const link of [
      undefined, 'http://fred.stlouisfed.org/', 'https://user@fred.stlouisfed.org/',
      'https://localhost/', 'https://127.0.0.1/', 'https://[::1]/', 'https://intranet.internal/',
      'https://fred.stlouisfed.org.invalid/', 'https://fred.stlouisfed.org/?api_key=fixture',
      'https://fred.stlouisfed.org/?id=x&%74oken=fixture', 'https://stooq.com/?s=x&sig=test',
      'https://stooq.com/?s=test%26signature%3Dtest', 'https://stooq.com/?X-Amz-Signature=test',
      'https://www.eia.gov/#access_token=fixture', 'https://stooq.com/;sessionid=fixture',
    ]) assert.throws(() => valid({[field]:link}),InvalidHistory);
  }
});

test('private cleanup protects both builds, recent stages and unrelated Blob folders',async () => {
  const {files,stage,activate} = fixtures();
  const a=snapshot(), b=snapshot(31), unused=snapshot(33), recent=snapshot(34);
  await stage(a);
  assert.equal((await activate(a)).status,204);
  await stage(unused); await stage(b);
  files.set('technicals/other',{pathname:'technicals/other'});
  for (const f of files.values()) f.uploadedAt = new Date(0);
  await stage(recent);
  assert.equal((await activate(b,digest(pack(a.meta)))).status,204);
  assert.ok(files.has('technicals/other'));
  for (const s of [a,b,recent]) assert.ok([...files.keys()].some(k=>k.includes(s.row.sha256)));
  assert.ok(![...files.keys()].some(k=>k.includes(unused.row.sha256)));
});

test('the optional spot vector belongs only to forward-point records',()=>{
  const id = 'FWD_EURUSD_1M_T';
  const d = Array.from({length:7},(_,i)=>date(i));
  const c = d.map((_,i)=>Math.sin(i));
  const empty = d.map(()=>null);
  const x = {id,d,o:empty,h:empty,l:empty,c,rolls:[],spot:c.map(a=>2+a)};
  assert.equal(validateSeries(pack(x),id).spot.length,d.length);
  for (const spot of [[], c, d]) assert.throws(()=>validateSeries(pack({...x,spot}),id),InvalidHistory);
  assert.throws(()=>validateSeries(pack({...x,id:'LAB'}),'LAB'),InvalidHistory);
});

test('a forward needs an observed origin in the index and the series',()=>{
  const {row,meta,bars} = snapshot();
  const id = 'FWD_EURUSD_1W_O';
  Object.assign(row,{id,sub_class:'TRADED',unit:'pips',bar_type:'close'});
  assert.equal(validateIndex(pack(meta)).series[0].id,id);
  row.sub_class = 'unverified';
  assert.throws(()=>validateIndex(pack(meta)),InvalidHistory);
  const invalid = 'FWD_EURUSD_1W_UNRECOGNISED';
  assert.throws(()=>validateSeries(pack({...bars,id:invalid}),invalid),InvalidHistory);
});

test('old and new index clocks are validated independently and counts must agree', () => {
  const {meta,row} = snapshot();
  const check = (fields, counts={}) =>
    validateIndex(pack({...meta,...counts,series:[{...row,...fields}]}));
  const daily = {raw_lag:2, normal_lag:1, allowances:[1], cadence:'daily', stale:1};
  const late = {stale_count:1};
  check({});
  check(daily, late);
  check({...daily,source:'EIA',cadence:'weekly',normal_lag:2,allowances:[3],stale:0});
  check({...daily,source:'SNB',cadence:'monthly',normal_lag:2,allowances:[1],stale:0});
  const tape = {source:'DTCC FX ATM estimate',raw_lag:61,normal_lag:0,cadence:'print',allowances:[0]};
  check(tape);
  const empty = {...tape,raw_lag:0,status:'no_prints',first:'',last:'',splice:'',bytes:0,rows:0,sha256:''};
  check(empty,{total_bytes:0});
  check({...empty,status:'below_depth'},{total_bytes:0});
  check({...daily,id:'NZON',status:'blocked'},{...late,failed_count:1});
  for (const [id,symbol] of [['SET','^SET.BK'],['FTXIN9','XIN9.FGI']]) {
    const one = {...daily,id,symbol,rows:1,first:row.last,splice:'',asset_class:'Equities',unit:'price',
      status:'below_depth',source:'Yahoo Finance'};
    check(one,late);
    for (const bad of [{id:'OTHER'},{rows:2},{source:'OTHER'},{symbol:'OTHER'},{first:'2000-01-01'}])
      assert.throws(() => check({...one,...bad},late),InvalidHistory);
  }
  for (const edit of [{...daily,allowances:[]},{...daily,allowances:[-1]},
    {...daily,allowances:[1.5]}, {...daily,raw_lag:'2'}, {...daily,raw_lag:null},
    {...daily,unexpected:[1]}, {...daily,normal_lag:3}, {...daily,cadence:'other'},
    {...daily,status:'blocked'}, {...daily,status:'no_prints'}, {...daily,source:tape.source},
    {...daily,cadence:'monthly'}, {...daily,cadence:'weekly'}, {...daily,cadence:'archive'}]) {
    assert.throws(() => check(edit,late),InvalidHistory);
  }
  assert.throws(() => check({...tape,status:'no_prints'}),InvalidHistory);
  assert.throws(() => check({...tape,source:'Generated'}),InvalidHistory);
  assert.throws(() => check(daily),InvalidHistory);
  assert.throws(() => check({...empty,status:'unavailable'},{total_bytes:0}),InvalidHistory);
  assert.throws(() => check({raw_lag:0}),InvalidHistory);
});

test('a private failure reason must be a recognised code on a failed update', () => {
  const {meta,row} = snapshot();
  const failed = {...row, cadence:'daily', raw_lag:0, normal_lag:0, allowances:[0],
    status:'failed', failure_code:'http_403'};
  const bytes = fields => pack({...meta, failed_count:1, series:[{...failed, ...fields}]});
  assert.equal(validateIndex(bytes({})).series[0].failure_code,'http_403');
  for (const failure_code of ['provider message', 'http_999', null, ['timeout'], {}, 200])
    assert.throws(() => validateIndex(bytes({failure_code})), InvalidHistory);
  assert.throws(() => validateIndex(pack({...meta, series:[{...failed,status:'ok'}]})),InvalidHistory);
});

test('permanent exclusions carry only empty former provider metadata and never suppress live outages', () => {
  const {meta,row} = snapshot();
  const fields = {cadence:'daily',normal_lag:0,raw_lag:0,allowances:[0]};
  const empty = {...row,...fields,id:'AU30Y',asset_class:'Rates',sub_class:'Government',unit:'bp',
    source:'No active feed',symbol:'321',aliases:'AU30Y 321',source_url:'https://www.investing.com/rates-bonds/test',
    source_note:'blocked: source refuses cloud IPs. Investing.com 321. No verified equivalent.',
    status:'source_blocked',first:'',last:'',splice:'',primary_first:'',prefix_last:'',prefix_url:'',
    prefix:'',prefix_note:'',sha256:'',bytes:0,rows:0};
  const check = (patch={},counts={}) =>
    validateIndex(pack({...meta,total_bytes:0,...counts,series:[{...empty,...patch}]}));
  check();
  assert.throws(()=>check({},{failed_count:1}),InvalidHistory);
  for (const patch of [{source:'RBNZ'},{failure_code:'http_403'},{rows:1},{checked:'ok'},
    {source_note:''},{symbol:'xyz'},{symbol:'123'},{aliases:'1321'},{source_url:row.source_url},
    {prefix_last:row.first},{status:'failed'},{asset_class:'FX'}]) {
    assert.throws(()=>check(patch),InvalidHistory);
  }
});

test('the Hang Seng TECH, KOSPI 200 and PSEi source links are limited to their exact public pages',()=>{
  const {meta,row}=snapshot();
  const naver='https://finance.naver.com/sise/sise_index.naver?code=KPI200';
  const pse='https://frames.pse.com.ph/compositeSector';
  const hsi='https://www.hsi.com.hk/api/wsit-hsi-ddoc-ea-public-website-proxy/v1/product-data/pub/' +
            'indexes/metadata/v2?data=valueHistoryPub&language=en-hk&indexCodes=02083.00';
  const check=source_url=>validateIndex(pack({...meta,series:[{...row,source_url}]}));
  check(naver);
  check(pse);
  check(hsi);
  for (const [id,symbol,link] of [['KOSPI200','%5EKS200',naver],['HSTECH','HSTECH.HK',hsi],['PSEI','PSEI.PS',pse]]) {
    const source_url = 'https://query1.finance.yahoo.com/v8/finance/chart/'+symbol+'?range=1mo&interval=1d';
    const cash = {...row,id,symbol,source_url,asset_class:'Equities',sub_class:'Index',
      source:'Yahoo Finance',prefix_url:link,second_source_url:link,second:'Local cash index'};
    validateIndex(pack({...meta,series:[cash]}));
  }
  for (const url of [hsi.replace('02083', '12083'), hsi+'&token=extra', naver.replace('KPI200','other'),naver+'&token=value',naver+'#extra',pse+'/other',pse+'?key=bad'])
    assert.throws(()=>check(url),InvalidHistory);
});

test('only approved replacement publishers can extend the price-free clock or public source selectors',()=>{
  const {meta,row}=snapshot();
  function check(fields) {
    return validateIndex(pack({...meta,series:[{...row,cadence:'daily',raw_lag:0,normal_lag:0,allowances:[0],...fields}]}));
  }
  const monthly={source:'Bank of Italy',cadence:'monthly',normal_lag:32,allowances:[33]};
  check(monthly);
  assert.throws(()=>check({...monthly,source:'SNB'}),InvalidHistory);
  const csi='https://www.csindex.com.cn/csindex-home/perf/index-perf?indexCode=000300&startDate=20050408';
  for (const source_url of [csi,'https://a2a.bancaditalia.it/infostat/','https://www.hkgb.gov.hk/en/statistics/closing.html'])
    check({source_url});
  check({source:'Taipei Exchange (TPEx)',cadence:'print',source_url:'https://www.tpex.org.tw/en-us/bond/'});
  for (const source_url of [csi+'&token=secret',csi.replace('000300','invalid'),csi.replace('www.csindex.com.cn','www.tpex.org.tw')])
    assert.throws(()=>check({source_url}),InvalidHistory);
});
