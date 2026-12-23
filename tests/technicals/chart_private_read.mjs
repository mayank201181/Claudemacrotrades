// Run npm ci --prefix site, then node --test tests/technicals/chart_private_read.mjs.
// All identity responses and generated bars stay inside this process.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {test} from 'node:test';
import {gzipSync, gunzipSync} from 'node:zlib';
import {createAuthorizer, createHandler} from '../../site/lib/chart-read.mjs';
import {loadShard, validatePrintSessions} from '../../site/lib/chart-store.mjs';
import chartAssets from '../../site/lib/chart-assets.json' with {type:'json'};

const build = 'e'.repeat(20);
const token = 'fixture-access-token';
const member = {id:'fixture-reader', aud:'authenticated', email_confirmed_at:'2001-03-05T12:00:00Z'};
const share = {key:'k'.repeat(32), device:'d'.repeat(32)};
const config = {supabaseUrl:'https://desk.invalid', supabaseKey:'fixture-anon-key'};
const bearer = {Authorization:'Bearer ' + token};
const query = {asset:'SYNTH', build, frame:'D', horizon:'6M'};

function generateShard() {
  const bars = Array.from({length:300}, (_,i) =>
    [new Date(Date.UTC(2019,0,i+1)).toISOString().slice(0,10), i+2, i+4, i+1, i+3]);
  return {asset:query.asset, name:'Synthetic asset', unit:'test', barType:'ohlc',
    status:{D:'OK',W:'EMPTY'}, bars:{D:bars,W:[]}, available:{D:['1M'],W:[]},
    starts:{D:{'1M':[250,bars[250][0]]},W:{}}};
}

function fixture(environment = {}, reader) {
  const state = {identity:{...member}, userStatus:200, deskStatus:200, shareStatus:403, scanStatus:400,
    userCalls:0, deskCalls:0, shareCalls:0, loads:0};
  const paths = [];
  const gate = async (url, options) => {
    assert.equal(new URL(url).origin, config.supabaseUrl);
    assert.equal(options.headers.apikey, config.supabaseKey);
    const path = new URL(url).pathname;
    paths.push(path);
    if (path === '/auth/v1/user') {
      assert.equal(options.method, 'GET');
      assert.equal(options.headers.Authorization, bearer.Authorization);
      ++state.userCalls;
      return Response.json(state.identity, {status:state.userStatus});
    }
    assert.equal(options.method,'POST');
    const body = JSON.parse(options.body);
    if (path === '/rest/v1/rpc/dash_feed_index') {
      assert.equal(options.headers.Authorization, bearer.Authorization);
      assert.deepEqual(body, {p_family:'__chart_access__'});
      ++state.deskCalls;
      return Response.json([], {status:state.deskStatus});
    }
    if (path === '/rest/v1/rpc/dash_scan_ok') {
      assert.equal(options.headers.Authorization, undefined);
      assert.deepEqual(Object.keys(body).sort(), ['p_device','p_k']);
      return Response.json(true, {status:body.p_k===share.key && body.p_device===share.device ? state.scanStatus : 400});
    }
    assert.equal(path, '/rest/v1/rpc/dash_share_all');
    assert.equal(options.headers.Authorization, undefined);
    assert.equal(body.p_fn, 'dash_feed_index');
    assert.deepEqual(body.p_args, {p_family:'__chart_access__'});
    ++state.shareCalls;
    return Response.json([], {status:body.p_k===share.key && body.p_device===share.device ? state.shareStatus : 403});
  };
  const envelope = {build, snapshot:'2001-03-05T12:00:00Z', shard:generateShard()};
  const handler = createHandler(createAuthorizer(config,gate,environment), async (asked,id,study,frame) => {
    ++state.loads;
    return reader ? reader(asked,id,study,frame) : asked===build && id===query.asset ? envelope : null;
  });
  const call = (overrides={}, headers=bearer) => handler(new Request('https://chart.invalid/api/technicals/candles', {
    method:'POST', headers:{'Content-Type':'application/json', ...headers}, body:JSON.stringify({...query,...overrides})
  }));
  return {call, state, paths, handler};
}

