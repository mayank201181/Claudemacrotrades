// node --test tests/a59_trend_health.mjs. Run the real stream with offline generated inputs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { stripTypeScriptTypes } from 'node:module';
import { pathToFileURL } from 'node:url';

let handler;
globalThis.Deno = { serve(fn) { handler = fn; } };
globalThis.a59sql = async (strings) => {
  const s = strings.join('?');
  assert.match(s, /^select/);
  return s.includes('ingest_token') ? [{ v: 'local' }] : [];
};
const src = readFileSync('supabase/functions/dash-trend/index.ts', 'utf8')
  .replace(/^import postgres .*$/m, '').replace(/^const sql = postgres.*$/m, 'const sql = globalThis.a59sql;')
  .replaceAll("'../_shared/", "'" + pathToFileURL('supabase/functions/_shared/').href);
const js = stripTypeScriptTypes(src, { mode: 'transform' });
await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));
async function run(t, params, fetchFn, day = '2026-12-12') {
  t.mock.method(Date, 'now', () => Date.parse(day + 'T00:30Z'));
  t.mock.method(globalThis, 'fetch', fetchFn);
  t.mock.method(globalThis, 'setTimeout', (cb, ms, ...args) => setImmediate(cb, ...args));
  const res = await handler({ json: async () => ({ token: 'local', ...params }) });
  return res.json();
}
const down = async () => new Response(null, { status: 503 });
test('both monitors fail a completed zero-data stream before attempting to store any rows', async (t) => {
  for (const mode of [{ dry: true }, {}, { shadow: 'TM1.1' }]) {
    const result = await run(t, mode, down);
    assert.equal(result.status, 'NO_DATA');
    assert.equal(result.ok, false);
    assert.equal(result.stored, false);
    assert.equal(result.n_ok, 0);
  }
});
const feeds = (day) => {
  const ts = Array.from({ length: 500 }, (_, i) => Date.parse(day) / 1000 - (499 - i) * 86400)
    .filter(t => new Date(t * 1000).getUTCDay() % 6);
  const x = ts.map((_, i) => 1 + Math.sin((20261212 + i) / 4) / 20);
  return async url => {
    if (url.includes('fredgraph')) return new Response(['date,x', ...ts.map((t, i) =>
      new Date(t * 1000).toISOString().slice(0, 10) + ',' + x[i])].join('\n'));
    if (!url.includes('finance.yahoo')) return down();
    return Response.json({ chart: { result: [{ timestamp: ts, meta: { exchangeTimezoneName: 'Asia/Tokyo' },
      indicators: { quote: [{ close: x }] } }] } });
  };
};
test('session lag is visible even inside TM1 scoring tolerance, using separate venue calendars', async (t) => {
  const params = { only: ['UST10Y', 'NKY'] };
  const { fetch_errors, n_ok } = await run(t, params, feeds('2026-12-08'));
  assert.equal(n_ok, 2); // preserve scoring for existing consumers
  for (const a of params.only) assert.match(fetch_errors['_lag_' + a] || '', /stale by 3 days.*2026-12-11/);
  const jan = await run(t, params, feeds('2027-01-08'), '2027-01-12');
  assert.equal(jan.fetch_errors._lag_NKY, undefined); // Coming of Age Day
  assert.match(jan.fetch_errors._lag_UST10Y, /stale by 1 day/);
});
test('the latest screen warns on missed scheduled runs and labels the stale row and count', async () => {
  const window = {};
  const now = Date.parse('2026-12-15T01:30Z');
  runInNewContext(readFileSync('site/trend.js', 'utf8'), {
    window, document: { getElementById: () => true }, fetch: down, Date: class extends Date { static now() { return now; } },
  });
  const el = { querySelectorAll: () => [], querySelector: () => ({}), innerHTML: '' };
  const run = { run_date: '2026-12-12', run_utc: '2026-12-12T00:30Z', status: 'OK', n_assets: 1,
    fetch_errors: { _lag_NKY: 'stale by 3 days (expected 2026-12-11)' } };
  const states = [{ asset_id: 'NKY', status: 'OK', asset_class: 'equities', state: 'UP', last_date: '2026-12-08' }];
  window.MacroDeskTrend.render(el, { active: () => true, store: () => null, esc: String, rpc: async () => ({ run, states }) });
  await new Promise(setImmediate);
  assert.equal(el.innerHTML.includes('every asset on time'), false);
  assert.match(el.innerHTML, /2026-12-15/);
  assert.ok(el.innerHTML.split('stale by 3 days').length >= 3);
});
