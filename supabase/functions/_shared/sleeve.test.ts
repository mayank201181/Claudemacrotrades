// Hourly fill of a resting sleeve limit (9 Dec 2026 desk review). Synthetic cards and bars only.
// Run: cd supabase/functions && deno test _shared/sleeve.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { type Bar, HOUR, markLinear, markLive } from './marks.ts';
import { nthWeekday, sgtStamp, sleeveLimitFill, sleeveMarketFill, type SleeveRow, type SleeveVerdict } from './sleeve.ts';

const DAY = 24 * HOUR;
// Made-up card: written Sun 4 Jan 2026, a short that waits for a pullback up to 105; REF 100, stop 112, target 80.
const OPENED = '2026-01-04';
const START = Date.UTC(2026, 0, 3, 16); // 00:00 SGT on the open date
const short = (o: Partial<SleeveRow> = {}): SleeveRow => ({
  model: 'fable', pid: 'M91', status: 'pending', tclass: 'macro', proxy: '^MADEUP', direction: -1, opened: OPENED, filled: null,
  ref: 100, entry: 105, stop: 112, meta: { sleeve: true, asset: 'MADEUP' }, ...o,
});
const long = (o: Partial<SleeveRow> = {}): SleeveRow => short({ pid: 'M92', direction: 1, entry: 95, stop: 88, ...o });

// Weekday hourly bars from `from` to `to`; `f` gives the close, `hl` an optional [high, low] for one bar.
function bars(from: number, to: number, f: (t: number) => number, hl: (t: number) => [number, number] | null = () => null): Bar[] {
  const out: Bar[] = [];
  for (let t = from; t < to; t += HOUR) {
    const w = new Date(t).getUTCDay(); if (w === 0 || w === 6) continue;
    const c = f(t), x = hl(t);
    out.push({ ts: t, o: c + 0.05, h: x ? x[0] : c + 0.2, l: x ? x[1] : c - 0.2, c });
  }
  return markLive(out);
}
const H0 = Date.UTC(2025, 11, 22); // history starts two weeks before the card
const MON = Date.UTC(2026, 0, 5), TUE = MON + DAY, WED = TUE + DAY;
const fill = (v: SleeveVerdict) => { assert.equal(v.kind, 'fill', JSON.stringify(v)); return v as Extract<SleeveVerdict, { kind: 'fill' }>; };
const not = (v: SleeveVerdict, kind: 'waiting' | 'unpriced', re: RegExp) => {
  assert.equal(v.kind, kind, JSON.stringify(v)); assert.match((v as { reason: string }).reason, re);
};

test('helpers: the fill stamp and the n-th weekday', () => {
  assert.equal(sgtStamp(Date.UTC(2026, 0, 6, 2)), '2026-01-06 10:00 SGT');
  assert.equal(sgtStamp(Date.UTC(2026, 0, 6, 17, 30)), '2026-01-07 01:30 SGT');
  assert.equal(nthWeekday('2026-01-04', 1), '2026-01-05');  // Sunday: the first session is Monday
  assert.equal(nthWeekday('2026-01-05', 1), '2026-01-05');
  assert.equal(nthWeekday('2026-01-04', 10), '2026-01-16');
  assert.equal(nthWeekday('2026-02-30', 10), null);
});

test('a short fills on the first bar whose HIGH reaches the limit, at the limit, at that bar', () => {
  const touch = TUE + 2 * HOUR; // Tue 6 Jan 10:00 SGT
  const h = bars(H0, WED, () => 100, (t) => (t === touch ? [105.4, 99.8] : null));
  const v = fill(sleeveLimitFill(short(), h, WED));
  assert.equal(v.entry, 105);                     // the limit, although the bar traded 105.4
  assert.equal(v.filled, '2026-01-06 10:00 SGT'); assert.equal(v.barTs, touch);
  assert.equal(v.meta.filled_by, 'dash-mark'); assert.match(v.meta.fill_basis, /limit 105 touched .* \(high 105\.4\); filled at the limit/);
  // a high exactly at the limit fills; one a tick short does not
  fill(sleeveLimitFill(short(), bars(H0, WED, () => 100, (t) => (t === touch ? [105, 99.8] : null)), WED));
  not(sleeveLimitFill(short(), bars(H0, WED, () => 100, (t) => (t === touch ? [104.99, 99.8] : null)), WED), 'waiting', /limit 105 not touched to 2026-01-07 08:00 SGT/);
  // a LOW through the level is nothing to a short
  not(sleeveLimitFill(short(), bars(H0, WED, () => 100, (t) => (t === touch ? [100.2, 90] : null)), WED), 'waiting', /not touched/);
});

