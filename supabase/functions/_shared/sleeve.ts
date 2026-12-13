// Hourly fill of a resting limit on a macro-sleeve card (9 Dec 2026 desk review, "hourly fill of pending sleeve
// limits"). Kept apart from dash-mark so it can be tested.
//
// The Sunday sleeve task writes a card it will not chase as "pending limit": entry = the limit (a pullback level),
// valid 10 sessions. Until now nothing looked at the limit between two Sunday runs, so a card whose limit traded on
// Monday stayed pending all week and took its fill from the next weekly file. dash-mark now gives it the treatment
// rule R60 gives a daily-book card resting at its REF: the first complete hourly bar that reaches the limit fills
// it, at the limit, at that bar's start.
//
//   long  (direction +1): a bar's low  <= limit
//   short (direction -1): a bar's high >= limit
//   entry = the limit, never better (a bar that opens through the limit still fills at the limit)
//   filled = that bar's start, "YYYY-MM-DD HH:MM SGT"
//
// A card is a resting limit when it is class macro, pending, not filled, and carries a numeric entry: Sleeve.gs
// stores an entry only when the META field starts with a number ("4.792 (limit)"); a plain pending card prints a
// fill rule there ("Mon 14 Dec first-hour close") and keeps entry null.
//
// MARKET ENTRIES (13 Dec 2026, owner's yes): such a plain pending card no longer waits for the next Sunday file and
// a daily close. sleeveMarketFill() fills it at the CLOSE of the proxy's first complete hourly bar in its first
// session on or after the open date (the books' first-hour clock, spec v13), stamped at that bar's end. The sleeve's
// own VOID test runs at the fill: a fill that has used more than half the stop distance from REF (|REF - stop|)
// against the card is written void, never opened. A card with no Yahoo proxy (JGB10Y, UST2Y, EUR10Y_AAA) is still
// filled by the Sunday task on its first daily close.
import { type Bar, HOUR, isLive } from './marks.ts';

import { venueOpen } from './closures.ts';
import { proxyDay, proxyVenue } from './proxy_session.ts';

const SGT = 8 * HOUR;
const DAY = 24 * HOUR;

export interface SleeveRow {
  model: string; pid: string; status: string | null; tclass: string | null; proxy: string | null;
  direction: number | string | null; opened: string | null; filled: string | null;
  ref: number | string | null; entry: number | string | null; stop: number | string | null;
  meta: Record<string, unknown> | null;
}

export type SleeveVerdict =
  // The limit traded: what dash-mark writes to the row.
  | { kind: 'fill'; entry: number; filled: string; barTs: number; meta: Record<string, string> }
  // A market entry whose first-hour close had used more than half the stop distance: written void, never opened.
  | { kind: 'void'; entry: number; filled: string; barTs: number; meta: Record<string, string> }
  // Priceable, and the limit has not traded (or the card is not a limit, or its 10 sessions are over).
  | { kind: 'waiting'; reason: string }
  // Cannot be judged on hourly bars: no Yahoo proxy, no bars, or the proxy is not the card's own series.
  | { kind: 'unpriced'; reason: string };

export interface SleeveOpts {
  validSessions?: number; // the limit's life in exchange sessions from its open date (the sleeve task: 10)
  refBand?: number;       // the proxy must trade within this share of the card's REF when the window opens
}

const fin = (x: unknown): number | null => {
  if (x == null || x === '') return null;
  const v = Number(x);
  return Number.isFinite(v) ? v : null;
};
const ymd = (t: number) => new Date(t).toISOString().slice(0, 10);

// The bar's start as the book writes a fill time.
export function sgtStamp(ts: number): string {
  const s = new Date(ts + SGT).toISOString();
  return `${s.slice(0, 10)} ${s.slice(11, 16)} SGT`;
}

// The n-th weekday counted from `date` itself (n = 1 is the first weekday on or after it), as YYYY-MM-DD.
export function nthWeekday(date: string, n: number): string | null {
  let t = Date.parse(date + 'T00:00:00Z');
  if (!Number.isFinite(t) || ymd(t) !== date || !(n >= 1)) return null;
  for (let k = 0; ; t += DAY) {
    const wd = new Date(t).getUTCDay();
    if (wd !== 0 && wd !== 6 && ++k >= n) return ymd(t);
  }
}

