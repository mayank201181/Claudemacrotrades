#!/usr/bin/env python3
"""Extremes and seasonality scanner: conditional setups for the Macro Takeaways, with their own base rates.

  python3 -I scanner.py --out <folder>            build <folder>/extremes_latest.md (and caches under <folder>)
  python3 -I scanner.py --out <folder> --no-fetch  rebuild from the cached history only (tests)

  Add --attention-out FILE in the repository to write a public, derived attention edition.

What it does, every morning, over the market pack's price universe (Yahoo daily bars, up to 16 years, cached) and the
CFTC Traders in Financial Futures / Disaggregated reports (public Socrata API, weekly since 2006):

  FX series ("=X") are built on the 17:00 New York session (see fx_bars); tests in test_scanner_fx.py.

  1. flags today's extremes: closes outside the 20-day Bollinger band for 4+ sessions, stretch from the 20-day mean
     of 2.5 ATR or more, RSI(14) at 75/25, a 20-day move of 2 sigma or more against its own 3-year distribution,
     a cross-asset pair whose legs have diverged by 2.2 sigma while still correlated, and a CFTC net position at or
     beyond its 3-year 5th/95th percentile;
  2. gives each flag the base rate from the SAME series' own history: how often the move reverted over the next
     5, 10 and 20 sessions after the same kind of extreme, the median forward move, the sample size, what a fade
     had to sit through on the way (adverse excursion), the dates of the last three such events, and the
     unconditional rate the same series would have shown on any day (the baseline), with a binomial test;
  3. lists the seasonal windows opening now (the next 20 sessions, each past year): hit rate, median move, years,
     the asset's unconditional rate, and the placebo rate (the share of all calendar start dates in that series
     that would pass the same test, which is what chance alone produces);
  4. writes a flags history (one row per flag per day) so the weekly review can judge the flags later.

Nothing here is a signal on its own. A flag is a CONDITIONAL candidate: it matters only with a catalyst or a
mechanism, and it must pass the trade gate like any other lean. The digest rule that reads this file says how.
Stdlib only, no credentials. Yahoo and CFTC are public, delayed sources.
"""
import argparse
import csv
import datetime as dt
import json
import math
import os
import statistics
import sys
import time
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

SGT = dt.timezone(dt.timedelta(hours=8))
UA = {"User-Agent": "Mozilla/5.0"}   # Yahoo answers 429 to fuller browser strings and to the python default
MAX_YEARS = 16
HORIZONS = (5, 10, 20)
COOLDOWN = 10           # sessions a condition must have been false before a new event is counted
MIN_N = 20              # events below this print THIN
PASS_EDGE = 10          # points of hit rate above the baseline needed, with p < 0.05, to print REVERTS
SEAS_MIN_YEARS = 10
SEAS_HIT = 0.70

# label, yahoo symbol(s), kind (px price; yld yield in %, moves in bp), group
ASSETS = [
    ("DXY", "DX-Y.NYB", "px", "FX"), ("EURUSD", "EURUSD=X", "px", "FX"), ("USDJPY", "JPY=X", "px", "FX"),
    ("GBPUSD", "GBPUSD=X", "px", "FX"), ("AUDUSD", "AUDUSD=X", "px", "FX"), ("NZDUSD", "NZDUSD=X", "px", "FX"),
    ("USDCAD", "CAD=X", "px", "FX"), ("USDCHF", "CHF=X", "px", "FX"), ("EURJPY", "EURJPY=X", "px", "FX"),
    ("AUDJPY", "AUDJPY=X", "px", "FX"), ("GBPJPY", "GBPJPY=X", "px", "FX"),
    ("AUDNZD", "AUDNZD=X", "px", "FX"), ("EURGBP", "EURGBP=X", "px", "FX"), ("EURCHF", "EURCHF=X", "px", "FX"),
    ("USDCNH", "CNH=X", "px", "AsiaFX"), ("USDKRW", "KRW=X", "px", "AsiaFX"),
    ("USDTWD", "TWD=X", "px", "AsiaFX"), ("USDINR", "INR=X", "px", "AsiaFX"), ("USDSGD", "SGD=X", "px", "AsiaFX"),
    ("USDIDR", "IDR=X", "px", "AsiaFX"), ("USDPHP", "PHP=X", "px", "AsiaFX"), ("USDTHB", "THB=X", "px", "AsiaFX"),
    ("USDMYR", "MYR=X", "px", "AsiaFX"),
    ("USDBRL", "BRL=X", "px", "EMFX"), ("USDMXN", "MXN=X", "px", "EMFX"), ("USDZAR", "ZAR=X", "px", "EMFX"),  # R50, 29 Nov 2026
    ("UST2Y", "FRED:DGS2", "yld", "Rates"), ("UST5Y", "^FVX", "yld", "Rates"), ("UST10Y", "^TNX", "yld", "Rates"),
    ("UST30Y", "^TYX", "yld", "Rates"), ("UST10 fut", "ZN=F", "px", "Rates"),
    ("Brent", "BZ=F", "px", "Energy"), ("WTI", "CL=F", "px", "Energy"), ("HenryHub", "NG=F", "px", "Energy"),
    ("TTF", "TTF=F", "px", "Energy"), ("HeatOil", "HO=F", "px", "Energy"), ("Gasoline", "RB=F", "px", "Energy"),
    ("Gold", "GC=F", "px", "Metals"), ("Silver", "SI=F", "px", "Metals"), ("Copper", "HG=F", "px", "Metals"),
    ("SPX", "^GSPC", "px", "Equity"), ("NDX", "^NDX", "px", "Equity"), ("RUT", "^RUT", "px", "Equity"),
    ("SOX", "^SOX", "px", "Equity"), ("SX5E", "^STOXX50E", "px", "Equity"), ("DAX", "^GDAXI", "px", "Equity"),
    ("N225", "^N225", "px", "APAC eq"), ("KOSPI", "^KS11", "px", "APAC eq"), ("TAIEX", "^TWII", "px", "APAC eq"),
    ("HSI", "^HSI", "px", "APAC eq"), ("HSCEI", "^HSCE", "px", "APAC eq"), ("CSI300", "000300.SS|000001.SS", "px", "APAC eq"),
    ("NIFTY", "^NSEI", "px", "APAC eq"), ("ASX200", "^AXJO", "px", "APAC eq"), ("STI", "^STI", "px", "APAC eq"),
    ("IBOV", "^BVSP", "px", "EM eq"), ("MEXBOL", "^MXX", "px", "EM eq"), ("JSE ALSI", "^J203.JO", "px", "EM eq"),  # R50
    ("VIX", "^VIX", "px", "Vol"), ("MOVE", "^MOVE", "px", "Vol"),
]

# Synthetic series built from two loaded ones: label, leg a minus leg b (yields in %), kind, group
SYNTH = [("US 2s10s", "UST10Y", "UST2Y", "yld", "Rates"), ("US 5s30s", "UST30Y", "UST5Y", "yld", "Rates")]

# Cross-asset pairs: leg a, leg b, the sign their moves normally share (+1 together, -1 opposite)
PAIRS = [("DXY", "Gold", -1), ("UST10Y", "USDJPY", 1), ("UST10Y", "Gold", -1), ("Brent", "USDCAD", -1),
         ("Copper", "AUDUSD", 1), ("USDCNH", "AUDUSD", -1), ("VIX", "SPX", -1), ("SOX", "KOSPI", 1),
         ("SOX", "TAIEX", 1), ("USDJPY", "N225", 1), ("US 2s10s", "USDJPY", -1)]
PAIR_Z = 2.2            # divergence of the two legs' 20-session moves, each in units of its own 60-session sigma
PAIR_CORR = 0.3         # the 60-session correlation must still carry the normal sign at least this strongly

