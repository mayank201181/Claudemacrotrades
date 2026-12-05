// Native Node test of the server handler. The synthetic history is generated in memory.
import assert from 'node:assert/strict';
import {gzipSync, gunzipSync} from 'node:zlib';
import {test} from 'node:test';
import {createHandler} from '../../supabase/functions/a52-candles/read.mjs';

const build = 'e'.repeat(20);
const token = 'test-user-bearer';
const service = 'test-server-credential';
function fixture() {
  const rows = Array.from({length: 300}, (_, index) => {
    const day = new Date(Date.UTC(2019, 0, index + 1)).toISOString().slice(0, 10);
    return [day, index, index + 1, index - 1, index];
  });
  const shard = {asset: 'SYNTH', name: 'Fixture', unit: 'fixture', barType: 'OHLC',
    bars: {D: rows, W: []}, status: {D: 'OK', W: 'EMPTY'}, available: {D: ['1M'], W: []},
    starts: {D: {'1M': [250,rows[250][0]]}, W: {}}};
  const envelope = {body: gzipSync(JSON.stringify(shard)).toString('base64'), build, snapshot: 'synthetic'};
  const state = {entitled: true, shareApproved: false, authenticated: true, reads: 0, identities: 0};
  const request = async (url, options) => {
    const auth = options.headers.Authorization;
    if (url.endsWith('/auth/v1/user')) {
      ++state.identities;
      assert.equal(auth, 'Bearer ' + token);
      return Response.json({id:'fixture'}, {status:state.authenticated ? 200 : 401});
    }
    if (url.endsWith('/a52_chart_access')) {
      assert.notEqual(auth, 'Bearer ' + service);
      const {p_link_key, p_device} = JSON.parse(options.body);
      const approvedShare = state.shareApproved && p_link_key === 'k'.repeat(32) && p_device === 'd'.repeat(32);
      return Response.json(approvedShare || (state.entitled && auth === 'Bearer ' + token));
    }
    assert.ok(url.endsWith('/a52_chart_read'));
    assert.equal(auth, 'Bearer ' + service);
    ++state.reads;
    return Response.json(envelope);
  };
  const handler = createHandler({base:'https://test.invalid',anon:'anonymous',service}, request);
  const call = (options = {}, headers = {Authorization: 'Bearer ' + token}) =>
    handler(new Request('https://example.invalid/chart', {method: 'POST',
      headers:{'Content-Type':'application/json', ...headers},
      body:JSON.stringify({asset:'SYNTH', frame:'D', build, ...options})}));
  return {state, call};
}

test('unidentified, revoked and expired readers cannot open a cached private asset', async () => {
  const {state, call} = fixture();
  assert.equal((await call({}, {})).status, 401);
  assert.equal(state.reads, 0);
  assert.equal((await call()).status, 200);
  assert.equal((await call()).status, 200);
  assert.equal(state.reads, 1);
  assert.equal(state.identities, 2);
  state.entitled = false;
  assert.equal((await call()).status, 403);
  assert.equal((await call({share: {key:'x'.repeat(24),device:'j'.repeat(32)}},{})).status, 403);
  state.authenticated = false;
  assert.equal((await call()).status, 401);
  assert.equal(state.reads, 1);
});

test('horizon fallback, immutable build, warm-up and compressed private delivery', async () => {
  const {call} = fixture();
  const reply = await call({horizon:'6M'}, {Authorization:'Bearer ' + token,'Accept-Encoding':'br, gzip'});
  assert.equal(reply.status, 200);
  assert.match(reply.headers.get('Cache-Control'), /private, no-store/);
  assert.equal(reply.headers.get('Content-Encoding'), 'gzip');
  const data = JSON.parse(gunzipSync(Buffer.from(await reply.arrayBuffer())));
  assert.equal(data.horizon, '1M');
  assert.equal(data.build, build);
  assert.equal(data.bars.findIndex(row => row[0] === data.visibleFrom), 199);
  const empty = await (await call({frame:'W'})).json();
  assert.deepEqual(empty.bars, []);
  assert.equal(empty.horizon, null);
});

test('invalid input and oversized request rejected before a private read', async () => {
  const {state, call} = fixture();
  assert.equal((await call({frame:'hourly'})).status, 400);
  assert.equal((await call({asset:'x'.repeat(5000)})).status, 413);
  assert.equal(state.reads, 0);
});

test('approved share key and device can read independently of an expired session', async () => {
  const {state, call} = fixture();
  const query = {share: {key: 'k'.repeat(32), device: 'd'.repeat(32)}};
  state.entitled = false;
  state.authenticated = false;
  state.shareApproved = true;
  assert.equal((await call(query, {})).status, 200);
  assert.equal((await call(query)).status, 200);
  state.shareApproved = false;
  assert.equal((await call(query, {})).status, 403);
  assert.equal(state.reads, 1);
});
