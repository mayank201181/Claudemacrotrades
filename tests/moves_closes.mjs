// In-memory only, including the gzip and identity substitutes.
import assert from 'node:assert/strict';
import {gzipSync} from 'node:zlib';
import {handler} from '../site/api/moves/closes.mjs';
import {createAuthorizer} from '../site/lib/chart-read.mjs';

const blobs = new Map();
let identity, membership = true, reads = 0;
const verify = async (_, wf, aud) => wf === identity && aud === 'macro-desk:moves:write';
const auth = createAuthorizer({supabaseUrl:'https://desk.invalid'},async url =>
  url.endsWith('/user') ? Response.json({id:crypto.randomUUID(), aud:'authenticated', email_confirmed_at:true}) :
    new Response(null,{status:membership ? 200 : 403}),{},false);
const api = handler(verify,auth,async (key, opts) => {
  assert.equal(opts.access,'private');
  reads++;
  const data = blobs.get(key);
  return data && {stream:new Response(data).body,blob:{etag:String(data.length)}};
}, async (key,bytes,opts) => {
  assert.equal(opts.access,'private');
  if (blobs.has(key)) assert.equal(opts.ifMatch, String(blobs.get(key).length));
  blobs.set(key,bytes);
});
const first = new Date().toISOString();
const second = new Date(Date.now()+1000).toISOString();
const doc = {built_at:first,cuts:{latest:{A:[Math.random(),'bp']}}};
async function request(code, frame, body, stamp=first, signed=true) {
  const query = new URLSearchParams({frame});
  if (!body) {query.set('date','latest');query.set('built_at',stamp);}
  const req = new Request('https://desk.invalid/api/moves/closes?'+query,{
    method:body?'PUT':'GET',headers:signed ? {Authorization:'Bearer '+crypto.randomUUID()} : {},
    body:body && gzipSync(JSON.stringify(body))
  });
  const r = await api(req);
  assert.match(r.headers.get('cache-control'),/private, no-store/);
  assert.equal(r.status,code);
  return r.json();
}
await request(401,'daily',null,first,false);
membership = false;
await request(403,'daily');
await request(403,'daily',doc);
assert.equal(reads,0);
membership = true;
identity = 'history';
await request(200,'daily',doc);
await request(409,'daily',doc);
await request(404,'daily',null,second);
assert.deepEqual((await request(200,'daily')).rows,doc.cuts.latest);
await request(403,'h4',doc);
identity = 'technicals_h4';
await request(200,'h4',doc);
assert.equal(blobs.size,2);
identity = 'moves_late';
const next = {built_at:second, cuts:{latest:{}},keep:['A']};
await request(409,'late',next);
await request(200,'late',{...next,previous:first});
assert.deepEqual((await request(200,'daily',null,second)).rows,doc.cuts.latest);
await request(404,'daily');
console.log('Private workflow, membership, edition and storage checks passed');
