// dash-mark: hourly. Pulls Yahoo bars for every open trade's proxy and every tested idea's
// proxy, writes dash.bars, then computes
//   - dash.live_marks: latest hourly mark of each open trade in R (one R = the card's planned risk under rule R17,
//     |entry - stop| for cards filled before it), intraday touches since fill,
//     the latest complete daily close with close-breaches (the exit basis up to spec v13), and the
//     hourly-close stop breach spec v15 uses (target on touch, stop on hourly close);
//   - convexity cards (rule R01): the model value V as a share of the payout, R = V / p0fill − 1,
//     touches on live hourly bars after the fill (which freeze the card) and settlement at the cut;
//   - dash.idea_outcomes: forward move of every tested idea in its own direction, in ATR(20) units,
//     at 1/5/10/20 sessions after the idea's date, from the first price a reader could deal at
//     after the 08:00 SGT digest (see ideaRef: a gap over a market closure is not credited);
//   - option twins (rule R18): for a cash FX card whose block carries a TWIN line, the premium of that structure
//     at the card's fill, its hourly mark, a touch, the settlement at the cut or an early close with the card.
//   - resting sleeve limits (9 Dec 2026 review): a pending macro-sleeve card (pid Mnn) with a numeric entry rests as a
//     limit; the first complete hourly bar that reaches it fills the card at the limit (_shared/sleeve.ts), and
//     the card is open and marked from that run on. Cards that cannot be judged are listed, never guessed.
//     A pending sleeve card with no numeric entry is a market entry (13 Dec 2026): it fills at the close of the
//     proxy's first complete hourly bar on or after its open date, or is written void if that close had used more
//     than half the stop distance.
//   - UPKEEP SWITCH (owner's decision, 27 Dec 2026): while dash.config has a row `trade_upkeep_stopped`, nothing above
//     that belongs to a trade runs: no live marks, twins, sleeve fills or year-end marks, and no trade row or stored
//     mark is touched. Only the tested ideas' outcomes and their price bars go on. Undo: delete that row.
// Invoked by pg_cron with the ingest token; read-only towards trades, except (1) the twin_* keys it adds to a
// card's meta (the book never writes those keys, and ingest merges meta, so neither side overwrites the other) and
// (2) a sleeve fill: status pending -> open (void for a market entry that fails the half-stop test), filled, entry and the meta keys filled_by and fill_basis, written
// only while the row is still pending and unfilled. Migration 033 keeps dash_sleeve_upsert from undoing that fill.
import postgres from 'npm:postgres@3.4.4';
import { type Bar, barDate, completeDaily as completeDailyAt, dropBadTicks, fxNySessions, HOUR, ideaRef, markLinear, markLive, oneR as planned1R, stampDaily } from '../_shared/marks.ts';
import { cardFromMeta, fxBase, liveSinceFill, markConvexity } from '../_shared/convexity.ts';
import { scoreTwin } from '../_shared/twin.ts';
import { sleeveLimitFill, sleeveMarketFill, type SleeveRow } from '../_shared/sleeve.ts';
import { dueDate } from '../_shared/mark_session.ts';
import { proxyDay } from '../_shared/proxy_session.ts';
import { barsAtCut, yeCaptureFrom, yeDayDue, yearEndLinear, yeKey, type YearEndMark } from '../_shared/yearend.ts';
import { fetchYahooChart, newBreaker, staleReason } from '../_shared/yahoo.ts';

const sql = postgres(Deno.env.get('SUPABASE_DB_URL')!, { max: 1, prepare: false });

function legs(proxy: string): { legs: string[]; op: '' | '-' | '/' } {
  const m = proxy.match(/^([^\s\/]+?)([\-\/])([\^A-Z][^\s\/]*)$/);
  if (m && (m[2] === '/' || m[1].startsWith('^') || /[.=]/.test(m[1]))) return { legs: [m[1], m[3]], op: m[2] as '-' | '/' };
  return { legs: [proxy], op: '' };
}

