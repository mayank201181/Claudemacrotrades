// Tests for the scorer data problems of STATUS Open items 11 (weekly review dry runs, 10 Nov 2026), fixed 14 Dec 2026.
// Each fails on main at 59cbc91 (dropBadTicks did not exist there); the comment says what the old code gave.
// Run: npx -y tsx --test supabase/functions/_shared/scorer_items.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { type Bar, dropBadTicks, fxNySessions, HOUR, markLinear, markLive } from './marks.ts';
import { parseLedgerT } from './parse.ts';

const U = (s: string) => Date.parse(s);
const bar = (ts: number, c: number, r = 0.1): Bar => ({ ts, o: c + r / 4, h: c + r / 2, l: c - r / 2, c });

test('bad tick: a lone hourly print far below every close is cut to the body (HYG 4 Nov 2026)', () => {
  const hs: Bar[] = [];
  for (let i = 0; i < 48; i++) hs.push(bar(U('2026-11-03T14:30:00Z') + i * HOUR, 77.5 + (i % 3) * 0.02, 0.08));
  hs[30] = { ts: hs[30].ts, o: 77.535, h: 77.57, l: 72.5, c: 77.5 };
  dropBadTicks(hs);
  assert.equal(hs[30].l, 77.5, 'old: low 72.50 kept');
  assert.equal(hs[30].h, 77.57, 'the high was not a bad tick');
  // and a short card with a target at 75 is not paid by it
  const m = markLinear(markLive(hs), [], { dir: -1, entry: 77.6, stop: 78.5, target: 75, oneR: 0.9, fillTs: hs[0].ts }, hs[47].ts + 2 * HOUR)!;
  assert.equal(m.target_touched, false, 'old: target touched on the bad print');
});

test('bad tick: two hours sharing one absurd low (^VIX 23 Nov 2026) are both cut', () => {
  const hs: Bar[] = [];
  for (let i = 0; i < 30; i++) hs.push(bar(U('2026-11-23T00:00:00Z') + i * HOUR, 28 + (i % 4) * 0.3, 0.7));
  hs[14] = { ts: hs[14].ts, o: 31.16, h: 35.08, l: 15.39, c: 28.07 };
  hs[15] = { ts: hs[15].ts, o: 26.76, h: 29.87, l: 15.39, c: 27.38 };
  dropBadTicks(hs);
  assert.equal(hs[14].l, 28.07);
  assert.equal(hs[15].l, 26.76);
});

test('bad tick: a real spike-and-reverse hour and a crash hour are kept', () => {
  const hs: Bar[] = [];
  for (let i = 0; i < 30; i++) hs.push(bar(U('2026-11-06T00:00:00Z') + i * HOUR, 150 + (i % 2) * 0.05, 0.15));
  // payrolls: wick 1.5 figures (10 median ranges), close back near the open
  hs[13] = { ts: hs[13].ts, o: 150.0, h: 151.5, l: 149.95, c: 150.1 };
  // crash hour: closes far from its neighbours
  hs[20] = { ts: hs[20].ts, o: 150.0, h: 150.05, l: 144.0, c: 146.0 };
  dropBadTicks(hs);
  assert.equal(hs[13].h, 151.5);
  assert.equal(hs[20].l, 144.0);
});

test('bad tick: OHLC made consistent (a close outside its own range)', () => {
  const hs: Bar[] = [{ ts: 0, o: 18300, h: 18310, l: 18286, c: 17708 }];
  dropBadTicks(hs);
  assert.ok(hs[0].l <= hs[0].c && hs[0].h >= hs[0].o, 'old: l 18,286 above c 17,708');
});

test('thin FX quote (IDR=X): a session with no 17:00 New York hour closes on its last hour before the cut', () => {
  // IDR=X as Yahoo served 10-11 Dec 2026: many hours with no close, the 21:00 UTC hour missing on 10 Dec
  const hs: Bar[] = [];
  const gaps = new Set([11, 12, 16, 17, 18, 21, 23]);
  for (let t = U('2026-12-09T22:00:00Z'); t <= U('2026-12-11T23:00:00Z'); t += HOUR) {
    const hr = new Date(t).getUTCHours();
    if (gaps.has(hr) && t < U('2026-12-11T00:00:00Z')) continue;
    hs.push(bar(t, t < U('2026-12-10T12:30:00Z') ? 18365 : 18299, 5));
  }
  const s = fxNySessions(hs);
  const d10 = s.find((b) => b.sd === '2026-12-10');
  assert.ok(d10, 'old: no 10 Dec session, so the daily mark stayed empty');
  assert.equal(d10!.c, 18299, 'the 20:00 UTC hour, the last before the 22:00 UTC cut');
  assert.equal(d10!.ce, U('2026-12-10T22:00:00Z'));
  // the last session in the series still needs its cut hour
  const cut = hs.filter((b) => b.ts < U('2026-12-11T21:00:00Z'));
  assert.equal(fxNySessions(cut).find((b) => b.sd === '2026-12-11'), undefined);
});

test('ledger: an arrow inside the idea is not the verdict arrow (synthetic row; the live case was a 4 Nov row)', () => {
  const t = parseLedgerT('- 2026-01-05 · T · Example: long ABC (policy rate 2%→3%, ext -1.0) → not carded (b) · proxy ABC=X · stop inside noise', 'fable', 10)!;
  assert.equal(t.verdict, 'not carded', 'old: "3%, ext -1.0) → not carded"');
  assert.equal(t.fail_code, 'b');
  assert.equal(t.idea, 'Example: long ABC (policy rate 2%→3%, ext -1.0)');
  assert.equal(t.proxy, 'ABC=X');
  assert.equal(t.reason, 'stop inside noise');
});

test('ledger: a note line with no verdict arrow is not a tested idea (synthetic; the live cases were two notes of 29-30 Nov)', () => {
  assert.equal(parseLedgerT('- 2026-01-05 · T · stale-REF note: every REF today is an old close', 'fable', 20), null,
    'old: stored with an empty verdict');
});