// One pending sleeve card against its proxy's hourly bars (stamped at their start, `live` set by markLive; a
// two-leg proxy's bars carry h = l = c, so such a card fills on an hourly close).
// The window opens at 00:00 SGT on the card's open date (the sleeve fills "on or after its open date") and takes
// complete bars only: a fill is written once and never recomputed, so a bar still running is left to the next run.
export function sleeveLimitFill(t: SleeveRow, hourly: Bar[], now: number, opts: SleeveOpts = {}): SleeveVerdict {
  const validSessions = opts.validSessions ?? 10, refBand = opts.refBand ?? 0.1;
  const asset = typeof t.meta?.asset === 'string' && t.meta.asset ? ` (asset ${t.meta.asset})` : '';
  if (!t.proxy) return { kind: 'unpriced', reason: `no Yahoo proxy${asset}` };
  const limit = fin(t.entry);
  if (limit == null) return { kind: 'waiting', reason: 'no numeric limit: fills on the Sunday task\'s own rule' };
  const dir = fin(t.direction);
  if (dir !== 1 && dir !== -1) return { kind: 'unpriced', reason: 'no direction' };
  const stop = fin(t.stop);
  // A limit on the wrong side of its stop is a misread card, not an order.
  if (stop != null && !(dir > 0 ? stop < limit : stop > limit)) return { kind: 'unpriced', reason: `stop ${stop} is on the wrong side of the limit ${limit}` };
  const od = (t.opened ?? '').match(/\d{4}-\d{2}-\d{2}/)?.[0];
  const start = od ? Date.parse(od + 'T00:00:00Z') - SGT : NaN;
  const symbols = t.proxy.split(/[-/](?=[A-Z^])/);
  const venues = symbols.map(s => proxyVenue(s)[0]);
  const session = (d: string) => venues.every(v => venueOpen(d, v));
  const dayOf = (ts: number) => proxyDay(symbols[0], ts);
  let lastDay: string | null = null;
  if (od && nthWeekday(od, 1) && validSessions >= 1) {
    let left = validSessions;
    for (let ms = start + SGT; left > 0; ms += DAY) {
      const day = ymd(ms);
      if (venues.some(v => venueOpen(day, v) == null)) {
        return { kind: 'unpriced', reason: 'refresh the venue calendar for ' + day };
      }
      if (session(day) && --left === 0) lastDay = day;
    }
  }
  if (!od || !Number.isFinite(start) || !lastDay) return { kind: 'unpriced', reason: `open date ${t.opened ?? '-'} not read` };
  if (!hourly.length) return { kind: 'unpriced', reason: `no hourly bars for ${t.proxy}` };
  if (hourly[0].ts > start) return { kind: 'unpriced', reason: `hourly bars for ${t.proxy} start after the card's open date` };

  // The proxy must be the card's own series: the last price before the window (else the window's first open)
  // has to sit near the card's REF. A card whose levels are on another scale would fill at once and wrongly.
  const ref = fin(t.ref) ?? limit;
  const before = hourly.filter((b) => b.ts + HOUR <= start).pop();
  const window = hourly.filter((b) => b.ts >= start && now - b.ts >= HOUR && isLive(b));
  const at = before?.c ?? window[0]?.o;
  if (at == null) return { kind: 'waiting', reason: `limit ${limit} resting: no complete hourly bar since ${od}` };
  if (!(ref > 0) || !(at > 0) || Math.abs(at / ref - 1) > refBand) {
    return { kind: 'unpriced', reason: `${t.proxy} trades at ${+at.toPrecision(7)}, the card's REF is ${ref}: not the same series` };
  }

  for (const b of window) {
    const day = dayOf(b.ts);
    if (day < od || !session(day) || symbols.some(s => proxyDay(s, b.ts) !== day)) continue;
    if (day > lastDay) return { kind: 'waiting', reason: `limit ${limit} lapsed after ${validSessions} sessions (${lastDay}): the Sunday task closes it` };
    if (dir > 0 ? b.l <= limit : b.h >= limit) {
      const touched = dir > 0 ? b.l : b.h;
      return {
        kind: 'fill', entry: limit, filled: sgtStamp(b.ts), barTs: b.ts,
        meta: {
          filled_by: 'dash-mark',
          fill_basis: `limit ${limit} touched on the hourly bar starting ${sgtStamp(b.ts)} (${dir > 0 ? 'low' : 'high'} ${+touched.toPrecision(8)}); filled at the limit`,
        },
      };
    }
  }
  const last = window[window.length - 1];
  if (dayOf(now - HOUR) > lastDay) {
    return { kind: 'waiting', reason: `limit ${limit} lapsed after ${validSessions} sessions (${lastDay}): the Sunday task closes it` };
  }
  return { kind: 'waiting', reason: `limit ${limit} not touched to ${last ? sgtStamp(last.ts + HOUR) : od}` };
}