// Download failures of this run, by symbol (an 8 s timeout and one retry on the second host: _shared/yahoo.ts).
// A symbol here leaves its trades' old live_marks rows in place; the response lists those trades under `stale`.
function runSource() {
  const fetchErr = new Map<string, string>();
  const breaker = newBreaker();
  async function yahoo(symbol: string, interval: '60m' | '1d', range: string): Promise<Bar[]> {
    const got = await fetchYahooChart(symbol, interval, range, { breaker });
    if (got.reason && !fetchErr.has(symbol)) fetchErr.set(symbol, `${interval} ${range}: ${got.reason}`);
    // deno-lint-ignore no-explicit-any
    const j = got.json as any;
    if (!j) return [];
    const res = j?.chart?.result?.[0];
    const q = res?.indicators?.quote?.[0];
    if (!res?.timestamp || !q) return [];
    const out: Bar[] = [];
    res.timestamp.forEach((t: number, i: number) => {
      const c = q.close?.[i];
      if (!Number.isFinite(c) || !Number.isFinite(t) || Math.abs(t) > 8640000000000) return;
      out.push({ ts: t * 1000, o: q.open?.[i] ?? c, h: q.high?.[i] ?? c, l: q.low?.[i] ?? c, c });
    });
    // Daily bars carry the venue's session date and close time (EDGE-001: a US stock bar is stamped 14:30 UTC).
    // A16 EDGE-07: a daily series with no venue time zone cannot be dated, so it is not used (hourly bars are UTC).
    // Bad ticks are cut before anything reads the bars (dropBadTicks, scorer item 11, 14 Dec 2026).
    if (interval !== '1d') return dropBadTicks(out);
    const tz = res.meta?.exchangeTimezoneName;
    return tz ? stampDaily(dropBadTicks(out), tz, symbol) : [];
  }
  return { yahoo, fetchErr };
}

function combine(a: Bar[], b: Bar[], op: '-' | '/', daily: boolean): Bar[] {
  const key = (x: Bar) => (daily ? barDate(x) : String(Math.floor(x.ts / HOUR)));
  const mb = new Map(b.map((x) => [key(x), x]));
  const f = (x: number, y: number) => (op === '-' ? x - y : x / y);
  const out: Bar[] = [];
  for (const x of a) {
    const y = mb.get(key(x));
    if (!y) continue;
    const c = f(x.c, y.c), o = f(x.o, y.o);
    if (!Number.isFinite(c) || !Number.isFinite(o)) continue; // EDGE-004: a zero leg makes no ratio bar
    // Spread highs/lows are not knowable from legs; the bar is live only when both legs traded. A daily spread
    // bar is complete when both legs' sessions are.
    const ce = x.ce != null || y.ce != null ? Math.max(x.ce ?? 0, y.ce ?? 0) : undefined;
    out.push({ ts: x.ts, o, h: c, l: c, c, live: !!x.live && !!y.live, ...(daily ? { sd: barDate(x), ce } : {}) });
  }
  return out;
}

// Symbols whose daily archive is rewritten in one run (scorer item 11, 14 Dec 2026).
const REPAIR_BUDGET = 15;
const SGT = 8 * 3600000;
const sgtDate = (t: number) => new Date(t + SGT).toISOString().slice(0, 10);
// Daily session dates and close times come from the venue's time zone (marks.ts stampDaily, barDate).

function parseFill(s: string | null): number | null {
  if (!s) return null;
  const m = s.match(/(\d{4}-\d{2}-\d{2})(?:\s+(\d{1,2}):(\d{2})\s*SGT)?/);
  if (!m) return null;
  const base = Date.parse(m[1] + 'T00:00:00Z') - SGT;
  return m[2] ? base + (Number(m[2]) * 60 + Number(m[3])) * 60000 : base + 24 * 3600000 - 1; // date-only = daily close fill
}

function atr20(bars: Bar[], spread: boolean): number | null {
  if (bars.length < 21) return null;
  const tail = bars.slice(-21);
  let s = 0;
  for (let i = 1; i < tail.length; i++) {
    const p = tail[i - 1].c, b = tail[i];
    s += spread ? Math.abs(b.c - p) : Math.max(b.h - b.l, Math.abs(b.h - p), Math.abs(b.l - p));
  }
  return s / 20;
}