# CFTC: label, dataset, contract code, group column prefix, price label whose move the position bets on,
# sign (+1 net long means the price label rises, -1 the opposite, for USDJPY-style quotes)
# Futures and options combined, options by their delta (owner's words, 2 Jan 2027: "include options always for other products
# too.. wherever available"). Every rank, flag and base rate uses them; the futures-only reports stand beside them in section C.
TFF, DIS = "yw9f-hn96", "kh3c-gbw2"
FUT_ONLY = {TFF: "gpe5-46if", DIS: "72hh-3qpy"}
CFTC = [
    ("EUR (lev funds)", TFF, "099741", "lev_money", "EURUSD", 1), ("JPY (lev funds)", TFF, "097741", "lev_money", "USDJPY", -1),
    ("GBP (lev funds)", TFF, "096742", "lev_money", "GBPUSD", 1), ("AUD (lev funds)", TFF, "232741", "lev_money", "AUDUSD", 1),
    ("NZD (lev funds)", TFF, "112741", "lev_money", "NZDUSD", 1), ("CAD (lev funds)", TFF, "090741", "lev_money", "USDCAD", -1),
    ("CHF (lev funds)", TFF, "092741", "lev_money", "USDCHF", -1), ("MXN (lev funds)", TFF, "095741", "lev_money", "USDMXN", -1),
    ("BRL (lev funds)", TFF, "102741", "lev_money", "USDBRL", -1), ("ZAR (lev funds)", TFF, "122741", "lev_money", "USDZAR", -1), ("DXY (lev funds)", TFF, "098662", "lev_money", "DXY", 1),
    ("UST 2y (lev funds)", TFF, "042601", "lev_money", "UST2Y", -1), ("UST 10y (lev funds)", TFF, "043602", "lev_money", "UST10Y", -1),
    ("UST 10y (asset mgrs)", TFF, "043602", "asset_mgr", "UST10Y", -1), ("UST bond (lev funds)", TFF, "020601", "lev_money", "UST30Y", -1),
    ("S&P 500 (lev funds)", TFF, "13874+", "lev_money", "SPX", 1), ("S&P 500 (asset mgrs)", TFF, "13874+", "asset_mgr", "SPX", 1),
    ("Nasdaq 100 (lev funds)", TFF, "20974+", "lev_money", "NDX", 1), ("Nikkei yen (lev funds)", TFF, "240743", "lev_money", "N225", 1),
    ("VIX fut (lev funds)", TFF, "1170E1", "lev_money", "VIX", 1),
    ("Gold (managed money)", DIS, "088691", "m_money", "Gold", 1), ("Silver (managed money)", DIS, "084691", "m_money", "Silver", 1),
    ("Copper (managed money)", DIS, "085692", "m_money", "Copper", 1), ("WTI (managed money)", DIS, "067651", "m_money", "WTI", 1),
    ("Brent NYMEX (managed money)", DIS, "06765T", "m_money", "Brent", 1), ("HenryHub (managed money)", DIS, "023651", "m_money", "HenryHub", 1),
]
CFTC_COLS = {"lev_money": ("lev_money_positions_long", "lev_money_positions_short"),
             "asset_mgr": ("asset_mgr_positions_long", "asset_mgr_positions_short"),
             "m_money": ("m_money_positions_long_all", "m_money_positions_short_all")}

NOTES = []


def note(s):
    NOTES.append(s)
    print(s, file=sys.stderr)


def get(url, timeout=30, tries=3, headers=UA):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:      # noqa
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


# ---------------------------------------------------------------- history cache
def yahoo_bars(sym, rng):
    path = f"/v8/finance/chart/{urllib.parse.quote(sym)}?range={rng}&interval=1d&includePrePost=false"
    try:
        j = json.loads(get("https://query1.finance.yahoo.com" + path))
    except Exception:
        j = json.loads(get("https://query2.finance.yahoo.com" + path))
    res = j["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    out = []
    now = dt.datetime.now(dt.timezone.utc)
    regular = res.get("meta", {}).get("currentTradingPeriod", {}).get("regular", {})
    session_end = regular.get("end")
    # A16 PY02: the session date is the stamp's date in the venue's own time zone (Yahoo stamps Tokyo and Sydney
    # bars at local midnight, the previous UTC day). FX ("=X") no longer comes through here: see fx_bars below.
    try:
        vtz = ZoneInfo(res.get("meta", {}).get("exchangeTimezoneName") or "UTC")
    except Exception:
        vtz = dt.timezone.utc
    today = now.astimezone(vtz).date()
    for i, ts in enumerate(res.get("timestamp") or []):
        d_loc = dt.datetime.fromtimestamp(ts, vtz).date()
        if d_loc > today:
            continue
        # today's bar only once its regular session has ended
        if d_loc == today and not (
                session_end and dt.datetime.fromtimestamp(session_end, vtz).date() == d_loc
                and ts <= session_end <= now.timestamp()):
            continue
        c = q["close"][i]
        if c is None or not (c == c) or c <= 0:
            continue
        h, l = q["high"][i], q["low"][i]
        d = d_loc.isoformat()
        out.append((d, float(c), float(h) if h else float(c), float(l) if l else float(c)))
    return out


def fred_bars(sid, rng):
    """FRED daily series as (date, close, high, low) with high = low = close. FRED stalls without an Accept header."""
    start = (dt.date.today() - dt.timedelta(days=366 * MAX_YEARS if rng == "15y" else 100)).isoformat()
    req = urllib.request.Request(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}",
                                 headers={"User-Agent": "curl/8.5.0", "Accept": "*/*"})
    last = None
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                t = r.read().decode()
            break
        except Exception as e:      # noqa
            last = e
            time.sleep(2.0)
    else:
        raise last
    out = []
    for ln in t.splitlines()[1:]:
        d, _, v = ln.partition(",")
        try:
            v = float(v)
        except ValueError:
            continue
        out.append((d, v, v, v))
    return out


# ---------------------------------------------------------------- FX on the 17:00 New York session
# Bug of 9 Dec 2026: the scanner kept Yahoo's FX daily bar under its London date. A completed Yahoo FX daily bar is a
# snapshot at 00:00 London (open == close), so the bar dated D holds the close of the session BEFORE D, and with the
# bar of the running day left out the file printed "EURUSD ... 1.0822 (2026-12-07)": the close of Fri 4 Dec plus the
# weekend gap, two sessions behind a spot near 1.087. The owner's convention is FX closes at 17:00 New York everywhere.
# Construction, the same as scripts/marketpack/marketpack.py (fx_ny_sessions, fx_london_shift, expected_session),
# copied here because this file runs as a standalone copy:
#   - the last 730 days: hourly bars cut at 17:00 New York (a bar belongs to the session ending at the next 17:00);
#   - before that (hourly bars do not go further back): the daily bar shifted, close of session D := open of the bar
#     after D, the last bar used for its open only. Both parts carry the New York session date, so no bar is a day off.
# The cache for these series is a new file, history/<label>.ny17.csv: it never holds a London-dated row, and the old
# <label>.csv is neither read nor written, so the first run after this change rebuilds each FX series by itself.
NY = ZoneInfo("America/New_York")
LDN = ZoneInfo("Europe/London")
FX_BASIS = "ny17"       # cache version key for FX series, part of the file name
FX_HOURLY_MIN = 60      # completed hourly sessions needed before the hourly part is trusted on a full build


def now_ts():
    return time.time()


def is_fx(syms):
    return all(sym.endswith("=X") for sym in syms.split("|"))


def _ny_cut(d):
    return dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY).timestamp()