test('requires a confirmed authenticated Supabase user and current desk RPC access on every read', async () => {
  const {state,call,paths} = fixture();
  assert.equal((await call({},{})).status,401);
  assert.deepEqual(paths,[]);
  assert.equal((await call()).status,200);
  assert.equal((await call()).status,200);
  state.deskStatus=400; // PostgREST exception from the existing dash.allowed() gate.
  assert.equal((await call()).status,403);
  state.userStatus=401;
  state.deskStatus=200;
  assert.equal((await call()).status,401);
  state.userStatus=200;
  for (const identity of [{...member,aud:'anon'}, {...member,email_confirmed_at:null}, {...member,id:null}]) {
    state.identity=identity;
    assert.equal((await call()).status,401);
  }
  assert.equal(state.loads,2);
  assert.equal(state.userCalls,7);
  assert.equal(state.deskCalls,7);
});

test('approved Technicals scan link/device reads charts without session and stops on revocation', async () => {
  const {state,call} = fixture();
  assert.equal((await call({share},{})).status,403);
  state.scanStatus=200;
  assert.equal((await call({share},{})).status,200);
  assert.equal((await call({share:{...share,device:'x'.repeat(32)}},{})).status,403);
  state.scanStatus=400;
  assert.equal((await call({share},{})).status,403);
  state.scanStatus=503;
  assert.equal((await call({share},{})).status,503);
});

test('existing approved whole-desk link/device works without session and stops on revocation', async () => {
  const {state,call} = fixture();
  assert.equal((await call({share},{})).status,403);
  state.shareStatus=200;
  assert.equal((await call({share},{})).status,200);
  assert.equal((await call({share:{...share,device:'x'.repeat(32)}},{})).status,403);
  state.userStatus=401;
  assert.equal((await call({share})).status,200);
  state.shareStatus=403;
  assert.equal((await call({share})).status,403);
  assert.equal((await call({share:{key:share.key,device:'short'},approved:true},{})).status,401);
  assert.equal(state.loads,2);
});

test('temporary preview reader requires matching confirmed user, preview deployment and unexpired grant', async () => {
  const expiry = Date.now() + 60_000;
  const preview = {VERCEL_ENV:'preview',A52_PREVIEW_READER_SUB:member.id,
    A52_PREVIEW_READER_UNTIL:new Date(expiry).toISOString()};
  for (const [environment, expected] of [[preview,200], [{...preview,VERCEL_ENV:'production'},403],
      [{...preview,VERCEL_ENV:'development'},403], [{...preview,A52_PREVIEW_READER_SUB:'different'},403],
      [{...preview,A52_PREVIEW_READER_UNTIL:new Date(expiry-120000).toISOString()},403]]) {
    const {call,state} = fixture(environment);
    state.deskStatus=403;
    assert.equal((await call()).status,expected);
    state.userStatus=401;
    assert.equal((await call()).status,401);
    assert.equal((await call({},{})).status,401);
  }
});

test('private gzip window carries exact build, horizon fallback and 199 overlay warm-up bars', async () => {
  const {call} = fixture();
  const compressed=await call({},{...bearer,'Accept-Encoding':'br, gzip'});
  assert.equal(compressed.status,200);
  assert.match(compressed.headers.get('cache-control'),/private, no-store/);
  for(const key of ['CDN-Cache-Control','Vercel-CDN-Cache-Control']) assert.equal(compressed.headers.get(key),'no-store');
  assert.equal(compressed.headers.get('Content-Encoding'),'gzip');
  const bytes=Buffer.from(await compressed.arrayBuffer());
  assert.ok(bytes.length<300000);
  const data=JSON.parse(gunzipSync(bytes));
  assert.equal(data.build,build);
  assert.equal(data.horizon,'1M');
  assert.equal(data.bars.findIndex(row => row[0]===data.visibleFrom),199);
  const plain=await call({},{...bearer,'Accept-Encoding':'gzip;q=0, br'});
  assert.equal(plain.headers.get('content-encoding'),null);
  assert.deepEqual(await plain.json(),data);
  const empty=await (await call({frame:'W'})).json();
  assert.deepEqual(empty.bars,[]); assert.equal(empty.horizon,null);
});