test('a long fills on the first bar whose LOW reaches the limit, at the limit', () => {
  const touch = MON + 5 * HOUR;
  const h = bars(H0, WED, () => 100, (t) => (t === touch || t === touch + 3 * HOUR ? [100.2, 94.1] : null));
  const v = fill(sleeveLimitFill(long(), h, WED));
  assert.equal(v.entry, 95); assert.equal(v.barTs, touch); // the first of the two touches
  assert.equal(v.filled, sgtStamp(touch)); assert.match(v.meta.fill_basis, /\(low 94\.1\)/);
  not(sleeveLimitFill(long(), bars(H0, WED, () => 100, (t) => (t === touch ? [110, 99.8] : null)), WED), 'waiting', /not touched/);
});

test('never better than the limit: a bar that opens through it still fills at the limit', () => {
  // the market gaps from 100 to 107 on Tuesday: a real sell limit at 105 would have dealt at 107
  const h = bars(H0, WED, (t) => (t >= TUE ? 107 : 100));
  const v = fill(sleeveLimitFill(short(), h, WED));
  assert.equal(v.entry, 105); assert.equal(v.barTs, TUE);
});

test('only bars after the card was written, complete and live, can fill it', () => {
  const pre = START - 30 * HOUR;  // Fri 2 Jan, before the card existed
  not(sleeveLimitFill(short(), bars(H0, WED, () => 100, (t) => (t === pre ? [106, 99.8] : null)), WED), 'waiting', /not touched/);
  // the running hour is left to the next run; an hour later the same bar fills
  const touch = TUE + 2 * HOUR, h = bars(H0, touch + HOUR, () => 100, (t) => (t === touch ? [105.4, 99.8] : null));
  not(sleeveLimitFill(short(), h, touch + 30 * 60000), 'waiting', /not touched/);
  assert.equal(fill(sleeveLimitFill(short(), h, touch + HOUR)).barTs, touch);
  // a flat requote printed while the market is shut is not a trade
  const dead = bars(H0, WED, () => 100);
  dead.push({ ts: WED, o: 106, h: 106, l: 106, c: 106, live: false });
  not(sleeveLimitFill(short(), dead, WED + 2 * HOUR), 'waiting', /not touched/);
  // no complete bar yet since the card: still resting
  not(sleeveLimitFill(short(), bars(H0, START - 40 * HOUR, () => 100), START + HOUR), 'waiting', /not touched|no complete hourly bar/);
});

test('the limit lives ten sessions: a touch after them does not fill', () => {
  const late = Date.UTC(2026, 0, 19, 3); // Mon 19 Jan, the eleventh weekday
  const h = bars(H0, late + 5 * HOUR, () => 100, (t) => (t === late ? [106, 99.8] : null));
  not(sleeveLimitFill(short(), h, late + 5 * HOUR), 'waiting', /lapsed after 10 sessions \(2026-01-16\)/);
  // the tenth session itself still fills
  const lastDay = Date.UTC(2026, 0, 16, 20);
  const h2 = bars(H0, lastDay + 3 * HOUR, () => 100, (t) => (t === lastDay ? [106, 99.8] : null));
  assert.equal(fill(sleeveLimitFill(short(), h2, lastDay + 3 * HOUR)).barTs, lastDay);
  // no touch and the window over: lapsed, the Sunday task closes it
  not(sleeveLimitFill(short(), bars(H0, late + 5 * HOUR, () => 100), late + 5 * HOUR), 'waiting', /lapsed/);
});