def _partial_session(done, last_t):
    """A57-011: is the latest elapsed 17:00 New York session cut short? Its last hourly bar must start within 2 hours
    of the cut, or, for a pair whose quotes routinely stop earlier (onshore Asia), no more than 2 hours earlier than
    its usual stop over the previous 10 sessions."""
    gap = lambda d: _ny_cut(d) - last_t[d]
    prior = sorted(gap(d) for d in done[-11:-1])
    usual = prior[len(prior) // 2] if prior else 0
    return gap(done[-1]) > max(2 * 3600, usual + 2 * 3600)


def fx_open(d):
    """FX trades every weekday except 25 December and 1 January (22 Dec 2026, as marketpack.closed)."""
    return d.weekday() < 5 and (d.month, d.day) not in ((1, 1), (12, 25))


def weekdays_between(a, b):
    """Number of FX sessions after a, up to and including b (0 when b <= a)."""
    n, d = 0, a
    while d < b:
        d += dt.timedelta(days=1)
        n += fx_open(d)
    return n


def expected_fx_session(now):
    """The session an FX row should be showing: the latest one whose 17:00 New York has passed. An older bar is
    labelled 'stale by N d', never guessed away."""
    d = dt.datetime.fromtimestamp(now, NY).date()
    while not fx_open(d) or _ny_cut(d) > now:
        d -= dt.timedelta(days=1)
    return d


def stale_tag(date_iso, now):
    """', stale by N d' when the last completed 17:00 New York session in the data is older than the expected one."""
    last, exp = dt.date.fromisoformat(date_iso), expected_fx_session(now)
    return f", stale by {weekdays_between(last, exp)} d" if last < exp else ""


def yahoo_raw(sym, rng, interval):
    """Yahoo chart rows as (timestamp, open, high, low, close), nulls included."""
    path = f"/v8/finance/chart/{urllib.parse.quote(sym)}?range={rng}&interval={interval}&includePrePost=false"
    try:
        j = json.loads(get("https://query1.finance.yahoo.com" + path))
    except Exception:
        j = json.loads(get("https://query2.finance.yahoo.com" + path))
    res = j["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    return list(zip(res.get("timestamp") or [], q["open"], q["high"], q["low"], q["close"]))


def fx_ny_sessions(rows, now):
    """Hourly Yahoo FX rows -> [(session date, close, high, low)] of COMPLETED 17:00 New York sessions. A bar belongs
    to the session that ends at the next 17:00 New York; Sunday evening trading belongs to Monday. The session still
    trading (its 17:00 has not passed) is left out, and so are the thin quotes of 25 December and 1 January."""
    by, last_t = {}, {}
    for t, o, h, l, c in rows:
        if c is None or c != c or c <= 0:
            continue
        d = (dt.datetime.fromtimestamp(t, NY) + dt.timedelta(hours=7)).date()
        if d.weekday() == 5:
            continue
        if d.weekday() == 6:
            d += dt.timedelta(days=1)
        if not fx_open(d):
            continue
        h, l = (h if h else c), (l if l else c)
        b = by.get(d)
        by[d] = [c, h, l] if b is None else [c, max(b[1], h), min(b[2], l)]
        last_t[d] = max(last_t.get(d, t), t)
    done = [d for d in sorted(by) if _ny_cut(d) <= now]
    # A57-011 (as marketpack.fx_ny_sessions): a latest session whose last bar starts over 2 hours before the cut is partial.
    if done and _partial_session(done, last_t):
        done = done[:-1]
    return [(d.isoformat(), float(by[d][0]), float(by[d][1]), float(by[d][2])) for d in done]


def fx_london_shift(rows):
    """Daily Yahoo FX rows -> [(session date, close, high, low)]: a completed daily bar is a 00:00 London snapshot, so
    session D's close is the open of the bar after D. The last bar (the running day) gives its open only."""
    ok = [r for r in rows if r[1] and r[4] and r[1] == r[1] and r[4] == r[4] and r[1] > 0 and r[4] > 0]
    out = []
    for i in range(len(ok) - 1):
        d = dt.datetime.fromtimestamp(ok[i][0], LDN).date()
        if not fx_open(d):
            continue
        c = float(ok[i + 1][1])
        h, l = float(ok[i][2] or c), float(ok[i][3] or c)
        out.append((d.isoformat(), c, max(h, c), min(l, c)))
    return out


def fx_bars(sym, full, now):
    """One FX symbol on the 17:00 New York session -> (rows, basis). full: 15 years (shifted daily bars up to the first
    whole hourly session, hourly sessions after); otherwise a 3-month hourly top-up. basis 'fx60' when the newest rows
    come from hourly bars, 'fxday' when hourly bars are missing and every row is the shifted daily bar (those end one
    session earlier and print 'stale by 1 d'). The first hourly session of a pull is partial and is dropped.
    Offshore CNH can have no long daily series. In that case allow the hourly history on its own
    when it meets the scanner's 300-session inclusion threshold."""
    try:
        sess = fx_ny_sessions(yahoo_raw(sym, "730d" if full else "3mo", "60m"), now)[1:]
    except Exception:      # noqa
        sess = []
    if not full and len(sess) > 20:
        return sess, "fx60"
    time.sleep(0.7)
    try:
        day = fx_london_shift(yahoo_raw(sym, "15y" if full else "3mo", "1d"))
    except Exception:  # allow the shorter, same-symbol offshore history below
        if sym != "CNH=X" or not full or len(sess) < 300:
            raise
        day = []
    if full and sym == "CNH=X" and len(day) <= 200 and len(sess) >= 300:
        note(f"USDCNH: only the {len(sess)} offshore hourly sessions available")
        return sess, "fx60"
    if len(day) <= (200 if full else 20):
        return [], "fxday"
    if len(sess) < (FX_HOURLY_MIN if full else 20):
        return day, "fxday"
    return ([r for r in day if r[0] < sess[0][0]] if full else []) + sess, "fx60"


def cache_path(outdir, label):
    return os.path.join(outdir, "history", label.replace(" ", "_").replace("/", "_") + ".csv")


def read_cache(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return [(r["date"], float(r["close"]), float(r["high"]), float(r["low"])) for r in csv.DictReader(f)]


def write_cache(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "close", "high", "low"])
        for r in rows:
            w.writerow([r[0], f"{r[1]:.6f}", f"{r[2]:.6f}", f"{r[3]:.6f}"])


def merge(old, new):
    d = {r[0]: r for r in old}
    for r in new:
        d[r[0]] = r
    rows = sorted(d.values())
    cutoff = (dt.date.today() - dt.timedelta(days=366 * MAX_YEARS)).isoformat()
    rows = [r for r in rows if r[0] >= cutoff]
    # Only newly fetched, session-checked bars can supply today's value.
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    today_seen = any(r[0] == today for r in new)
    return [r for r in rows if r[0] < today or (r[0] == today and today_seen)]


def load_fx(outdir, label, syms, fetch, now, confirmed=None):
    """An FX series on the 17:00 New York session from its own cache file (history/<label>.ny17.csv). A missing or
    short file is built whole (15 years); otherwise the last 3 months of hourly sessions are merged in. Rows from
    the old London-dated cache (history/<label>.csv) are never read, so the two bases cannot meet in one series."""
    # Legacy USDCNH files have no provenance and can contain CNY. Leave them untouched.
    # Even a legacy caller passing an alternate symbol must never substitute onshore data.
    if label == "USDCNH":
        syms = "CNH=X"
        cache_key = f"{label}.{syms}.{FX_BASIS}"
    else:
        cache_key = f"{label}.{FX_BASIS}"
    path = cache_path(outdir, cache_key)
    rows = read_cache(path)
    if not fetch:
        return rows
    full = len(rows) < 500
    got, basis = [], ""
    for sym in syms.split("|"):
        try:
            got, basis = fx_bars(sym, full, now)
            if len(got) > (200 if full else 20):
                break
            got = []
        except Exception as e:      # noqa
            got = []
            note(f"{label}: {sym} {type(e).__name__}")
        time.sleep(0.7)
    if not got:
        note(f"{label}: no bars fetched, cache of {len(rows)} used")
    elif basis == "fxday":
        if not full:    # never overwrite hourly sessions already cached with the shifted daily bar
            got = [r for r in got if r[0] > rows[-1][0]]
        note(f"{label}: no hourly bars, shifted daily bars used (00:00 London snapshot, one session behind)")
    if got:
        rows = merge(rows, got)
        write_cache(path, rows)
        if (confirmed is not None and basis == "fx60" and rows and rows[-1][0] == got[-1][0]
                and rows[-1][0] <= expected_fx_session(now).isoformat()):
            confirmed.add(label)
    time.sleep(0.7)
    return rows


VENUE_DATES_MARK = "venue_dates_v1"  # A16 PY02: caches written before venue-dated bars are rebuilt once


def load_history(outdir, fetch=True):
    series = {}
    confirmed = set()
    mark = os.path.join(outdir, "history", VENUE_DATES_MARK)
    rebuild = fetch and not os.path.exists(mark)
    rebuild_failed = False
    now = now_ts()
    for label, syms, kind, group in ASSETS:
        if is_fx(syms):
            rows = load_fx(outdir, label, syms, fetch, now, confirmed)
            if len(rows) >= 300:
                series[label] = {"kind": kind, "group": group, "rows": rows, "fx": True,
                                 "attention_ok": label in confirmed}
            else:
                note(f"{label}: only {len(rows)} bars, skipped")
            continue
        path = cache_path(outdir, label)
        rows = [] if rebuild else read_cache(path)
        # Legacy multi-symbol caches have no record of which index supplied a
        # bar. Only a clean, primary-symbol capture proves the series identity.
        exact = "|" not in syms
        if fetch:
            rng = "15y" if len(rows) < 500 else "3mo"   # "max" serves sparse bars for some indices
            got = []
            for sym in syms.split("|"):
                try:
                    got = fred_bars(sym[5:], rng) if sym.startswith("FRED:") else yahoo_bars(sym, rng)
                    if len(got) > (200 if rng == "15y" else 20):
                        exact |= not rows and sym == syms.split("|")[0]
                        break
                except Exception as e:      # noqa
                    note(f"{label}: {sym} {type(e).__name__}")
                time.sleep(0.7)
            if got:
                rows = merge(rows, got)
                write_cache(path, rows)
            else:
                if rebuild:  # keep the old cache this run; the rebuild is tried again next run
                    rows, rebuild_failed = read_cache(path), True
                note(f"{label}: no bars fetched, cache of {len(rows)} used")
            time.sleep(0.7)
        if len(rows) >= 300:
            series[label] = {"kind": kind, "group": group, "rows": rows, "attention_ok": exact}
        else:
            note(f"{label}: only {len(rows)} bars, skipped")
    if rebuild and not rebuild_failed:
        os.makedirs(os.path.dirname(mark), exist_ok=True)
        open(mark, "w").close()
    for label, a, b, kind, group in SYNTH:
        if a in series and b in series:
            db = {r[0]: r[1] for r in series[b]["rows"]}
            rows = [(r[0], r[1] - db[r[0]]) for r in series[a]["rows"] if r[0] in db]
            rows = [(d, v, v, v) for d, v in rows]
            if len(rows) >= 300:
                series[label] = {"kind": kind, "group": group, "rows": rows, "signed": True}
    return series


# ---------------------------------------------------------------- indicators
def moves(kind, closes):
    """Session-to-session move: log return in % for prices, change in bp for yields."""
    if kind == "yld":
        return [None] + [(closes[i] - closes[i - 1]) * 100 for i in range(1, len(closes))]
    return [None] + [100 * math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]


def fwd(kind, closes, i, k):
    if i + k >= len(closes):
        return None
    if kind == "yld":
        return (closes[i + k] - closes[i]) * 100
    return 100 * math.log(closes[i + k] / closes[i])


def sd(xs):
    xs = [x for x in xs if x is not None]
    return statistics.pstdev(xs) if len(xs) > 2 else 0.0


def atr_series(rows, kind, n=20):
    out = [None] * len(rows)
    trs = []
    for i in range(1, len(rows)):
        _, c, h, l = rows[i]
        pc = rows[i - 1][1]
        tr = max(h - l, abs(h - pc), abs(l - pc), abs(c - pc))
        if kind == "yld":
            tr *= 100
        trs.append(tr)
        if len(trs) >= n:
            out[i] = sum(trs[-n:]) / n
    return out


def rsi_series(closes, n=14):
    out = [None] * len(closes)
    gains = losses = None
    for i in range(1, len(closes)):
        ch = closes[i] - closes[i - 1]
        g, l = max(ch, 0), max(-ch, 0)
        if i == n:
            gains = sum(max(closes[j] - closes[j - 1], 0) for j in range(1, n + 1)) / n
            losses = sum(max(closes[j - 1] - closes[j], 0) for j in range(1, n + 1)) / n
        elif i > n:
            gains = (gains * (n - 1) + g) / n
            losses = (losses * (n - 1) + l) / n
        if i >= n:
            out[i] = 50.0 if gains == losses == 0 else (100.0 if losses == 0 else 100 - 100 / (1 + gains / losses))
    return out


def conditions(label, s, readings=None):
    """Per session: dict of signal -> direction (+1 extreme on the upside, -1 downside, 0 none) and a reading."""
    rows, kind = s["rows"], s["kind"]
    closes = [r[1] for r in rows]
    n = len(closes)
    mv = moves(kind, closes)
    atr = atr_series(rows, kind)
    rsi = rsi_series(closes)
    sig = {k: [0] * n for k in ("BB_STREAK", "STRETCH", "RSI", "Z20")}
    read = {k: [""] * n for k in sig}
    if readings is not None:
        readings.update({k: [None] * n for k in sig})
        readings["RSI"] = rsi
    streak = 0
    # trailing sums for the 20-day mean and sd
    for i in range(20, n):
        win = closes[i - 19:i + 1]
        m = sum(win) / 20
        s20 = statistics.pstdev(win)
        c = closes[i]
        side = 1 if c > m + 2 * s20 else -1 if c < m - 2 * s20 else 0
        if side == 0:
            streak = 0
        elif streak * side > 0:
            streak += side
        else:
            streak = side
        if readings is not None:
            readings["BB_STREAK"][i] = streak
        if abs(streak) >= 4:
            sig["BB_STREAK"][i] = 1 if streak > 0 else -1
            read["BB_STREAK"][i] = f"{abs(streak)} closes {'above upper' if streak > 0 else 'below lower'} 20d 2-sigma band"
        if atr[i]:
            ext = (c - m) / atr[i] if kind != "yld" else (c - m) * 100 / atr[i]
            if readings is not None:
                readings["STRETCH"][i] = ext
            if abs(ext) >= 2.5:
                sig["STRETCH"][i] = 1 if ext > 0 else -1
                read["STRETCH"][i] = f"ext {ext:+.1f} ATR from the 20d mean"
        if rsi[i] is not None and (rsi[i] >= 75 or rsi[i] <= 25):
            sig["RSI"][i] = 1 if rsi[i] >= 75 else -1
            read["RSI"][i] = f"RSI14 {rsi[i]:.0f}"
        if i >= 20:
            r20 = fwd(kind, closes, i - 20, 20)
            hist = [fwd(kind, closes, j, 20) for j in range(max(20, i - 756), i - 20, 5)]
            sdev = sd(hist)
            if sdev > 0 and len(hist) > 60:
                z = r20 / sdev
                if readings is not None:
                    readings["Z20"][i] = z
                if abs(z) >= 2:
                    sig["Z20"][i] = 1 if z > 0 else -1
                    unit = "bp" if kind == "yld" else "%"
                    read["Z20"][i] = f"20d move {r20:+.1f}{unit} = {z:+.1f} sigma of its 3y 20d moves"
    return closes, mv, atr, sig, read


def events(flags):
    """Indices where a condition becomes true after COOLDOWN sessions without it, with its direction."""
    out = []
    last_true = -10 ** 9
    for i, d in enumerate(flags):
        if d:
            if i - last_true > COOLDOWN:
                out.append((i, d))
            last_true = i
    return out


def binom_p(hits, n, p0):
    """Two-sided normal approximation of a binomial test against p0."""
    if n == 0 or p0 <= 0 or p0 >= 1:
        return 1.0
    z = (hits - n * p0) / math.sqrt(n * p0 * (1 - p0))
    return 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))


