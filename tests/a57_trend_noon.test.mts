// A57-012: dash-trend's 17:00 New York daily close never comes from an earlier hour or a forming bar.
// Run: npx -y tsx --test tests/a57_trend_noon.test.mts (imports a copy of index.ts with postgres stubbed)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync, rmSync } from 'node:fs';

(globalThis as any).Deno = { env: { get: () => 'postgres://stub' }, serve: () => {} };
const src = new URL('../supabase/functions/dash-trend/index.ts', import.meta.url);
const copy = new URL('../supabase/functions/dash-trend/_a57_test_copy.mts', import.meta.url);
writeFileSync(copy, readFileSync(src, 'utf8').replace("import postgres from 'npm:postgres@3.4.4';",
  'const postgres = () => { const f: any = () => Promise.resolve([]); return new Proxy(f, { get: () => f }); };'));
let mod: any;
try { mod = await import(copy.href); } finally { rmSync(copy); }
const { parseYahooHourlyNy } = mod;

// Thu 10 Dec and Fri 11 Dec 2026, EST (UTC-5): 16:00 NY = 21:00 UTC.
const H = 3600, t0 = Date.UTC(2026, 11, 10, 14) / 1000; // 09:00 NY Thu
const chart = (ts: number[]) => ({ chart: { result: [{ timestamp: ts, indicators: { quote: [{ close: ts.map((_, i) => 150 + i * 0.01) }] } }] } });
const thu = Array.from({ length: 8 }, (_, i) => t0 + i * H); // 09:00..16:00 NY
const fri = Array.from({ length: 4 }, (_, i) => t0 + 24 * H + i * H); // 09:00..12:00 NY

test('a Friday ending on the noon bar is held back', () => {
  const r = parseYahooHourlyNy(chart([...thu, ...fri]), t0 + 30 * H);
  assert.equal(r.bars[r.bars.length - 1].date, '2026-12-10');
  assert.match(r.held ?? '', /^2026-12-11 held back/);
});

test('a complete 16:00 bar counts; a forming one does not', () => {
  const full = [...thu, ...Array.from({ length: 8 }, (_, i) => t0 + 24 * H + i * H)];
  const ok = parseYahooHourlyNy(chart(full), t0 + 24 * H + 9 * H);
  assert.equal(ok.bars[ok.bars.length - 1].date, '2026-12-11'); assert.equal(ok.held, undefined);
  const forming = parseYahooHourlyNy(chart(full), t0 + 24 * H + 7.5 * H);
  assert.equal(forming.bars[forming.bars.length - 1].date, '2026-12-10'); assert.match(forming.held ?? '', /still forming/);
});