test('cards that cannot be judged stay pending and say why', () => {
  const h = bars(H0, WED, () => 106); // would "fill" any of them if it were looked at
  not(sleeveLimitFill(short({ proxy: null, meta: { asset: 'MADEUP2Y' } }), [], WED), 'unpriced', /^no Yahoo proxy \(asset MADEUP2Y\)$/);
  not(sleeveLimitFill(short({ proxy: null, meta: null }), [], WED), 'unpriced', /^no Yahoo proxy$/);
  not(sleeveLimitFill(short({ entry: null }), h, WED), 'waiting', /no numeric limit/);        // a plain pending card
  not(sleeveLimitFill(short({ direction: null }), h, WED), 'unpriced', /no direction/);
  not(sleeveLimitFill(short({ stop: 101 }), h, WED), 'unpriced', /wrong side of the limit/);
  not(sleeveLimitFill(long({ stop: 99 }), h, WED), 'unpriced', /wrong side of the limit/);
  not(sleeveLimitFill(short({ opened: 'next week' }), h, WED), 'unpriced', /open date/);
  not(sleeveLimitFill(short(), [], WED), 'unpriced', /no hourly bars for \^MADEUP/);            // a failed download
  not(sleeveLimitFill(short(), bars(TUE, WED, () => 106), WED), 'unpriced', /start after the card's open date/);
  // the proxy is on another scale than the card's levels (REF 100, the series trades at 61): never a fill
  not(sleeveLimitFill(short({ entry: 60, stop: 70 }), bars(H0, WED, () => 61), WED), 'unpriced', /trades at 61, the card's REF is 100: not the same series/);
  // numbers arrive from Postgres as strings
  const touch = TUE + 2 * HOUR;
  const v = fill(sleeveLimitFill(short({ entry: '105.00', stop: '112', ref: '100', direction: '-1' as never }), bars(H0, WED, () => 100, (t) => (t === touch ? [105.4, 99.8] : null)), WED));
  assert.equal(v.entry, 105);
});

test('after the fill the card is marked like any other open card', () => {
  const touch = TUE + 2 * HOUR;
  const h = bars(H0, WED, (t) => (t > touch ? 103 : 100), (t) => (t === touch ? [105.4, 99.8] : null));
  const v = fill(sleeveLimitFill(short(), h, WED));
  // dash-mark's own fill-time reader (parseFill) on the stamp
  const m = v.filled.match(/(\d{4}-\d{2}-\d{2})\s+(\d{1,2}):(\d{2})\s*SGT/)!;
  const fillTs = Date.parse(m[1] + 'T00:00:00Z') - 8 * HOUR + (Number(m[2]) * 60 + Number(m[3])) * 60000;
  assert.equal(fillTs, touch);
  const mark = markLinear(h, [], { dir: -1, entry: v.entry, stop: 112, target: 80, oneR: 7, fillTs }, WED)!;
  near(mark.r, (105 - 103) / 7); assert.equal(mark.hi_since_fill, 105.4);
  assert.equal(mark.stop_touched, false); assert.equal(mark.target_touched, false); assert.equal(mark.stop_closed_h, false);
});
const near = (got: number, want: number, tol = 1e-12) => assert.ok(Math.abs(got - want) < tol, `got ${got}, want ${want}`);

// Market entries (13 Dec 2026): a pending card with no numeric entry fills at the first-hour close.
const mkt = (o: Partial<SleeveRow> = {}): SleeveRow => long({ pid: 'M93', entry: null, stop: 88, ...o });

test('a market entry fills at the CLOSE of the first complete hourly bar of its first session, stamped at its end', () => {
  // the made-up proxy sits on the New York calendar: its Monday session starts at 00:00 NY, 05:00 UTC
  const FIRST = MON + 5 * HOUR;
  const h = bars(H0, WED, (t) => (t === FIRST ? 101 : 100));
  const v = fill(sleeveMarketFill(mkt(), h, WED));
  assert.equal(v.entry, 101); assert.equal(v.barTs, FIRST);
  assert.equal(v.filled, sgtStamp(FIRST + HOUR));
  assert.equal(v.meta.filled_by, 'dash-mark'); assert.match(v.meta.fill_basis, /first-hour close 101 .* used -8% of the stop distance from REF 100/);
  // the running first hour is left to the next run
  not(sleeveMarketFill(mkt(), h, FIRST + 30 * 60000), 'waiting', /no session bar/);
  // a short takes the same bar
  assert.equal(fill(sleeveMarketFill(mkt({ direction: -1, stop: 112 }), h, WED)).entry, 101);
});

test('a market entry that has used more than half the stop distance is VOID, not opened', () => {
  // long, REF 100, stop 88 (risk 12): a first-hour close at 93.9 has used 51%; 94.1 has used 49%
  const v = sleeveMarketFill(mkt(), bars(H0, WED, (t) => (t >= MON ? 93.9 : 100)), WED);
  assert.equal(v.kind, 'void'); assert.match((v as { meta: Record<string, string> }).meta.fill_basis, /used 51% .*VOID/);
  fill(sleeveMarketFill(mkt(), bars(H0, WED, (t) => (t >= MON ? 94.1 : 100)), WED));
});

test('market entry guards: limit cards, no proxy, another series, bad stop', () => {
  const h = bars(H0, WED, () => 100);
  not(sleeveMarketFill(mkt({ entry: 95 }), h, WED), 'waiting', /resting limit/);
  not(sleeveMarketFill(mkt({ proxy: null }), h, WED), 'unpriced', /no Yahoo proxy .*daily close/);
  not(sleeveMarketFill(mkt(), bars(H0, WED, () => 50), WED), 'unpriced', /not the same series/);
  not(sleeveMarketFill(mkt({ stop: 105 }), h, WED), 'unpriced', /wrong side/);
});
