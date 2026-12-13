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
import {createStore,LIMIT} from '../site/lib/history-store.mjs';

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
      if (old) assert.equal(options.ifMatch,old.etag);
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
