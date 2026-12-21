#!/usr/bin/env python3
"""Factor watch, step 3: put every Peter Brandt (Factor) position and pending setup next to what the desk's own
signals say about the same market, and print one plain-text file the Macro Takeaways read (rule R105).

Inputs
  --positions  TSV written by the morning run from the newest Factor documents (private, project files). Columns:
               id, doc_date, market, status, dir, units, weekly_class, daily_class, level, note
               status: POSITION | PENDING | WATCH | EXITED | NO_VIEW. dir: +1 if Brandt gains when the desk series of
               `market` rises (short Treasury futures = +1 on UST30Y, a yield), -1 if he gains when it falls, 0 none.
               weekly_class / daily_class: the R79 pattern vocabulary (hs_top, hs_bottom, cont_hs, rectangle, sym_tri,
               asc_tri, desc_tri, wedge_channel, cup_handle, double, flag_pennant, rounding, broadening, trend_line,
               retest, other).
  --priors     TSV from build_priors.py (private, project files).
  Desk data    public data branches of this repo: trend-data/ta_summary.json (Trend + Technicals combined: TL1
               primary/short/momentum, daily/weekly/monthly agreement, indicator confluence, CFTC z signed to the
               series, stretch), analogs-data/assets/<id>.json (closest five 120-session paths and what followed).
               --cache DIR reads <DIR>/ta_summary.json and <DIR>/analogs/<id>.json instead (tests, offline).

Verdict per row (dir != 0 and a mapped market): six votes, each +1 if it points Brandt's way, -1 if against, 0 if flat or
missing: TL1 primary trend, TL1 short trend, momentum, technicals (agreement score + confluence net), analogs (median
60-session move of the five closest 120-session paths, counted only when 4 of 5 share the sign), positioning (CFTC
leveraged/asset-manager z over 3y signed to the series: crowd on his side at |z| >= 1.5 votes against, crowd on the
other side votes for). CONFIRMS: score >= 3 and positioning not against. CONFLICTS: score <= -2. Else MIXED.
These are descriptions of the desk's own reads, not a model; the Takeaways decide (R85 judgment, R105).
Standard library only. Never prints Brandt's text beyond the short note the run wrote.
"""
import argparse, base64, csv, datetime as dt, json, math, os, statistics, struct, sys, urllib.request

RAW = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/{branch}/{path}"
UA = {"User-Agent": "desk-factor-watch/1.0"}