def base_rate(kind, closes, atr, evs, direction, exclude_last=0, dates=None):
    """Reversion base rate after past events of one direction: for each horizon, hit = forward move against the
    extreme, median forward move (signed, in % or bp), n; baseline = share of all k-day moves against that direction."""
    res = {}
    n = len(closes)
    for k in HORIZONS:
        f = [fwd(kind, closes, i, k) for i, d in evs if d == direction and i < n - k - exclude_last]
        f = [x for x in f if x is not None]
        allf = [fwd(kind, closes, j, k) for j in range(0, n - k - exclude_last)]
        allf = [x for x in allf if x is not None]
        base = sum(1 for x in allf if x * direction < 0) / len(allf) if allf else 0.5
        hits = sum(1 for x in f if x * direction < 0)
        res[k] = {"n": len(f), "hit": hits / len(f) if f else None, "med": statistics.median(f) if f else None,
                  "base": base, "p": binom_p(hits, len(f), base) if f else 1.0,
                  "med_atr": None}
    # path risk for whoever fades the extreme: the worst move in the extreme's own direction inside 20 sessions
    k = HORIZONS[-1]
    idx = [i for i, d in evs if d == direction and i < n - k - exclude_last]
    adverse = []
    for i in idx:
        worst = 0.0
        for j in range(1, k + 1):
            m = fwd(kind, closes, i, j)
            if m is not None:
                worst = max(worst, m * direction)
        adverse.append(worst)
    adverse.sort()
    res["mae95"] = adverse[min(len(adverse) - 1, int(math.ceil(0.95 * len(adverse))) - 1)] if adverse else None
    res["mae50"] = statistics.median(adverse) if adverse else None
    res["last"] = [dates[i] for i in idx[-3:]] if dates else []
    return res


def verdict(br, k=20):
    r = br[k]
    if r["n"] < MIN_N:
        return "THIN"
    if r["hit"] is not None and r["p"] < 0.05 and (r["hit"] - r["base"]) * 100 >= PASS_EDGE:
        return "REVERTS"
    if r["hit"] is not None and r["p"] < 0.05 and (r["base"] - r["hit"]) * 100 >= PASS_EDGE:
        return "CONTINUES"
    return "NO EDGE"


def unit(kind):
    return "bp" if kind == "yld" else "%"


