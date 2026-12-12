// Run with node --test tests/a59_mark_outages.mjs. Local, generated unit inputs only.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { pathToFileURL } from 'node:url';
import { fetchYahooChart, newBreaker } from '../supabase/functions/_shared/yahoo.ts';

let handler, ideas, rows;
globalThis.Deno = { serve(fn) { handler = fn; } };
globalThis.a59sql = async (strings) => {
  const s = strings.join('?').trim();
  assert.match(s, /^select/i);
  if (s.includes('from dash.config')) return [{ v: 'local', value: 'local' }];
  if (s.includes('from dash.tested')) return ideas;
  if (s.includes("where proxy is not null and status = 'open'")) return rows;
  return [];
};
async function load(name) {
  const src = readFileSync('supabase/functions/' + name + '/index.ts', 'utf8')
    .replace(/^import postgres .*$/m, '').replace(/^const sql = postgres.*$/m, 'const sql = globalThis.a59sql;')
    .replaceAll("'../_shared/", "'" + pathToFileURL('supabase/functions/_shared/').href);
  const js = stripTypeScriptTypes(src, { mode: 'transform' });
  await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));
  const fn = handler;
  return (params = {}) => fn({ json: async () => ({ token: 'local', dry: true, ...params }) });
}
const mark = await load('dash-mark'), history = await load('dash-history');
const sec = (day) => Date.parse(day + 'T20:00Z') / 1000;
const chart = (timestamp, close) => Response.json({ chart: { result: [{ timestamp,
  meta: { exchangeTimezoneName: 'America/New_York' }, indicators: { quote: [{ close }] } }] } });

test('old nonempty hourly responses never overwrite a current mark, even with fresh daily data', async (t) => {
  t.mock.method(Date, 'now', () => Date.parse('2026-12-12T00:30Z'));
  ideas = [];
  rows = [{ proxy: 'UNIT', direction: 1, entry: 1, stop: 0 }];
  let day = '2026-12-09';
  t.mock.method(globalThis, 'fetch', async url => chart([sec(url.includes('interval=1d') ? '2026-12-11' : day)], [1]));
  const out = await (await mark()).json();
  assert.equal(out.stale_count, 1);
  assert.match(out.stale[0].reason, /2026-12-09.*2026-12-11/);
  assert.equal(out.would.live_marks.length, 0);
  day = '2026-12-11';
  assert.equal((await (await mark()).json()).live, 1);
  day = '2026-12-24';
  t.mock.method(Date, 'now', () => Date.parse('2026-12-26T00:30Z'));
  assert.equal((await (await mark()).json()).live, 1);
});
test('a throttled or server-wide outage stops early and fails the empty run', async (t) => {
  ideas = Array.from({ length: 40 }, (_, i) => ({ proxy: 'UNIT' + i, d: '2026-12-10' }));
  rows = [];
  let status, calls;
  t.mock.method(globalThis, 'fetch', async () => { calls++; return new Response(null, { status }); });
  for (status of [429, 503]) {
    calls = 0;
    const res = await mark();
    assert.equal(res.status, 503);
    assert.equal((await res.json()).ok, false);
    assert.ok(calls > 0 && calls <= 16, String(calls));
  }
  ideas = [];
  assert.equal((await mark()).status, 200);
});
test('Retry-After holds the affected host only, including HTTP date form', async (t) => {
  let now = Date.parse('2026-12-12T00:00Z');
  t.mock.method(Date, 'now', () => now);
  for (const absolute of [false, true]) {
    const breaker = newBreaker();
    let attempts = 0;
    const fetchFn = async (url) => {
      if (url.includes('query2')) return Response.json({});
      attempts++;
      return new Response(null, { status: 429, headers: {
        'Retry-After': absolute ? new Date(now + 3000).toUTCString() : '3' } });
    };
    for (let i = 0; i < 4; i++) {
      assert.equal((await fetchYahooChart('UNIT', '1d', '1mo', { breaker, fetchFn })).reason, null);
      now += 1000;
    }
    assert.equal(attempts, 2);
  }
});
test('both history intervals reject header-only output after filtering', async (t) => {
  let times, values;
  t.mock.method(globalThis, 'fetch', async () => chart(times, values));
  for (const interval of ['1d', '60m']) {
    for (const [ts, close, expected] of [[[], [], 404], [[null], [1], 404], [[sec('2026-12-11')], [null], 404],
        [[sec('2026-12-11')], [1], 200]]) {
      times = ts; values = close;
      const res = await history({ interval, symbol: 'UNIT' });
      assert.equal(res.status, expected);
      if (expected === 200) assert.equal(res.headers.get('x-rows'), '1');
    }
  }
});
