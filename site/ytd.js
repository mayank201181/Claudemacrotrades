/* Year-to-date view of a trade book (owner's ask, 14 Dec 2026).
   The books' P&L is frozen at the 31 Dec close. A trade still open on 1 Jan carries on, but in the new year it counts
   only from its 31 Dec mark: YTD R = R - R at the year-end mark. dash-mark writes that mark once, into the card's meta
   under `ye<year>` ({d, mark, r, basis}; supabase/functions/_shared/yearend.ts). Where it is missing, the book's own
   daily mark on or before 31 Dec stands in; with neither, the trade shows its full R and is flagged.
   Inception to date (ITD) is the book exactly as stored. Calibration and stops, targets and 1R never change.
   ytdView returns a copy of the book in which every R the Trades tab reads (result_r, live.r, live.daily_r, marks)
   is already rebased, so the same figures and filters then describe the year alone. Trades that ended before
   1 Jan, and ideas tested before it, are left out. The original values stay on t.itd. */
(function (root) {
  const d10 = (x) => String(x || '').slice(0, 10);
  const num = (x) => (x == null || x === '' || !Number.isFinite(Number(x)) ? null : Number(x));
  const isFinal = (t) => !/^(open|pending)$/.test(t.status || '');
  // The writer captures at 00:00 UTC. A stamped fill or close before 08:00 SGT on
  // 1 Jan belongs to the prior year, even while a missing mark is being retried.
  // Date-only records keep their stated day.
  function annualDay(value) {
    const m = String(value || '').match(/^(\d{4})-01-01\s+(\d{1,2}):[0-5]\d\s*SGT/);
    return m && Number(m[2]) < 8 ? `${Number(m[1])-1}-12-31` : d10(value);
  }

  function usable(m, cutoff) {
    const d = d10(m?.d), timestamp = Date.parse(d + 'T00:00:00Z');
    return Number.isFinite(timestamp) && new Date(timestamp).toISOString().slice(0, 10) === d
      && d <= cutoff && num(m?.r) != null;
  }
  // The writer accepts only a closing session within a week of year end.
  const validFreeze = (m, end) => usable(m, end) && Date.parse(end) - Date.parse(d10(m.d)) <= 7 * 86400000;

  // The year-end mark a carried trade starts the year from, or null.
  // `prevEnd`: the last day of the earlier year (a simulation passes another day).
  function carryOf(t, year, prevEnd = `${year - 1}-12-31`) {
    const ye = (t.meta || {})[`ye${year - 1}`];
    if (validFreeze(ye, prevEnd)) return { r: num(ye.r), mark: num(ye.mark), d: d10(ye.d), basis: ye.basis || 'year-end close', src: 'year-end mark' };
    const marks = (t.marks || []).filter(m => usable(m, prevEnd));
    const m = marks.reduce((last, x) => !last || d10(x.d) >= d10(last.d) ? x : last, null);
    if (m) return { r: num(m.r), mark: num(m.mark), d: d10(m.d), basis: 'book mark', src: 'book mark (no year-end mark written)' };
    return null;
  }

  // `day`: the date the view is for (today, or the as-of date picked). The year is that date's year.
  // `sim` (tests only): {start: 'YYYY-MM-DD'} treats that day as 1 Jan, so a year-end can be replayed on today's book.
  function ytdView(data, day, sim) {
    const year = Number(d10(day).slice(0, 4));
    const B = sim?.start || `${year}-01-01`;
    const prevEnd = new Date(Date.parse(B + 'T00:00:00Z') - 86400000).toISOString().slice(0, 10);
    const trades = [], carried = [], unmarked = [];
    for (const t of data.trades || []) {
      const end = annualDay(t.closed || t.last_seen);
      if (isFinal(t) && end && end < B) continue;
      const fd = annualDay(t.filled);
      // The marker's year-end mark is authoritative: an FX card filled early on 1 Jan SGT, before the 31 Dec New York
      // close, carries one and is rebased on it (Codex P1 on #468).
      const ye = t.meta?.[`ye${year - 1}`];
      const hasYe = !sim && validFreeze(ye, prevEnd);
      if (!hasYe && (!fd || fd >= B || t.status === 'pending')) { trades.push(t); continue; } // a new-year trade: all of it counts
      const c = carryOf(t, year, prevEnd);
      const itd = { result_r: t.result_r, live_r: t.live?.r ?? null, live_daily_r: t.live?.daily_r ?? null };
      if (!c) { unmarked.push(t.pid); trades.push({ ...t, itd, carry: { missing: true } }); continue; }
      const less = (x) => (num(x) == null ? x : Math.round((num(x) - c.r) * 10000) / 10000);
      const v = {
        ...t, itd, carry: c,
        result_r: less(t.result_r),
        live: t.live ? { ...t.live, r: less(t.live.r), daily_r: less(t.live.daily_r) } : t.live,
        // Only marks from the new year: an earlier mark minus the base would be a figure nobody booked.
        marks: (t.marks || []).filter((m) => d10(m.d) >= B).map((m) => ({ ...m, r: less(m.r) })),
      };
      carried.push(v);
      trades.push(v);
    }
    const tested = (data.tested || []).filter((x) => d10(x.d) >= B);
    const fallback = carried.filter(t => t.carry.src !== 'year-end mark').map(t => t.pid);
    return { ...data, trades, tested, period: { kind: 'ytd', year, carried: carried.length, carriedR: carried.reduce((a, t) => a + t.carry.r, 0), fallback, unmarked } };
  }

  const api = { ytdView, carryOf, annualDay };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.MacroDeskYTD = api;
})(typeof window !== 'undefined' ? window : globalThis);