// A pending market card (no numeric entry) against its proxy's hourly bars: the close of the first complete live
// hourly bar whose session day is on or after the open date and is a session of every leg. Never recomputed once
// written (dash-mark writes only a row that is still pending and unfilled).
export function sleeveMarketFill(t: SleeveRow, hourly: Bar[], now: number, opts: SleeveOpts = {}): SleeveVerdict {
  const refBand = opts.refBand ?? 0.1;
  const asset = typeof t.meta?.asset === 'string' && t.meta.asset ? ` (asset ${t.meta.asset})` : '';
  if (!t.proxy) return { kind: 'unpriced', reason: `no Yahoo proxy${asset}: the Sunday task fills it on a daily close` };
  if (fin(t.entry) != null) return { kind: 'waiting', reason: 'a resting limit, not a market entry' };
  const dir = fin(t.direction);
  if (dir !== 1 && dir !== -1) return { kind: 'unpriced', reason: 'no direction' };
  const ref = fin(t.ref), stop = fin(t.stop);
  if (ref == null || !(ref > 0) || stop == null) return { kind: 'unpriced', reason: 'no REF or stop' };
  const risk = Math.abs(ref - stop);
  if (!(risk > 0) || !(dir > 0 ? stop < ref : stop > ref)) return { kind: 'unpriced', reason: `stop ${stop} is on the wrong side of REF ${ref}` };
  const od = (t.opened ?? '').match(/\d{4}-\d{2}-\d{2}/)?.[0];
  const start = od ? Date.parse(od + 'T00:00:00Z') - SGT : NaN;
  if (!od || !Number.isFinite(start)) return { kind: 'unpriced', reason: `open date ${t.opened ?? '-'} not read` };
  const symbols = t.proxy.split(/[-/](?=[A-Z^])/);
  const venues = symbols.map(s => proxyVenue(s)[0]);
  if (!hourly.length) return { kind: 'unpriced', reason: `no hourly bars for ${t.proxy}` };
  if (hourly[0].ts > start) return { kind: 'unpriced', reason: `hourly bars for ${t.proxy} start after the card's open date` };
  const before = hourly.filter((b) => b.ts + HOUR <= start).pop();
  const window = hourly.filter((b) => b.ts >= start && now - b.ts >= HOUR && isLive(b));
  const at = before?.c ?? window[0]?.o;
  if (at == null) return { kind: 'waiting', reason: `market entry: no complete hourly bar since ${od}` };
  if (!(at > 0) || Math.abs(at / ref - 1) > refBand) {
    return { kind: 'unpriced', reason: `${t.proxy} trades at ${+at.toPrecision(7)}, the card's REF is ${ref}: not the same series` };
  }
  for (const b of window) {
    const day = proxyDay(symbols[0], b.ts);
    if (day < od || symbols.some(s => proxyDay(s, b.ts) !== day)) continue;
    const open = venues.map(v => venueOpen(day, v));
    if (open.some(o => o == null)) return { kind: 'unpriced', reason: 'refresh the venue calendar for ' + day };
    if (!open.every(Boolean)) continue;
    const px = b.c, used = dir * (ref - px) / risk, end = b.ts + HOUR;
    const basis = `first-hour close ${+px.toPrecision(8)} on the hourly bar ${sgtStamp(b.ts)} to ${sgtStamp(end).slice(11)}; ` +
      `used ${Math.round(100 * used)}% of the stop distance from REF ${ref}`;
    if (used > 0.5) {
      return { kind: 'void', entry: px, filled: sgtStamp(end), barTs: b.ts,
        meta: { filled_by: 'dash-mark', fill_basis: basis + ': VOID (over half the stop distance against the card)' } };
    }
    return { kind: 'fill', entry: px, filled: sgtStamp(end), barTs: b.ts, meta: { filled_by: 'dash-mark', fill_basis: basis } };
  }
  const last = window[window.length - 1];
  return { kind: 'waiting', reason: `market entry: no session bar on or after ${od} complete to ${last ? sgtStamp(last.ts + HOUR) : od}` };
}