Deno.serve(async (req) => {
  try {
    const body = await req.json().catch(() => ({}));
    const [{ value }] = await sql`select value from dash.config where key = 'ingest_token'`;
    if (body?.token !== value) return new Response('forbidden', { status: 403 });
    // {dry: true}: compute everything, write nothing, and return the rows that would have been written.
    const dry = body?.dry === true;
    const { yahoo, fetchErr } = runSource();
    const stale: { model: string; pid: string; reason: string }[] = [];
    const would: Record<string, unknown[]> = { live_marks: [], twin_meta: [], idea_outcomes: [], sleeve_fills: [], year_marks: [] };
    // Year-end mark (_shared/yearend.ts): captured in the ten days after 31 Dec. {dry: true, ye_day: 'YYYY-MM-DD'}
    // replays the capture as if that day were the year-end (a simulation; it never writes).
    const yeSim = dry && typeof body?.ye_day === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(body.ye_day) ? body.ye_day as string : null;

    // Upkeep switch: with the row present, the three trade queries return nothing, so no loop below reaches a trade.
    const [{ off }] = await sql`select exists (select 1 from dash.config where key = 'trade_upkeep_stopped') as off`;
    const trades = await sql`select model, pid, status, tclass, proxy, direction, ref, entry, stop, target, filled, meta from dash.trades
      where not ${off}::boolean and proxy is not null and status = 'open'`;
    // Live marks only ever describe open trades, except a convexity card's touch or settlement (paid set),
    // which is kept once the card closes so the scorecard's paid uses the settlement share.
    if (!dry && !off) await sql`delete from dash.live_marks v where not exists (select 1 from dash.trades t where t.model = v.model and t.pid = v.pid
      and (t.status = 'open' or (t.tclass = 'convexity' and v.paid is not null)))`;
    // References computed by the current method (ref_v = 4) are frozen; older ones are recomputed once.
    const known = new Map((await sql`select model, d::text d, idea, proxy, ref, ref_d::text ref_d from dash.idea_outcomes where ref_v = 4`).map((r) => [`${r.model}|${r.d}|${r.idea}`, r]));
    const ideas = await sql`select model, d::text d, idea, proxy, direction from dash.tested
      where proxy is not null and direction is not null and d >= current_date - 120`;
    // Twins still running: the card is open, or closed with its twin not yet touched, settled or closed with it.
    const twins = await sql`select model, pid, status, proxy, direction, filled, closed, structure, meta from dash.trades
      where not ${off}::boolean and jsonb_exists(meta, 'twin') and filled is not null and proxy is not null and (status = 'open' or status like 'closed-%')
        and coalesce(meta->>'twin_state', 'open') not in ('touch', 'expiry', 'view') and first_seen >= current_date - 200`;
    // Sleeve cards still pending (the weekly file is their only other writer). One without a proxy is fetched too,
    // so that the response can say it is not priced.
    const resting = await sql`select model, pid, status, tclass, proxy, direction, ref, entry, stop, target, opened, filled, meta from dash.trades
      where not ${off}::boolean and tclass = 'macro' and status = 'pending' and filled is null and pid ~ '^M[0-9]+$'`;
    const proxies = new Set<string>([...trades.map((t) => t.proxy), ...ideas.map((i) => i.proxy), ...twins.map((t) => t.proxy),
      ...resting.filter((t) => t.proxy).map((t) => t.proxy)]);
    const symbols = new Set<string>();
    for (const p of proxies) for (const l of legs(p).legs) symbols.add(l);

    // A convexity card lives up to 65 sessions and its touches run from the fill, so its legs also fetch 6 months
    // of hourly bars (Yahoo serves 60m bars for up to 730 days). Linear marks, idea references and dash.bars
    // keep Yahoo's own 1-month series, exactly as before.
    const longHourly = new Set<string>();
    for (const t of trades) if (t.tclass === 'convexity') for (const l of legs(t.proxy).legs) longHourly.add(l);
    for (const t of twins) longHourly.add(t.proxy); // a twin sits on one '=X' symbol
    // EDGE-003: a linear trade filled more than 25 days ago needs hourly bars back to its fill, or a breach in its
    // first weeks drops out of the one-month window. EDGE-013: an idea older than that with no frozen reference
    // needs the hourly bars around its cut (ideas reach back 120 days); it never falls back to a daily close.
    const old = Date.now() - 25 * 86400000;
    for (const t of trades) {
      const ft = parseFill(t.filled);
      if (t.tclass !== 'convexity' && ft != null && ft < old) for (const l of legs(t.proxy).legs) longHourly.add(l);
    }
    // A57-007: a stored reference belongs to its instrument; an idea whose proxy changed is dealt again.
    const keptRef = (i: { model: string; d: string; idea: string; proxy: string }) => {
      const p = known.get(`${i.model}|${i.d}|${i.idea}`);
      return p?.ref != null && String(p.proxy ?? '').trim().toUpperCase() === String(i.proxy ?? '').trim().toUpperCase() ? p : undefined;
    };
    for (const i of ideas) {
      if (keptRef(i)) continue;
      if (Date.parse(i.d + 'T00:00:00Z') < old) for (const l of legs(i.proxy).legs) longHourly.add(l);
    }
    const hourly = new Map<string, Bar[]>(), daily = new Map<string, Bar[]>(), hourlyRaw = new Map<string, Bar[]>();
    let repairBudget = REPAIR_BUDGET;
    for (const s of symbols) {
      // A16 EDGE-05: an FX symbol's daily bars are built from its hourly bars on the 17:00 New York cut (Yahoo's
      // daily FX bar is a London-midnight bar), so FX always fetches six months of hourly bars, and only those.
      const fx = /=X$/i.test(s);
      const long = longHourly.has(s) || fx;
      const [h1, d, h6] = await Promise.all([fx ? Promise.resolve([]) : yahoo(s, '60m', '1mo'), yahoo(s, '1d', '1y'), long ? yahoo(s, '60m', '6mo') : Promise.resolve([])]);
      const h = fx ? h6 : h1;
      if (long) hourlyRaw.set(s, h6);
      // Linear marks and idea references read the six-month series where one was fetched (copies: the
      // convexity code stamps its own liveness on hourlyRaw).
      hourly.set(s, markLive(long && h6.length ? h6.map((b) => ({ ...b })) : h));
      const dd = fx ? fxNySessions(h6) : d;
      daily.set(s, dd);
      // The daily archive holds the bars the scorer reads, one row per session (14 Dec 2026, scorer item 11): FX on
      // the 17:00 New York cut, others on the venue's session, and never Yahoo's running bar (it is stamped at the
      // fetch time, so every hourly run had added a new row for the same date: 2,137 duplicate dates on 14 Dec).
      const keepD = dd.filter((b) => Number.isFinite(b.ce ?? NaN));
      // A daily row is stamped at its session's close (Codex P1 on #444): its UTC date is then the session date for
      // every venue (FX 21:00/22:00 UTC, US 20:00-22:00, Europe 16:30, Asia 05:30-09:00 UTC), which is how
      // scripts/macro_sleeve/replay.sql reads it (ts::date). Yahoo's own stamps (local midnight in Tokyo is 15:00 UTC
      // the day before; the FX session bar starts at the previous day's cut) put some rows on the day before.
      const dailyRow = (b: Bar) => ({ symbol: s, interval: '1d', ts: new Date(b.ce!), o: b.o, h: b.h, l: b.l, c: b.c });
      const rows = [
        // The archive takes the latest two days of hourly bars and two weeks of daily bars each hour (it took 200
        // and 60, nearly all unchanged: with ~150 symbols the upserts pushed the run past the worker's 2 s CPU cap).
        ...h.slice(-48).map((b) => ({ symbol: s, interval: '60m', ts: new Date(b.ts), o: b.o, h: b.h, l: b.l, c: b.c })),
        ...keepD.slice(-10).map(dailyRow),
      ];
      if (rows.length && !dry) await sql`insert into dash.bars ${sql(rows)} on conflict (symbol, interval, ts) do update set o = excluded.o, h = excluded.h, l = excluded.l, c = excluded.c`;
      // Any other daily row in the fetched year (running-bar snapshots, Yahoo's London-midnight FX bars, a second
      // stamp for a session) is removed, so the archive repairs itself. A symbol with such rows first gets its whole
      // fetched year of session bars written, then the strays go; at most REPAIR_BUDGET symbols a run do this (the
      // CPU cap), the rest follow in later runs. Once repaired, a symbol has no strays (the running bar is never
      // written), so this costs one count a symbol an hour. The window starts 23 hours before the first kept session's
      // close: every old stamp of that session (Yahoo's London midnight for FX, 22 h before the cut; a futures
      // snapshot of the evening before) is later than that, and the session before it closed 23 or more hours earlier.
      if (keepD.length && !dry) {
        const keepTs = keepD.map((b) => new Date(b.ce!).toISOString());
        const from = new Date(keepD[0].ce! - 23 * HOUR);
        const [{ n }] = await sql`select count(*)::int n from dash.bars where symbol = ${s} and interval = '1d' and ts > ${from}
          and not (ts = any(${keepTs}::timestamptz[]))`;
        if (n > 0 && repairBudget > 0) {
          repairBudget--;
          for (let i = 0; i < keepD.length; i += 200) {
            await sql`insert into dash.bars ${sql(keepD.slice(i, i + 200).map(dailyRow))} on conflict (symbol, interval, ts) do update set o = excluded.o, h = excluded.h, l = excluded.l, c = excluded.c`;
          }
          await sql`delete from dash.bars where symbol = ${s} and interval = '1d' and ts > ${from} and not (ts = any(${keepTs}::timestamptz[]))`;
        }
      }
    }
    const series = (proxy: string, daily_: boolean): Bar[] => {
      const { legs: ls, op } = legs(proxy);
      const src = daily_ ? daily : hourly;
      if (!op) return src.get(ls[0]) ?? [];
      return combine(src.get(ls[0]) ?? [], src.get(ls[1]) ?? [], op, daily_);
    };
    const now = Date.now();
    const completeDaily = (bars: Bar[]) => completeDailyAt(bars, now);

    // Convexity: liveness is judged against the 20 sessions before the fill (R01 item 5), then legs combine.
    const convexSkipped: string[] = [];
    const markConvex = async (t: (typeof trades)[number]) => {
      const { legs: ls, op } = legs(t.proxy);
      const card = cardFromMeta(t.proxy, t.meta ?? {}, op, ls);
      const fillTs = parseFill(t.filled);
      if (typeof card === 'string' || fillTs == null) { convexSkipped.push(`${t.model} ${t.pid}: ${typeof card === 'string' ? card : 'no fill'}`); return false; }
      const lb = ls.map((s) => liveSinceFill(hourlyRaw.get(s) ?? [], fillTs, fxBase(s) != null));
      const h = op ? combine(lb[0], lb[1], op, false) : lb[0];
      const m = markConvexity(card, h, completeDaily(series(t.proxy, true)), fillTs, now, true); // A16 TS01: the live feed
      if (!m) {
        convexSkipped.push(`${t.model} ${t.pid}: no live hourly bars`);
        stale.push({ model: t.model, pid: t.pid, reason: staleReason(ls, fetchErr, 'no live hourly bars') });
        return false;
      }
      const row = {
        model: t.model, pid: t.pid, as_of: new Date(m.as_of), price: m.price, r: m.r,
        hi_since_fill: m.hi_since_fill, lo_since_fill: m.lo_since_fill, stop_touched: m.stop_touched, target_touched: m.target_touched,
        daily_close: m.daily_close, daily_close_d: m.daily_close_d, daily_r: m.daily_r, stop_closed: m.stop_closed, target_closed: m.target_closed,
        v: m.v, daily_v: m.daily_v, left_n: m.left_n, touched_at: m.touched_at == null ? null : new Date(m.touched_at),
        touched_px: m.touched_px, settled_px: m.settled_px, paid: m.paid,
      };
      if (dry) would.live_marks.push(row); else await sql`insert into dash.live_marks ${sql(row)} on conflict (model, pid) do update set
        as_of = excluded.as_of, price = excluded.price, r = excluded.r, hi_since_fill = excluded.hi_since_fill,
        lo_since_fill = excluded.lo_since_fill, stop_touched = excluded.stop_touched, target_touched = excluded.target_touched,
        daily_close = excluded.daily_close, daily_close_d = excluded.daily_close_d, daily_r = excluded.daily_r,
        stop_closed = excluded.stop_closed, target_closed = excluded.target_closed, v = excluded.v, daily_v = excluded.daily_v,
        left_n = excluded.left_n, touched_at = excluded.touched_at, touched_px = excluded.touched_px,
        settled_px = excluded.settled_px, paid = excluded.paid`;
      return true;
    };

    // Resting sleeve limits, before the marks: a card filled here is open and is marked below in this same run.
    const sleeveFilled: string[] = [], sleeveUnpriced: string[] = [], sleeveWaiting: string[] = [];
    const nowOpen: typeof trades[number][] = [];
    for (const t of resting) {
      const tag = `${t.model} ${t.pid}`;
      try {
        // A numeric entry is a resting limit; none is a market entry, filled at the first-hour close (13 Dec 2026).
        const market = t.entry == null || t.entry === '' || !Number.isFinite(Number(t.entry));
        const v = (market ? sleeveMarketFill : sleeveLimitFill)(t as unknown as SleeveRow, t.proxy ? series(t.proxy, false) : [], now);
        if (v.kind === 'unpriced') {
          sleeveUnpriced.push(`${tag}: ${t.proxy ? staleReason(legs(t.proxy).legs, fetchErr, v.reason) : v.reason}`);
          continue;
        }
        if (v.kind === 'waiting') { sleeveWaiting.push(`${tag}: ${v.reason}`); continue; }
        const st = v.kind === 'void' ? 'void' : 'open';
        if (dry) would.sleeve_fills.push({ model: t.model, pid: t.pid, status: st, entry: v.entry, filled: v.filled, ...v.meta });
        else {
          // Only a row that is still pending and unfilled is written: a weekly file that got there first wins.
          const done = await sql`update dash.trades set status = ${st}, filled = ${v.filled}, entry = ${v.entry},
            meta = coalesce(meta, '{}'::jsonb) || ${sql.json(v.meta)}::jsonb, updated_at = now()
            where model = ${t.model} and pid = ${t.pid} and tclass = 'macro' and status = 'pending' and filled is null returning pid`;
          if (!done.length) { sleeveWaiting.push(`${tag}: no longer pending when the fill was written`); continue; }
        }
        sleeveFilled.push(`${tag}: ${v.kind === 'void' ? 'VOID at the first-hour close' : market ? 'filled (first-hour close)' : 'filled (limit)'} at ${v.entry} ${v.filled}`);
        if (v.kind === 'void') continue;
        nowOpen.push({ ...t, status: 'open', entry: v.entry, filled: v.filled, meta: { ...(t.meta ?? {}), ...v.meta } } as typeof trades[number]);
      } catch (e) { sleeveUnpriced.push(`${tag}: ${String(e)}`); }
    }

    let nLive = 0, nConvex = 0;
    for (const t of [...trades, ...nowOpen]) {
      // A convexity card has no stop or target ('stop -'); it must never reach the linear R below.
      if (t.tclass === 'convexity') {
        try { if (await markConvex(t)) nConvex++; } catch (e) { convexSkipped.push(`${t.model} ${t.pid}: ${String(e)}`); }
        continue;
      }
      if (t.entry == null || t.stop == null || t.direction == null) continue;
      const dir = Number(t.direction), entry = Number(t.entry), stop = Number(t.stop), target = t.target == null ? null : Number(t.target);
      const oneR = planned1R(entry, stop, t.meta?.risk); // R17: the card's planned risk when it carries one
      // Spec v15: the stop fires on an hourly CLOSE at or beyond the level (a wick through it does not).
      const m = markLinear(series(t.proxy, false), completeDaily(series(t.proxy, true)),
        { dir, entry, stop, target, oneR, fillTs: parseFill(t.filled),
          restingLimit: t.tclass === 'macro' && t.meta?.filled_by === 'dash-mark' }, now);
      // No fresh mark: the old live_marks row is left as it is and the trade is listed as stale.
      if (!m) { stale.push({ model: t.model, pid: t.pid, reason: staleReason(legs(t.proxy).legs, fetchErr, oneR ? 'no hourly bars' : 'one R is zero') }); continue; }
      const symbolsForMark = legs(t.proxy).legs;
      const due = dueDate(symbolsForMark, now);
      const observed = symbolsForMark.map(s => proxyDay(s, m.as_of)).sort()[0];
      if (!due || observed < due || m.as_of > now) {
        const reason = !due ? 'calendar coverage unavailable' : `hourly session ${observed}, expected ${due} or newer`;
        stale.push({ model: t.model, pid: t.pid, reason });
        continue;
      }
      // A missing daily close must not suppress an otherwise valid hourly risk mark.
      if (!m.daily_close_d || m.daily_close_d < due) {
        stale.push({ model: t.model, pid: t.pid, reason: `daily close ${m.daily_close_d ?? 'missing'}, expected ${due}` });
        m.daily_close = m.daily_close_d = m.daily_r = null;
      }
      const row = {
        model: t.model, pid: t.pid, ...m, as_of: new Date(m.as_of),
        stop_closed_h_at: m.stop_closed_h_at == null ? null : new Date(m.stop_closed_h_at),
      };
      if (dry) would.live_marks.push(row); else {
        const saved = await sql`insert into dash.live_marks ${sql(row)} on conflict (model, pid) do update set
        as_of = excluded.as_of, price = excluded.price, r = excluded.r, hi_since_fill = excluded.hi_since_fill,
        lo_since_fill = excluded.lo_since_fill, stop_touched = excluded.stop_touched, target_touched = excluded.target_touched,
        daily_close = excluded.daily_close, daily_close_d = excluded.daily_close_d, daily_r = excluded.daily_r,
        stop_closed = excluded.stop_closed, target_closed = excluded.target_closed, stop_closed_h = excluded.stop_closed_h,
        stop_closed_h_px = excluded.stop_closed_h_px, stop_closed_h_at = excluded.stop_closed_h_at
        where dash.live_marks.as_of is null or dash.live_marks.as_of <= excluded.as_of returning pid`;
        if (!saved.length) {
          stale.push({ model: t.model, pid: t.pid, reason: 'newer mark retained' });
          continue;
        }
      }
      nLive++;
    }

    // Year-end marks: once per open trade, into meta.ye<year>; a trade filled after the capture time has none.
    const yeDay = yeSim ?? yeDayDue(now);
    const yeWritten: string[] = [], yeMissing: string[] = [];
    if (yeDay) {
      const key = yeKey(yeDay);
      for (const t of [...trades, ...nowOpen]) {
        if (!yeSim && t.meta?.[key]) continue;
        const fillTs = parseFill(t.filled);
        if (fillTs == null || fillTs >= yeCaptureFrom(yeDay)) continue;
        const tag = `${t.model} ${t.pid}`;
        try {
          let ye: YearEndMark | null = null;
          if (t.tclass === 'convexity') {
            const { legs: ls, op } = legs(t.proxy);
            const card = cardFromMeta(t.proxy, t.meta ?? {}, op, ls);
            if (typeof card !== 'string') {
              const lb = ls.map((s) => liveSinceFill(hourlyRaw.get(s) ?? [], fillTs, fxBase(s) != null));
              const { h, d, cut } = barsAtCut(op ? combine(lb[0], lb[1], op, false) : lb[0], completeDaily(series(t.proxy, true)), yeDay);
              // Codex P1: the hourly history must reach the last session due by 31 Dec on every leg, or no baseline is frozen.
              const expected = dueDate(ls, yeCaptureFrom(yeDay));
              const lastTs = h.length ? h[h.length - 1].ts : null;
              const covered = expected != null && lastTs != null && ls.every((s) => proxyDay(s, lastTs) >= expected);
              const m = covered ? markConvexity(card, h, d, fillTs, cut, false) : null;
              if (m) ye = { d: yeDay, mark: m.price, r: Math.round(m.r * 1e4) / 1e4, basis: 'model value at the 22:00 UTC close' };
            }
          } else if (t.entry != null && t.stop != null && t.direction != null) {
            const entry = Number(t.entry);
            const expected = dueDate(legs(t.proxy).legs, yeCaptureFrom(yeDay)); // the last session due by 31 Dec, holidays known
            ye = yearEndLinear(completeDaily(series(t.proxy, true)), { dir: Number(t.direction), entry, oneR: planned1R(entry, Number(t.stop), t.meta?.risk), fillTs }, yeDay, expected);
          }
          if (!ye) { yeMissing.push(`${tag}: no close for the last session due on or before ${yeDay} yet (retried next run)`); continue; }
          const val = { ...ye, at: new Date(now).toISOString() };
          if (dry) { would.year_marks.push({ model: t.model, pid: t.pid, key, ...val }); yeWritten.push(tag); continue; }
          const done = await sql`update dash.trades set meta = coalesce(meta, '{}'::jsonb) || jsonb_build_object(${key}::text, ${sql.json(val)}::jsonb)
            where model = ${t.model} and pid = ${t.pid} and status = 'open' and not coalesce(meta, '{}'::jsonb) ? ${key} returning pid`;
          if (done.length) yeWritten.push(tag);
        } catch (e) { yeMissing.push(`${tag}: ${String(e)}`); }
      }
    }

    // Option twins. A view or reader close of the card closes its twin at the book's closing mark (a spot bar close).
    // twins_notes: what a priced twin's terms did not print (a missing rr is priced flat), a book line that now
    // differs from the terms priced, and where the terms differ from the card's STRUCTURE line. Nothing is skipped
    // for a note; a term that cannot be read skips the twin instead (twins_skipped).
    const twinSkipped: string[] = [], twinNotes: string[] = [];
    let nTwin = 0;
    if (twins.length) {
      const closing = new Map<string, number>();
      for (const r of await sql`select m.model, m.pid, m.mark from dash.trade_marks m join dash.trades t on t.model = m.model and t.pid = m.pid
        where jsonb_exists(t.meta, 'twin') and t.status in ('closed-view', 'closed-reader') and m.d::text = left(t.closed, 10) and m.mark is not null`) {
        closing.set(`${r.model}|${r.pid}`, Number(r.mark));
      }
      for (const t of twins) {
        try {
          const res = scoreTwin(t as never, hourlyRaw.get(t.proxy) ?? [], closing.get(`${t.model}|${t.pid}`) ?? null, now, true);
          if (res.skipped) twinSkipped.push(`${t.model} ${t.pid}: ${res.skipped}`); else nTwin++;
          for (const note of res.notes) twinNotes.push(`${t.model} ${t.pid}: ${note}`);
          if (res.meta && dry) would.twin_meta.push({ model: t.model, pid: t.pid, ...res.meta });
          else if (res.meta) await sql`update dash.trades set meta = meta || ${sql.json(res.meta)}::jsonb where model = ${t.model} and pid = ${t.pid}`;
        } catch (e) { twinSkipped.push(`${t.model} ${t.pid}: ${String(e)}`); }
      }
    }

    let nOut = 0;
    const outRows: Record<string, unknown>[] = [];
    for (const i of ideas) {
      const spread = legs(i.proxy).op !== '';
      const d = completeDaily(series(i.proxy, true));
      const cut = Date.parse(i.d + 'T00:00:00Z'); // 08:00 SGT on the idea's date
      const before = d.filter((b) => barDate(b) < i.d);
      const after = d.filter((b) => barDate(b) >= i.d);
      const atr = atr20(before, spread);
      if (!atr) continue;
      // Once set, the reference never moves. Only a reference dealt on hourly bars is set: with no hourly
      // history (a failed download) the idea waits for the next run (EDGE-013), never the prior daily close.
      const prev = keptRef(i);
      const h = prev?.ref != null ? [] : series(i.proxy, false); // A16 CPU-01: a frozen reference needs no hourly join
      let ref: number | null = null, refD: string | null = null;
      if (prev?.ref != null) { ref = Number(prev.ref); refD = prev.ref_d; }
      else if (h.length && h[0].ts <= cut - 2 * 86400000) {
        const r = ideaRef(h, cut, now); // null: the market has not printed since the digest
        if (r) { ref = r.px; refD = sgtDate(r.ts); }
      }
      const dir = Number(i.direction);
      const ret = (k: number) => (ref != null && after.length >= k ? (dir * (after[k - 1].c - ref)) / atr : null);
      const lastB = after[after.length - 1];
      const row = {
        model: i.model, d: i.d, idea: i.idea, proxy: i.proxy, direction: dir,
        ref_d: refD, ref, atr20: atr, ret1: ret(1), ret5: ret(5), ret10: ret(10), ret20: ret(20),
        last_d: lastB && ref != null ? barDate(lastB) : null,
        ret_last: lastB && ref != null ? (dir * (lastB.c - ref)) / atr : null, updated_at: new Date(), ref_v: 4,
      };
      outRows.push(row);
      nOut++;
    }
    // One upsert per 400 rows (it was one query per idea, about a thousand an hour).
    if (dry) would.idea_outcomes = outRows;
    else for (let k = 0; k < outRows.length; k += 400) {
      await sql`insert into dash.idea_outcomes ${sql(outRows.slice(k, k + 400))} on conflict (model, d, idea) do update set
        proxy = excluded.proxy, direction = excluded.direction, ref_d = excluded.ref_d, ref = excluded.ref, atr20 = excluded.atr20,
        ret1 = excluded.ret1, ret5 = excluded.ret5, ret10 = excluded.ret10, ret20 = excluded.ret20,
        last_d = excluded.last_d, ret_last = excluded.ret_last, updated_at = excluded.updated_at, ref_v = excluded.ref_v`;
    }
    const ok = !symbols.size || [...symbols].some(s => daily.get(s)?.length || hourly.get(s)?.length);
    return new Response(JSON.stringify({ ok, ...(!ok ? { error: 'no usable Yahoo bars' } : {}), symbols: symbols.size, ...(off ? { trade_upkeep: 'stopped' } : {}), live: nLive, convexity: nConvex, convexity_skipped: convexSkipped,
      twins: nTwin, twins_skipped: twinSkipped, twins_notes: twinNotes,
      sleeve_filled: sleeveFilled, sleeve_pending_unpriced: sleeveUnpriced, sleeve_pending_waiting: sleeveWaiting,
      outcomes: nOut, stale, stale_count: stale.length,
      ...(yeDay ? { year_end: { day: yeDay, simulated: !!yeSim, marked: yeWritten, missing: yeMissing } } : {}),
      empty: [...symbols].filter((s) => !(daily.get(s)?.length)), ...(dry ? { dry: true, would } : {}) }), { status: ok ? 200 : 503, headers: { 'Content-Type': 'application/json' } });
  } catch (e) {
    return new Response(JSON.stringify({ ok: false, error: String(e) }), { status: 500 });
  }
});