test('production archive cache deduplicates reads by exact build and digest, retaining per-request access', async t => {
  // Use the Blob SDK's own HTTP mock transport. The real production loader owns both caches.
  const {MockAgent,getGlobalDispatcher,setGlobalDispatcher} =
    createRequire(new URL('../../site/package.json',import.meta.url))('undici');
  const agent=new MockAgent();
  agent.disableNetConnect();
  const previous=getGlobalDispatcher();
  setGlobalDispatcher(agent);
  const keys=['BLOB_READ_WRITE_TOKEN','BLOB_STORE_ID','VERCEL_OIDC_TOKEN'];
  const saved = Object.fromEntries(keys.map(k=>[k,process.env[k]]));
  for (const k of keys) delete process.env[k];
  process.env.BLOB_READ_WRITE_TOKEN='vercel_blob_rw_fixture_fake';
  t.after(async ()=>{
    setGlobalDispatcher(previous);
    for (const k of keys) if (saved[k]===undefined) delete process.env[k]; else process.env[k]=saved[k];
    await agent.close();
  });
  const pool=agent.get('https://fixture.private.blob.vercel-storage.com');
  const asset='CADSEK';
  const bytes=gzipSync(JSON.stringify({...generateShard(),asset}));
  const digest=createHash('sha256').update(bytes).digest('hex');
  const prefix='/technicals/v1/';
  const last='a'.repeat(20), missing='b'.repeat(20);
  for (const id of [build,last]) {
    const ids = id === last ? chartAssets.filter(s => s !== 'HUF5YIRS') : chartAssets;
    const assets = Object.fromEntries(ids.map(s => [s, s === asset ? digest : 'f'.repeat(64)]));
    const manifest={build:id,snapshot:'2001-03-05T12:00:00Z',assets};
    pool.intercept({path:prefix+'releases/'+id+'/manifest.json'}).reply(200,JSON.stringify(manifest));
  }
  pool.intercept({path:prefix+'objects/'+digest+'.gz'}).reply(200,bytes);
  pool.intercept({path:prefix+'releases/'+missing+'/manifest.json'}).reply(404);
  const {state,call}=fixture({},loadShard);
  assert.equal((await call({asset})).status,200);
  assert.equal((await call({asset})).status,200);
  assert.equal((await (await call({asset,build:last})).json()).build,last);
  assert.equal((await call({asset:'HUF5YIRS',build:last})).status,409);
  assert.equal((await call({asset,build:missing})).status,409);
  state.deskStatus=403;
  assert.equal((await call()).status,403);
  assert.equal(state.loads,5);
  assert.equal(state.userCalls,6);
  agent.assertNoPendingInterceptors();
});

test('unavailable services and wrong generation fail closed and request errors avoid private reads', async () => {
  const {state,call,handler}=fixture();
  state.userStatus=503; assert.equal((await call()).status,503); state.userStatus=200;
  state.deskStatus=429; assert.equal((await call()).status,503); state.deskStatus=200;
  assert.equal((await call({asset:'x'.repeat(5000)})).status,413);
  assert.equal((await call({frame:'hourly'})).status,400);
  assert.equal((await call({build:'latest'})).status,400);
  assert.equal((await handler(new Request('https://chart.invalid'))).status,405);
  assert.equal(state.loads,0);
  for (const envelope of [{build:'f'.repeat(20),shard:generateShard()},
      {build,shard:{...generateShard(),asset:'DIFFERENT'}}]) {
    const wrong=fixture({},()=>envelope);
    assert.equal((await wrong.call()).status,503);
  }
});

