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

  // Same card on each side, before and after rebasing. Re-read both valuations
  // independently so the residual can expose drift, including rounding.
  function reconcile(pairs, observe, day, start, prevEnd) {
    const valid = d => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d) &&
      Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0,10) === d;
    const amount = x => (typeof x === 'number' || (typeof x === 'string' && x.trim() !== '')) && num(x) != null;
    const bucket = () => ({dates:[], r:0});
    const sleeves = new Map(), keys = new Map();
    const id = t => JSON.stringify([t.model,t.pid]);
    const cards = pairs.filter(([,t]) => t.status === 'open' || /^closed/.test(t.status));
    for (const [,t] of cards) keys.set(id(t),(keys.get(id(t)) || 0) + 1);
    for (const [raw, t] of cards) {
      const before = observe(raw), after = observe(t), name = after.sleeve;
      if (!sleeves.has(name)) sleeves.set(name, {name, n:0, paired:0, missing:0, stale:0, unpriced:0,
        inception:0, opening:0, realised:bucket(), marked:bucket(), freezes:bucket(), books:bucket()});
      const s = sleeves.get(name);
      s.n++;
      if (!t.pid || keys.get(id(t)) > 1) { s.duplicate = true; continue; }
      const c = t.carry, fd = annualDay(t.filled);
      const freeze = c?.src === 'year-end mark';
      const opening = !c || c.missing ? null : freeze ? raw.meta?.['ye'+prevEnd.slice(0,4)]
        : raw.marks?.findLast(m => d10(m?.d) === c.d && usable(m,prevEnd));
      // A fill after the final session may carry the writer's zero-at-entry basis.
      const basis = c ? valid(fd) && fd <= prevEnd && !c.missing && valid(c.d) && c.d <= prevEnd &&
        (c.d >= fd || (freeze && c.r === 0)) && amount(opening?.r) && Number(opening.r) === c.r
        : valid(fd) && fd >= start;
      if (!basis) s.missing++;
      else if (c) {
        const b = freeze ? s.freezes : s.books;
        b.dates.push(c.d);
        b.r += c.r;
      }
      const older = t.asofOpen && valid(after.d) && after.d < day;
      const end = raw.meta?.['ye'+day.slice(0,4)];
      const yearClose = day.endsWith('-12-31') && validFreeze(end,day) && d10(end.d) === after.d;
      const stale = before.stale || after.stale || (older && !yearClose &&
        (t.tclass !== 'macro' || Date.parse(day)-Date.parse(after.d) > 7*86400000));
      if (stale) s.stale++;
      const priced = Number.isFinite(before.r) && Number.isFinite(after.r) &&
        valid(after.d) && after.d === before.d && after.d >= start && after.d <= day &&
        (!fd || (valid(fd) && fd <= after.d)) && before.sleeve === name;
      if (!priced) s.unpriced++;
      if (!basis || stale || !priced) continue;
      s.paired++;
      s.inception += before.r;
      s.opening += c?.r ?? 0;
      if (Math.abs(before.r - (c?.r ?? 0) - after.r) > (c ? .00005 : 0) + 1e-9) s.broken = true;
      const b = t.status === 'open' ? s.marked : s.realised;
      b.dates.push(after.d);
      b.r += after.r;
    }
    return [...sleeves.values()].map(s => {
      const total = s.realised.r + s.marked.r;
      const delta = s.inception - s.opening - total;
      // ytdView rounds each carried result to 4 decimals. Never explain away a larger error.
      const broken = !!s.broken || !Number.isFinite(delta) ||
        Math.abs(delta) > (s.freezes.dates.length+s.books.dates.length)*.00005 + 1e-9;
      const complete = !s.duplicate && s.n === s.paired && !broken && !s.books.dates.length;
      return {...s, prevEnd, broken, residual:s.paired && Number.isFinite(delta) ? delta : null, total:complete ? total : null};
    });
  }

  // `day`: the date the view is for (today, or the as-of date picked). The year is that date's year.
  // `sim` (tests only): {start: 'YYYY-MM-DD'} treats that day as 1 Jan, so a year-end can be replayed on today's book.
  function ytdView(data, day, sim, observe) {
    const year = Number(d10(day).slice(0, 4));
    const B = sim?.start || `${year}-01-01`;
    const prevEnd = new Date(Date.parse(B + 'T00:00:00Z') - 86400000).toISOString().slice(0, 10);
    const trades = [], carried = [], unmarked = [], pairs = [];
    for (const t of data.trades || []) {
      const end = annualDay(t.closed || t.last_seen);
      if (isFinal(t) && end && end < B) continue;
      const fd = annualDay(t.filled);
      // The marker's year-end mark is authoritative: an FX card filled early on 1 Jan SGT, before the 31 Dec New York
      // close, carries one and is rebased on it (Codex P1 on #468).
      const ye = t.meta?.[`ye${year - 1}`];
      const hasYe = !sim && validFreeze(ye, prevEnd);
      const keep = v => { trades.push(v); if (observe) pairs.push([t, v]); };
      if (!hasYe && (!fd || fd >= B || t.status === 'pending')) { keep(t); continue; } // a new-year trade: all of it counts
      const c = carryOf(t, year, prevEnd);
      const itd = { result_r: t.result_r, live_r: t.live?.r ?? null, live_daily_r: t.live?.daily_r ?? null };
      if (!c) { unmarked.push(t.pid); keep({ ...t, itd, carry: { missing: true } }); continue; }
      const less = (x) => (num(x) == null ? x : Math.round((num(x) - c.r) * 10000) / 10000);
      const v = {
        ...t, itd, carry: c,
        result_r: less(t.result_r),
        live: t.live ? { ...t.live, r: less(t.live.r), daily_r: less(t.live.daily_r) } : t.live,
        // Only marks from the new year: an earlier mark minus the base would be a figure nobody booked.
        marks: (t.marks || []).filter((m) => d10(m.d) >= B).map((m) => ({ ...m, r: less(m.r) })),
      };
      carried.push(v);
      keep(v);
    }
    const tested = (data.tested || []).filter((x) => d10(x.d) >= B);
    const fallback = carried.filter(t => t.carry.src !== 'year-end mark').map(t => t.pid);
    const period = { kind: 'ytd', year, carried: carried.length, carriedR: carried.reduce((a, t) => a + t.carry.r, 0), fallback, unmarked };
    if (observe) period.bridge = reconcile(pairs, observe, d10(day), B, prevEnd);
    return { ...data, trades, tested, period };
  }

  const api = { ytdView, carryOf, annualDay, reconcile };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.MacroDeskYTD = api;
})(typeof window !== 'undefined' ? window : globalThis);