def fmt_br(br, kind):
    u = unit(kind)
    parts = []
    for k in HORIZONS:
        r = br[k]
        if r["hit"] is None:
            parts.append(f"{k}d n=0")
        else:
            parts.append(f"{k}d {r['hit'] * 100:.0f}% vs {r['base'] * 100:.0f}% (n={r['n']}, {round(r['hit'] * r['n'])} of {r['n']}, med {r['med']:+.1f}{u}, p={r['p']:.2f})")
    if br.get("mae95") is not None:
        parts.append(f"fade path 20d: adverse median {br['mae50']:.1f}{u}, 95th pct {br['mae95']:.1f}{u}")
    if br.get("last"):
        parts.append("last " + ", ".join(br["last"]))
    return " · ".join(parts)


# ---------------------------------------------------------------- cross-asset divergence
def pair_scan(series, samples=None):
    """For each pair: the gap between the legs' 20-session moves (each over its own 60-session sigma, leg b signed by
    the pair's normal relation). A gap of PAIR_Z or more while the 60-session correlation still has its normal sign is
    a divergence; the base rate is leg a's own record after past divergences of the same side."""
    out, tests = [], 0
    for a, b, sign in PAIRS:
        if a not in series or b not in series:
            continue
        sa, sb = series[a], series[b]
        db = {r[0]: r[1] for r in sb["rows"]}
        rows = [(r[0], r[1], db[r[0]]) for r in sa["rows"] if r[0] in db]
        if len(rows) < 400:
            continue
        dates = [r[0] for r in rows]
        ca, cb = [r[1] for r in rows], [r[2] for r in rows]
        ra, rb = moves(sa["kind"], ca), moves(sb["kind"], cb)
        n = len(rows)
        flags, gaps, corrs = [0] * n, [None] * n, [None] * n
        for i in range(80, n):
            xa, xb = ra[i - 59:i + 1], rb[i - 59:i + 1]
            ma, mb = sum(xa) / 60, sum(xb) / 60
            va = sum((x - ma) ** 2 for x in xa) / 60
            vb = sum((x - mb) ** 2 for x in xb) / 60
            if va <= 0 or vb <= 0:
                continue
            corr = sum((x - ma) * (y - mb) for x, y in zip(xa, xb)) / 60 / math.sqrt(va * vb)
            za = sum(ra[i - 19:i + 1]) / (math.sqrt(va) * math.sqrt(20))
            zb = sum(rb[i - 19:i + 1]) / (math.sqrt(vb) * math.sqrt(20))
            gap = za - sign * zb
            gaps[i], corrs[i] = gap, corr
            if abs(gap) >= PAIR_Z and corr * sign >= PAIR_CORR:
                flags[i] = 1 if gap > 0 else -1
        tests += 2 * len(HORIZONS)
        last = n - 1
        if flags[last]:
            d = flags[last]
            if samples is not None:
                samples[f"{a} vs {b}", "PAIR_DIV"] = dates, gaps
            br = base_rate(sa["kind"], ca, None, events(flags), d, dates=dates)
            out.append({"asset": f"{a} vs {b}", "group": "Pairs", "signal": "PAIR_DIV", "dir": d,
                        "read": (f"{a} is {'rich' if d > 0 else 'cheap'} to {b}: 20d gap {gaps[last]:+.1f} sigma, 60d corr {corrs[last]:+.2f} "
                                 f"(normal sign {'+' if sign > 0 else '-'}); base rate is {a}'s own move after past gaps"),
                        "date": dates[last], "close": ca[last], "br": br, "kind": sa["kind"], "verdict": verdict(br),
                        "evs": 0})
    return out, tests


# ---------------------------------------------------------------- seasonality
def seasonal(label, s, today, k=20):
    """The window from today's calendar date over the next k sessions in each past year; and the placebo rate."""
    rows, kind = s["rows"], s["kind"]
    closes = [r[1] for r in rows]
    dates = [dt.date.fromisoformat(r[0]) for r in rows]
    years = sorted({d.year for d in dates})
    idx_by_date = {}
    # first session index at or after each calendar date, per year
    def first_on_or_after(target):
        lo, hi = 0, len(dates)
        while lo < hi:
            mid = (lo + hi) // 2
            if dates[mid] < target:
                lo = mid + 1
            else:
                hi = mid
        return lo if lo < len(dates) else None

    def window_returns(month, day):
        out = []
        for y in years:
            try:
                start = dt.date(y, month, day)
            except ValueError:
                start = dt.date(y, month, 28)
            if start >= today - dt.timedelta(days=k * 2):
                continue
            i = first_on_or_after(start)
            if i is None or (dates[i] - start).days > 5 or i + k >= len(closes):
                continue
            r = fwd(kind, closes, i, k)
            if r is not None:
                out.append((y, r))
        return out

    this = window_returns(today.month, today.day)
    n = len(this)
    if n < SEAS_MIN_YEARS:
        return None
    ups = sum(1 for _, r in this if r > 0)
    downs = sum(1 for _, r in this if r < 0)
    hit = max(ups, downs) / n
    direction = 1 if ups >= downs else -1
    med = statistics.median(r for _, r in this)
    allf = [fwd(kind, closes, j, k) for j in range(0, len(closes) - k)]
    allf = [x for x in allf if x is not None]
    base_up = sum(1 for x in allf if x > 0) / len(allf) if allf else 0.5
    base_down = sum(x < 0 for x in allf) / len(allf) if allf else 0.5
    base = base_up if direction > 0 else base_down
    p = binom_p(max(ups, downs), n, base)
    # placebo: share of all start dates in the calendar year passing the same rule
    passed = total = 0
    for doy in range(1, 366, 3):
        d0 = dt.date(2001, 1, 1) + dt.timedelta(days=doy - 1)
        w = window_returns(d0.month, d0.day)
        if len(w) >= SEAS_MIN_YEARS:
            total += 1
            u = sum(1 for _, r in w if r > 0)
            down = sum(1 for _, r in w if r < 0)
            if max(u, down) / len(w) >= SEAS_HIT:
                passed += 1
    placebo = passed / total if total else None
    last5 = ", ".join(f"{y % 100:02d}:{r:+.1f}" for y, r in this[-5:])
    return {"n": n, "hit": hit, "dir": direction, "med": med, "base": base, "p": p, "placebo": placebo, "last5": last5,
            "years": f"{this[0][0]}-{this[-1][0]}"}


# ---------------------------------------------------------------- CFTC
def cftc_fetch_cached(outdir):
    """Both counts, keyed dataset:code:group. cftc_net.json holds futures and options ONLY: recount.py and pos_odds.py (News
    tools) take the first key that fits a code and group, so a futures-only key there would be counted in its place."""
    cache = {}
    for name in ("cftc_net.json", "cftc_net_fut.json"):
        path = os.path.join(outdir, "history", name)
        if os.path.exists(path):
            with open(path) as f:
                cache.update(json.load(f))
    return cache


def cftc_fetch(outdir):
    """Weekly net positions per contract and group, cached as JSON; one request per dataset (two with a refresh)."""
    cache = cftc_fetch_cached(outdir)
    for ds, main in [(TFF, TFF), (DIS, DIS)] + [(fut, m) for m, fut in FUT_ONLY.items()]:
        codes = sorted({c for _, d, c, _, _, _ in CFTC if d == main})
        groups = sorted({g for _, d, _, g, _, _ in CFTC if d == main})
        cols = ["cftc_contract_market_code", "report_date_as_yyyy_mm_dd", "open_interest_all"]
        for g in groups:
            cols += list(CFTC_COLS[g])
        have = [k for k in cache if k.startswith(ds + ":")]
        since = "2006-01-01"
        if have:
            last = max(max(v.keys()) for k, v in cache.items() if k.startswith(ds + ":") and v)
            since = (dt.date.fromisoformat(last) - dt.timedelta(days=21)).isoformat()
        # A contract added to CFTC after the cache was built has no history yet: fetch it from 2006 on its own.
        new_codes = [c for c in codes
                     if max([len(v) for k, v in cache.items() if k.startswith(f"{ds}:{c}:")] or [0]) < 52] if have else []
        batches = [(sorted(set(codes) - set(new_codes)), since)] + ([(new_codes, "2006-01-01")] if new_codes else [])
        data, failed = [], False
        for bcodes, bsince in batches:
            if not bcodes:
                continue
            where = "cftc_contract_market_code in(" + ",".join(f"'{c}'" for c in bcodes) + f") and report_date_as_yyyy_mm_dd>'{bsince}'"
            url = (f"https://publicreporting.cftc.gov/resource/{ds}.json?$select=" + ",".join(cols) +
                   "&$where=" + urllib.parse.quote(where) + "&$limit=50000")
            try:
                data += json.loads(get(url, timeout=120, tries=2))
            except Exception as e:      # noqa
                note(f"CFTC {ds}: {type(e).__name__}, cache used")
                failed = True
        if failed and not data:
            continue
        for r in data:
            code, d = r["cftc_contract_market_code"], r["report_date_as_yyyy_mm_dd"][:10]
            for g in groups:
                lc, sc = CFTC_COLS[g]
                if r.get(lc) is None or r.get(sc) is None:
                    continue
                key = f"{ds}:{code}:{g}"
                cache.setdefault(key, {})[d] = [float(r[lc]) - float(r[sc]), float(r.get("open_interest_all") or 0)]
    os.makedirs(os.path.join(outdir, "history"), exist_ok=True)
    fut = tuple(ds + ":" for ds in FUT_ONLY.values())
    for name, keep in (("cftc_net_fut.json", True), ("cftc_net.json", False)):
        with open(os.path.join(outdir, "history", name), "w") as f:
            json.dump({k: v for k, v in cache.items() if k.startswith(fut) == keep}, f)
    return cache