test('selected study is separately authorized, SHA-verified, and cut to visible candle dates', async t => {
  const {MockAgent,getGlobalDispatcher,setGlobalDispatcher} =
    createRequire(new URL('../../site/package.json',import.meta.url))('undici');
  const agent = new MockAgent();
  agent.disableNetConnect();
  const previous = getGlobalDispatcher(), previousToken = process.env.BLOB_READ_WRITE_TOKEN;
  setGlobalDispatcher(agent);
  process.env.BLOB_READ_WRITE_TOKEN = 'vercel_blob_rw_fixture_fake';
  t.after(async () => {
    setGlobalDispatcher(previous);
    if (previousToken === undefined) delete process.env.BLOB_READ_WRITE_TOKEN;
    else process.env.BLOB_READ_WRITE_TOKEN = previousToken;
    await agent.close();
  });

  const pool = agent.get('https://fixture.private.blob.vercel-storage.com');
  const version = '8'.repeat(20), root = generateShard(), length = root.bars.D.length;
  const reading = Array.from({length},(_,i) => i / 17);
  const tape = {reading,lines:{signal:reading.map(n => n-1)},events:{cross:[7,249,250,294]}};
  const part = gzipSync(JSON.stringify({asset:query.asset,frame:'D',studies:{macd:tape,other:tape}}));
  const digest = data => createHash('sha256').update(data).digest('hex');
  const h = digest(part);
  root.studyParts = {D:{macd:h,other:h},W:{}};
  const bytes = gzipSync(JSON.stringify(root)), rootHash = digest(bytes);
  const manifest = {build:version,snapshot:'2001-03-05T12:00:00Z',assets:{SYNTH:rootHash},parts:{SYNTH:[h]}};
  const prefix = '/technicals/v1/';
  pool.intercept({path:prefix+'releases/'+version+'/manifest.json'}).reply(200,JSON.stringify(manifest));
  pool.intercept({path:prefix+'objects/'+rootHash+'.gz'}).reply(200,bytes);
  pool.intercept({path:prefix+'objects/'+h+'.gz'}).reply(200,part);
  // The same real archive reader is used on every request, including cache hits.
  const {call,state} = fixture({}, loadShard);
  assert.equal((await call({build:version,study:'macd'},{})).status,401);
  assert.equal(state.loads,0);
  assert.equal((await call({build:version,study:'toString'})).status,400);
  const blank = await (await call({build:version})).json();
  assert.ok(!Object.hasOwn(blank,'reading'));
  const selected = {build:version,study:'macd'};
  const result = await call(selected);
  assert.equal(result.status,200);
  const data = await result.json();
  assert.equal(data.build,version); assert.equal(data.horizon,'1M');
  assert.equal(data.study,'macd'); assert.equal(data.asset,root.asset); assert.equal(data.frame,'D');
  assert.deepEqual(data.dates,root.bars.D.slice(250).map(r=>r[0]));
  assert.deepEqual(data.reading,reading.slice(250));
  assert.deepEqual(data.lines.signal,tape.lines.signal.slice(250));
  assert.deepEqual(data.events.cross,[0,44]);
  assert.ok(!Object.hasOwn(data,'bars') && !Object.hasOwn(data,'other'));
  assert.equal((await call({build:version,study:'unknown'})).status,400);
  assert.equal((await call(selected)).status,200);
  state.deskStatus=403;
  assert.equal((await call(selected)).status,403);
  agent.assertNoPendingInterceptors();

  const legacy = fixture();
  assert.equal((await legacy.call()).status,200);
  assert.equal((await legacy.call({study:'macd'})).status,409);
});

test('private print windows include actual counts on gap days and preserve both outside ticks', async () => {
  const dates = ['2001-03-06','2001-03-07','2001-03-08'];
  const native = [[dates[0],null,null,null,-1],[dates[2],null,null,null,3]];
  const sessions = [[dates[0],5,4,1,-1,4],[dates[1],null,null,null,null,2],[dates[2],1,2,1,3,8]];
  const shard = {asset:'TEST',name:'Test',unit:'bp',barType:'close-only',
    status:{D:'fresh',W:'unavailable'},available:{D:['ALL'],W:[]},
    bars:{D:native,W:[]},starts:{D:{ALL:[0,dates[0]]},W:{}},printSessions:{D:sessions,W:[]}};
  validatePrintSessions(shard);
  const envelope = {snapshot:'2001-03-08T21:00:00Z',build:'f'.repeat(20)};
  const {call,state} = fixture({}, async () => ({...envelope,shard}));
  const input = {asset:'TEST',build:envelope.build,horizon:'ALL'};
  assert.equal((await call(input,{})).status,401);
  assert.equal(state.loads,0);
  const response = await call(input);
  assert.equal(response.status,200);
  assert.match(response.headers.get('cache-control'), /private, no-store/);
  const data = await response.json();
  assert.deepEqual(data.printSessions,sessions);
  assert.deepEqual(data.bars,native);
  const malformed = structuredClone(shard);
  malformed.printSessions.D[1][5] = 7;      // Seven trades without two late ones that agree: a gap as well.
  validatePrintSessions(malformed);
  malformed.printSessions.D[1][4] = 1;
  assert.throws(() => validatePrintSessions(malformed));
});