# market key -> (ta_summary id, analogs id, prior asset class)
MARKETS = {
    "DXY": ("DXY", "DXY", "fx"), "EURUSD": ("EURUSD", "EURUSD", "fx"), "GBPUSD": ("GBPUSD", None, "fx"),
    "USDJPY": ("USDJPY", "USDJPY", "fx"), "AUDUSD": ("AUDUSD", "AUDUSD", "fx"), "NZDUSD": ("NZDUSD", "NZDUSD", "fx"),
    "USDCAD": ("USDCAD", "USDCAD", "fx"), "USDCHF": ("USDCHF", "USDCHF", "fx"), "USDCNH": ("USDCNH", "USDCNH", "fx"),
    "USDMXN": ("USDMXN", "USDMXN", "fx"), "USDZAR": ("USDZAR", "USDZAR", "fx"), "USDSGD": ("USDSGD", "USDSGD", "fx"),
    "GBPJPY": ("GBPJPY", "GBPJPY", "fx"), "GBPNZD": ("GBPNZD", "GBPNZD", "fx"), "GBPAUD": ("GBPAUD", "GBPAUD", "fx"),
    "GBPCAD": ("GBPCAD", "GBPCAD", "fx"), "GBPCHF": ("GBPCHF", "GBPCHF", "fx"), "EURGBP": ("EURGBP", "EURGBP", "fx"),
    "EURJPY": ("EURJPY", "EURJPY", "fx"), "AUDJPY": ("AUDJPY", "AUDJPY", "fx"), "EURAUD": ("EURAUD", "EURAUD", "fx"),
    "EURCHF": ("EURCHF", "EURCHF", "fx"), "AUDNZD": ("AUDNZD", "AUDNZD", "fx"), "CADJPY": ("CADJPY", "CADJPY", "fx"),
    "NZDJPY": ("NZDJPY", "NZDJPY", "fx"), "CHFJPY": ("CHFJPY", "CHFJPY", "fx"),
    "SPX": ("SPX", "SPX", "equity_index"), "NDX": ("NDX", "NDX", "equity_index"), "RTY": ("RTY", "RUT", "equity_index"),
    "NKY": ("NKY", "NKY", "equity_index"), "FTSE": ("FTSE", "FTSE", "equity_index"), "SX5E": ("SX5E", "SX5E", "equity_index"),
    "DAX": ("DAX", "DAX", "equity_index"), "SMI": (None, "SMI", "equity_index"), "IBEX": (None, "IBEX", "equity_index"),
    "CAC": (None, "CAC", "equity_index"), "FTSEMIB": (None, "FTSEMIB", "equity_index"),
    "NIFTY": ("NIFTY", "NIFTY", "equity_index"), "HSI": ("HSI", "HSI", "equity_index"), "HSCEI": ("HSCEI", "HSCEI", "equity_index"),
    "KOSPI": ("KOSPI", "KOSPI", "equity_index"), "TWSE": ("TWSE", "TAIEX", "equity_index"), "ASX200": ("AS51", "ASX200", "equity_index"),
    "CSI300": ("CSI300", None, "equity_index"), "STI": ("STI", "STI", "equity_index"), "SOX": (None, "SOX", "equity_index"),
    "UST2Y": ("UST2Y", "US2Y", "rates"), "UST5Y": ("UST5Y", "US5Y", "rates"), "UST10Y": ("UST10Y", "US10Y", "rates"),
    "UST30Y": ("UST30Y", "US30Y", "rates"), "US2Y10Y": ("US2Y10Y", "US2Y10Y", "rates"), "DE10Y": ("DE10Y", None, "rates"),
    "UK10Y": ("UK10Y", None, "rates"), "GBP5YSONIA": ("GBP5YSONIA", None, "rates"), "JGB10Y": ("JGB10Y", "JP10Y", "rates"),
    "USD5YSOFR": ("USD5YSOFR", None, "rates"),
    "GOLD": ("GOLD", "GOLD", "metals"), "SILVER": ("SILVER", "SILVER_FUT", "metals"), "COPPER": ("COPPER", "COPPER", "metals"),
    "GDX": (None, "GDX", "single_stock_etf_other"), "WTI": ("WTI", None, "energy"), "BRENT": ("BRENT", "BRENT", "energy"),
    "NATGAS": ("NATGAS", None, "energy"), "BTC": (None, "BTCUSD", "crypto"), "VIX": ("VIX", "VIX", "equity_index"),
}
STATUSES = {"POSITION", "PENDING", "WATCH", "EXITED", "NO_VIEW"}
CLASSES = {"hs_top", "hs_bottom", "cont_hs", "rectangle", "sym_tri", "asc_tri", "desc_tri", "wedge_channel", "cup_handle",
           "double", "flag_pennant", "rounding", "broadening", "trend_line", "retest", "other"}
# Freshness: ta_summary runs every day (weekends too); analogs cut at the last US close, so a long weekend
# plus a holiday leaves up to 4-5 calendar days. Older inputs cast no vote and are named in INPUT PROBLEMS.
TA_MAX_AGE = 2
ANALOG_MAX_AGE = 5
WEAK = {"sym_tri", "desc_tri", "retest", "broadening"}  # R79 low-hit-rate classes (weekly)