def pct_rank(xs, x):
    return sum(1 for v in xs if v <= x) / len(xs)


def us_federal_holidays(year):
    """US federal holidays observed in a year (the CFTC's release calendar shifts around them)."""
    D = dt.date
    def nth(month, wd, n):  # n-th weekday wd (Mon 0) of a month; n = -1 the last
        if n > 0:
            d = D(year, month, 1)
            return d + dt.timedelta(days=(wd - d.weekday()) % 7 + 7 * (n - 1))
        d = D(year, month + 1, 1) - dt.timedelta(days=1) if month < 12 else D(year, 12, 31)
        return d - dt.timedelta(days=(d.weekday() - wd) % 7)
    def obs(d):
        return d - dt.timedelta(days=1) if d.weekday() == 5 else d + dt.timedelta(days=1) if d.weekday() == 6 else d
    out = {obs(D(year, 1, 1)), nth(1, 0, 3), nth(2, 0, 3), nth(5, 0, -1), obs(D(year, 7, 4)), nth(9, 0, 1),
           nth(10, 0, 2), obs(D(year, 11, 11)), nth(11, 3, 4), obs(D(year, 12, 25))}
    if year >= 2021:
        out.add(obs(D(year, 6, 19)))
    out.add(obs(D(year + 1, 1, 1)))  # 1 Jan on a Saturday is observed on 31 Dec
    return out


CFTC_SEMIWEEKLY_FROM = "2026-12-14"
# Report dates whose release ran late beyond the holiday rule: US government shutdowns (Oct 2013, Dec 2018 to Jan 2019,
# Oct to Nov 2025) and the ION incident (Feb 2023). Windows are generous (each runs to the end of the catch-up as
# best known); an event inside one has no known publication date and gives no forward return (A16 PY01).
CFTC_DELAYED = [("2013-09-30", "2013-11-05"), ("2018-12-18", "2019-03-12"), ("2023-01-31", "2023-03-21"),
                ("2025-09-23", "2026-01-31")]


def cftc_release(report_date):
    """Publication date of the COT report for a position date: Tuesday -> Friday 15:30 New York until 8 Dec 2026,
    then Monday -> Wednesday and Wednesday -> Friday, the next business day for each federal holiday in between;
    None inside a known delay window."""
    d = dt.date.fromisoformat(report_date)
    if any(a <= report_date <= b for a, b in CFTC_DELAYED):
        return None
    if report_date >= CFTC_SEMIWEEKLY_FROM:
        # Twice weekly from 14 Dec 2026: Monday positions out Wednesday, Wednesday positions out Friday, 15:30 New
        # York; a federal holiday from the position date to the release day pushes it one business day each.
        due = d + dt.timedelta(days=2)
        hol = us_federal_holidays(d.year) | us_federal_holidays(due.year)
        rel = due
        for _ in range(sum(1 for k in range(1, 3) if d + dt.timedelta(days=k) in hol)):
            rel += dt.timedelta(days=1)
            while rel.weekday() >= 5 or rel in hol:
                rel += dt.timedelta(days=1)
        return {"2026-12-23": dt.date(2026, 12, 30)}.get(report_date, rel)  # CFTC moved Fri 25 Dec to Wed 30 Dec
    fri = d + dt.timedelta(days=(4 - d.weekday()) % 7)
    mon = fri - dt.timedelta(days=4)
    hol = us_federal_holidays(fri.year) | us_federal_holidays(mon.year)
    rel = fri
    for _ in range(sum(1 for k in range(5) if mon + dt.timedelta(days=k) in hol)):
        rel += dt.timedelta(days=1)
        while rel.weekday() >= 5 or rel in hol:
            rel += dt.timedelta(days=1)
    return rel


def cftc_weekly(d):
    """Report dates, one per Monday-Sunday week (the last; the newest report is always the last point)."""
    dates = []
    for k in sorted(d):
        # Twice-weekly COT from 14 Dec 2026 (Monday and Wednesday positions): one a week, so 156 points stay three years.
        if dates and dt.date.fromisoformat(dates[-1]).isocalendar()[:2] == dt.date.fromisoformat(k).isocalendar()[:2]:
            dates[-1] = k
        else:
            dates.append(k)
    return dates


def cftc_futures_only(d, asof):
    """Net and 3-year percentile of the futures-only count at the same report date, against its own history."""
    dates = [k for k in cftc_weekly(d or {}) if k <= asof]
    if not dates or dates[-1] != asof:
        return None
    net = [d[k][0] for k in dates]
    return {"net": net[-1], "pct": pct_rank(net[-157:], net[-1]) if len(net) > 156 else None}


def cftc_scan(cache, series, samples=None):
    out = []
    for label, ds, code, grp, px, sign in CFTC:
        d = cache.get(f"{ds}:{code}:{grp}")
        if not d:
            out.append({"label": label, "err": "no data"})
            continue
        dates = cftc_weekly(d)
        net = [d[k][0] for k in dates]
        # extremes through history on a rolling 3-year window (156 weekly reports), event = first week beyond the 5/95 pct
        flags = [0] * len(net)
        pcts = [None] * len(net)
        for i in range(156, len(net)):
            w = net[i - 156:i + 1]
            p = pct_rank(w, net[i])
            pcts[i] = p
            flags[i] = 1 if p >= 0.95 else -1 if p <= 0.05 else 0
        evs = []
        last_true = -10 ** 9
        for i, fl in enumerate(flags):
            if fl:
                if i - last_true > 8:
                    evs.append((i, fl))
                last_true = i
        if samples is not None and flags[-1]:
            # Prior Mondays disappear from the weekly chart once Wednesdays land.
            # Keep the original reports for same-weekday changes in the optional strip.
            samples[label, "CFTC"] = dates, net, d
        s = series.get(px)
        # This scanner can run as a standalone file. Match the tab's 4w
        # date without importing it or substituting a Wednesday for Monday.
        target = dt.date.fromisoformat(dates[-1]) - dt.timedelta(weeks=4)
        prior = target.isoformat()
        if dates[-1] < CFTC_SEMIWEEKLY_FROM:
            if len(dates) >= 5 and dt.date.fromisoformat(dates[-5]).isocalendar()[:2] == target.isocalendar()[:2]:
                prior = dates[-5]
        elif prior < CFTC_SEMIWEEKLY_FROM:
            prior = None
        change = net[-1] - d[prior][0] if prior in d and d[prior][0] is not None else None
        res = {"label": label, "px": px, "asof": dates[-1], "net": net[-1], "oi": d[dates[-1]][1], "pct": pcts[-1],
               "chg4": change, "chg4_from": prior if change is not None else None, "flag": flags[-1], "evs": 0,
               "fut": cftc_futures_only(cache.get(f"{FUT_ONLY.get(ds)}:{code}:{grp}"), dates[-1])}
        if s and pcts[-1] is not None:
            closes = [r[1] for r in s["rows"]]
            pdates = [r[0] for r in s["rows"]]
            def px_index(day):
                lo, hi = 0, len(pdates)
                while lo < hi:
                    mid = (lo + hi) // 2
                    if pdates[mid] < day:
                        lo = mid + 1
                    else:
                        hi = mid
                return lo if lo < len(pdates) else None
            br = {}
            for direction in (1, -1):
                # a crowded long (direction +1) in the contract means the crowd bets on px moving sign*direction
                bet = sign * direction
                f = {k: [] for k in HORIZONS}
                for i, fl in evs:
                    if fl != direction:
                        continue
                    # A14 PY03 / A16 PY01: a position is published two to three days later at 15:30 New York (a business
                    # day later per federal holiday that week; unknown inside a delay window), so its forward move
                    # starts at the first close after the publication day.
                    # A position from before the price history has no forward move here (px_index would pair it with the
                    # first close, years later).
                    rel = cftc_release(dates[i]) if dates[i] >= pdates[0] else None
                    if rel is None:
                        continue
                    j = px_index((rel + dt.timedelta(days=1)).isoformat())
                    if j is None:
                        continue
                    for k in HORIZONS:
                        r = fwd(s["kind"], closes, j, k)
                        if r is not None:
                            f[k].append(r)
                allf = {k: [x for x in (fwd(s["kind"], closes, j, k) for j in range(0, len(closes) - k)) if x is not None] for k in HORIZONS}
                br[direction] = {}
                for k in HORIZONS:
                    base = sum(1 for x in allf[k] if x * bet < 0) / len(allf[k]) if allf[k] else 0.5
                    hits = sum(1 for x in f[k] if x * bet < 0)
                    br[direction][k] = {"n": len(f[k]), "hit": hits / len(f[k]) if f[k] else None,
                                        "med": statistics.median(f[k]) if f[k] else None, "base": base,
                                        "p": binom_p(hits, len(f[k]), base) if f[k] else 1.0}
            res["br"] = br
            res["evs"] = len(evs)
            res["kind"] = s["kind"]
        out.append(res)
    return out


