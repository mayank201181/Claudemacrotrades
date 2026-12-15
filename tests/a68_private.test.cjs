// In-memory A52 storage double. No network or authentication provider.
const test = require('node:test');
const assert = require('node:assert/strict');
const {gunzipSync} = require('node:zlib');
const {createHash} = require('node:crypto');

const id = 'XX0000000001';
const row = (date,nav=1) => ({date,currency:'USD',shares:5,nav});
const book = (...rows) => ({version:1,funds:rows.length ? {[id]:rows} : {}});
const first = row('2026-01-05'), second = row('2026-01-06',2);
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const read = async res => JSON.parse(gunzipSync(Buffer.from(await res.arrayBuffer())));

async function service() {
  const {createFlowStore,pack} = await import('../site/lib/flows-store.mjs');
  const {createFlowArchive} = await import('../site/api/technicals/flows-archive.mjs');
  let now = new Date('2026-01-05T22:07:00Z'), current = null, writes = 0, calls = 0;
  const blob = {
    get: async (path, opts) => {
      calls++;
      assert.equal(path,'flows/v1/prospective.gz');
      assert.deepEqual(opts,{access:'private',useCache:false});
      return current && {statusCode:200,blob:{etag:hash(current)},stream:new Response(current).body};
    },
    put: async (path, bytes, opts) => {
      assert.equal(path,'flows/v1/prospective.gz');
      assert.equal(opts.access,'private');
      assert.equal(opts.addRandomSuffix,false);
      if (current ? (!opts.allowOverwrite || opts.ifMatch !== hash(current)) : opts.allowOverwrite)
        throw Object.assign(new Error('secret'),{name:'BlobPreconditionFailedError'});
      current = bytes;
      writes++;
    }
  };
  const verify = (token,workflow,aud) => {
    assert.equal(workflow,'flows');
    assert.equal(aud,'macro-desk:a68-flows:private');
    return token === 'fixture';
  };
  const handler = createFlowArchive(verify,createFlowStore(blob,() => now));
  const call = (method,body,ticket,auth='fixture',query='') => {
    const headers = auth ? {authorization:'Bearer '+auth} : {};
    if (body) Object.assign(headers,{'content-type':'application/gzip','x-a68-sha256':hash(body),
      'x-a68-claim':ticket});
    return handler(new Request('https://example.invalid/archive'+query,{method,body,headers}));
  };
  return {call,pack,blob,set:t => now = new Date(t), count:() => ({writes,calls})};
}

test('only the OIDC-bound main flows workflow can read the prospective archive',async () => {
  const {matchesWorkflow} = await import('../site/api/technicals/chart-ingest.mjs');
  const repo = 'mayank201181/Claudemacrotrades', ref = 'refs/heads/main';
  const claims = {repository:repo, repository_id:'1405340550', repository_owner_id:'266407286',ref,
    sub:'repo:mayank201181@266407286/Claudemacrotrades@1405340550:ref:'+ref,
    workflow_ref:repo+'/.github/workflows/flows.yml@'+ref,event_name:'schedule'};
  assert.equal(matchesWorkflow(claims,'flows'),true);
  assert.equal(matchesWorkflow(claims,'technicals'),false);
  assert.equal(matchesWorkflow({...claims,ref:'refs/heads/draft'},'flows'),false);
  assert.equal(matchesWorkflow({...claims,event_name:'pull_request'},'flows'),false);
  const s = await service();
  for (const method of ['GET','POST','PUT']) {
    assert.equal((await s.call(method,null,null,'')).status,401);
    assert.equal((await s.call(method,null,null,'wrong')).status,403);
  }
  assert.equal((await s.call('DELETE')).status,405);
  assert.equal((await s.call('GET',null,null,'fixture','?path=another')).status,400);
  assert.deepEqual(s.count(),{calls:0,writes:0});
});

test('one claim and one append per class/day, including across midnight and job retries',async () => {
  const s = await service();
  assert.deepEqual(await read(await s.call('GET')),book());
  assert.equal(s.count().writes,0);
  const res = await s.call('POST');
  const claim = res.headers.get('x-a68-claim');
  assert.equal(claim.length,64);
  assert.equal(res.headers.get('vercel-cdn-cache-control'),'no-store');
  assert.deepEqual(await read(res),book());
  assert.equal((await s.call('PUT',s.pack(book(first)),claim)).status,204);
  assert.equal((await s.call('PUT',s.pack(book(first)),claim)).status,409);
  for (const time of ['2026-01-05T22:37:00Z','2026-01-06T00:01:00Z','2026-01-06T12:37:00Z']) {
    s.set(time);
    const duplicate = await s.call('POST');
    assert.equal(duplicate.headers.get('x-a68-claim'),null);
    assert.deepEqual(await read(duplicate),book(first));
  }
  assert.equal(s.count().writes,2);
  s.set('2026-01-06T22:37:00Z');
  const today = (await s.call('POST')).headers.get('x-a68-claim');
  assert.equal((await s.call('PUT',s.pack(book(first,second)),claim)).status,409);
  for (const replacement of [book(),book(second),book(row(first.date,3)),book(first,second,row('2026-01-07'))])
    assert.ok([400,409].includes((await s.call('PUT',s.pack(replacement),today)).status));
  assert.equal((await s.call('PUT',s.pack(book(first,second)),today)).status,204);
  assert.deepEqual(await read(await s.call('GET')),book(first,second));
});

test('bad day, duplicate, replay, metadata, multi-row seed or unreadable storage cannot reset the book',async () => {
  const s = await service();
  const claim = (await s.call('POST')).headers.get('x-a68-claim');
  for (const invalid of [book(first,first), book(row('2026-01-03')), book(row('2026-02-01')),
    book(row(first.date,-1)), book({...first,any:'metadata'}),book({...first,shares:null}),
    book(row('2026-01-02'),first),{...book(first),unknown:true}]) {
    assert.ok([400,409].includes((await s.call('PUT',s.pack(invalid),claim)).status));
  }
  assert.deepEqual(await read(await s.call('GET')),book());
  s.blob.get = async () => {throw new Error('secret');};
  const failure = await s.call('POST');
  assert.equal(failure.status,503);
  assert.equal(await failure.text(),'');
});

test('competing reservations use conditional writes and a failed read-back withholds success',async () => {
  const s = await service();
  const both = await Promise.all([s.call('POST'),s.call('POST')]);
  assert.deepEqual(both.map(r=>r.status).sort(),[200,409]);
  assert.equal(both.filter(r=>r.headers.has('x-a68-claim')).length,1);
  const claim = both.find(r=>r.status===200).headers.get('x-a68-claim');
  s.blob.put = async () => {};
  assert.equal((await s.call('PUT',s.pack(book(first)),claim)).status,409);
  assert.deepEqual(await read(await s.call('GET')),book());
});