def load_json(branch, path, cache, cache_name):
    if cache:
        p = os.path.join(cache, cache_name)
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    try:
        req = urllib.request.Request(RAW.format(branch=branch, path=path), headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except Exception:
        return None


def cfl_text(c):
    if not c:
        return "n/a"
    return f"{c.get('net')}" if c.get("matched") else f"unmatched (Technicals bar {c.get('last_bar_date')}, no vote)"


def age_days(iso, today):
    try:
        return (today - dt.date.fromisoformat(iso[:10])).days
    except (TypeError, ValueError):
        return None


def sgn(x):
    return 0 if x is None or x == 0 else (1 if x > 0 else -1)


def analog_read(book, horizon=60, window="120", method="vol", minimum=60):
    """Median move after the five closest paths (as the Analogs tab draws them); None when absent."""
    try:
        d = book["data"]
        refs = d["groups"][window][method][str(minimum)]["refs"]
        moves = [d["traces"][str(i)]["legs"][0]["moves"][str(horizon)] for i, _, tail in refs if tail >= horizon]
        moves = [m for m in moves if m is not None]
        if len(moves) < 3:
            return None
        unit = d["units"][0]
        ups = sum(1 for m in moves if m > 0)
        return {"median": statistics.median(moves), "n": len(moves), "up": ups, "unit": unit}
    except (KeyError, TypeError, IndexError):
        return None


def proxy_trend(book):
    """For markets with no Trend/Technicals row: decode the analogs book's daily closes (int32 LE x step, log or bp
    codec, as site/analogs.js) and return MA20 vs MA100 and MA5 vs MA35 signs (the Trend grid's two pairs)."""
    try:
        h = book["data"]["history"]
        raw = base64.b64decode(h["data"])
        codes = struct.unpack("<%di" % (len(raw) // 4), raw)
        vals = [c * h["step"] if h["codec"] == "bp" else math.exp(c * h["step"]) for c in codes]
        if len(vals) < 120:
            return None
        ma = lambda n: sum(vals[-n:]) / n
        return {"trend": sgn(ma(20) - ma(100)), "mom": sgn(ma(5) - ma(35))}
    except (KeyError, TypeError, ValueError, struct.error):
        return None


def priors_table(path):
    t = {}
    if path and os.path.exists(path):
        for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"):
            t[(r["kind"], r["key"])] = r
    return t


def prior_text(pri, kind, key):
    r = pri.get((kind, key))
    return f"{key} n{r['n']} win {r['win_pct']}% avg {float(r['avg_R']):+.2f}R" if r else f"{key or '-'} no prior"


def judge(row, ta, an, px=None):
    d = int(row["dir"].strip())
    votes = {}
    if not ta and px:
        votes["trend"] = px["trend"]
        votes["mom"] = px["mom"]
    if ta:
        votes["trend"] = sgn({"Up": 1, "Down": -1}.get(ta.get("primary"), 0))
        votes["short"] = sgn({"Trend up": 1, "Trend down": -1}.get(ta.get("short"), 0))
        votes["mom"] = sgn(ta.get("mom_state"))
        agr = (ta.get("agreement") or {}).get("score") or 0
        cfl = ta.get("confluence") or {}
        # Unmatched Technicals (behind Trend or another bar date): ta_summary hides it, so no vote either.
        con = (cfl.get("net") or 0) if cfl.get("matched") else 0
        votes["tech"] = sgn(agr + con)
        cf = ta.get("cftc") or {}
        z = cf.get("quote_z3y")
        if z is None or cf.get("late"):
            # Overdue report: ta_summary suppresses it too, so it casts no vote.
            votes["pos"] = 0
        elif z * d >= 1.5:
            votes["pos"] = -d  # crowd already on his side: votes against
        elif z * d <= -1.5:
            votes["pos"] = d   # crowd on the other side: squeeze fuel
        else:
            votes["pos"] = 0
    if an:
        votes["analog"] = sgn(an["median"]) if max(an["up"], an["n"] - an["up"]) >= min(4, an["n"]) else 0
    score = sum(v * d for v in votes.values())
    pos_against = votes.get("pos", 0) * d < 0
    if len(votes) < 3:
        verdict = "NO DESK DATA"
    elif score >= 3 and not pos_against:
        verdict = "CONFIRMS"
    elif score <= -2:
        verdict = "CONFLICTS"
    else:
        verdict = "MIXED"
    return verdict, score, votes


def fmt_votes(votes, d):
    lab = {1: "+", -1: "-", 0: "0"}
    return " ".join(f"{k}{lab[v * d]}" for k, v in votes.items())


def changes(prev, rows, desk_by_mk):
    """What Brandt did between the previous positions file and this one, with today's desk read beside each move."""
    def key(r):
        return (r.get("market") or "").upper()
    def side(r):
        try:
            return int((r.get("dir") or "0").strip())
        except ValueError:
            return 0
    def desk(mk):
        v = desk_by_mk.get(mk)
        if not v:
            return "desk: no row"
        verdict, score, votes, d = v
        return f"desk now: {'; '.join(d)}" + (f" | verdict {verdict} {score:+d}" if verdict != "INFO" else "")
    old = {key(r): r for r in prev}
    new = {key(r): r for r in rows}
    out = []
    for mk, r in new.items():
        st, o = (r.get("status") or "").upper(), old.get(mk)
        sd = {1: "up", -1: "down", 0: "no side"}.get(side(r), "?")
        if o is None:
            if st in ("POSITION", "PENDING", "EXITED"):
                out.append(f"  NEW {mk}: {st} {r.get('units') or ''} with series {sd} ({r.get('id')}) | {desk(mk)}")
            continue
        ost = (o.get("status") or "").upper()
        what = []
        if ost != st:
            what.append(f"{ost} -> {st}")
        if side(o) != side(r) and st not in ("EXITED", "NO_VIEW"):
            what.append(f"side {side(o):+d} -> {side(r):+d}")
        if (o.get("units") or "") != (r.get("units") or "") and st == ost == "POSITION":
            what.append(f"units {o.get('units') or '-'} -> {r.get('units') or '-'}")
        if (o.get("level") or "") != (r.get("level") or "") and r.get("level") and st in ("POSITION", "PENDING"):
            what.append(f"level {o.get('level') or '-'} -> {r.get('level')}")
        if what:
            out.append(f"  CHANGED {mk}: {', '.join(what)} ({r.get('id')}) | {desk(mk)}")
    for mk, o in old.items():
        if mk not in new and (o.get("status") or "").upper() in ("POSITION", "PENDING"):
            out.append(f"  DROPPED {mk}: was {(o.get('status') or '').upper()} {o.get('units') or ''}, not named in his newest update | {desk(mk)}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--positions")
    ap.add_argument("--priors")
    ap.add_argument("--out")
    ap.add_argument("--today")
    ap.add_argument("--now", default="")
    ap.add_argument("--sources", default="", help="one line naming the Factor documents read")
    ap.add_argument("--cache")
    ap.add_argument("--pending", help="unapplied Factor documents (default: seen_pending.txt beside --positions)")
    ap.add_argument("--prev", help="positions before the newest applied document (default: positions_prev.tsv beside --positions)")
    ap.add_argument("--list-markets", action="store_true", help="print the market keys and exit")
    a = ap.parse_args(argv)
    if a.list_markets:
        print(" ".join(sorted(MARKETS)))
        return 0

    if not (a.positions and a.out and a.today):
        ap.error("--positions, --out and --today are required")
    rows = list(csv.DictReader(open(a.positions, encoding="utf-8"), delimiter="\t"))
    problems = []
    for r in rows:
        if (r.get("status") or "").upper() not in STATUSES:
            problems.append(f"{r.get('id')}: status {r.get('status')!r}")
        if (r.get("dir") or "0").strip() not in ("1", "-1", "0", "+1"):
            problems.append(f"{r.get('id')}: dir {r.get('dir')!r}")
        for k in ("weekly_class", "daily_class"):
            if r.get(k) and r[k] not in CLASSES:
                problems.append(f"{r.get('id')}: {k} {r[k]!r}")
    pend_file = a.pending or os.path.join(os.path.dirname(os.path.abspath(a.positions)), "seen_pending.txt")
    pending = [l.strip() for l in open(pend_file, encoding="utf-8") if l.strip()] if os.path.exists(pend_file) else []
    prev_file = a.prev or os.path.join(os.path.dirname(os.path.abspath(a.positions)), "positions_prev.tsv")
    prev = list(csv.DictReader(open(prev_file, encoding="utf-8"), delimiter="\t")) if os.path.exists(prev_file) else None
    pri = priors_table(a.priors)
    ta_doc = load_json("trend-data", "ta_summary.json", a.cache, "ta_summary.json")
    ta_rows = {r["asset"]: r for r in (ta_doc or {}).get("rows", [])}
    ta_asof = (ta_doc or {}).get("run_date", "FAILED")
    today = dt.date.fromisoformat(a.today)
    ta_age = age_days(ta_asof, today)
    if ta_rows and (ta_age is None or ta_age > TA_MAX_AGE):
        # An old snapshot keeps status "fresh" from its own run day: never vote with it.
        problems.append(f"ta_summary run_date {ta_asof} is {ta_age if ta_age is not None else '?'} days old "
                        f"(max {TA_MAX_AGE}): Trend/Technicals/CFTC votes dropped")
        ta_rows = {}
    stale_analogs = []

    out, counts, notes = [], {"CONFIRMS": 0, "MIXED": 0, "CONFLICTS": 0, "NO DESK DATA": 0}, []
    analog_dates = set()
    desk_by_mk = {}
    for r in rows:
        st = (r.get("status") or "").upper()
        mk = (r.get("market") or "").upper()
        ta_id, an_id, cls = MARKETS.get(mk, (mk if mk in ta_rows else None, None, ""))
        ta = ta_rows.get(ta_id) if ta_id else None
        an_book = load_json("analogs-data", f"assets/{an_id}.json", a.cache, f"analogs/{an_id}.json") if an_id else None
        if an_book:
            an_age = age_days((an_book.get("cutoff") or "")[:10], today)
            if an_age is None or an_age > ANALOG_MAX_AGE:
                stale_analogs.append(f"{an_id} cutoff {(an_book.get('cutoff') or '?')[:10]}")
                an_book = None
        an = analog_read(an_book) if an_book else None
        px = proxy_trend(an_book) if (an_book and not ta) else None
        if an_book and an_book.get("cutoff"):
            analog_dates.add(an_book["cutoff"][:10])
        try:
            d = int((r.get("dir") or "0").strip())
        except ValueError:
            d = 0
        wk, dy = r.get("weekly_class", ""), r.get("daily_class", "")
        prior = f"wk {prior_text(pri, 'wclass', wk)}; day {prior_text(pri, 'dclass', dy)}; class {prior_text(pri, 'asset', cls)}"
        flags = []
        if wk in WEAK:
            flags.append("WEAK PATTERN (R79)")
        if cls == "fx" and st in ("POSITION", "PENDING"):
            flags.append("FX: his weakest class, prefer an option (R18)")
        if ta:
            e = ((ta.get("extension") or {}).get("100") or {}).get("pct")
            if e is not None and ((d > 0 and e >= 95) or (d < 0 and e <= 5)):
                flags.append(f"STRETCHED (100d extension pct {e:.0f})")
            if ta.get("status") not in (None, "fresh"):
                flags.append(f"desk data {ta.get('status')}")
        if st in ("EXITED", "NO_VIEW") or d == 0:
            verdict, score, votes = "INFO", 0, {}
        else:
            verdict, score, votes = judge(r, ta, an, px)
            counts[verdict] += 1
        desk = []
        if ta:
            desk.append(f"TL1 {ta.get('primary')}/{ta.get('short')}/{ta.get('momentum')}, read '{ta.get('read')}'")
            agr = ta.get("agreement") or {}
            desk.append(f"TA d/w/m {agr.get('daily')}/{agr.get('weekly')}/{agr.get('monthly')} confluence {cfl_text(ta.get('confluence'))}")
            cf = ta.get("cftc") or {}
            if cf.get("quote_z3y") is not None:
                stale = f", LATE: {cf.get('sessions_behind', '?')} report(s) overdue, no vote" if cf.get("late") else ""
                desk.append(f"CFTC {cf.get('contract')} {cf.get('group')} z3y {cf.get('quote_z3y'):+.2f} (signed to series, report {cf.get('report_date')}{stale})")
            else:
                desk.append("CFTC none")
        elif px:
            desk.append(f"no Trend/Technicals row; proxy from analogs closes: MA20 vs MA100 {px['trend']:+d}, MA5 vs MA35 {px['mom']:+d}")
        else:
            desk.append("no Trend/Technicals row")
        if an:
            u = "bp" if an["unit"] == "bp" else "%"
            desk.append(f"analogs 60d median {an['median']:+.2f}{u} ({an['up']}/{an['n']} up)")
        elif an_id:
            desk.append("analogs n/a")
        side = {1: "with series up", -1: "with series down", 0: "no side"}.get(d, "?")
        line = (f"{r.get('id')} | {mk} | {st} {r.get('units') or ''} | Brandt {side} | wk {wk or '-'} / day {dy or '-'} | "
                f"level {r.get('level') or '-'} | VERDICT {verdict}" + (f" (score {score:+d}: {fmt_votes(votes, d)})" if votes else ""))
        desk_by_mk[mk] = (verdict, score, votes, desk)
        out.append(line)
        out.append(f"   desk: {'; '.join(desk)}")
        out.append(f"   prior: {prior}" + (f" | FLAGS: {', '.join(flags)}" if flags else ""))
        if r.get("note"):
            out.append(f"   his note: {r['note'][:200]}")

    moves = changes(prev, rows, desk_by_mk) if prev is not None else None
    if stale_analogs:
        problems.append(f"analogs older than {ANALOG_MAX_AGE} days, no analog/proxy vote: " + ", ".join(sorted(set(stale_analogs))))
    head = (f"FACTOR WATCH built {a.today} {a.now} SGT | rows {len(rows)} | CONFIRMS {counts['CONFIRMS']} · "
            f"MIXED {counts['MIXED']} · CONFLICTS {counts['CONFLICTS']} · NO DESK DATA {counts['NO DESK DATA']}")
    body = [head,
            f"Sources: {a.sources or 'see positions file'} | desk: ta_summary {ta_asof}, analogs cutoff {', '.join(sorted(analog_dates)) or 'n/a'}",
            "How to read: Brandt = Peter Brandt's Factor positions (POSITION), orders and setups he says he will take (PENDING) and charts he",
            "is watching (WATCH). Votes: + agrees with his side, - against. Positioning votes against when the crowd is already on his side.",
            "Prior = his own 2016-2024 record for that pattern / asset class (R79). Rule R105: Brandt is one input among many, never copied;",
            "his MOVES (new trade, exit, side or size change) are the signal: check whether our own trend, momentum, technicals, analogs,",
            "Hybrid or Vol reads have turned the same way. Not printed in the email body.",
            ""] + (["MOVES SINCE HIS PREVIOUS UPDATE:"] + (moves or ["  none"]) + [""] if moves is not None else
                   ["MOVES SINCE HIS PREVIOUS UPDATE: no earlier positions file kept yet", ""]) + (["STATE NOT CURRENT: " + str(len(pending)) + " Factor document(s) found but not yet applied ("
                     + "; ".join("|".join(x.split("|")[:3]) for x in pending[:5]) + "). His positions may have changed: use these rows as context only, "
                     "no new [factor] card from this file until they are applied.", ""] if pending else []) + (["INPUT PROBLEMS (rows kept): " + "; ".join(problems), ""] if problems else []) + out + ["", f"END FACTOR WATCH {a.today}"]
    open(a.out, "w", encoding="utf-8").write("\n".join(body) + "\n")
    print(head)
    return 0


if __name__ == "__main__":
    main()
