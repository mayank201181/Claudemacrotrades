// fetchYahooChart and staleReason (dash-mark's download and its stale list). Run: npx -y tsx --test supabase/functions/_shared/yahoo.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fetchYahooChart, newBreaker, staleReason, type FetchLike } from './yahoo.ts';

const ok = (body: unknown) => ({ ok: true, status: 200, json: () => Promise.resolve(body) });
const bad = (status: number) => ({ ok: false, status, json: () => Promise.resolve({}) });

test('a 200 on the first host is returned without a retry', async () => {
  const calls: string[] = [];
  const f: FetchLike = (u) => { calls.push(u); return Promise.resolve(ok({ chart: 1 })); };
  const r = await fetchYahooChart('ABC=X', '60m', '1mo', { fetchFn: f });
  assert.deepEqual(r, { json: { chart: 1 }, reason: null });
  assert.equal(calls.length, 1); assert.match(calls[0], /^https:\/\/query1\.finance\.yahoo\.com\/v8\/finance\/chart\/ABC%3DX\?interval=60m&range=1mo$/);
});

test('a non-200 is retried once on query2; both failing gives no data and the reason', async () => {
  const calls: string[] = [];
  const f: FetchLike = (u) => { calls.push(u); return Promise.resolve(u.includes('query1') ? bad(429) : ok({ chart: 2 })); };
  assert.deepEqual(await fetchYahooChart('ABC', '1d', '1y', { fetchFn: f }), { json: { chart: 2 }, reason: null });
  assert.equal(calls.length, 2); assert.match(calls[1], /query2\.finance\.yahoo\.com/);
  const r = await fetchYahooChart('ABC', '1d', '1y', { fetchFn: () => Promise.resolve(bad(503)) });
  assert.equal(r.json, null); assert.equal(r.reason, 'query1 HTTP 503; query2 HTTP 503');
});

test('a thrown fetch and a hung fetch are caught: the hung one is aborted at the timeout', async () => {
  const thrown = await fetchYahooChart('ABC', '1d', '1y', { fetchFn: () => Promise.reject(new Error('connection reset')) });
  assert.equal(thrown.json, null); assert.equal(thrown.reason, 'query1 connection reset; query2 connection reset');
  const hang: FetchLike = (_u, init) => new Promise((_res, rej) => init!.signal!.addEventListener('abort', () => rej(new Error('aborted'))));
  const t0 = Date.now();
  const r = await fetchYahooChart('ABC', '1d', '1y', { fetchFn: hang, timeoutMs: 30 });
  assert.equal(r.json, null); assert.equal(r.reason, 'query1 timeout 30 ms; query2 timeout 30 ms');
  assert.ok(Date.now() - t0 < 1000);
});

test('after the breaker limit of lost requests, later symbols are not fetched', async () => {
  const br = newBreaker(2);
  let n = 0;
  const f: FetchLike = () => { n++; return Promise.reject(new Error('down')); };
  await fetchYahooChart('AAA', '1d', '1y', { fetchFn: f, breaker: br });
  assert.equal(n, 2);
  const r = await fetchYahooChart('BBB', '1d', '1y', { fetchFn: f, breaker: br });
  assert.equal(n, 2); assert.match(r.reason!, /^not fetched/);
  // an HTTP error is an answer, not a lost request: it never trips the breaker
  const br2 = newBreaker(1);
  await fetchYahooChart('AAA', '1d', '1y', { fetchFn: () => Promise.resolve(bad(404)), breaker: br2 });
  assert.equal(br2.lost, 0);
});

test('staleReason names the failed leg, else the fallback', () => {
  const errs = new Map([['BBB', 'query1 HTTP 429; query2 HTTP 429']]);
  assert.equal(staleReason(['AAA', 'BBB'], errs), 'BBB: query1 HTTP 429; query2 HTTP 429');
  assert.equal(staleReason(['AAA'], errs), 'no hourly bars');
});
