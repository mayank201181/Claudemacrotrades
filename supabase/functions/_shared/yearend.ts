// Year-end mark (owner's ask, 14 Dec 2026): the books' P&L is frozen at the 31 Dec close and a trade still open on
// 1 Jan counts in the new year only from that mark. dash-mark writes the mark once per trade into the card's meta
// under `ye<year>` ({d, mark, r, basis}); the Trades tab's YTD view subtracts r from the trade's R. Stops, targets,
// 1R and the trade's own (inception) R are untouched, so calibration (R23) still uses the original entry.
//
// Timing. The year-end day is 31 Dec. A run captures the mark from 00:00 UTC on 1 Jan (08:00 SGT), when every venue's
// 31 Dec session has closed (FX on the 17:00 New York cut = 22:00 UTC, US cash 21:00 UTC), for ten days; a trade
// missed in that window (no bars) has no mark and the site falls back to the book's own daily mark on or before
// 31 Dec, then to its full R (and says so).
//   - linear card: the last complete daily close dated on or before 31 Dec (a venue shut on 31 Dec uses its last
//     session); R = dir × (close − entry) / 1R. A card filled after that close starts the new year at its entry (R 0).
//   - convexity card: the model R of its last hourly bar finished by 22:00 UTC on 31 Dec (the FX close).
import { type Bar, barCloseTime, barDate, HOUR } from './marks.ts';

export interface YearEndMark { d: string; mark: number; r: number; basis: string }

const DAY = 24 * HOUR;
export const yeKey = (day: string) => `ye${day.slice(0, 4)}`;
// The first instant a run may capture the mark for `day` (00:00 UTC the next day).
export const yeCaptureFrom = (day: string) => Date.parse(day + 'T00:00:00Z') + DAY;
// The convexity valuation time: the FX close on `day` (22:00 UTC).
export const yeConvexCut = (day: string) => Date.parse(day + 'T22:00:00Z');

// The year-end day a run at `now` should capture, or null outside the ten-day window after a 31 Dec.
export function yeDayDue(now: number): string | null {
  const y = new Date(now).getUTCFullYear() - 1;
  const day = `${y}-12-31`;
  return now >= yeCaptureFrom(day) && now < yeCaptureFrom(day) + 10 * DAY ? day : null;
}

const round = (x: number, k = 4) => Math.round(x * 10 ** k) / 10 ** k;

// `daily`: complete daily bars (as dash-mark's completeDaily returns them).
// `expected`: the instrument's last session due on or before `day` (dash-mark: dueDate at the capture time, which knows
// venue holidays). When the series has not reached it yet (Yahoo late with the 31 Dec bar), there is no mark, and the
// next run tries again (Codex P1 on #468): a mark, once written, is never rewritten.
export function yearEndLinear(
  daily: Bar[], t: { dir: number; entry: number; oneR: number; fillTs: number | null }, day: string, expected: string | null = null,
): YearEndMark | null {
  if (!t.oneR || !Number.isFinite(t.entry)) return null;
  const upto = daily.filter((b) => barDate(b) <= day);
  const last = upto[upto.length - 1];
  if (!last) return null;
  const d = barDate(last);
  if (expected && expected <= day && d < expected) return null;
  // More than a week without a close before the year-end day: no mark (the site says so) rather than a stale one.
  if (Date.parse(day + 'T00:00:00Z') - Date.parse(d + 'T00:00:00Z') > 7 * DAY) return null;
  if (t.fillTs != null && t.fillTs >= barCloseTime(last)) return { d, mark: t.entry, r: 0, basis: 'filled after the last close of the year: entry' };
  return { d, mark: last.c, r: round((t.dir * (last.c - t.entry)) / t.oneR), basis: 'daily close' };
}

// Hourly and daily bars cut to what was known at the convexity cut, for a replay of markConvexity at that time.
export function barsAtCut(hourly: Bar[], daily: Bar[], day: string): { h: Bar[]; d: Bar[]; cut: number } {
  const cut = yeConvexCut(day);
  return { h: hourly.filter((b) => b.ts + HOUR <= cut), d: daily.filter((b) => barCloseTime(b) <= cut), cut };
}