# ---------------------------------------------------------------- output
def fmt_num(x):
    return f"{x:,.0f}"


def fmt_level(x):
    a = abs(x)
    return f"{x:,.0f}" if a >= 1000 else f"{x:,.1f}" if a >= 100 else f"{x:,.2f}" if a >= 10 else f"{x:,.4f}"


def crowd_state(flag, net):
    """The side of a CFTC extreme. The high end of a series that is always net short is its least short, never a crowded long."""
    if not flag:
        return "-"
    if flag > 0:
        return "CROWDED LONG" if net > 0 else "LEAST SHORT"
    return "CROWDED SHORT" if net < 0 else "LEAST LONG"


def build(outdir, fetch, attention_out=None):
    now = dt.datetime.fromtimestamp(now_ts(), SGT)
    today = now.date()
    series = load_history(outdir, fetch)
    fx_labels = {label for label, s in series.items() if s.get("fx")}
    flags, tests = [], 0
    samples = {} if attention_out else None
    for label, s in series.items():
        readings = {} if attention_out else None
        closes, mv, atr, sig, read = conditions(label, s, readings)
        last = len(closes) - 1
        for name in ("BB_STREAK", "STRETCH", "RSI", "Z20"):
            evs = events(sig[name])
            tests += 2 * len(HORIZONS)
            d = sig[name][last]
            if d:
                if samples is not None:
                    samples[label, name] = [r[0] for r in s["rows"]], readings[name]
                # the current event itself is excluded from its own base rate (no forward data anyway)
                br = base_rate(s["kind"], closes, atr, evs, d, dates=[r[0] for r in s["rows"]])
                flags.append({"asset": label, "group": s["group"], "signal": name, "dir": d, "read": read[name][last],
                              "date": s["rows"][last][0], "close": closes[last], "br": br, "kind": s["kind"],
                              "verdict": verdict(br), "evs": sum(1 for _, x in evs if x == d)})
    pair_flags, pair_tests = pair_scan(series, samples)
    flags += pair_flags
    tests += pair_tests
    seas = []
    for label, s in series.items():
        r = seasonal(label, s, today)
        if r and r["hit"] >= SEAS_HIT:
            seas.append(dict(r, asset=label, group=s["group"], kind=s["kind"]))
    cftc = cftc_scan(cftc_fetch(outdir) if fetch else cftc_fetch_cached(outdir), series, samples)

    order = {"REVERTS": 0, "CONTINUES": 1, "NO EDGE": 2, "THIN": 3}
    flags.sort(key=lambda f: (order[f["verdict"]], f["br"][20]["p"]))
    seas.sort(key=lambda r: r["p"])

    L = []
    L.append(f"EXTREMES AND SEASONALITY SCANNER — built {now:%a %d %b %Y %H:%M} SGT · {len(series)} series · "
             f"{len(flags)} extreme flags · {len(seas)} seasonal windows · {sum(1 for c in cftc if c.get('flag'))} positioning extremes")
    L.append("Sources: Yahoo Finance daily bars (delayed, up to 16 years, cached); CFTC Traders in Financial Futures and "
             "Disaggregated reports (public API; Tuesday as-of released Friday until 8 Dec 2026, then twice weekly: Monday as-of out Wednesday, Wednesday as-of out Friday; one report per week used). Script: scripts/scanner/scanner.py in the Macro Desk repo.")
    L.append("")
    L.append("HOW TO USE (Macro Takeaways; data from a pre-run script; read under the scanner rule)")
    L.append("1. Nothing in this file is a trade on its own. A flag is a CONDITIONAL candidate: it becomes a lean only when the run also has a "
             "catalyst or mechanism for the turn (an event inside the horizon, a positioning extreme the other way, a policy line, a level where "
             "a small opposite surprise flips the flow). A flag without a catalyst is printed and left alone.")
    L.append("2. Read the base rate before the flag. 'REVERTS' means this series' own history shows the move fading over the next 20 sessions "
             "more often than its unconditional rate, by 10 points or more, with p < 0.05 on at least 20 past events. 'NO EDGE' means the extreme "
             "did not predict a turn here; 'CONTINUES' means it predicted follow-through; 'THIN' means fewer than 20 past events. A REVERTS base rate "
             "is a prior for p on a card, not the card's p: it is overlapping, in-sample, and one of many tests (section D).")
    L.append("3. Seasonal windows are weaker evidence than extremes: compare each window's hit rate with its placebo rate (the share of all start "
             "dates in that series that would pass the same 70% rule by chance). A window whose hit rate barely clears the placebo rate is noise.")
    L.append("4. Positioning extremes here are the CFTC read at the newest as-of date (Monday or Wednesday since 14 Dec 2026); R02 (database extremes) still decides HARD POSITIONING "
             "and R09's crowd field. Use this section for the base rate of what the price did after the same extreme before.")
    L.append("5. A card that uses a flag prints one SCANNER line after the TREND line: \"SCANNER: <asset> <signal> <reading>; base rate 20d "
             "<hit>% vs <base>% (n=<n>), <verdict>; catalyst: <what>\". The weekly review reads flags_history.csv beside the cards.")
    L.append("")
    L.append("## A. TODAY'S EXTREMES (one line per asset and signal; direction = side of the extreme; base rate = how often the move reverted "
             "over 5 / 10 / 20 sessions after the same extreme in this series, against the unconditional rate; med = median forward move, signed)")
    L.append("Columns: asset | signal | reading | last close (bar date; FX: the 17:00 New York close and its New York session date, "
             "'stale by N d' when that session is older than the latest completed one) | 5d / 10d / 20d reversion rate vs baseline (n, median move, p) | verdict")
    if not flags:
        L.append("none today")
    for f in flags:
        side = "UP extreme" if f["dir"] > 0 else "DOWN extreme"
        if f["signal"] == "PAIR_DIV":
            side = "leg a rich" if f["dir"] > 0 else "leg a cheap"
        stale = stale_tag(f["date"], now.timestamp()) if fx_labels & set(f["asset"].split(" vs ")) else ""
        L.append(f"{f['asset']} | {f['signal']} {side} | {f['read']} | {fmt_level(f['close'])} ({f['date']}{stale}) | {fmt_br(f['br'], f['kind'])} | {f['verdict']}")
    L.append("")
    L.append("## B. SEASONAL WINDOWS OPENING NOW (the next 20 sessions from today's calendar date in each past year; only windows with a hit rate "
             "of 70% or more over 10+ years are listed; placebo = share of all start dates in this series passing the same rule)")
    L.append("Columns: asset | direction | years n | hit rate vs unconditional | median 20d move | p | placebo rate | last five years")
    if not seas:
        L.append("none today")
    for r in seas:
        d = "UP" if r["dir"] > 0 else "DOWN"
        pl = f"{r['placebo'] * 100:.0f}%" if r["placebo"] is not None else "n/a"
        strength = "CLEARS PLACEBO" if r["placebo"] is not None and r["hit"] - r["placebo"] >= 0.25 and r["p"] < 0.05 else "WEAK"
        L.append(f"{r['asset']} | {d} | {r['n']} ({r['years']}) | {r['hit'] * 100:.0f}% vs {r['base'] * 100:.0f}% | {r['med']:+.1f}{unit(r['kind'])} | "
                 f"p={r['p']:.2f} | placebo {pl} | {r['last5']} | {strength}")
    L.append("")
    L.append("## C. POSITIONING (CFTC net positions, futures and options together, options by their delta; 3-year percentile; extreme = at or beyond the 5th / 95th percentile; base rate = how often the "
             "price moved AGAINST the extreme over 5 / 10 / 20 sessions after past extremes at the same end, vs the unconditional rate; "
             "LEAST SHORT / LEAST LONG = at the extreme of the range but still net short / net long: the side is trimmed, not crowded)")
    L.append("Columns: contract (group) | as-of | net contracts | 4-week change | 3y pct | state | base rate after the same extreme | verdict | futures only, for comparison: net (3y pct against its own history); SIDES DIFFER = long on one count, short on the other")
    for c in cftc:
        if c.get("err"):
            L.append(f"{c['label']} | {c['err']}")
            continue
        state = crowd_state(c["flag"], c["net"])
        brs = ""
        v = ""
        if c.get("br") and c["flag"]:
            br = c["br"][c["flag"]]
            brs = fmt_br(br, c["kind"])
            v = verdict(br)
        elif c.get("br"):
            # show the nearer extreme's record for context when within 10 points of one
            near = 1 if c["pct"] >= 0.85 else -1 if c["pct"] <= 0.15 else 0
            if near:
                br = c["br"][near]
                brs = ("record after past extremes at the " + ("high" if near > 0 else "low") + " end: " + fmt_br(br, c["kind"]))
                v = verdict(br)
        chg = f"{c['chg4']:+,.0f} vs {c['chg4_from']}" if c["chg4"] is not None else "n/a"
        pct_text = f"{c['pct'] * 100:.0f}" if c['pct'] is not None else "n/a"
        fut = c["fut"]
        beside = "n/a" if not fut else (f"{fmt_num(fut['net'])} (" + (f"{fut['pct'] * 100:.0f}" if fut["pct"] is not None else "n/a") + ")"
                                        + (" SIDES DIFFER" if fut["net"] * c["net"] < 0 else ""))
        L.append(f"{c['label']} | {c['asof']} | {fmt_num(c['net'])} | {chg} | {pct_text} | {state} | {brs or '-'} | {v or '-'} | {beside}")
    L.append("")
    exp_fp = 0.05 * tests
    L.append("## D. METHOD AND HONESTY")
    L.append(f"- Tests run this morning: {len(series)} series x 4 signals x 2 sides x 3 horizons, plus {len(PAIRS)} pairs x 2 sides x 3 horizons = {tests} base rates, plus {len(cftc)} positioning series "
             f"and {len(series)} seasonal windows. At p < 0.05 about {exp_fp:.0f} of the {tests} base rates pass by chance alone, so a REVERTS verdict on one flag "
             f"is weak evidence; a REVERTS verdict that repeats across horizons, across related series, and agrees with a positioning extreme is stronger.")
    L.append(f"- Events: a condition counts once when it first turns true after {COOLDOWN} sessions without it; forward moves overlap across events and "
             f"are in-sample (the whole cached history, up to {MAX_YEARS} years). Baseline = the share of all k-session moves in this series that go "
             f"against the extreme's side, so drift (equities up, some Asian currencies one way) is already in the comparison.")
    L.append("- Signals: BB_STREAK = 4 or more consecutive closes outside the 20-session 2-sigma band; STRETCH = close 2.5 ATR(20) or more from the "
             "20-session mean; RSI = RSI(14) at 75 or above, 25 or below; Z20 = the 20-session move at 2 sigma or more of the series' own 20-session "
             "moves over the prior 3 years. Yields are in bp, everything else in log %.")
    L.append(f"- PAIR_DIV = the gap between two legs' 20-session moves (each over its own 60-session sigma, leg b signed by the pair's normal "
             f"relation) at {PAIR_Z} or more while their 60-session correlation still has its normal sign by {PAIR_CORR} or more; the base rate is leg a's own "
             "record after past gaps of the same side, so it says whether leg a came back, not which leg closes the gap. Asian index legs close "
             "before the US leg, which a 20-session window mostly absorbs. Thresholds are fixed in the script, never set from today's reading.")
    L.append("- Fade path: for the same past events, the worst move in the extreme's own direction inside the next 20 sessions (median and 95th "
             "percentile). It is what a fade had to sit through, a guide to stop width, not a stop. 'last' = the three most recent past events.")
    L.append("- Seasonality uses calendar start dates, 20 sessions forward, one observation per year; it says nothing about why, and the placebo rate "
             "shows how often such a window appears by chance in the same series.")
    L.append("- FX (every '=X' series; DXY is an index and keeps its own bar): sessions close at 17:00 New York. The last 730 days are hourly bars "
             "cut at 17:00 New York; older history is Yahoo's daily bar moved to the session it closes (a 00:00 London snapshot, about two hours "
             "after the cut, and after the weekend for a Friday). Dates are New York session dates throughout.")
    L.append("- Not covered: intraday extremes, option skew, single stocks, anything needing a paid source. Positioning here is "
             "US futures and the options on them; the database's 83 positioning series stay under R02.")
    if NOTES:
        L.append("- Build notes: " + "; ".join(NOTES[:12]))
    L.append("")
    L.append(f"Footer line for the digest: \"Scanner: {now:%d %b %H:%M} SGT · {len(flags)} flags ({sum(1 for f in flags if f['verdict'] == 'REVERTS')} REVERTS) · "
             f"{len(seas)} seasonal · {sum(1 for c in cftc if c.get('flag'))} positioning extremes\"")
    text = "\n".join(L) + "\n"
    with open(os.path.join(outdir, "extremes_latest.md"), "w", encoding="utf-8") as f:
        f.write(text)
    # flags history
    hp = os.path.join(outdir, "flags_history.csv")
    head = ["sgt_date", "asset", "signal", "dir", "reading", "bar_date", "close", "n20", "hit20", "base20", "med20", "p20", "verdict"]
    kept = []
    if os.path.exists(hp):
        with open(hp, newline="", encoding="utf-8") as f:
            kept = [r for r in list(csv.reader(f))[1:] if r and r[0] != today.isoformat()]     # a rebuild replaces today's rows
    with open(hp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(kept)
        for x in flags:
            r = x["br"][20]
            w.writerow([today.isoformat(), x["asset"], x["signal"], x["dir"], x["read"], x["date"], f"{x['close']:.6g}", r["n"],
                        f"{r['hit']:.3f}" if r["hit"] is not None else "", f"{r['base']:.3f}", f"{r['med']:.3f}" if r["med"] is not None else "",
                        f"{r['p']:.3f}", x["verdict"]])
        for r in seas:
            w.writerow([today.isoformat(), r["asset"], "SEASONAL", r["dir"], f"{r['n']}y hit {r['hit']:.2f} placebo {r['placebo']}", "", "",
                        r["n"], f"{r['hit']:.3f}", f"{r['base']:.3f}", f"{r['med']:.3f}", f"{r['p']:.3f}", ""])
        for c in cftc:
            if c.get("flag"):
                br = c["br"][c["flag"]][20] if c.get("br") else {}
                w.writerow([today.isoformat(), c["px"], "CFTC " + c["label"], c["flag"], f"pct {c['pct']:.2f} net {c['net']:.0f}", c["asof"], "",
                            br.get("n", ""), f"{br['hit']:.3f}" if br.get("hit") is not None else "", f"{br.get('base', 0):.3f}",
                            f"{br['med']:.3f}" if br.get("med") is not None else "", f"{br.get('p', 1):.3f}", verdict(c["br"][c["flag"]]) if c.get("br") else ""])
    if attention_out:
        # The default standalone -I copy keeps no package dependency.
        if not __package__:
            from pathlib import Path
            sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from attention.feeds import extremes
        from attention.score import write_report
        public_flags = [f for f in flags if all(series[leg].get("attention_ok", True)
                                               for leg in f["asset"].split(" vs "))]
        write_report(attention_out, extremes(public_flags, cftc, samples, now))
    print(f"ok: {os.path.join(outdir, 'extremes_latest.md')} {len(text.encode())} bytes · {len(series)} series · {len(flags)} flags · "
          f"{len(seas)} seasonal · {sum(1 for c in cftc if c.get('flag'))} positioning extremes")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--attention-out", metavar="FILE", help="Optional public comparison JSON (repository copy)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    return build(a.out.rstrip("/"), not a.no_fetch, a.attention_out)


if __name__ == "__main__":
    sys.exit(main())
