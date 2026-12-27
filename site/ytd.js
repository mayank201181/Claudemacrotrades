/* Year-to-date view of a trade book (owner's ask, 14 Dec 2026).
   The books' P&L is frozen at the 31 Dec close. A trade still open on 1 Jan carries on, but in the new year it counts
   only from its 31 Dec mark: YTD R = R - R at the year-end mark. dash-mark writes that mark once, into the card's meta
   under `ye<year>` ({d, mark, r, basis}; supabase/functions/_shared/yearend.ts). Where it is missing, the book's own
   daily mark on or before 31 Dec stands in; with neither, the trade shows its full R and is flagged.
   Inception to date (ITD) is the book exactly as stored. Calibration and stops, targets and 1R never change.
   ytdView returns a copy of the book in which every R the Trades tab reads (result_r, live.r, live.daily_r, marks)
   is already rebased, so the same figures and filters then describe the year alone. Trades that ended before
   1 Jan, and ideas tested before it, are left out. The original values stay on t.itd.
   `stopped` (trade upkeep switched off, 27 Dec 2026): no year-end mark is written any more, so an open trade whose last
   price is from the earlier year starts the new year at that price. */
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

  // The last hourly price of an open trade (Singapore date), when it was taken in the earlier year.
  function lastPrice(t, prevEnd) {
    const at = Date.parse(t.live?.as_of), d = Number.isFinite(at) ? new Date(at + 8 * 3600000).toISOString().slice(0, 10) : '';
    return d && d <= prevEnd && num(t.live.r) != null
      ? { r: num(t.live.r), mark: num(t.live.price), d, basis: 'last price before upkeep stopped', src: 'last price' } : null;
  }

  const valid = d => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d) &&
    Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0,10) === d;
  const amount = x => (typeof x === 'number' || (typeof x === 'string' && x.trim() !== '')) && num(x) != null;
  function tradeTime(value) {
    if (!value || valid(value)) return null; // Do not infer an hour for a date-only record.
    const m = String(value).match(/^(\d{4}-\d\d-\d\d)\s+([01]?\d|2[0-3]):([0-5]\d)\s*SGT\b/);
    return m && valid(m[1]) ? Date.parse(m[1]) + ((+m[2]-8)*60 + +m[3])*60000 : NaN;
  }

  // Check the same writer evidence on both sides of the year. Older records
  // may omit the audit tags. A contradiction must still withhold the total.
  function verified(t, m, end, fill, now) {
    const capture = Date.parse(end) + 86400000;
    if (!validFreeze(m,end) || !valid(m.d) || !amount(m.r) || now < capture ||
        ((m.basis || 'mark' in m || 'at' in m) && !amount(m.mark))) return false;
    if ('at' in m) {
      const at = Date.parse(m.at);
      if (!valid(d10(m.at)) || !/T(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(Z|[+-]\d\d:\d\d)$/.test(m.at) ||
          !(at >= capture && at < capture + 10*86400000 && at <= now)) return false;
    }
    // Every eligible session falls in late December, when NY 17:00 is 22:00 UTC.
    const cut = Date.parse(m.d + 'T22:00:00Z');
    if (t.tclass === 'convexity') return (!m.basis || m.basis === 'model value at the 22:00 UTC close')
      && m.d === end && (fill == null || fill < cut);
    const entry = m.basis === 'filled after the last close of the year: entry';
    if (m.basis && !entry && m.basis !== 'daily close') return false;
    if (t.direction != null && (!amount(t.direction) || Math.abs(+t.direction) !== 1)) return false;
    const fx = /=X$/i.test(t.proxy) || /\bFX\b/i.test(t.asset_class);
    const late = fx && fill != null ? fill >= cut : m.d < annualDay(t.filled);
    if (entry || late) {
      if ((fx && fill != null && !late) || m.d > d10(t.filled) || (!entry && m.basis)) return false;
      return +m.r === 0 && (m.mark == null || t.entry == null || (amount(t.entry) && +m.mark === +t.entry));
    }
    if (t.entry == null || t.direction == null || !amount(m.mark)) return true;
    if (!amount(t.entry)) return false;
    // Match marks.ts oneR, including planned risk after a gapped fill.
    const plan = String(t.meta?.risk ?? '').replace(/[−–]/g,'-').replace(/,/g,'').match(/[+-]?(?:\d+(?:\.\d*)?|\.\d+)/);
    const risk = plan && +plan[0] > 0 ? +plan[0] : amount(t.stop) ? Math.abs(t.entry - t.stop) : null;
    const move = t.direction * (m.mark - t.entry);
    if (risk == null) return +m.r === 0 || move * m.r > 0;
    return risk > 0 && Number.isFinite(risk) && Math.round(10000 * (move / risk)) / 10000 === +m.r;
  }

  // A verified opening is a valuation in its own right, never a new hourly
  // bar. The final December bar can already say 1 Jan on a Singapore clock.
  function datedMark(t, start, day, ye) {
    if (t.status !== 'open' || day.endsWith('-12-31') ||
        (amount(t.live?.r) && !(Date.parse(t.live.as_of) < Date.parse(start))) ||
        (amount(t.live?.daily_r) && t.live.daily_close_d >= start)) return null;
    let latest = null;
    for (const m of t.marks || []) {
      if (valid(m?.d) && m.d >= start && m.d <= day && amount(m.r) && (!latest || m.d >= latest.d)) latest = m;
    }
    return latest || ye;
  }

  // The first NY 17:00 after the New Year holiday is 22:00 UTC on the
  // next weekday. After that the dated freeze may still be shown, but
  // cannot certify a current total if the feed has yet to resume.
  function firstClose(start) {
    const d = new Date(start + 'T22:00:00Z');
    do d.setUTCDate(d.getUTCDate() + 1); while (d.getUTCDay() % 6 === 0);
    return +d;
  }

  // Same card on each side, before and after rebasing. Re-read both valuations
  // independently so the residual can expose drift, including rounding.
  function reconcile(pairs, observe, day, start, prevEnd) {
    const bucket = () => ({dates:[], r:0});
    const sleeves = new Map(), keys = new Map();
    const id = t => JSON.stringify([t.model,t.pid]);
    const cards = pairs.filter(([,t]) => t.status === 'open' || /^closed/.test(t.status));
    for (const [,t] of cards) keys.set(id(t),(keys.get(id(t)) || 0) + 1);
    for (const [raw, t] of cards) {
      const original = observe(raw), after = observe(t), name = after.sleeve;
      const ye = raw.meta?.['ye'+prevEnd.slice(0,4)];
      const dated = t.carryMark && t.carry?.src === 'year-end mark' && datedMark(raw,start,day,ye);
      const openingOnly = dated && dated === ye;
      const before = dated ? {sleeve:original.sleeve, now:original.now, d:dated.d, r:num(dated.r)} : original;
      if (!sleeves.has(name)) sleeves.set(name, {name, n:0, paired:0, missing:0, stale:0, unpriced:0,
        inception:0, opening:0, realised:bucket(), marked:bucket(), freezes:bucket(), books:bucket(), closingBooks:bucket()});
      const s = sleeves.get(name);
      s.n++;
      if (!t.pid || keys.get(id(t)) > 1) { s.duplicate = true; continue; }
      const c = t.carry, fd = annualDay(t.filled);
      const fill = tradeTime(t.filled), now = before.now ?? Date.now();
      const exit = isFinal(t) ? tradeTime(t.closed || t.last_seen) : null;
      // The hourly bar is stamped at its start. A fill inside the bar counts.
      const ordered = (fill == null || fill <= now) && (exit == null || (exit <= now && (fill == null || fill <= exit)))
        && (before.bar == null || fill == null || before.bar + 3600000 > fill);
      const freeze = c?.src === 'year-end mark';
      const duplicate = d => raw.marks?.filter(m => d10(m?.d) === d).length > 1;
      if (raw.duplicateBookClose || (!freeze && c?.d && duplicate(c.d)) ||
          (t.status === 'open' && before.bar == null && duplicate(before.d))) { s.duplicate = true; continue; }
      const opening = !c || c.missing ? null : freeze ? ye
        : raw.marks?.findLast(m => d10(m?.d) === c.d && usable(m,prevEnd));
      const basis = c ? valid(fd) && fd <= prevEnd && !c.missing && valid(c.d) && c.d <= prevEnd &&
        amount(opening?.r) && Number(opening.r) === c.r &&
        (freeze ? verified(raw,opening,prevEnd,fill,now) : c.d >= fd)
        : valid(fd) && fd >= start;
      if (!basis) s.missing++;
      else if (c) {
        const b = freeze ? s.freezes : s.books;
        b.dates.push(c.d);
        b.r += c.r;
      }
      const older = t.asofOpen && valid(after.d) && after.d < day;
      const end = raw.meta?.['ye'+day.slice(0,4)];
      const closing = t.asofOpen && day.endsWith('-12-31');
      const yearClose = closing && validFreeze(end,day);
      if (closing && !yearClose && Number.isFinite(before.r) && valid(before.d)) {
        s.closingBooks.dates.push(before.d);
        s.closingBooks.r += before.r;
      }
      const stale = before.stale || after.stale || (older && !yearClose && !openingOnly &&
        (t.tclass !== 'macro' || Date.parse(day)-Date.parse(after.d) > 7*86400000));
      if (stale) s.stale++;
      const priced = ordered && Number.isFinite(before.r) && Number.isFinite(after.r) &&
        valid(after.d) && after.d === before.d && after.d <= day && before.sleeve === name &&
        (openingOnly ? basis && after.d === c.d && after.r === 0
          : after.d >= start && (yearClose ? end.d === before.d && +end.r === before.r && verified(raw,end,day,fill,now)
            : valid(fd) && fd <= after.d));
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
      const complete = !s.duplicate && s.n === s.paired && !broken && !s.books.dates.length && !s.closingBooks.dates.length;
      return {...s, prevEnd, broken, residual:s.paired && Number.isFinite(delta) ? delta : null, total:complete ? total : null};
    });
  }

  // `day`: the date the view is for (today, or the as-of date picked). The year is that date's year.
  // `sim` (tests only): {start: 'YYYY-MM-DD'} treats that day as 1 Jan, so a year-end can be replayed on today's book.
  function ytdView(data, day, sim, observe, stopped) {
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
      const last = stopped && !hasYe && t.status === 'open' && lastPrice(t, prevEnd);
      const c = last || carryOf(t, year, prevEnd);
      const itd = { result_r: t.result_r, live_r: t.live?.r ?? null, live_daily_r: t.live?.daily_r ?? null };
      if (!c) { unmarked.push(t.pid); keep({ ...t, itd, carry: { missing: true } }); continue; }
      const less = (x) => (num(x) == null ? x : Math.round((num(x) - c.r) * 10000) / 10000);
      const v = {
        ...t, itd, carry: c,
        result_r: less(t.result_r),
        live: t.live ? { ...t.live, r: less(t.live.r), daily_r: less(t.live.daily_r) } : t.live,
        // Only marks from the new year: an earlier mark minus the base would be a figure nobody booked.
        marks: (t.marks || []).filter((m) => d10(m?.d) >= B).map((m) => ({ ...m, r: less(m.r) })),
      };
      const dated = hasYe && valid(fd) && fd <= prevEnd && datedMark(t, B, d10(day), ye);
      if (dated) {
        // Bound replays to the end of the selected Singapore date.
        const now = Math.min(observe?.(t).now ?? Date.now(), Date.parse(d10(day) + 'T16:00:00Z') - 1);
        const fill = tradeTime(t.filled);
        if ((fill == null || fill <= now) && verified(t, ye, prevEnd, fill, now)) {
          v.live = null;
          // A January book value supersedes the freeze. Only the weekly
          // sleeve can count it in live totals without an hourly quote.
          const frozen = dated === ye;
          const stale = frozen ? now >= firstClose(B) : !t.asofOpen &&
            (t.tclass !== 'macro' || Date.parse(d10(day)) - Date.parse(dated.d) > 7*86400000);
          v.carryMark = {d:dated.d, mark:num(dated.mark), r:less(dated.r), frozen, stale};
        }
      }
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
