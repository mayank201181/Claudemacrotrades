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
  const endOf = (t) => (isFinal(t) ? d10(t.closed) || d10(t.last_seen) : '');
  // A close stamped "YYYY-MM-DD HH:MM SGT" before 08:00 SGT on 1 Jan (00:00 UTC, the marker's year-end capture point)
  // happened in the 31 Dec session (an FX card closed before the New York close), so it belongs to the earlier year.
  // Codex P1 on #468. Date-only closes keep the date rule.
  function endedBefore(t, B) {
    if (!isFinal(t)) return false;
    const s = String(t.closed || t.last_seen || '');
    const m = s.match(/^(\d{4}-\d{2}-\d{2})\s+(\d{1,2}):(\d{2})\s*SGT/);
    if (m) return Date.parse(m[1] + 'T00:00:00Z') - 8 * 3600000 + (Number(m[2]) * 60 + Number(m[3])) * 60000 < Date.parse(B + 'T00:00:00Z');
    const end = endOf(t);
    return !!end && end < B;
  }

  // The year-end mark a carried trade starts the year from, or null.
  // `prevEnd`: the last day of the earlier year (a simulation passes another day).
  function carryOf(t, year, prevEnd = `${year - 1}-12-31`) {
    const ye = (t.meta || {})[`ye${year - 1}`];
    if (ye && num(ye.r) != null) return { r: num(ye.r), mark: num(ye.mark), d: d10(ye.d) || prevEnd, basis: ye.basis || 'year-end close', src: 'year-end mark' };
    const marks = (t.marks || []).filter((m) => m.d && d10(m.d) <= prevEnd && num(m.r) != null);
    const m = marks[marks.length - 1];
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
      if (endedBefore(t, B)) continue; // ended in an earlier year: that year's P&L
      const fd = d10(t.filled);
      // The marker's year-end mark is authoritative: an FX card filled early on 1 Jan SGT, before the 31 Dec New York
      // close, carries one and is rebased on it (Codex P1 on #468). Without one, the fill date decides.
      const hasYe = !sim && num(((t.meta || {})[`ye${year - 1}`] || {}).r) != null;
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
    return { ...data, trades, tested, period: { kind: 'ytd', year, carried: carried.length, carriedR: carried.reduce((a, t) => a + t.carry.r, 0), unmarked } };
  }

  const api = { ytdView, carryOf };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.MacroDeskYTD = api;
})(typeof window !== 'undefined' ? window : globalThis);
