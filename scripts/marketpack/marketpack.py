#!/usr/bin/env python3
"""Daily MARKET PACK for the Macro Takeaways digest (stdlib only, public sources, no keys).

Sections
  A  PRICE ACTION   Yahoo Finance daily bars for ~55 book assets: moves in sigma, trend vs moving
                    averages, extension in ATR, 10-day z, run, realised-vol ratio, breakouts.
  B  PARTICIPATION  Yahoo futures quotes (the most-held contract per root): volume vs 20-day average,
                    open interest and its day-on-day change, and the price/OI read.
  C  POSITIONING    the SQL the digest runs itself (build-up over the msd positioning series).
  D  FX OPTIONS     DTCC swap data repository (US-reported trades, UTC days; the day that is ending is
                    read from the intraday files): option notional by pair vs its 20-day average,
                    base-call share, NDF volume, large strikes expiring soon, and implied vol by tenor
                    with a risk-reversal proxy, backed out of the reported premiums.
  E  HEADLINES      wire and newspaper RSS headlines from the last 24 hours, plus the Fed's own feeds.
  F  SHORTS JP/AU   QuiVad republication of JFSA (fund-level) and ASIC (aggregate) disclosed short positions.
  G  FUNDAMENTALS   the weekly fundamentals pack (scripts/fundpack/fundpack.py), copied in when built within 9 days.
  H  CREDIT/CYCLE   FRED HY OAS, VIX z, Fed target and futures (R22).
  I  DOLLAR DRIVERS 2y differentials vs EUR/JPY, USD beta on equity down days, Asia FX vs SOX, CFTC and DTCC USD positioning.
  J  ASIA RATES     Asia govvies (MOF, BOK ECOS, ChinaMoney, Trading Economics) and swaps (DTCC rates prints) with
                    1d/3d/1w bp changes, curves, swap-gov spreads, a UST beta split of the 10Y moves (J4), and an Asia rates commentary list (asia_rates_history.csv).

Usage: python3 -I marketpack.py --out /mnt/project-files/marketpack/ [--sql posbuild.sql]
Writes market_pack_latest.md plus small history files (oi_history.csv, dtcc_daily.csv,
dtcc_strikes.csv, dtcc_iv_obs.csv, shorts_history.csv) in --out. A failed source prints a line. Zero section A coverage stops the build before publication.
"""
import argparse, bisect, concurrent.futures, csv, datetime as dt, email.utils, gzip, html, io, json, math, os, re, sys
import time, urllib.error, urllib.parse, urllib.request, http.cookiejar, zipfile
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

SGT = dt.timezone(dt.timedelta(hours=8))
UA = {"User-Agent": "Mozilla/5.0"}  # Yahoo answers 429 to fuller browser strings and to curl/python defaults
NOW = dt.datetime.now(dt.timezone.utc)
SPOT = {}  # label -> last, filled by section A, used by section D for strike distance
RVOL = {}  # label -> 20-day realised vol, annualised %, filled by section A, used by section D beside implied vol

# ---------------------------------------------------------------- http
_cj = http.cookiejar.CookieJar()
_opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_cj))


def get(url, timeout=30, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with _opener.open(req, timeout=timeout) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                return data
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2.0 * (i + 1))
    raise last


# ---------------------------------------------------------------- A. price action
ASSETS = [
    # label, yahoo symbol, kind (px = price, yld = yield in %, changes in bp)
    ("DXY", "DX-Y.NYB", "px"), ("EURUSD", "EURUSD=X", "px"), ("USDJPY", "JPY=X", "px"),
    ("GBPUSD", "GBPUSD=X", "px"), ("AUDUSD", "AUDUSD=X", "px"), ("NZDUSD", "NZDUSD=X", "px"),
    ("USDCAD", "CAD=X", "px"), ("USDCHF", "CHF=X", "px"), ("EURJPY", "EURJPY=X", "px"),
    ("AUDJPY", "AUDJPY=X", "px"), ("USDCNH", "CNH=X|CNY=X", "px"), ("USDKRW", "KRW=X", "px"),
    ("USDTWD", "TWD=X", "px"), ("USDINR", "INR=X", "px"), ("USDSGD", "SGD=X", "px"),
    ("USDIDR", "IDR=X", "px"), ("USDPHP", "PHP=X", "px"), ("USDTHB", "THB=X", "px"),
    ("USDMYR", "MYR=X", "px"),
    ("USDBRL", "BRL=X", "px"), ("USDMXN", "MXN=X", "px"), ("USDZAR", "ZAR=X", "px"),  # LatAm/SA, 29 Nov 2026 (R50)
    ("UST5Y", "^FVX", "yld"), ("UST10Y", "^TNX", "yld"), ("UST30Y", "^TYX", "yld"),
    ("UST2 fut", "ZT=F", "px"), ("UST10 fut", "ZN=F", "px"),
    ("Brent", "BZ=F", "px"), ("WTI", "CL=F", "px"), ("HenryHub", "NG=F", "px"), ("TTF", "TTF=F", "px"),
    ("HeatOil", "HO=F", "px"), ("Gold", "GC=F", "px"), ("Silver", "SI=F", "px"), ("Copper", "HG=F", "px"),
    ("SPX", "^GSPC", "px"), ("NDX", "^NDX", "px"), ("RUT", "^RUT", "px"), ("SOX", "^SOX", "px"),
    ("SX5E", "^STOXX50E", "px"), ("DAX", "^GDAXI", "px"), ("N225", "^N225", "px"), ("KOSPI", "^KS11", "px"),
    ("TAIEX", "^TWII", "px"), ("HSI", "^HSI", "px"), ("HSCEI", "^HSCE", "px"), ("CSI300", "000300.SS|000001.SS", "px"),
    ("NIFTY", "^NSEI", "px"), ("ASX200", "^AXJO", "px"), ("STI", "^STI", "px"),
    ("IBOV", "^BVSP", "px"), ("MEXBOL", "^MXX", "px"), ("JSE ALSI", "^J203.JO", "px"),  # R50
    ("VIX", "^VIX", "px"), ("VIX3M", "^VIX3M", "px"), ("VXN", "^VXN", "px"), ("MOVE", "^MOVE", "px"),
    ("OVX", "^OVX", "px"), ("GVZ", "^GVZ", "px"), ("BTC", "BTC-USD", "px"),
]


def yahoo_chart(sym, rng="1y", interval="1d", raw=False):
    """-> (meta, rows). raw=True keeps rows whose close is null (close None) so a caller can see a gap."""
    path = (f"/v8/finance/chart/{urllib.parse.quote(sym)}?range={rng}&interval={interval}&includePrePost=false")
    try:
        j = json.loads(get("https://query1.finance.yahoo.com" + path))
    except Exception:  # noqa: BLE001
        j = json.loads(get("https://query2.finance.yahoo.com" + path))
    res = j["chart"]["result"][0]
    meta = res["meta"]
    q = res["indicators"]["quote"][0]
    rows = []
    for t, o, h, l, c, v in zip(res.get("timestamp", []), q["open"], q["high"], q["low"], q["close"], q["volume"]):
        if c is None:
            if raw:
                rows.append((t, o, h, l, None, v or 0))
            continue
        rows.append((t, o if o is not None else c, h if h is not None else c, l if l is not None else c, c, v or 0))
    return meta, rows


def _sd(xs):
    if len(xs) < 3:
        return float("nan")
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def price_stats(kind, rows, last_px):
    closes = [r[4] for r in rows]
    if last_px is not None and closes:
        closes[-1] = last_px  # live quote replaces the forming bar's close
    n = len(closes)
    if n < 30:
        return None
    if kind == "yld":
        ch = [(closes[i] - closes[i - 1]) * 100 for i in range(1, n)]  # bp
        def move(k):
            return (closes[-1] - closes[-1 - k]) * 100 if n > k else float("nan")
    else:
        ch = [math.log(closes[i] / closes[i - 1]) for i in range(1, n) if closes[i - 1] > 0 and closes[i] > 0]
        def move(k):
            return (closes[-1] / closes[-1 - k] - 1) * 100 if n > k else float("nan")
    # drop unchanged requotes (holidays) from the sigma estimate
    ch_nz = [x for x in ch if x != 0]
    sig = _sd(ch_nz[-60:])
    sig_pct = sig * 100 if kind == "px" else sig  # daily sigma in % (px) or bp (yld)
    def zs(k):
        mv = move(k)
        return mv / (sig_pct * math.sqrt(k)) if sig_pct and sig_pct == sig_pct and sig_pct > 0 else float("nan")
    ma = lambda k: sum(closes[-k:]) / k if n >= k else float("nan")
    ma20, ma50, ma200 = ma(20), ma(50), ma(200)
    ma50_prev = sum(closes[-60:-10]) / 50 if n >= 60 else float("nan")
    trs = []
    for i in range(max(1, n - 20), n):
        h, l, pc = rows[i][2], rows[i][3], closes[i - 1]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    atr = sum(trs) / len(trs) if trs else float("nan")
    # some Yahoo series carry flat or missing highs/lows; never let ATR fall below the close-to-close spread
    cc = [abs(closes[i] - closes[i - 1]) for i in range(max(1, n - 20), n)]
    if cc and atr == atr:
        atr = max(atr, sum(cc) / len(cc))
    ext = (closes[-1] - ma20) / atr if atr and atr == atr and atr > 0 else float("nan")
    # 10-day return z against the last 250 sessions' 10-day returns
    if kind == "yld":
        r10 = [closes[i] - closes[i - 10] for i in range(10, n)]
    else:
        r10 = [math.log(closes[i] / closes[i - 10]) for i in range(10, n) if closes[i - 10] > 0]
    z10 = (r10[-1] / _sd(r10[-250:])) if len(r10) > 30 and _sd(r10[-250:]) > 0 else float("nan")
    last10 = [closes[i] - closes[i - 1] for i in range(n - 10, n)]
    up, dn = sum(1 for x in last10 if x > 0), sum(1 for x in last10 if x < 0)
    run = up if up >= dn else -dn
    rv10, rv60 = _sd(ch_nz[-10:]), _sd(ch_nz[-60:])
    rvr = rv10 / rv60 if rv60 and rv60 == rv60 and rv60 > 0 else float("nan")
    rv20 = _sd(ch_nz[-20:]) * math.sqrt(252) * 100 if kind == "px" else float("nan")  # annualised %
    prior = closes[:-1]
    hi = lambda k: max(r[2] for r in rows[-1 - k:-1]) if n > k else float("nan")
    lo = lambda k: min(r[3] for r in rows[-1 - k:-1]) if n > k else float("nan")
    flags = []
    for k, name in ((250, "52w"), (60, "60d"), (20, "20d")):
        if n > k and closes[-1] > hi(k):
            flags.append(f"{name} HIGH"); break
    for k, name in ((250, "52w"), (60, "60d"), (20, "20d")):
        if n > k and closes[-1] < lo(k):
            flags.append(f"{name} LOW"); break
    if (ext == ext and abs(ext) >= 1.5) or (z10 == z10 and abs(z10) >= 1.5) or abs(run) >= 8:
        flags.append("BUILD-UP " + ("up" if (ext if ext == ext else z10) > 0 else "down"))
    if rvr == rvr and rvr >= 1.5:
        flags.append("VOL WAKING")
    if rvr == rvr and rvr <= 0.6:
        flags.append("VOL ASLEEP")
    trend = "n/a"
    if ma50 == ma50 and ma200 == ma200:
        a50, a200 = closes[-1] > ma50, closes[-1] > ma200
        slope = "rising" if ma50 > ma50_prev else "falling"
        trend = ("above" if a50 else "below") + " 50/" + ("above" if a200 else "below") + f" 200, 50d {slope}"
    elif ma50 == ma50:
        trend = ("above" if closes[-1] > ma50 else "below") + " 50"
    return dict(last=closes[-1], d1=move(1), w1=move(5), m1=move(21), z1=zs(1), z5=zs(5), z21=zs(21),
                ext=ext, z10=z10, run=run, rvr=rvr, rv20=rv20, trend=trend, flags=flags, sig=sig_pct)


def fmt(x, d=2, sign=True):
    if x is None or x != x:
        return "n/a"
    return (f"{x:+.{d}f}" if sign else f"{x:.{d}f}")


def fmt_level(x):
    if x is None or x != x:
        return "n/a"
    a = abs(x)
    d = 6 if a < 0.1 else 4 if a < 5 else 3 if a < 50 else 2 if a < 1000 else 1 if a < 20000 else 0
    return f"{x:,.{d}f}"


# ---- section A session construction (9 Dec 2026 audit: fixes 1-5; tests in test_marketpack_sessions.py)
NY = ZoneInfo("America/New_York")
A_FUT = {"UST2 fut": "ZT", "UST10 fut": "ZN", "Brent": "BZ", "WTI": "CL", "HenryHub": "NG", "HeatOil": "HO",
         "Gold": "GC", "Silver": "SI", "Copper": "HG"}  # section A label -> futures root (contract picked as in B)
A_FUT_EXTRA = {"HO": ("NYM", "FGHJKMNQUVXZ")}  # roots in A that section B does not carry
FXNY = {}       # label -> {NY session date: 17:00 New York close}, filled by section A, read by section I
A_CHECK = []    # (label, kind, symbol, basis, last date, previous date, 1d) for the self-check
FILLED = set()  # (label, date) of closes Yahoo's daily file left blank and fill_gaps found elsewhere
FUT_Q = {}      # futures quotes fetched once (sections A and B share them)
FUT_STORED = set()  # roots whose contract came from the stored open interest because Yahoo gave no usable quote
OI_HISTORY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "oi_history.csv")  # section B's file, beside the live copy
SELF_TOL = {"px": 0.03, "yld": 0.3}  # self-check tolerance: % points for prices, bp for yields

# Exchange holidays (22 Dec 2026): without them a closed market read as late data, and from 26 to 28 December every
# futures contract would have been refused. Weekday closures as YYMMDD, November 2026 to December 2027, from each
# exchange's own notice; US also covers CME futures, the ICE dollar index and Cboe, UST is SIFMA's list, EU is Euronext
# and TARGET. A date here only explains a missing bar: outside the US a bar printed on one is used (India's Diwali
# evening session). After HOLS_END plain weekdays count again and the pack's header says so.
# test_marketpack_sessions.py holds this table against supabase/functions/_shared/closures.ts.
HOLS_END = dt.date(2027, 12, 31)
HOLS = {k: frozenset(v.split()) for k, v in {
    "US": "261126 261225 270101 270118 270215 270326 270531 270618 270705 270906 271125 271224",
    "UST": "261111 261126 261225 270101 270118 270215 270326 270531 270618 270705 270906 271011 271111 271125 271224",
    "EU": "261225 270101 270326 270329",
    "DE": "261224 261225 261231 270101 270326 270329 271224 271231",
    "UK": "261225 261228 270101 270326 270329 270503 270531 270830 271227 271228",
    "JP": "261103 261123 261231 270101 270111 270211 270223 270322 270429 270503 270504 270505 270719 270811 270920 "
          "270923 271011 271103 271123 271231",
    "KR": "261225 261231 270101 270208 270209 270301 270503 270505 270513 270719 270816 270914 270915 270916 271004 "
          "271011 271227 271231",
    "TW": "261225 270101 270202 270203 270204 270205 270208 270209 270210 270301 270405 270406 270430 270609 270915 "
          "270928 271011 271025 271224 271231",
    "HK": "261225 270101 270208 270209 270326 270329 270405 270513 270609 270701 270916 271001 271008 271227",
    "CN": "270101 270205 270208 270209 270210 270211 270212 270405 270503 270504 270505 270609 270915 271001 271004 "
          "271005 271006 271007",
    "IN": "261110 261124 261225 270126 270310 270322 270326 270414 270415 270419 270517 270616 271029",
    "AU": "261225 261228 270101 270126 270326 270329 270614 271227 271228",
    "NZ": "261225 261228 270101 270104 270208 270326 270329 270426 270607 270625 271025 271227 271228",
    "SG": "261225 270101 270208 270310 270326 270517 270520 270809 271028",
    "BR": "261102 261120 261224 261225 261231 270101 270208 270209 270326 270421 270527 270907 271012 271102 271115 "
          "271224 271231",
    "MX": "261225 270101 270201 270315 270325 270326 270916 271102 271115",
    "ZA": "261104 261216 261225 270101 270322 270326 270329 270427 270616 270809 270924 271216 271227",
}.items()}
CAL = {"MOVE": "UST", "SX5E": "EU", "DAX": "DE", "N225": "JP", "KOSPI": "KR", "TAIEX": "TW", "HSI": "HK", "HSCEI": "HK",
       "CSI300": "CN", "NIFTY": "IN", "ASX200": "AU", "STI": "SG", "IBOV": "BR", "MEXBOL": "MX", "JSE ALSI": "ZA",
       **dict.fromkeys((*A_FUT, "DXY", "TTF", "UST5Y", "UST10Y", "UST30Y", "SPX", "NDX", "RUT", "SOX", "VIX", "VIX3M",
                        "VXN", "OVX", "GVZ"), "US")}  # section A label -> calendar; =X pairs are "FX", BTC has none


def closed(cal, d):
    """True when calendar `cal` has weekday d as a closing day. FX is shut on 25 December and 1 January, every year."""
    return (d.month, d.day) in ((1, 1), (12, 25)) if cal == "FX" else f"{d:%y%m%d}" in HOLS.get(cal, ())


def thin_print(cal, d):
    """A US closing day: what prints then (VIX on Thanksgiving) is no session. Elsewhere a printed bar is one."""
    return cal in ("US", "UST") and closed(cal, d)


def closed_span(cal, a, b):
    """The weekdays after a, up to and including b, when `cal` closes on all of them: 'D' or 'D to E', else ''."""
    days = [d for d in (a + dt.timedelta(days=i) for i in range(1, (b - a).days + 1)) if d.weekday() < 5]
    if not days or not all(closed(cal, d) for d in days):
        return ""
    return str(days[0]) + (f" to {days[-1]}" if len(days) > 1 else "")


def _tz(meta):
    try:
        return ZoneInfo(meta.get("exchangeTimezoneName") or "UTC")
    except Exception:  # noqa: BLE001
        return dt.timezone.utc


def prev_weekday(d, cal=None):
    """The last weekday before d on which `cal` was open (no calendar: any weekday)."""
    d -= dt.timedelta(days=1)
    while d.weekday() >= 5 or closed(cal, d):
        d -= dt.timedelta(days=1)
    return d


def weekdays_between(a, b, cal=None):
    """Number of weekdays after a, up to and including b, on which `cal` was open (0 when b <= a)."""
    n, d = 0, a
    while d < b:
        d += dt.timedelta(days=1)
        n += d.weekday() < 5 and not closed(cal, d)
    return n


def _ny_cut(d):
    return dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY).timestamp()


def _half_day(cal, d):
    """The US futures' short sessions, over by about 13:45 New York: 3 July, Thanksgiving Friday and Christmas Eve."""
    return cal == "US" and ((d.month, d.day) in ((7, 3), (12, 24))
                            or d.month == 11 and d.weekday() == 4 and closed(cal, d - dt.timedelta(days=1)))


def _partial_session(done, last_t, cal="FX"):
    """A57-011: is the latest elapsed 17:00 New York session cut short? Its last hourly bar must start within 2 hours
    of the cut, or, for a pair whose quotes routinely stop earlier (onshore Asia), no more than 2 hours earlier than
    its usual stop over the previous 10 sessions. A half day may stop four hours early."""
    gap = lambda d: _ny_cut(d) - last_t[d]
    prior = sorted(gap(d) for d in done[-11:-1])
    usual = prior[len(prior) // 2] if prior else 0
    return gap(done[-1]) > max(2 * 3600, usual + 2 * 3600, 5 * 3600 if _half_day(cal, done[-1]) else 0)


def expected_session(now_ts, tz, ny_cut=False, end_ts=None, cal=None):
    """The session date a row should be showing: the previous weekday in the venue's time zone, or, for series on the
    17:00 New York clock (FX, CME futures), the latest weekday whose 17:00 New York has passed, skipping the days
    `cal` was closed. An older bar is labelled 'stale by N d', never guessed away."""
    if ny_cut:
        d = dt.datetime.fromtimestamp(now_ts, NY).date()
        while d.weekday() >= 5 or closed(cal, d) or _ny_cut(d) > now_ts:
            d -= dt.timedelta(days=1)
        return d
    today = dt.datetime.fromtimestamp(now_ts, tz).date()
    if (end_ts and end_ts <= now_ts and dt.datetime.fromtimestamp(end_ts, tz).date() == today and today.weekday() < 5
            and not closed(cal, today)):
        return today  # today's regular session has already ended (end_ts: Yahoo's currentTradingPeriod)
    return prev_weekday(today, cal)


def session_bars(meta, raw, now_ts, ny_cut=False, keep_live=False, cal=None):
    """Yahoo daily rows, nulls included -> (dates, rows, info) holding COMPLETED sessions only, keyed by the session
    date in the exchange's own time zone.

    Why (bug of 8 and 9 Dec 2026, Asian indices' 1d was a two-session move): the old code dropped every null-close row
    and then overwrote the last remaining close with the live quote. Before the next open Yahoo can serve the latest
    session without a usable bar (a null placeholder, or no row yet) while meta.regularMarketPrice already holds that
    session's close; the overwrite then replaced the session BEFORE it, so 1d printed close(D) / close(D-2).
    Here: rows sharing a session date are merged (Yahoo sends a null placeholder plus a live row); a trailing null
    is dropped and the quote, when dated after the last bar, is APPENDED as its own session; an interior null is
    reported in info['gaps'], never skipped silently; a session still trading is taken out (info['forming'])
    unless keep_live (24-hour markets). On a closing day of `cal` a null is no gap and a quote alone is no session."""
    tz = _tz(meta)
    by, nulls = {}, set()
    for t, o, h, l, c, v in raw:
        d = dt.datetime.fromtimestamp(t, tz).date()
        if thin_print(cal, d):
            continue
        if c is None or c != c:
            if not closed(cal, d):
                nulls.add(d)
            continue
        o, h, l = (o if o is not None else c), (h if h is not None else c), (l if l is not None else c)
        b = by.get(d)
        by[d] = (t, o, h, l, c, v or 0) if b is None else (b[0], b[1], max(b[2], h), min(b[3], l), c, max(b[5], v or 0))
    nulls -= set(by)
    info = {"gaps": [], "forming": None, "appended": False, "trailing_null": None, "tz": tz}
    last = max(by) if by else None
    recent = sorted(by)[-23:][0] if by else None  # only a gap inside the printed windows (1d, 1w, 1m) matters
    for d in sorted(nulls):
        if last is None or d > last:
            info["trailing_null"] = d
        elif d.weekday() < 5 and d > recent:  # Yahoo also sends null rows for weekends and old holidays
            info["gaps"].append(d)
    px, qt = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
    if px is not None and qt and last is not None:
        qd = dt.datetime.fromtimestamp(qt, tz).date()
        if qd > last and closed(cal, qd):
            info["forming"] = (qd, px, qt)
        elif qd > last:
            by[qd] = (qt, px, px, px, px, 0)
            info["appended"] = True
            info["gaps"] += [d for d in sorted(nulls) if last < d < qd and d.weekday() < 5]
    dates = sorted(by)
    if dates:
        d = dates[-1]
        if ny_cut:
            forming = _ny_cut(d) > now_ts
        else:
            reg = (meta.get("currentTradingPeriod") or {}).get("regular") or {}
            end = reg.get("end")
            if end and dt.datetime.fromtimestamp(end, tz).date() == d:
                forming = now_ts < end
            else:  # no session clock for this bar: forming only if it is today's and the quote is still ticking
                forming = d >= dt.datetime.fromtimestamp(now_ts, tz).date() and bool(qt) and now_ts - qt < 1800
        if forming and not keep_live:
            info["forming"] = (d, by[d][4], by[d][0])
            dates = dates[:-1]
        elif forming:
            info["live_bar"] = d
    return dates, [by[d] for d in dates], info


def fx_ny_sessions(rows, now_ts, cal="FX"):
    """Hourly Yahoo rows -> (dates, rows, forming) of 17:00 New York sessions (owner's convention, 6 Dec 2026: FX
    closes at 17:00 New York everywhere; US futures too, with cal "US"). A bar belongs to the session that ends at the
    next 17:00 New York; Sunday evening trading belongs to Monday. Only sessions whose 17:00 has passed are returned;
    the one still trading comes back separately as (date, last price). A closing day of `cal` makes no session, however
    thinly it is quoted: 25 December and 1 January in FX, exchange holidays for futures."""
    by, last_t = {}, {}
    for t, o, h, l, c, v in rows:
        if c is None or c != c or c <= 0:
            continue
        d = (dt.datetime.fromtimestamp(t, NY) + dt.timedelta(hours=7)).date()
        if d.weekday() == 5:
            continue
        if d.weekday() == 6:
            d += dt.timedelta(days=1)
        if closed(cal, d):
            continue
        o, h, l = (o if o is not None else c), (h if h is not None else c), (l if l is not None else c)
        b = by.get(d)
        by[d] = [o, h, l, c] if b is None else [b[0], max(b[1], h), min(b[2], l), c]
        last_t[d] = max(last_t.get(d, t), t)
    done = [d for d in sorted(by) if _ny_cut(d) <= now_ts]
    # A57-011 (_partial_session): a latest elapsed session whose quotes stopped early is left out, so the stale
    # checks see it instead of a mid-session price stamped with the cut.
    if done and _partial_session(done, last_t, cal):
        done = done[:-1]
    live = [d for d in sorted(by) if _ny_cut(d) > now_ts]
    out = [(int(_ny_cut(d)), by[d][0], by[d][1], by[d][2], by[d][3], 0) for d in done]
    return done, out, ((live[-1], by[live[-1]][3]) if live else None)


def fut_ny_sessions(rows, now_ts, cal):
    """fx_ny_sessions for a futures contract, from 5-minute bars. When no trading follows on the same evening (a Friday,
    the eve of a holiday) Yahoo writes the exchange settlement over the day's last bar: on 4 Dec 2026 silver's 16:55 bar
    says 46.123 after trades at 46.48. That bar is left out, so such a close is the price five minutes earlier."""
    session = lambda t: (dt.datetime.fromtimestamp(t, NY) + dt.timedelta(hours=7)).date()
    last = {}
    for b in rows:
        if b[4] is not None:
            last[session(b[0])] = max(b[0], last.get(session(b[0]), 0))
    final = {t for d, t in last.items() if d.weekday() == 4 or closed(cal, d + dt.timedelta(days=1))}
    return fx_ny_sessions([b for b in rows if b[0] not in final], now_ts, cal)


def half_day_closes(closes, daily, cal):
    """{date: row} with a shortened session's row taken from Yahoo's daily rows. Its intraday bars of every length stop at
    13:00 New York although metals and energy trade on: on 27 Nov 2026 the last one was 0.56% under WTI's settlement and
    0.81% under Brent's. The daily row holds the day's last quote, and later the settlement."""
    return {d: daily[d] if _half_day(cal, d) and d in daily else row for d, row in closes.items()}


def fx_london_shift(rows):
    """Fallback when hourly bars are missing: Yahoo's completed FX daily bar is a 00:00 London snapshot, so session
    D's close is the open of the bar after D (see _bars). The live bar is left out."""
    ldn = ZoneInfo("Europe/London")
    days = [dt.datetime.fromtimestamp(r[0], ldn).date() for r in rows]
    keep = [i for i in range(len(rows) - 1) if not closed("FX", days[i])]
    out = [(rows[i][0], rows[i][1], max(rows[i][2], rows[i + 1][1]), min(rows[i][3], rows[i + 1][1]), rows[i + 1][1], 0)
           for i in keep]
    return [days[i] for i in keep], out


def fut_quotes():
    """Quotes for every candidate contract, fetched once (None when Yahoo refuses; A then keeps the continuous series)."""
    if "q" not in FUT_Q:
        syms = [s for root, suf, mo, _ in ROOTS for s in candidates(root, suf, mo)]
        syms += [s for root, (suf, mo) in A_FUT_EXTRA.items() for s in candidates(root, suf, mo)]
        for wait in (0, 30, 60):
            time.sleep(wait)
            try:
                FUT_Q["q"] = yahoo_quotes(syms)
                break
            except Exception:  # noqa: BLE001
                FUT_Q["q"] = None
    return FUT_Q["q"]


def _pick_contract(quotes, symbols, for_history=False):
    """Use NY-dated quotes. Only A can use undated OI to locate a separately dated chart."""
    ref = expected_session(NOW.timestamp(), NY, ny_cut=True, cal="US")
    eligible, undated, past = [], [], []
    for symbol in symbols:
        q = quotes.get(symbol)
        if not q or q.get("symbol") != symbol:
            continue
        try:
            oi = q.get("openInterest")
            if not oi or not math.isfinite(oi) or oi <= 0:
                continue
            expiry = q.get("expireDate") or q.get("expirationDate")
            if expiry and dt.datetime.fromtimestamp(expiry, dt.timezone.utc).date() < ref:
                continue
            stamp = q.get("regularMarketTime")
            if not stamp:
                undated.append(q)
                continue
            moment = dt.datetime.fromtimestamp(stamp, NY)
            if moment > NOW or moment.weekday() >= 5:
                continue
            day = moment.date()
            if closed("US", day):  # Globex quotes through some holidays with no settlement: the last session's contract
                day = prev_weekday(day, "US")
            if day < ref:
                past.append(moment.date())
                continue
            if for_history:  # after midnight New York every live quote carries the new day; only an expired one is still ref's
                eligible.append(q)
                continue
            if day != ref or not math.isfinite(q.get("regularMarketPrice")):
                continue
            eligible.append(q)
        except (TypeError, ValueError, OverflowError, OSError):
            continue
    if not eligible and for_history and not past:
        eligible = undated
    if eligible:
        return max(eligible, key=lambda q: q["openInterest"]), ""
    if past:
        return None, f"stale by {weekdays_between(max(past), ref, 'US')} d (last quote {max(past)} NY)"
    return None, f"no valid dated quote for {ref} NY"


def stored_contract(listed):
    """The most-held of these contracts in section B's newest stored print, at most a week old; None without one."""
    try:
        with open(OI_HISTORY) as f:
            rows = [r for r in csv.DictReader(f) if r["symbol"] in listed]
        newest = max(r["date"] for r in rows)
        if dt.date.fromisoformat(newest) < (NOW - dt.timedelta(days=7)).date():
            return None
        return max((r for r in rows if r["date"] == newest), key=lambda r: float(r["oi"]))["symbol"]
    except (OSError, KeyError, ValueError):
        return None


def fut_contract(root):
    """The most-held contract of a root, the same pick as section B; the last stored pick when Yahoo gives no usable
    quote; None when it cannot be told."""
    spec = {r: (suf, mo) for r, suf, mo, _ in ROOTS}
    spec.update(A_FUT_EXTRA)
    if root not in spec:
        return None
    q, listed = fut_quotes(), candidates(root, *spec[root])
    pick, _ = _pick_contract(q, listed, for_history=True) if q else (None, "")
    if pick:
        return pick["symbol"]
    con = stored_contract(listed)
    if con:
        FUT_STORED.add(root)
    return con


def mask_gaps(st, dates, gaps):
    """A null bar between the last two sessions (a bar Yahoo has not filled; known holidays are no gap) makes
    '1d' a two-session move, so 1d prints n/a and the move goes into the flags under its true dates."""
    if len(dates) > 1 and any(g > dates[-2] for g in gaps):
        st["flags"].insert(0, f"1d n/a: {fmt(st['d1'], 2)} is the move since {dates[-2].isoformat()}")
        st["d1"] = st["z1"] = float("nan")


def fill_gaps(sym, dates, rows, gaps, meta, ny_cut):
    """Closes for sessions Yahoo's daily file leaves blank -> (dates, rows, gaps left, flags).

    Yahoo blanked 22 Dec 2026 for most indices and the US yields. 1w and 1m count sessions, so the blank made SOX's 1w
    +11.2% (true +4.9%) and TAIEX's one-day move -5.7% (true -3.6%). The close comes from Yahoo's previous close when that is
    the session before the last one and agrees with its own day's last 5-minute price (it is sometimes days old), else
    from that 5-minute price. A day whose 5-minute bars stop early stays a gap."""
    try:
        bars = yahoo_chart(sym, rng="1mo", interval="5m")[1]
    except Exception:  # noqa: BLE001
        return dates, rows, gaps, []
    try:
        prev = yahoo_chart(sym, rng="1d", interval="5m")[0]
    except Exception:  # noqa: BLE001  (no bars yet on the morning of a new session)
        prev = {}
    tz, by = _tz(meta), {}
    for t, o, h, l, c, _v in bars:
        d = dt.datetime.fromtimestamp(t, tz).date()
        if ny_cut and t >= _ny_cut(d):
            continue
        b = by.get(d)
        by[d] = (t, o, h, l, c, 0) if b is None else (t, b[1], max(b[2], h), min(b[3], l), c, 0)
    clock = lambda t: (lambda x: x.hour * 60 + x.minute)(dt.datetime.fromtimestamp(t, tz))
    ends = sorted(clock(b[0]) for b in by.values())
    out, left, flags = dict(zip(dates, rows)), [], []
    for g in gaps:
        b = by.get(g)
        if b is None or clock(b[0]) < ends[len(ends) // 2] - 35:
            left.append(g)
            continue
        c, source = b[4], "its last 5-minute price"
        p = prev.get("previousClose") or prev.get("chartPreviousClose")
        earlier = [r[4] for d, r in zip(dates, rows) if d < g][-15:]
        if (p and [d for d in dates if d > g] == dates[-1:] and abs(p / c - 1) <= 0.005
                and not any(abs(x / p - 1) < 1e-5 for x in earlier)):
            c, source = p, "Yahoo's previous close"
        out[g] = (b[0], b[1], max(b[2], c), min(b[3], c), c, 0)
        flags.append(f"{g.isoformat()} close filled from {source} (blank in Yahoo's daily file)")
    dates = sorted(out)
    return dates, [out[d] for d in dates], left, flags


def a_series(label, sym, kind, now_ts):
    """One section A row's completed-session series -> dict(dates, rows, flags, basis, symbol, live, name) or None."""
    flags, live, name = [], None, label
    cal = "FX" if sym.endswith("=X") else CAL.get(label)
    if sym.endswith("=X"):
        meta, hr = yahoo_chart(sym, rng="2y", interval="60m")
        dates, rows, forming = fx_ny_sessions(hr, now_ts)
        basis = "fx60"
        if len(dates) < 60:  # hourly history missing: the documented daily-bar shift, flagged
            meta, raw = yahoo_chart(sym)
            dates, rows = fx_london_shift(raw)
            basis, forming = "fxday", None
            flags.append("00:00 London basis (no hourly bars)")
        gaps, ny_cut = [], True
        px, qt = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
        if px is not None and qt and dates and qt > _ny_cut(dates[-1]):
            live = (px, qt)
    else:
        fut = sym.endswith("=F")
        use = sym
        if fut:
            con = fut_contract(A_FUT.get(label, ""))
            if con:
                use = con
        meta, raw = yahoo_chart(use, raw=True)
        cut = fut or sym == "DX-Y.NYB"
        dates, rows, info = session_bars(meta, raw, now_ts, ny_cut=cut, keep_live=sym.endswith("-USD"), cal=cal)
        if fut and use != sym and len(dates) < 30:  # a contract too young for the statistics
            use = sym
            meta, raw = yahoo_chart(use, raw=True)
            dates, rows, info = session_bars(meta, raw, now_ts, ny_cut=True, cal=cal)
        if fut and use != sym:
            name = f"{label} ({use.split('.')[0]})"
            if A_FUT.get(label) in FUT_STORED:
                flags.append("contract from the last stored open interest (Yahoo gave no usable quote)")
        elif fut:
            flags.append("continuous series, contract not identified: moves may span a roll")
        basis, gaps, ny_cut = ("fut" if fut else "day"), info["gaps"], cut
        sym = use
        if fut and dates and not use.endswith("=F"):
            # Yahoo's daily rows of a contract are settlements, but the newest one is a trade. On 22 Dec 2026 silver's 1d
            # read -1.35%, from a settlement to a 17:00 trade; the 17:00 to 17:00 move was -1.24% and the settlements'
            # -2.27%. So both closes come from intraday bars, as for FX: 5 minutes for the last month, hourly before that
            # (where a Friday is still the settlement, see fut_ny_sessions).
            try:
                hdates, hrows, _ = fx_ny_sessions(yahoo_chart(use, rng="2y", interval="60m")[1], now_ts, cal)
                fdates, frows, forming = fut_ny_sessions(yahoo_chart(use, rng="1mo", interval="5m")[1], now_ts, cal)
                near = dict(zip(fdates[1:], frows[1:]))  # the first session of a pull can be cut short
                far = {d: r for d, r in zip(hdates, hrows) if d < min(near)}
                both = half_day_closes({**far, **near}, dict(zip(dates, rows)), cal)
                hdates, hrows = list(both), list(both.values())
            except Exception:  # noqa: BLE001
                hdates = []
            if hdates and len(hdates) >= min(60, len(dates) - 5) and hdates[-1] >= dates[-1]:
                old = {d: r for d, r in zip(dates, rows) if d < hdates[-60:][0]}  # hourly bars start later: 155 days for Brent
                by = {**old, **dict(zip(hdates, hrows))}
                dates, basis = sorted(by), "fut5"
                rows = [by[d] for d in dates]
                days = [dates[-1] - dt.timedelta(days=i) for i in range((dates[-1] - dates[-23:][0]).days, 0, -1)]
                gaps = [d for d in days if d.weekday() < 5 and not closed(cal, d) and d not in by]  # no intraday bars that day
                info["forming"] = info["forming"] or forming and (*forming, now_ts)
                flags += [f"{d.isoformat()} closed early: its close is the day's last quote or settlement, not a 17:00 price"
                          for d in dates[-2:] if _half_day(cal, d)]
            else:
                flags.append("daily bars (no intraday ones): 1d can run from a settlement to a last trade")
        if gaps and not fut:
            dates, rows, gaps, filled = fill_gaps(use, dates, rows, gaps, meta, ny_cut)
            flags += filled
        if info["forming"]:
            live = (info["forming"][1], meta.get("regularMarketTime") or info["forming"][2])
        if info.get("live_bar"):
            flags.append("live bar (24h market)")
        for g in gaps:
            flags.append(f"BAR GAP {g.isoformat()} (null bar: holiday or missing; 1w/1m count sessions)")
    if not dates:
        return None
    clock = (now_ts, _tz(meta), ny_cut, ((meta.get("currentTradingPeriod") or {}).get("regular") or {}).get("end"))
    exp = expected_session(*clock, cal)
    shut = closed_span(cal, dates[-1], expected_session(*clock))
    if dates[-1] < exp:
        flags.insert(0, f"stale by {weekdays_between(dates[-1], exp, cal)} d (last bar {dates[-1].isoformat()}; holiday or late data)")
    elif shut:
        flags.insert(0, f"market closed {shut}: last session {dates[-1]}")
    if len(dates) > 1 and dates[-2] != prev_weekday(dates[-1]) and not sym.endswith("-USD"):
        shut = closed_span(cal, dates[-2], prev_weekday(dates[-1]))
        flags.append(f"1d vs {dates[-2].isoformat()} ({f'closed {shut}' if shut else 'no bar between: holiday or missing'})")
    if kind == "yld" and len(rows) > 1 and rows[-1][4] == rows[-2][4]:
        flags.append("UNCHANGED BAR, check")
    return dict(dates=dates, rows=rows, flags=flags, basis=basis, symbol=sym, live=live, name=name, gaps=gaps,
                qt=meta.get("regularMarketTime"))


def section_a():
    out, ok, bad = [], 0, []
    now_ts = NOW.timestamp()
    out.append("## A. PRICE ACTION (Yahoo Finance, delayed; completed sessions only: last = close of the last completed "
               "session, FX and US futures at 17:00 New York from intraday bars, futures on the contract section B picks and "
               "not at its settlement)")
    out.append("Columns: asset | last close | close time SGT | 1d | 1w | 1m (moves in %, yields in bp; [sigma] = move / "
               "daily sigma(60d) x sqrt(days)) | trend vs MA50/MA200 | ext = (last - MA20)/ATR20 | z10 | run "
               "(+up/-down closes of last 10) | rv10/rv60 | flags (stale by N d = the last bar is older than the "
               "market's last session; market closed = a holiday, so the close shown is the latest there is; "
               "live = a quote after that close, not in the moves)")
    for label, sym, kind in ASSETS:
        try:
            st, used, s = None, None, None
            for alt in sym.split("|"):  # Yahoo sometimes serves a single bar for a symbol; fall back
                s = a_series(label, alt, kind, now_ts)
                st = price_stats(kind, s["rows"], None) if s else None
                if st:
                    used = alt; break
            if not st:
                bad.append(label); continue
            st["flags"] = s["flags"] + st["flags"]
            mask_gaps(st, s["dates"], s["gaps"])
            blend = s["basis"] == "fut" and s["symbol"].endswith("=F")
            if blend:  # contract not identified: a move could mix two delivery months or a thin last trade
                for k in ("d1", "w1", "m1", "z1", "z5", "z21", "ext", "z10", "rvr"):
                    st[k] = float("nan")
                st["run"], st["flags"] = 0, s["flags"] + ["1d, 1w, 1m n/a: cite a settlement with its source"]
            if used != sym.split("|")[0]:
                st["flags"].insert(0, f"bars from {used}")
            t = s["rows"][-1][0]
            if s["basis"] in ("fx60", "fxday", "fut5", "fut"):
                ts = dt.datetime.fromtimestamp(_ny_cut(s["dates"][-1]), SGT).strftime("%d %b %H:%M")
            elif any(x.startswith("live bar") for x in s["flags"]) and s.get("qt"):
                ts = dt.datetime.fromtimestamp(s["qt"], SGT).strftime("%d %b %H:%M")
            else:
                ts = s["dates"][-1].strftime("%d %b") + " close"
            if s["live"]:
                st["flags"].append(f"live {fmt_level(s['live'][0])} at {dt.datetime.fromtimestamp(s['live'][1], SGT):%d %b %H:%M} SGT")
            u = "bp" if kind == "yld" else "%"
            d = 1 if kind == "yld" else 2
            out.append(" | ".join([
                s["name"], fmt_level(st["last"]), ts,
                f"1d {fmt(st['d1'], d)}{u} [{fmt(st['z1'], 1)}]",
                f"1w {fmt(st['w1'], d)}{u} [{fmt(st['z5'], 1)}]",
                f"1m {fmt(st['m1'], d)}{u} [{fmt(st['z21'], 1)}]",
                st["trend"], f"ext {fmt(st['ext'], 1)}", f"z10 {fmt(st['z10'], 1)}", f"run {st['run']:+d}",
                f"rv {fmt(st['rvr'], 2, False)}", ", ".join(st["flags"]) or "-"]))
            SPOT[label] = s["live"][0] if s["live"] else st["last"]
            if s["basis"] in ("fx60", "fxday"):
                FXNY[label] = {dd.isoformat(): r[4] for dd, r in zip(s["dates"], s["rows"])}
            else:
                BARS[label] = s["rows"]
            RVOL[label] = st["rv20"]
            if not blend and not any(x.startswith("live bar") for x in s["flags"]):  # a bar still trading moves between two fetches
                A_CHECK.append((label, kind, s["symbol"], s["basis"], s["dates"][-1],
                                s["dates"][-2], st["d1"], s["rows"][-1][4], s["rows"][-2][4]))
                FILLED.update((label, d) for d in s["dates"] if any(x.startswith(f"{d} close filled") for x in s["flags"]))
            ok += 1
        except Exception as e:  # noqa: BLE001
            bad.append(f"{label} ({type(e).__name__})")
        time.sleep(0.15)
    out.append(f"A status: {ok}/{len(ASSETS)} assets" + (f" · failed: {', '.join(bad)}" if bad else ""))
    return out, ok


def recheck_1d(kind, basis, meta, raw, now_ts, last_date, cal=None, daily=None):
    """The self-check's own short path to a 1d move: closes keyed by session date from a second fetch (range=5d), the
    two most recent at or before the row's last session. -> (1d, last date, previous date) or None."""
    if basis in ("fx60", "fxday", "fut5"):
        dates, rows, _ = fut_ny_sessions(raw, now_ts, "US") if basis == "fut5" else fx_ny_sessions(raw, now_ts)
        closes = {d: r[4] for d, r in half_day_closes(dict(zip(dates, rows)), daily or {}, "US").items()}
    else:
        tz, closes = _tz(meta), {}
        for t, o, h, l, c, v in raw:
            d = dt.datetime.fromtimestamp(t, tz).date()
            if c is not None and c == c and not thin_print(cal, d):
                closes[d] = c
        px, qt = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
        if px is not None and qt and closes and dt.datetime.fromtimestamp(qt, tz).date() > max(closes):
            closes[dt.datetime.fromtimestamp(qt, tz).date()] = px
    ds = [d for d in sorted(closes) if d <= last_date]
    if len(ds) < 2:
        return None
    a, b = closes[ds[-1]], closes[ds[-2]]
    return ((a - b) * 100 if kind == "yld" else (a / b - 1) * 100), ds[-1], ds[-2]


def self_check(fetch=None, now_ts=None):
    """Recompute every section A row's 1d from an independent 5-day fetch; -> (FAIL lines, rows checked). Never raises."""
    now_ts = now_ts or NOW.timestamp()

    def one(item):
        label, kind, sym, basis, d_last, d_prev, d1 = item[:7]
        try:
            if basis == "fxday":
                return None  # the fallback basis has no second path
            meta, raw = (fetch or yahoo_chart)(sym, rng="5d", interval={"fx60": "60m", "fut5": "5m"}.get(basis, "1d"), raw=True)
            daily = None
            if basis == "fut5" and any(_half_day("US", d) for d in (d_last, d_prev)):
                dates, rows, _ = session_bars(*(fetch or yahoo_chart)(sym, rng="5d", raw=True), now_ts, ny_cut=True, cal="US")
                daily = dict(zip(dates, rows))
            r = recheck_1d(kind, basis, meta, raw, now_ts, d_last, CAL.get(label), daily)
            if r is None:
                return f"SELF-CHECK FAIL {label}: the 5-day fetch has fewer than two closes up to {d_last}"
            v, a, b = r
            u = "bp" if kind == "yld" else "%"
            if (label, d_prev) in FILLED and a == d_last and b < d_prev:
                return None  # the previous close was filled: this fetch has the same blank and cannot test it
            if (a, b) != (d_last, d_prev):
                if d1 != d1 and b != d_prev:
                    return None  # the row already prints n/a for a flagged BAR GAP
                return (f"SELF-CHECK FAIL {label}: row measures {d_last} vs {d_prev}, the 5-day fetch has {a} vs {b} "
                        f"(1d {fmt(d1, 2)}{u} vs {fmt(v, 2)}{u})")
            if d1 != d1 or abs(v - d1) > SELF_TOL[kind]:
                return f"SELF-CHECK FAIL {label}: 1d {fmt(d1, 2)}{u} in the row, {fmt(v, 2)}{u} from the 5-day fetch ({a} vs {b})"
            return ""
        except Exception as e:  # noqa: BLE001
            return f"SELF-CHECK n/a {label}: second fetch failed ({type(e).__name__})"
    try:
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            res = [r for r in ex.map(one, list(A_CHECK)) if r is not None]
    except Exception as e:  # noqa: BLE001
        return [f"SELF-CHECK n/a: {type(e).__name__}"], 0
    return [r for r in res if r], len(res)


# ---------------------------------------------------------------- B. futures participation
MCODE = "FGHJKMNQUVXZ"
ROOTS = [
    # root, suffix, allowed months, label
    ("ES", "CME", "HMUZ", "S&P 500 e-mini"), ("NQ", "CME", "HMUZ", "Nasdaq e-mini"),
    ("NKD", "CME", "HMUZ", "Nikkei (USD)"), ("ZT", "CBT", "HMUZ", "UST 2y"), ("ZF", "CBT", "HMUZ", "UST 5y"),
    ("ZN", "CBT", "HMUZ", "UST 10y"), ("ZB", "CBT", "HMUZ", "UST bond"), ("6E", "CME", "HMUZ", "EUR"),
    ("6J", "CME", "HMUZ", "JPY"), ("6A", "CME", "HMUZ", "AUD"), ("6B", "CME", "HMUZ", "GBP"),
    ("CL", "NYM", MCODE, "WTI"), ("BZ", "NYM", MCODE, "Brent"), ("NG", "NYM", MCODE, "Henry Hub"),
    ("GC", "CMX", "GJMQVZ", "Gold"), ("SI", "CMX", "HKNUZ", "Silver"), ("HG", "CMX", "HKNUZ", "Copper"),
]


def candidates(root, suffix, months, k=3):
    out, y, m = [], NOW.year, NOW.month
    for i in range(0, 15):
        mm = (m - 1 + i) % 12 + 1
        yy = y + (m - 1 + i) // 12
        code = MCODE[mm - 1]
        if code in months:
            out.append(f"{root}{code}{str(yy)[-2:]}.{suffix}")
        if len(out) >= k:
            break
    return out


def yahoo_quotes(symbols):
    try:
        get("https://fc.yahoo.com", tries=1)
    except Exception:  # noqa: BLE001  (404 is normal; it still sets the cookie)
        pass
    crumb = get("https://query1.finance.yahoo.com/v1/test/getcrumb").decode().strip()
    out = {}
    for i in range(0, len(symbols), 40):
        chunk = symbols[i:i + 40]
        url = ("https://query1.finance.yahoo.com/v7/finance/quote?symbols=" + urllib.parse.quote(",".join(chunk))
               + "&crumb=" + urllib.parse.quote(crumb))
        for q in json.loads(get(url))["quoteResponse"]["result"]:
            out[q["symbol"]] = q
    return out


def section_b(outdir):
    out = ["## B. FUTURES PARTICIPATION (Yahoo; the most-held contract per root; OI may lag a session)",
           "Columns: future | contract | last trade (Yahoo quote at the time shown, NOT the exchange settlement: never write \"settled\" from it) | 1d % | volume vs 20d avg | OI | OI 1d change | read "
           "(price up + OI up = new longs; up + OI down = short covering; down + OI up = new shorts; "
           "down + OI down = long liquidation; |OI change| < 0.5% = flat)"]
    hist_path = os.path.join(outdir, "oi_history.csv")
    hist = {}
    if os.path.exists(hist_path):
        for r in csv.DictReader(open(hist_path)):
            hist.setdefault(r["symbol"], []).append(r)
    try:
        allsyms = [s for root, suf, mo, _ in ROOTS for s in candidates(root, suf, mo)]
        quotes = None
        for wait in (0, 30, 60):  # Yahoo 429s this batch call now and then; it clears within a minute
            time.sleep(wait)
            try:
                quotes = FUT_Q.get("q") or yahoo_quotes(allsyms)  # section A may already hold them
                break
            except Exception as e2:  # noqa: BLE001
                err = e2
        if quotes is None:
            raise err
    except Exception as e:  # noqa: BLE001
        out.append(f"B status: unavailable ({type(e).__name__}: {e})")
        return out, 0
    today = NOW.astimezone(SGT).date().isoformat()
    new_rows, ok = [], 0
    for root, suf, mo, label in ROOTS:
        q, reason = _pick_contract(quotes, candidates(root, suf, mo))
        if not q:
            out.append(f"{label} | {reason}")
            continue
        sym, oi = q["symbol"], q.get("openInterest") or 0
        px, chg = q.get("regularMarketPrice"), q.get("regularMarketChangePercent")
        vol = q.get("regularMarketVolume") or 0
        avg = None
        try:
            _, rows = yahoo_chart(sym, rng="3mo")
            vols = [r[5] for r in rows[:-1] if r[5]]
            avg = sum(vols[-20:]) / len(vols[-20:]) if len(vols) >= 10 else None
        except Exception:  # noqa: BLE001
            pass
        qt = q["regularMarketTime"]
        # Keep the historical SGT comparison key. The visible timestamp is NY.
        qday = dt.datetime.fromtimestamp(qt, SGT).date().isoformat()
        quoted = dt.datetime.fromtimestamp(qt, NY)
        # compare with the latest stored print from an EARLIER trading day (weekend and re-runs repeat a print)
        prev = [r for r in hist.get(sym, []) if r["date"] < today and r.get("quote_day", "") and r["quote_day"] < qday]
        doi, read = None, "OI change n/a (history starts 1 Nov 2026)"
        if prev:
            p_oi = float(prev[-1]["oi"])
            if p_oi == oi:
                read = "OI not yet updated by Yahoo"
            elif p_oi > 0 and abs(oi - p_oi) / p_oi < 0.5:  # ignore a broken prior print
                doi = (oi - p_oi) / p_oi * 100
                read = "flat OI"
        if doi is not None and abs(doi) >= 0.5 and chg is not None:
            read = {(True, True): "new longs", (True, False): "short covering",
                    (False, True): "new shorts", (False, False): "long liquidation"}[(chg > 0, doi > 0)]
        out.append(" | ".join([label, sym, f"{fmt_level(px)} (quote {quoted:%Y-%m-%d %H:%M} NY)", f"{fmt(chg, 2)}%",
                               f"vol {vol:,.0f}" + (f" ({vol / avg:.1f}x 20d)" if avg else ""),
                               f"OI {oi:,.0f}", "OI " + (f"{doi:+.1f}%" if doi is not None else "n/a"), read]))
        new_rows.append({"date": today, "symbol": sym, "oi": oi, "volume": vol, "price": px,
                         "quote_time": qt, "quote_day": qday})
        ok += 1
    # keep one row per symbol per date (re-runs overwrite), and 120 days of history
    rows = [r for s in hist.values() for r in s if not (r["date"] == today and r["symbol"] in {x["symbol"] for x in new_rows})]
    rows += new_rows
    cutoff = (NOW - dt.timedelta(days=120)).date().isoformat()
    rows = sorted([r for r in rows if r["date"] >= cutoff], key=lambda r: (r["symbol"], r["date"]))
    with open(hist_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "symbol", "oi", "volume", "price", "quote_time", "quote_day"], extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    out.append(f"B status: {ok}/{len(ROOTS)} futures")
    return out, ok


# ---------------------------------------------------------------- D. DTCC FX options and NDFs
PRIO = ["EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY"]
WATCH = ["EURUSD", "USDJPY", "GBPUSD", "AUDUSD", "NZDUSD", "USDCAD", "USDCHF", "EURJPY", "AUDJPY", "EURGBP",
         "USDCNH", "USDCNY", "USDKRW", "USDTWD", "USDINR", "USDSGD", "USDIDR", "USDPHP", "USDTHB", "USDMYR", "USDHKD"]
APPROX_USD = {"USD": 1.0, "EUR": 1.15, "GBP": 1.33, "AUD": 0.70, "NZD": 0.57, "CHF": 1.22, "CAD": 0.72, "JPY": 0.0065}
MAX_TRADE_USD = 5e9  # larger single prints are reporting errors
NDF_CCY = ["KRW", "TWD", "INR", "IDR", "PHP", "MYR", "CNY"]
STRIKE_MAX_AWAY = 0.12  # a large expiring strike further than this from spot is left out of the list


def mkt_pair(a, b):
    ra = PRIO.index(a) if a in PRIO else 99
    rb = PRIO.index(b) if b in PRIO else 99
    return (a, b) if ra <= rb else (b, a)


def num(s):
    s = (s or "").replace(",", "").replace("+", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


DTCC_API = "https://pddata.dtcc.com/ppd/api"
DTCC_BUCKET = "kgc0418-tdw-data-0"  # the public bucket DTCC's own dashboard reads; general/bucketname names it
SLICE_FROM_HOUR = 21  # UTC. New York has closed by then in summer and all but closed in winter: the day is worth reading
SLICE_THREADS = 16


def dtcc_file(day):
    name = f"CFTC_CUMULATIVE_FOREX_{day:%Y_%m_%d}.zip"
    data = get(f"{DTCC_API}/report/cumulative/cftc/{name}", timeout=120)
    z = zipfile.ZipFile(io.BytesIO(data))
    return z.open(z.namelist()[0])


def dtcc_slices(day, kind="FOREX", key="CFTC_FX"):
    """A UTC day whose full-day file is not out yet, read from DTCC's intraday files.
    The full-day file of a UTC day appears at about 00:15 UTC on the next day, which is after the morning build,
    so without this the pack is a New York session behind. The intraday files (about 3,000 a day, a few rows
    each, numbered from 1) carry the same rows as they are published; Slice.json, the list the DTCC dashboard
    itself reads, names the newest one. Returns (rows, 'HH:MMZ' end of the newest file, number of files).
    Every file up to the newest must arrive, or this raises and the day is left to the full-day file."""
    try:
        bucket = get(DTCC_API + "/general/bucketname", timeout=20, tries=1).decode("ascii", "replace").strip()
    except Exception:  # noqa: BLE001
        bucket = ""
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket):
        bucket = DTCC_BUCKET
    base = f"https://{bucket}.s3.amazonaws.com/"
    tag = f"CFTC_SLICE_{kind}_{day:%Y_%m_%d}_"
    listed = {}
    for x in json.loads(get(base + "dashboard/Slice.json", timeout=60)).get(key) or []:
        m = re.fullmatch(re.escape(tag) + r"(\d+)\.zip", x.get("fileName") or "")
        if m:
            listed[int(m.group(1))] = x
    if not listed:
        raise ValueError("no intraday files listed for the day")
    top = max(listed)
    with concurrent.futures.ThreadPoolExecutor(SLICE_THREADS) as ex:
        blobs = list(ex.map(lambda n: get(f"{base}cftc/slices/{tag}{n}.zip", timeout=30), range(1, top + 1)))

    def rows():
        seen = set()
        for blob in blobs:
            z = zipfile.ZipFile(io.BytesIO(blob))
            for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8", errors="replace")):
                key = r.get("Dissemination Identifier")
                if key and key in seen:  # the full-day file carries a row once
                    continue
                seen.add(key)
                yield r

    return rows(), (listed[top].get("endTs") or "")[11:16] + "Z", top


# Implied vol from the premiums on DTCC vanilla prints (free; the only keyless FX vol source found).
IV_YAHOO = {"EURUSD": "EURUSD=X", "USDJPY": "JPY=X", "GBPUSD": "GBPUSD=X", "AUDUSD": "AUDUSD=X", "NZDUSD": "NZDUSD=X",
            "USDCAD": "CAD=X", "USDCHF": "CHF=X", "EURJPY": "EURJPY=X", "AUDJPY": "AUDJPY=X", "EURGBP": "EURGBP=X",
            "USDCNH": "CNH=X|CNY=X", "USDCNY": "CNH=X|CNY=X", "USDKRW": "KRW=X", "USDTWD": "TWD=X", "USDINR": "INR=X",
            "USDSGD": "SGD=X", "USDIDR": "IDR=X", "USDPHP": "PHP=X", "USDTHB": "THB=X", "USDMYR": "MYR=X",
            "USDHKD": "HKD=X"}
IV_TENORS = [("1W", 4, 10), ("2W", 11, 20), ("1M", 21, 45), ("2M", 46, 75), ("3M", 76, 110), ("6M", 150, 215), ("1Y", 330, 400)]
IV_KEEP = 12       # DTCC days of observations kept
IV_BACKFILL = 10   # DTCC days fetched for the table on its first run
IV_FIELDS = ["date", "pair", "days", "kind", "delta", "value"]
IV_RANGE = ["5d"]  # Yahoo 5-minute bars: "1mo" when a day older than four days is being priced
IV_FLOOR = {"atm": 0.0015, "wing": 0.0020}  # error floors in vol: the mix of expiries inside a tenor shifts a median this much
_BARS = {}
USD_RATE = []      # the US 3-month bill yield, read once
IRX_HIST = None    # A16 PY05: {NY date: 3-month bill yield} for dating backfills, read once


def _ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _black(F, K, sd, call):
    """Undiscounted Black price; sd = vol x sqrt(T)."""
    if sd <= 0:
        return max(0.0, (F - K) if call else (K - F))
    d1 = (math.log(F / K) + 0.5 * sd * sd) / sd
    d2 = d1 - sd
    return F * _ncdf(d1) - K * _ncdf(d2) if call else K * _ncdf(-d2) - F * _ncdf(-d1)


def _solve_sd(target, price):
    """The total stdev at which price(sd) = target (price rises with sd); None when no vol reprices it."""
    lo, hi = 1e-5, 1.5
    if not price(lo) < target < price(hi):
        return None
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if price(mid) > target:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def iv_print(r, base, quote):
    """One vanilla row -> (call on base, strike, base notional, premium, premium in base ccy, exec ts, expiry ts).
    Leg 2 notional = Leg 1 x strike on every row, so the legs give the base amount and the strike as quote per
    base; call/put amounts are sometimes rounded, so only their currencies are used (for the side)."""
    legs = {}
    for amt, ccy in ((r.get("Notional amount-Leg 1"), r.get("Notional currency-Leg 1")),
                     (r.get("Notional amount-Leg 2"), r.get("Notional currency-Leg 2"))):
        if "+" in (amt or ""):  # capped block size: the premium belongs to a larger trade
            return None
        v = num(amt)
        if v and ccy:
            legs[ccy.strip()] = v
    prem_raw, pccy = r.get("Option Premium Amount") or "", (r.get("Option Premium Currency") or "").strip()
    prem = num(prem_raw)
    if "+" in prem_raw or not prem or prem <= 0 or pccy not in (base, quote) or not legs.get(base) or not legs.get(quote):
        return None
    cc, pc = (r.get("Call currency") or "").strip(), (r.get("Put currency") or "").strip()
    call = True if (cc == base or pc == quote) else False if (pc == base or cc == quote) else None
    if call is None:
        return None
    try:
        t_ex = dt.datetime.fromisoformat((r.get("Execution Timestamp") or "")[:19]).replace(tzinfo=dt.timezone.utc)
        t_exp = dt.datetime.fromisoformat((r.get("Expiration Date") or "")[:10] + "T15:00:00").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None
    return (call, legs[quote] / legs[base], legs[base], prem, pccy == base, t_ex.timestamp(), t_exp.timestamp())


def iv_spot(pair, ts):
    """The latest Yahoo 5-minute close at or before an execution time, no older than 30 minutes; else None.
    (A14 PY01: the nearest close could be one after the trade, and the first bar of the day had no earlier one.)"""
    if pair not in _BARS:
        bars = []
        for sym in IV_YAHOO[pair].split("|"):
            try:
                meta, rows = yahoo_chart(sym, rng=IV_RANGE[0], interval="5m")
                bars = [(r[0] + 300, r[4]) for r in rows if r[4]]
            except Exception:  # noqa: BLE001
                bars = []
            if len(bars) > 50:
                break
        _BARS[pair] = ([b[0] for b in bars], [b[1] for b in bars])
        time.sleep(0.15)
    times, px = _BARS[pair]
    if not times:
        return None
    j = bisect.bisect_right(times, ts) - 1  # times are bar close times (start + 300 s)
    return px[j] if j >= 0 and ts - times[j] <= 1800 else None


def usd_rate():
    """The US 3-month bill yield from Yahoo (^IRX), as a decimal; 4% when it cannot be read. Used to discount premiums."""
    if not USD_RATE:
        try:
            v = float(yahoo_chart("^IRX", rng="5d")[0].get("regularMarketPrice")) / 100
            USD_RATE.append(v if 0 < v < 0.15 else 0.04)
        except Exception:  # noqa: BLE001
            USD_RATE.append(0.04)
    return USD_RATE[0]


def usd_rate_before(day):
    """A16 PY05: the 3-month bill yield of the last NY session before `day` (an ISO date), so a backfilled print is
    discounted at the rate known then, not at the run's rate; the run's rate when no history is held."""
    global IRX_HIST
    if IRX_HIST is None:
        IRX_HIST = {}
        try:
            for t, _o, _h, _l, c, _v in yahoo_chart("^IRX", rng="2y")[1]:
                if 0 < c / 100 < 0.15:
                    IRX_HIST[dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat()] = c / 100
        except Exception:  # noqa: BLE001
            pass
    prior = [d for d in IRX_HIST if d < day]
    return IRX_HIST[max(prior)] if prior else usd_rate()


def _median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if len(xs) % 2 else 0.5 * (xs[len(xs) // 2 - 1] + xs[len(xs) // 2])


def iv_observe(day_prints, carry_hist):
    """New days' prints -> observation rows (date, pair, days, kind, delta, value).
    S = an at-the-money straddle: a call and a put with the same strike, expiry and size, dealt within two
        minutes. Put-call parity gives the forward (F = K + (call - put) / DF) and the sum of the two premiums
        gives the vol, so an error in the spot timing cancels.
    F = that straddle's forward drift a year, ln(F / spot) / T: the rate of the quote currency less the base's.
    C, P = a single call or put, priced off spot x exp(drift x T) with the pair's median drift.
    Premiums are paid up front, so each is divided by the quote currency's discount factor before Black is
    inverted: the US bill yield for a USD quote, and that yield plus the USD pair's drift for any other."""
    obs, strads, singles = [], [], []
    for iso, prints in day_prints.items():
        for pair, rows in prints.items():
            seen, uniq = set(), []
            for x in sorted(rows, key=lambda x: x[5]):
                key = (x[0], round(x[1], 8), round(x[2]), round(x[3], 2), x[4], x[6])  # the same trade reported twice
                if key not in seen:
                    seen.add(key); uniq.append(x)
            puts, used = [x for x in uniq if not x[0]], set()
            for c in (x for x in uniq if x[0]):
                best = None
                for q in puts:
                    if q in used or q[6] != c[6] or abs(q[5] - c[5]) > 120:
                        continue
                    if abs(math.log(q[1] / c[1])) > 2e-4 or abs(math.log(q[2] / c[2])) > 0.01:
                        continue
                    if best is None or abs(q[5] - c[5]) < abs(best[5] - c[5]):
                        best = q
                if best is None:
                    continue
                used.add(best); used.add(c)
                T = (c[6] - c[5]) / (365 * 86400.0)
                s = iv_spot(pair, c[5])
                if not s or not 3 <= T * 365 <= 400:
                    continue
                cu, pu = (c[3] * s if c[4] else c[3]) / c[2], (best[3] * s if best[4] else best[3]) / best[2]
                strads.append((iso, pair, T, s, c[1], cu, pu))
                drift = math.log(max(c[1] + cu - pu, 1e-12) / s) / T  # discounting moves this by a few basis points only
                if T * 365 >= 6 and abs(drift) < 0.25:
                    obs.append([iso, pair, round(T * 365, 1), "F", 0.0, round(drift, 5)])
            singles += [(iso, pair, x) for x in uniq if x not in used]
    # A14 PY02: each day's carry is the median of the forwards observed up to and including that day; pooled over
    # a whole backfill, later days moved the forwards, deltas and vols of earlier ones.
    carry_rows = [r for r in list(carry_hist) + obs if r[3] == "F"]
    drift_for_day = {}
    for day in day_prints:
        pool = {}
        for row in carry_rows:
            if row[0] <= day:
                pool.setdefault(row[1], []).append(float(row[5]))
        drift_for_day[day] = {pair: _median(d) for pair, d in pool.items() if len(d) >= 3}

    def quote_rate(pair, drift, day):
        q = pair[3:]
        r = usd_rate_before(day)
        if q == "USD":
            return r
        q = "CNY" if q == "CNH" else q
        return r + drift.get("USD" + q, 0.0) - drift.get(q + "USD", 0.0)

    for iso, pair, T, s, K, cu, pu in strads:
        drift = drift_for_day[iso]
        df = math.exp(-quote_rate(pair, drift, iso) * T)
        F = K + (cu - pu) / df
        if F <= 0 or abs(math.log(F / K)) > 0.03:
            continue
        sd = _solve_sd((cu + pu) / df, lambda v: _black(F, K, v, True) + _black(F, K, v, False))
        vol = sd / math.sqrt(T) if sd else None
        if vol and 0.01 < vol < 0.8:
            obs.append([iso, pair, round(T * 365, 1), "S", 0.0, round(vol, 5)])
    for iso, pair, x in singles:
        drift = drift_for_day[iso]
        T = (x[6] - x[5]) / (365 * 86400.0)
        s = iv_spot(pair, x[5])
        if not s or not 3 <= T * 365 <= 400:
            continue
        F = s * math.exp(drift.get(pair, 0.0) * T)
        pu, K, call = (x[3] * s if x[4] else x[3]) / x[2] / math.exp(-quote_rate(pair, drift, iso) * T), x[1], x[0]
        if abs(math.log(K / F)) > 0.12:
            continue
        sd = _solve_sd(pu, lambda v: _black(F, K, v, call))
        vol = sd / math.sqrt(T) if sd else None
        if not vol or not 0.01 < vol < 0.8:
            continue
        d1 = (math.log(F / K) + 0.5 * sd * sd) / sd
        obs.append([iso, pair, round(T * 365, 1), "C" if call else "P",
                    round(_ncdf(d1) if call else _ncdf(d1) - 1, 3), round(vol, 5)])
    return obs


def _med_se(xs, floor=0.0):
    """Median, its standard error (from the interquartile range, never under the floor; None under 5 values), count."""
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return None, None, 0
    med = xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])
    if n < 5:
        return med, None, n
    q = lambda f: xs[min(n - 1, max(0, int(round(f * (n - 1)))))]
    return med, math.hypot(1.2533 * (q(0.75) - q(0.25)) / 1.349 / math.sqrt(n), floor), n


CB_COUNTRY = {"USD": "United States", "EUR": "Euro area", "GBP": "United Kingdom", "JPY": "Japan", "CHF": "Switzerland",
              "CAD": "Canada", "AUD": "Australia", "NZD": "New Zealand"}
CB_MORNING = {"JPY", "AUD", "NZD"}  # announced before London opens, so nearly all of that UTC day's prints come after it


def cb_decisions():
    """{currency: [decision dates]} from the Countries tab calendar, or None when it cannot be read."""
    try:
        ms = k_meetings(get(RAW_GH + "main/countries/calendar.csv", timeout=40).decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return None
    out = {ccy: [d.isoformat() for d in ms.get(country, [])] for ccy, country in CB_COUNTRY.items()}
    return out if all(out.values()) else None


def after_decision(pair, days, cb):
    """The days, newest first, whose prints all come after the last central bank decision of either currency. A one-week
    option bought before a decision pays for that day's move and one bought after does not, so the two are never pooled:
    on 22 Dec 2026 a pool across the Bank of Japan printed USDJPY 1W at 7.3 when it had traded 5.3 and 4.3 since."""
    if cb is None:
        return []
    past = [(d, ccy in CB_MORNING) for ccy in (pair[:3], pair[3:]) for d in cb.get(ccy, []) if min(days) <= d <= max(days)]
    return sorted((x for x in days if all(x > d or (x == d and morning) for d, morning in past)), reverse=True)


def iv_table(obs, cuts=None, cb=None):
    """Observation history -> the table lines of section D. cuts = {date: 'HH:MMZ'} for a day read from the
    intraday files, printed beside the date the prints run to. cb = {currency: [central bank decision dates]}."""
    dates = sorted({r[0] for r in obs})
    if not dates:
        return ["Implied vol from DTCC premiums: no usable prints"]
    last, prev = dates[-1], (dates[-2] if len(dates) > 1 else None)
    w5, p5 = set(dates[-5:]), set(dates[-10:-5])
    asof = last + (f" {cuts[last]}" if cuts and cuts.get(last) else "")
    out = [f"Implied vol from DTCC option premiums (vanilla and NDO prints to {asof}; vol in %, (n) = prints; ATM = "
           "straddles, with the forward from put-call parity, plus single prints of 0.40-0.60 delta; ± = one standard "
           "error; ~ = 5-day pool, or for 1W and 2W the newest days that hold 4 prints, never across a central bank decision "
           "of either currency; thin = under 4 such prints, so no figure: use the next tenor; RR25 = 0.15-0.35 delta calls minus puts, 21-110 days, 5-day pool, + = base-currency "
           "calls over; BF25 = the wings' average minus ATM; fwd = parity-implied forward drift a year; * = a change "
           "beyond two standard errors, anything else is noise; a US-reported sample, not a broker run):"]
    n_pairs = 0
    for pair in WATCH:
        rows = [r for r in obs if r[1] == pair]
        atm_all = [float(r[5]) for r in rows if r[3] == "S" or (r[3] in "CP" and 0.40 <= abs(float(r[4])) <= 0.60)]
        if len(atm_all) < 5:
            continue
        mid = _med_se(atm_all)[0]
        ok = lambda v: 0.5 * mid <= v <= 2.0 * mid  # drops package legs whose premium is not their own

        def atm(lo, hi, ds):
            return _med_se([float(r[5]) for r in rows if r[0] in ds and lo <= float(r[2]) <= hi and ok(float(r[5]))
                            and (r[3] == "S" or (r[3] in "CP" and 0.40 <= abs(float(r[4])) <= 0.60))], IV_FLOOR["atm"])

        def wing(kind, ds):
            return _med_se([float(r[5]) for r in rows if r[0] in ds and r[3] == kind and 21 <= float(r[2]) <= 110
                            and 0.15 <= abs(float(r[4])) <= 0.35 and ok(float(r[5]))], IV_FLOOR["wing"])

        def change(a, b):
            """a - b in vol points with a star when it is beyond two standard errors; '' when either is thin."""
            if a[0] is None or b[0] is None or a[1] is None or b[1] is None:
                return None
            d = (a[0] - b[0]) * 100
            return f"{d:+.2f}" + ("*" if abs(d) > 200 * math.sqrt(a[1] ** 2 + b[1] ** 2) else "")

        g10 = pair[:3] in PRIO and pair[3:] in PRIO
        day = {last} if g10 else w5
        cells = []
        for name, lo, hi in IV_TENORS:
            m, se, n = atm(lo, hi, day)
            pool = ""
            if g10 and n < 4:
                pool = "~"
                if hi > 20:
                    m, se, n = atm(lo, hi, w5)
                else:
                    m, se, n = None, None, 0
                    recent = after_decision(pair, w5, cb)
                    for k in range(1, len(recent) + 1):
                        m, se, n = atm(lo, hi, set(recent[:k]))
                        if n >= 4:
                            break
                    if n < 4:
                        cells.append(f"{name} thin ({n})")
            if n < 4:
                continue
            cells.append(f"{name} {m * 100:.1f}{pool}" + (f" ±{se * 100:.1f}" if se is not None and name in ("1M", "3M") else "") + f" ({n})")
        if not any("thin" not in c for c in cells):
            continue
        drift = _med_se([float(r[5]) for r in rows if r[3] == "F"])
        name = "USDCNH/CNY" if pair == "USDCNY" else pair  # the repository reports offshore and onshore yuan under CNY
        line = name + ("" if g10 else " [5d]") + " | " + (f"fwd {drift[0] * 100:+.1f}%/y ({drift[2]} straddles)" if drift[2] >= 3 else "fwd = spot assumed") + " | ATM " + " · ".join(cells)
        ch = []
        if g10 and prev:
            c1 = change(atm(21, 45, {last}), atm(21, 45, {prev}))
            if c1:
                ch.append(f"1d {c1}")
        if p5:
            c5 = change(atm(21, 45, w5), atm(21, 45, p5))
            if c5:
                ch.append(f"5d on prior 5d {c5}")
        if ch:
            line += " | 1M chg " + ", ".join(ch)
        cw, pw = wing("C", w5), wing("P", w5)
        if cw[2] >= 5 and pw[2] >= 5:
            rr = (cw[0] - pw[0]) * 100
            line += f" | RR25 {rr:+.2f} ±{100 * math.sqrt(cw[1] ** 2 + pw[1] ** 2):.2f} ({cw[2]}c/{pw[2]}p)"
            if p5:
                c0, p0 = wing("C", p5), wing("P", p5)
                if c0[2] >= 5 and p0[2] >= 5:
                    d = rr - (c0[0] - p0[0]) * 100
                    star = "*" if abs(d) > 200 * math.sqrt(cw[1] ** 2 + pw[1] ** 2 + c0[1] ** 2 + p0[1] ** 2) else ""
                    line += f", chg {d:+.2f}{star}"
            a = atm(21, 110, w5)
            bf = (0.5 * (cw[0] + pw[0]) - a[0]) * 100 if a[2] >= 5 else None
            if bf is not None and bf > 0:
                line += f" | BF25 {bf:.2f}"
        m1 = atm(21, 45, w5)
        rv = RVOL.get(pair) or RVOL.get(pair.replace("CNY", "CNH"))
        if m1[2] >= 4 and rv and rv == rv and 0.4 * m1[0] * 100 <= rv <= 2.5 * m1[0] * 100:  # a wilder gap is a bad Yahoo bar
            line += f" | 1M less 20d realised {m1[0] * 100 - rv:+.1f}"
        out.append(line)
        n_pairs += 1
    if not n_pairs:
        out.append("no pair with enough prints")
    return out


def iv_update(outdir, day_prints, redo=(), cuts=None):
    """Add the new days' observations to dtcc_iv_obs.csv, keep IV_KEEP DTCC days, return the table lines.
    Each processed day also gets one marker row (kind D), so a day without a usable print is not fetched again.
    redo = days whose stored observations came from the intraday files and are replaced by day_prints."""
    path = os.path.join(outdir, "dtcc_iv_obs.csv")
    hist = [[r[k] for k in IV_FIELDS] for r in csv.DictReader(open(path))] if os.path.exists(path) else []
    hist = [r for r in hist if not (r[0] in redo and r[0] in day_prints)]
    new = {d: p for d, p in day_prints.items() if d not in {r[0] for r in hist}}
    if new:
        IV_RANGE[0] = "1mo" if (NOW.date() - dt.date.fromisoformat(min(new))).days > 4 else "5d"
        hist += iv_observe(new, hist) + [[d, "-", 0, "D", 0, 0] for d in new]
    keep = set(sorted({r[0] for r in hist})[-IV_KEEP:])
    hist = sorted((r for r in hist if r[0] in keep), key=lambda r: (r[0], r[1], r[3]))
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(IV_FIELDS); w.writerows(hist)
    return iv_table(hist, cuts, cb_decisions())


def dtcc_summarise(day, rows=None):
    """One day's new trades -> per-pair option stats, NDF stats, strike buckets and vanilla prints with premiums.
    rows = the day's rows when they come from the intraday files; otherwise the full-day file is read."""
    if rows is None:
        rows = csv.DictReader(io.TextIOWrapper(dtcc_file(day), encoding="utf-8", errors="replace"))
    opt, ndf, strikes, prints = {}, {}, {}, {}
    for r in rows:
        if r.get("Action type") != "NEWT" or r.get("Event type") != "TRAD":
            continue
        fisn = r.get("UPI FISN") or ""
        parts = fisn.split()
        if len(parts) < 4:
            continue
        a, b = parts[-2], parts[-1]
        if len(a) != 3 or len(b) != 3:
            continue
        base, quote = mkt_pair(a, b)
        pair = base + quote
        usd = None
        legs = (("Notional amount-Leg 1", "Notional currency-Leg 1"), ("Notional amount-Leg 2", "Notional currency-Leg 2"),
                ("Call amount", "Call currency"), ("Put amount", "Put currency"))
        for amt, ccy in legs:
            if r.get(ccy) == "USD" and num(r.get(amt)):
                usd = num(r.get(amt)); break
        if usd is None:  # crosses: convert a G10 leg at a rough fixed rate (ranking only)
            for amt, ccy in legs:
                if r.get(ccy) in APPROX_USD and num(r.get(amt)):
                    usd = num(r.get(amt)) * APPROX_USD[r.get(ccy)]; break
        if usd is not None and usd > MAX_TRADE_USD:
            usd = None
        if "/Fwd NDF" in fisn:
            ccy = a if a != "USD" else b
            s = ndf.setdefault(ccy, [0, 0.0])
            s[0] += 1; s[1] += usd or 0
            continue
        if "/O " not in fisn:
            continue
        typ = parts[1] if len(parts) > 1 else "?"
        s = opt.setdefault(pair, {"n": 0, "usd": 0.0, "call": 0.0, "put": 0.0, "exotic": 0})
        s["n"] += 1; s["usd"] += usd or 0
        if typ in ("Bar", "Dig", "DigBar", "Targ"):
            s["exotic"] += 1
        cc, pc = r.get("Call currency"), r.get("Put currency")
        side = "call" if (cc == base or pc == quote) else "put" if (pc == base or cc == quote) else None
        if side and usd:
            s[side] += usd
        if typ in ("Van", "NDO") and pair in IV_YAHOO:
            pr = iv_print(r, base, quote)
            if pr:
                prints.setdefault(pair, []).append(pr)
        k = num(r.get("Strike Price"))
        kp = (r.get("Strike price currency/currency pair") or "").replace(" ", "")
        exp = (r.get("Expiration Date") or "")[:10]
        if k and kp and usd and typ in ("Van", "NDO") and exp:
            if kp.startswith(quote + "/") and k > 0:
                k = 1 / k
            dp = 2 if quote in ("JPY", "INR", "TWD", "PHP", "THB") else 0 if quote in ("KRW", "IDR") else 4
            key = (pair, round(k, dp), exp)
            strikes[key] = strikes.get(key, 0.0) + usd
    return opt, ndf, strikes, prints


def section_d(outdir, backfill_days=22):
    out = ["## D. FX OPTIONS AND NDFs (DTCC swap data repository: US-reported new trades only, a sample of the "
           "market; UTC days, and the day that is ending comes from the intraday files, see the Latest line; "
           "notionals capped by DTCC on block trades, so totals are floors)"]
    dpath, spath = os.path.join(outdir, "dtcc_daily.csv"), os.path.join(outdir, "dtcc_strikes.csv")
    daily = list(csv.DictReader(open(dpath))) if os.path.exists(dpath) else []
    strikes = list(csv.DictReader(open(spath))) if os.path.exists(spath) else []
    # a day stored from the intraday files (marker row of kind "part") is fetched again, and replaced only if that works
    part = {r["date"] for r in daily if r["kind"] == "part"}
    have = {r["date"] for r in daily} - part
    utc_today = NOW.date()
    # business days back from the most recent US date
    us_today = (NOW - dt.timedelta(hours=5)).date()
    days, d = [], us_today
    while len(days) < backfill_days:
        if d.weekday() < 5 and not closed("FX", d):
            days.append(d)
        d -= dt.timedelta(days=1)
    latest, fetched, errors = None, 0, []
    ipath = os.path.join(outdir, "dtcc_iv_obs.csv")
    iv_have = ({r["date"] for r in csv.DictReader(open(ipath))} if os.path.exists(ipath) else set()) - part
    iv_days = {d.isoformat() for d in days[:IV_BACKFILL]}  # the implied vol table needs each recent day's prints once
    day_prints, redo = {}, set()
    limit = backfill_days if not daily else (6 if iv_have else IV_BACKFILL + 1)
    for day in days:  # newest first
        iso = day.isoformat()
        need_iv = iso in iv_days and iso not in iv_have
        if iso in have and not need_iv:
            latest = latest or iso
            continue
        if fetched >= limit:
            break
        cut = files = None
        try:
            if day == utc_today:  # its full-day file comes out after midnight UTC
                if NOW.hour < SLICE_FROM_HOUR:
                    continue  # too little of the day to set beside full days
                rows, cut, files = dtcc_slices(day)
                opt, ndf, stk, prints = dtcc_summarise(day, rows)
            else:
                try:
                    opt, ndf, stk, prints = dtcc_summarise(day)
                except urllib.error.HTTPError as e:
                    if e.code != 404 or day != utc_today - dt.timedelta(days=1):
                        raise
                    rows, cut, files = dtcc_slices(day)  # the first minutes after midnight UTC: the day is over, its file is not out
                    opt, ndf, stk, prints = dtcc_summarise(day, rows)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{iso} {type(e).__name__}")
            continue
        fetched += 1
        if iso in part:
            daily = [r for r in daily if r["date"] != iso]
            strikes = [r for r in strikes if r["date"] != iso]
            redo.add(iso)
        if need_iv:
            day_prints[iso] = prints
        if iso in have:
            continue
        latest = latest or iso if day == days[0] else latest
        for pair, s in opt.items():
            daily.append({"date": iso, "kind": "opt", "key": pair, "n": s["n"], "usd": round(s["usd"]),
                          "call": round(s["call"]), "put": round(s["put"]), "exotic": s["exotic"]})
        for ccy, (n, usd) in ndf.items():
            daily.append({"date": iso, "kind": "ndf", "key": ccy, "n": n, "usd": round(usd), "call": 0, "put": 0, "exotic": 0})
        daily.append({"date": iso, "kind": "day", "key": "ALL", "n": sum(s["n"] for s in opt.values()),
                      "usd": 0, "call": 0, "put": 0, "exotic": 0})
        if cut:
            daily.append({"date": iso, "kind": "part", "key": cut, "n": files, "usd": 0, "call": 0, "put": 0, "exotic": 0})
        for (pair, k, exp), usd in stk.items():
            strikes.append({"date": iso, "pair": pair, "strike": k, "expiry": exp, "usd": round(usd)})
        have.add(iso)
    dates = sorted({r["date"] for r in daily if r["kind"] == "day"})
    if not dates:
        out.append("D status: unavailable (" + ", ".join(errors[:3]) + ")")
        return out, None
    cutoff = dates[-30] if len(dates) > 30 else dates[0]
    daily = [r for r in daily if r["date"] >= cutoff]
    strikes = [r for r in strikes if r["date"] >= (dates[-15] if len(dates) > 15 else dates[0])]
    for path, rows, fields in ((dpath, daily, ["date", "kind", "key", "n", "usd", "call", "put", "exotic"]),
                               (spath, strikes, ["date", "pair", "strike", "expiry", "usd"])):
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    last = dates[-1]
    prior = dates[-21:-1]
    def series(kind, key, field):
        m = {r["date"]: float(r[field]) for r in daily if r["kind"] == kind and r["key"] == key}
        return m
    cuts = {r["date"]: r["key"] for r in daily if r["kind"] == "part"}
    span = (f"UTC day to {cuts[last]}, from the intraday files: the whole New York session, and the full-day file "
            "replaces it at the next build") if last in cuts else "UTC day, full-day file"
    out.append(f"Latest DTCC day: {last} ({span}) · history {len(dates)} days" +
               (f" · fetch errors: {', '.join(errors[:3])}" if errors else ""))
    out.append("Options by pair: pair | trades | USD notional (vs 20d avg) | base-call share of notional (20d avg) "
               "| barrier/digital trades")
    for pair in WATCH:
        usd, n, call, put, exo = (series("opt", pair, f) for f in ("usd", "n", "call", "put", "exotic"))
        if last not in usd:
            continue
        hist = [usd.get(d, 0.0) for d in prior]
        avg = sum(hist) / len(hist) if hist else 0
        cs = call[last] / (call[last] + put[last]) if (call[last] + put[last]) > 0 else None
        hc = [call.get(d, 0) for d in prior]; hp = [put.get(d, 0) for d in prior]
        cs20 = sum(hc) / (sum(hc) + sum(hp)) if (sum(hc) + sum(hp)) > 0 else None
        line = f"{pair} | {int(n[last])} | ${usd[last] / 1e9:.2f}bn" + (f" ({usd[last] / avg:.1f}x)" if avg else "")
        if cs is not None:
            line += f" | {pair[:3]} calls {cs * 100:.0f}%" + (f" (20d {cs20 * 100:.0f}%)" if cs20 is not None else "")
        line += f" | {int(exo[last])}"
        out.append(line)
    out.append("NDF volume: ccy | trades | USD notional (vs 20d avg)")
    for ccy in NDF_CCY:
        usd, n = series("ndf", ccy, "usd"), series("ndf", ccy, "n")
        if last not in usd:
            continue
        hist = [usd.get(d, 0.0) for d in prior]
        avg = sum(hist) / len(hist) if hist else 0
        out.append(f"USD{ccy} NDF | {int(n[last])} | ${usd[last] / 1e9:.2f}bn" + (f" ({usd[last] / avg:.1f}x)" if avg else ""))
    # strike magnets: vanilla strikes traded in the last 15 days, expiring in the next 14 days
    t0, t1 = NOW.date().isoformat(), (NOW + dt.timedelta(days=14)).date().isoformat()
    agg = {}
    for r in strikes:
        if t0 <= r["expiry"] <= t1 and r["pair"] in WATCH:
            try:  # A14 PY18: cached strikes come back from the CSV as text, new ones as floats; one key for both
                key = (r["pair"], float(r["strike"]), r["expiry"])
            except (TypeError, ValueError):
                continue
            agg[key] = agg.get(key, 0.0) + float(r["usd"])
    big = sorted(((v, k) for k, v in agg.items() if v >= (100e6 if k[0][:3] in PRIO and k[0][3:] in PRIO else 50e6)),
                 key=lambda x: x[0], reverse=True)  # ties: strikes can mix str and float, so sort on notional only
    out.append("Large strikes expiring in the next 14 days (traded in the last 15 DTCC days; USD notional, floors):")
    if not big:
        out.append("none above $100m (G10) / $50m (Asia)")
    per_pair = {}
    for v, (pair, k, exp) in big:
        if per_pair.get(pair, 0) >= 4:
            continue
        sp = SPOT.get(pair) or SPOT.get(pair.replace("CNY", "CNH"))
        try:
            far = bool(sp) and abs(float(k) / sp - 1) > STRIKE_MAX_AWAY
        except (TypeError, ValueError):
            far = False
        if far:
            continue  # no magnet inside 14 days, and it drops junk prints such as a 0.01 strike
        per_pair[pair] = per_pair.get(pair, 0) + 1
        away = f" · spot {fmt_level(sp)}, {(float(k) / sp - 1) * 100:+.1f}% away" if sp else ""
        out.append(f"{pair} {k} exp {exp}: ${v / 1e6:,.0f}m{away}")
        if sum(per_pair.values()) >= 24:
            break
    try:
        out += iv_update(outdir, day_prints, redo, cuts)
    except Exception as e:  # noqa: BLE001
        out.append(f"Implied vol from DTCC option premiums: unavailable ({type(e).__name__})")
    return out, last


# ---------------------------------------------------------------- E. headlines
def gn(q):
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q + " when:1d", "hl": "en-US", "gl": "US", "ceid": "US:en"})


MARKET_WORDS = re.compile(
    r"\b(fed|fomc|powell|warsh|rate|rates|yield|yields|treasur\w*|bond\w*|gilt\w*|jgb\w*|dollar|yen|yuan|renminbi|"
    r"rupee|rupiah|ringgit|peso|baht|korean won|currenc\w*|forex|fx|inflation|cpi|pce|payroll\w*|jobs|gdp|recession|"
    r"oil|brent|crude|opec\w*|lng|gas|gold|silver|copper|stock\w*|equit\w*|shares|market\w*|central bank|"
    r"boj|pboc|rbi|bok|ecb|boe|rba|mas|tariff\w*|intervention|kospi|nikkei|s&p|nasdaq|dow|hang seng|taiex|"
    r"economy|economic|fiscal|deficit|budget|sanction\w*|hike\w*|cut\w*|easing|tightening)\b", re.I)

FED = "https://www.federalreserve.gov/feeds/"
FED_WORDS = re.compile(r"\b(fed|fed's|fed’s|fomc|warsh|federal reserve|rate hikes?|rate cuts?|interest rates?)\b", re.I)
FED_PRESS = ("wsj.com", "cnbc.com", "bloomberg.com", "reuters.com", "ft.com", "nytimes.com", "washingtonpost.com")
FEEDS = [
    # (group, url or urls, cap[, hours looked back, title filter: True keeps every title, a pattern replaces MARKET_WORDS])
    ("Federal Reserve (Board speeches, testimony, monetary policy releases; last 72h)",  # sparse, so 72 hours, unfiltered
     (FED + "speeches.xml", FED + "testimony.xml", FED + "press_monetary.xml"), 6, 72, True),
    ("Fed-watcher press (WSJ, CNBC, Bloomberg, Reuters, FT, NYT, Washington Post)",  # one query a site: Google ignores site: in an OR chain
     tuple(gn(f'(Fed OR FOMC OR Warsh OR "Federal Reserve") site:{site}') for site in FED_PRESS), 12, 24, FED_WORDS),
    ("Fed, other sources", gn('(Fed OR FOMC OR Warsh OR Timiraos OR "Fed\'s") (rates OR inflation OR policy)'), 6, 24, FED_WORDS),
    ("Reuters markets", gn("site:reuters.com/markets/currencies OR site:reuters.com/markets/rates-bonds OR site:reuters.com/markets/asia OR site:reuters.com/markets/us OR site:reuters.com/business/energy"), 8),
    ("Reuters business and world", gn("site:reuters.com (economy OR central bank OR tariffs OR sanctions)"), 5),
    ("Bloomberg markets", gn("site:bloomberg.com markets"), 6),
    ("Asia central banks and FX", gn('("Bank of Japan" OR BOJ OR PBOC OR "People\'s Bank of China" OR "Bank of Korea" OR "Reserve Bank of India" OR "Monetary Authority of Singapore") (rate OR currency OR yen OR yuan OR won OR rupee OR policy OR intervention)'), 6),
    ("Energy", gn("(OPEC OR Brent OR crude OR LNG) (prices OR supply OR output)"), 4),
    ("FT markets", "https://www.ft.com/markets?format=rss", 5),
    ("Nikkei Asia", "https://asia.nikkei.com/rss/feed/nar", 5),
    ("CNBC markets", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258", 5),
    ("WSJ markets", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain", 5),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_marketpulse", 4),
]


def section_e():
    out = ["## E. HEADLINES (RSS, last 24h; headlines are leads, not facts; a line without a link came through Google "
           "News, whose links cannot be fetched: search its title to reach the source)"]
    seen, total, failed = set(), 0, []
    for group, urls, cap, *opt in FEEDS:
        since = NOW - dt.timedelta(hours=opt[0] if opt else 24)
        words = opt[1] if len(opt) > 1 else MARKET_WORDS
        keep_all = words is True
        roots = []
        for url in ((urls,) if isinstance(urls, str) else urls):
            try:
                roots.append(ET.fromstring(get(url, timeout=25)))
            except Exception as e:  # noqa: BLE001
                failed.append(f"{group.split(' (')[0]} ({type(e).__name__})")
        items = []
        for it in (i for root in roots for i in root.iter("item")):
            title = html.unescape((it.findtext("title") or "").strip())
            link = (it.findtext("link") or "").strip()
            pub = it.findtext("pubDate") or ""
            try:
                when = email.utils.parsedate_to_datetime(pub)
                if when.tzinfo is None:
                    when = when.replace(tzinfo=dt.timezone.utc)
            except Exception:  # noqa: BLE001
                continue
            if not since <= when <= NOW or (len(title) < 25 and not keep_all):
                continue
            if "Stock Price & Latest News" in title or "Trending News" in title or not (keep_all or words.search(title)):
                continue
            src = ""
            s = it.find("source")
            if s is not None and s.text:
                src = s.text.strip()
                title = re.sub(r"\s+-\s+" + re.escape(src) + r"$", "", title)
            key = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()[:80]
            if key in seen:
                continue
            seen.add(key)
            items.append((when, title, src, link))
        items.sort(reverse=True)
        if items:
            out.append(f"### {group}")
        for when, title, src, link in items[:cap]:
            # a Google News link is a redirect no fetch tool can open, and 250 bytes a line: print the others only
            tail = "" if link.startswith("https://news.google.com/") or not link else f" · {link}"
            out.append(f"- {when.astimezone(SGT):%d %b %H:%M} SGT · {src or group.split(' (')[0]} · {title}{tail}")
            total += 1
    out.append(f"E status: {total} headlines" + (f" · failed: {', '.join(failed)}" if failed else ""))
    return out, total


# ---------------------------------------------------------------- F. disclosed shorts JP/AU
QUIVAD = "https://www.quivad.com/api/positions.jsonl.gz"  # keyless republication of regulator short registers


def section_f(outdir, top=8):
    """JFSA (Japan, fund-level, >=0.5% of shares) and ASIC (Australia, aggregate per stock) disclosed shorts."""
    out = ["## F. DISCLOSED SHORTS JP/AU (QuiVad from JFSA and ASIC registers; single-name crowding, not index positioning)"]
    try:
        raw = get(QUIVAD, timeout=60)
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        rows = [json.loads(l) for l in raw.decode().splitlines() if l.strip()]
    except Exception as e:  # noqa: BLE001
        out.append(f"F status: failed ({type(e).__name__})")
        return out, 0
    today = NOW.astimezone(SGT).date()
    wk = (today - dt.timedelta(days=7)).isoformat()
    hist_path = os.path.join(outdir, "shorts_history.csv")
    hist = {}
    if os.path.exists(hist_path):
        for r in csv.DictReader(open(hist_path)):
            hist.setdefault((r["market"], r["company"]), []).append((r["date"], float(r["pct"])))

    def prior(mkt, co):
        old = [v for d, v in sorted(hist.get((mkt, co), [])) if d <= wk]
        return old[-1] if old else None

    keep = []
    jp, au = {}, {}
    for r in rows:
        if r.get("unit") != "percent" or r.get("size") is None:
            continue
        if r["market"] == "jp":
            c = jp.setdefault(r["company"], {"pct": 0.0, "funds": 0, "last": ""})
            c["pct"] += r["size"]; c["funds"] += 1
            c["last"] = max(c["last"], r.get("disclosed_on") or "")
        elif r["market"] == "au" and r.get("aggregated") and " ETF" not in r["company"]:
            au[r["company"]] = {"pct": r["size"], "last": r.get("disclosed_on") or ""}
    n_total = len(jp) + len(au)

    def chg(mkt, co, pct):
        p = prior(mkt, co)
        return f" (1w {pct - p:+.2f})" if p is not None else ""

    def builders(mkt, book):
        moves = [(v["pct"] - prior(mkt, co), co, v["pct"]) for co, v in book.items() if prior(mkt, co) is not None]
        moves = [m for m in sorted(moves, reverse=True) if m[0] >= 0.5][:top]
        if not hist:
            return "Biggest 1w build-ups: history starts today, first read in 7 days."
        return "Biggest 1w build-ups (top-60 names): " + ("; ".join(f"{co} {d:+.2f} to {v:.2f}%" for d, co, v in moves) or "none of 0.5 points or more")

    if jp:
        latest = max(c["last"] for c in jp.values())
        out.append(f"### Japan (JFSA, fund positions of 0.5% or more, register as of {latest}): {len(jp)} names")
        ranked = sorted(jp.items(), key=lambda kv: -kv[1]["pct"])[:top]
        out.append("Most shorted (sum of disclosed fund shorts, % of shares | funds): " + "; ".join(
            f"{co} {c['pct']:.2f}%{chg('jp', co, c['pct'])} | {c['funds']}" for co, c in ranked))
        out.append(builders("jp", jp))
        keep += [("jp", co, c["pct"]) for co, c in sorted(jp.items(), key=lambda kv: -kv[1]["pct"])[:60]]
    if au:
        latest = max(c["last"] for c in au.values())
        out.append(f"### Australia (ASIC aggregate short positions, as of {latest}): {len(au)} stocks")
        ranked = sorted(au.items(), key=lambda kv: -kv[1]["pct"])[:top]
        out.append("Most shorted (% of shares): " + "; ".join(f"{co} {c['pct']:.2f}%{chg('au', co, c['pct'])}" for co, c in ranked))
        out.append(builders("au", au))
        keep += [("au", co, c["pct"]) for co, c in sorted(au.items(), key=lambda kv: -kv[1]["pct"])[:60]]
    # history: today's top 60 per market, 120 days kept
    cutoff = (today - dt.timedelta(days=120)).isoformat()
    lines = [(d, m, co, v) for (m, co), lst in hist.items() for d, v in lst if cutoff <= d < today.isoformat()]
    lines += [(today.isoformat(), m, co, round(v, 4)) for m, co, v in keep]
    with open(hist_path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "market", "company", "pct"]); w.writerows(sorted(lines))
    out.append(f"F status: {len(jp)} JP + {len(au)} AU names")
    return out, n_total


# ---------------------------------------------------------------- G. weekly fundamentals pack
def section_g(path):
    """Copy in the weekly fundamentals pack (built Sundays by scripts/fundpack/fundpack.py)."""
    if not os.path.exists(path):
        return ["## G. FUNDAMENTALS (weekly)", f"Fund pack: not found ({path})"], "missing"
    age = (time.time() - os.path.getmtime(path)) / 86400
    built = dt.datetime.fromtimestamp(os.path.getmtime(path), SGT)
    if age > 9:
        return ["## G. FUNDAMENTALS (weekly)", f"Fund pack: stale ({built:%d %b %Y}); skip section G"], f"stale {built:%d %b}"
    body = open(path).read().rstrip().replace("\n## ", "\n### ")
    return ["## G. FUNDAMENTALS (weekly; slow anchor, never a trigger; follow its own HOW TO USE)", body], f"{built:%d %b}"


# ---------------------------------------------------------------- H. credit filter and Fed-cycle stage (R22)
MONTH_CODES = "FGHJKMNQUVXZ"


def fred_series(sid, start):
    # FRED stalls (no answer, no error) on a request without an Accept header, so it gets its own headers and a short timeout
    # FRED's graph CSV answers 403 to cloud addresses since 19 Dec 2026 (CREDIT and FUNDING were n/a); the last two
    # tries ask ALFRED, the St. Louis Fed's vintage service, for the same series (current vintage, same values).
    hosts = ("fred.stlouisfed.org/graph/fredgraph", "fred.stlouisfed.org/graph/fredgraph", "alfred.stlouisfed.org/graph/alfredgraph")
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(f"https://{hosts[i]}.csv?id={sid}&cosd={start}", headers={"User-Agent": "curl/8.5.0", "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=12) as r:
                t = r.read().decode()
            if not t.startswith("observation_date,"):
                raise ValueError(f"{sid}: unexpected answer from {hosts[i]}")
            break
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2.0)
    else:
        raise last
    rows = []
    for ln in t.splitlines()[1:]:
        d, _, v = ln.partition(",")
        try:
            rows.append((d, float(v)))
        except ValueError:
            continue
    return rows


def _asof(rows, day):
    """Last value on or before an ISO day."""
    out = None
    for d, v in rows:
        if d > day:
            break
        out = v
    return out


def credit_state(vix_z, d6_bp):
    """Book rule (Willer and Saunders ch. 3): a VIX +2 sigma spike carries information only when HY spreads are wider over six months."""
    if vix_z is None or d6_bp is None or not all(map(math.isfinite, (vix_z, d6_bp))):
        return "n/a"
    if vix_z >= 2.0:
        return "confirmed" if d6_bp > 0 else "unconfirmed"
    return "calm-wider" if d6_bp >= 50 else "calm"


def cycle_stage(last_dir, months_since, p6, p12):
    """last_dir +1 hike, -1 cut, 0 none on record; p6/p12 = bp priced by fed funds futures 6 and 12 months out."""
    recent = last_dir != 0 and months_since is not None and months_since <= 9
    if recent and last_dir > 0 and (p6 is None or p6 > -25):
        return "late-hiking" if (p12 is not None and p12 < 25) else "hiking"
    if recent and last_dir < 0 and (p6 is None or p6 < 25):
        return "late-easing" if (p12 is not None and p12 > -25) else "easing"
    if p6 is not None and p6 >= 25:
        return "pre-hike"
    if p6 is not None and p6 <= -25:
        return "pre-cut"
    return "hold"


CYCLE_PRIOR = {
    "pre-hike": "payers work from about 3 months before the first hike; USD prior none",
    "hiking": "payers work until the last hike is in",
    "late-hiking": "receivers start around the last hike",
    "hold": "no cycle prior",
    "pre-cut": "receivers work from about 3 months before the first cut; USD fell about 4% into the first cut",
    "easing": "receivers work until one cut is left; USD sideways after the first cut (up if a soft landing)",
    "late-easing": "the easy receiving trade ends with the last cut",
}


def funding_lines():
    """FUNDING and liquidity lines (added 13 Dec 2026, R82 part C, Fable Takeaways): US money-market plumbing, IG/EM credit and
    bank/private-credit equity proxies from FRED and Yahoo, with a mechanical state. Evidence only, never a gate.
    Every input carries its observation date: a series older than its allowance is printed "stale by N d" and left out of
    the state, and the state says how many of the nine checks it rests on (none -> n/a, some missing -> partial)."""
    today = NOW.date()
    start = (today - dt.timedelta(days=60)).isoformat()
    sids = ("SOFR", "SOFR99", "IORB", "RRPONTSYD", "RPONTTLD", "WRESBAL", "BAMLC0A0CM", "BAMLEMCBPIOAS", "BAMLH0A0HYM2", "DCPF3M", "DTB3")

    def get1(sid):
        try:
            return fred_series(sid, start)
        except Exception:  # noqa: BLE001
            return []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:  # FRED can take ~8 s a request; run them side by side
        f = dict(zip(sids, ex.map(get1, sids)))
    stale = {}

    def age(day):
        return (today - dt.date.fromisoformat(day)).days if day else None

    def fresh(sid, allow=5):
        """Last (date, value) of a FRED series if it is within `allow` calendar days of today, else None (noted as stale)."""
        if not f[sid]:
            stale[sid] = "missing"
            return None
        d, v = f[sid][-1]
        if sid == "IORB":  # IORB is published with future-dated rows; take the value in force today
            past = [(dd, vv) for dd, vv in f[sid] if dd <= today.isoformat()]
            if not past:
                stale[sid] = "missing"
                return None
            d, v = past[-1]
        if age(d) > allow:
            stale[sid] = f"stale by {age(d)} d"
            return None
        return d, v

    def chg(sid, days, allow=5):
        x = fresh(sid, allow)
        if x is None:
            return None
        d, v = x
        b = _asof(f[sid], (dt.date.fromisoformat(d) - dt.timedelta(days=days)).isoformat())
        return None if b is None else v - b

    def at(sid, day):
        return _asof(f[sid], day) if f[sid] and day else None

    sx, ix, s99x = fresh("SOFR"), fresh("IORB"), fresh("SOFR99")
    sd, sofr = sx if sx else (None, None)
    iorb = ix[1] if ix else None
    spr = (sofr - at("IORB", sd)) * 100 if sofr is not None and ix and at("IORB", sd) is not None else None
    tail = (s99x[1] - sofr) * 100 if s99x and sofr is not None and s99x[0] == sd else None
    spr20 = None
    if sd:
        w = [(v - at("IORB", d)) * 100 for d, v in f["SOFR"] if d >= (dt.date.fromisoformat(sd) - dt.timedelta(days=28)).isoformat() and at("IORB", d) is not None]
        spr20 = sum(w) / len(w) if w else None
    rr = fresh("RRPONTSYD")
    rp = fresh("RPONTTLD")
    wr = fresh("WRESBAL", allow=12)  # weekly (Wednesday level, published Thursday)
    resw = chg("WRESBAL", 7, allow=12)
    cx, bx = fresh("DCPF3M"), fresh("DTB3")
    cpb = (cx[1] - at("DTB3", cx[0])) * 100 if cx and bx and at("DTB3", cx[0]) is not None else None
    igx = fresh("BAMLC0A0CM")
    ig1, em1, hy1 = chg("BAMLC0A0CM", 30), chg("BAMLEMCBPIOAS", 30), chg("BAMLH0A0HYM2", 30)
    emx = fresh("BAMLEMCBPIOAS")
    rel = {}
    for sym in ("KRE", "BIZD", "SPY"):
        try:
            _, bars = yahoo_chart(sym, rng="1mo")
            c = [b[4] for b in bars]
            last_day = dt.datetime.fromtimestamp(bars[-1][0], dt.timezone.utc).date() if bars else None
            if last_day is None or (today - last_day).days > 5:
                stale[sym] = f"stale by {(today - last_day).days} d" if last_day else "missing"
                rel[sym] = None
            else:
                rel[sym] = (c[-1] / c[-6] - 1) * 100 if len(c) >= 6 else None
        except Exception:  # noqa: BLE001
            stale[sym] = "missing"
            rel[sym] = None
    kre = rel["KRE"] - rel["SPY"] if rel["KRE"] is not None and rel["SPY"] is not None else None
    bizd = rel["BIZD"] - rel["SPY"] if rel["BIZD"] is not None and rel["SPY"] is not None else None
    bp = lambda x: None if x is None else x * 100  # noqa: E731
    checks = (("SOFR-IORB", spr, 3, 10, 1), ("SOFR99 tail", tail, 15, 40, 1), ("standing repo $bn", rp[1] if rp else None, 1, 10, 1),
              ("IG OAS 1m bp", bp(ig1), 10, 25, 1), ("HY OAS 1m bp", bp(hy1), 50, 100, 1), ("EM corp OAS 1m bp", bp(em1), 25, 60, 1),
              ("3m CP-bill bp", cpb, 35, 60, 1), ("KRE vs SPY 1w", kre, -4, -8, -1), ("BIZD vs SPY 1w", bizd, -4, -8, -1))
    stress, watch, missing = [], [], []
    for name, x, w, s_, sign in checks:
        if x is None:
            missing.append(name)
        elif x * sign >= s_ * sign:
            stress.append(name)
        elif x * sign >= w * sign:
            watch.append(name)
    ran = len(checks) - len(missing)
    if ran == 0:
        state = "n/a (no check could run)"
    elif ran < 5 and not (stress or watch):  # too few fresh checks to call it calm
        state = f"n/a (only {ran} of {len(checks)} checks ran; not run: {', '.join(missing)})"
    else:
        state = "stress" if stress else ("watch" if watch else "calm")
        if missing:
            state += f" (partial: {ran} of {len(checks)} checks; not run: {', '.join(missing)})"
    flags = ", ".join(stress + watch) or "none"
    st = "; ".join(f"{k} {v}" for k, v in stale.items())
    me = " · month-end window (repo spikes are seasonal)" if sd and (dt.date.fromisoformat(sd).day >= 26 or dt.date.fromisoformat(sd).day <= 2) else ""
    L = [f"FUNDING: SOFR {fmt(sofr, 2, False)}% ({sd or 'n/a'}) vs IORB {fmt(iorb, 2, False)}%: {fmt(spr, 0)}bp (28d avg {fmt(spr20, 0)}bp), SOFR99 tail {fmt(tail, 0, False)}bp"
         f" · ON RRP ${fmt(rr[1] if rr else None, 1, False)}bn ({rr[0] if rr else 'n/a'}) · standing repo take-up ${fmt(rp[1] if rp else None, 1, False)}bn ({rp[0] if rp else 'n/a'})"
         f" · reserves ${fmt(wr[1] / 1e6 if wr else None, 2, False)}tn ({wr[0] if wr else 'n/a'}, 1w {fmt(resw / 1e3 if resw is not None else None, 0)}bn)"
         f" · 3m CP-bill {fmt(cpb, 0)}bp ({cx[0] if cx else 'n/a'}){me}",
         f"CREDIT 2: IG OAS {fmt(igx[1] if igx else None, 2, False)}% ({igx[0] if igx else 'n/a'}, 1m {fmt(bp(ig1), 0)}bp) · EM corp OAS {fmt(emx[1] if emx else None, 2, False)}% ({emx[0] if emx else 'n/a'}, 1m {fmt(bp(em1), 0)}bp) · HY 1m {fmt(bp(hy1), 0)}bp"
         f" · KRE vs SPY 1w {fmt(kre, 1)}% · BIZD (BDCs, private credit) vs SPY 1w {fmt(bizd, 1)}% · state {state} (flags: {flags})"
         + (f" · left out: {st}" if st else ""),
         "Funding states: stress = SOFR 10bp+ over IORB, SOFR99 40bp+ over SOFR, $10bn+ standing repo, IG +25bp, HY +100bp or EM corp +60bp in a month, 3m CP 60bp+ over bills, or KRE/BIZD 8%+ behind SPY in a week; "
         "watch = SOFR 3bp+ over IORB, tail 15bp+, $1bn+ repo, IG +10, HY +50, EM +25, CP-bill 35bp+, or 4%+ behind SPY. A daily series more than 5 days old (reserves 12) is stale and left out of the state; "
         "\"partial\" names the checks that did not run, so calm on a partial state is calm on those checks only; with fewer than 5 of 9 checks run and no flag the state is n/a. US plumbing only: Asia and Europe funding come from the run's own reading."]
    return L


def section_h(outdir):
    L = ["## H. CREDIT FILTER AND FED CYCLE (R22; FRED daily series, Yahoo ^VIX and fed funds futures; evidence lines, never a gate)"]
    today = NOW.strftime("%Y-%m-%d")
    start = f"{NOW.year - 4}-01-01"
    state, stage, asof = "n/a", "n/a", None
    hy = d6 = vz = None
    try:
        oas = fred_series("BAMLH0A0HYM2", start)
        asof, hy = oas[-1]
        back = lambda days: _asof(oas, (dt.date.fromisoformat(asof) - dt.timedelta(days=days)).isoformat())  # noqa: E731
        m1, m6 = back(30), back(182)
        d1 = (hy - m1) * 100 if m1 is not None else None
        d6 = (hy - m6) * 100 if m6 is not None else None
        win = [v for d, v in oas if d >= (dt.date.fromisoformat(asof) - dt.timedelta(days=1096)).isoformat()]
        pct = 100.0 * sum(1 for v in win if v <= hy) / len(win)
        _, bars = yahoo_chart("^VIX", rng="2y")
        closes = [b[4] for b in bars][-250:]
        mu = sum(closes) / len(closes)
        vz = (closes[-1] - mu) / _sd(closes) if _sd(closes) else None
        state = credit_state(vz, d6)
        L.append(f"CREDIT: HY OAS {hy:.2f}% ({asof}), 1m {fmt(d1, 0)}bp, 6m {fmt(d6, 0)}bp, 3y pct {pct:.0f} · VIX {closes[-1]:.1f}, z250 {fmt(vz, 1)} · state {state}")
        L.append("States: confirmed = VIX z +2 or more AND HY OAS wider over 6 months (the book's only vol exit with information); "
                 "unconfirmed = VIX z +2 or more with credit not wider (the book sells such spikes); calm-wider = no VIX spike but HY OAS 50bp or more wider over 6 months (credit leads equities); calm = neither.")
    except Exception as e:  # noqa: BLE001
        L.append(f"CREDIT: not available ({type(e).__name__})")
    try:
        L += funding_lines()
    except Exception as e:  # noqa: BLE001
        L.append(f"FUNDING: not available ({type(e).__name__})")
    try:
        tgt = fred_series("DFEDTARU", "2015-01-01")
        upper = tgt[-1][1]
        last_dir, last_day, leg, prev = 0, None, 0, None
        for d, v in tgt:
            if prev is not None and v != prev:
                dirn = 1 if v > prev else -1
                leg = leg + 1 if dirn == last_dir else 1
                last_dir, last_day = dirn, d
            prev = v
        months = (NOW.date() - dt.date.fromisoformat(last_day)).days / 30.4 if last_day else None
        effr = fred_series("EFFR", f"{NOW.year - 1}-01-01")[-1][1]
        priced = {}
        for k in (3, 6, 12):
            y, m = NOW.year + (NOW.month - 1 + k) // 12, (NOW.month - 1 + k) % 12
            try:
                meta, _ = yahoo_chart(f"ZQ{MONTH_CODES[m]}{y % 100:02d}.CBT", rng="5d")
                priced[k] = (100.0 - meta["regularMarketPrice"] - effr) * 100
            except Exception:  # noqa: BLE001
                priced[k] = None
        stage = cycle_stage(last_dir, months, priced[6], priced[12])
        lm = f"last move {'hike' if last_dir > 0 else 'cut'} {last_day} (move {leg} of the leg, {months:.0f} months ago)" if last_day else "no move on record"
        L.append(f"CYCLE: Fed target upper {upper:.2f}%, EFFR {effr:.2f}% · {lm} · futures price {fmt(priced[3], 0)}bp in 3m, {fmt(priced[6], 0)}bp in 6m, {fmt(priced[12], 0)}bp in 12m · stage {stage} · book prior: {CYCLE_PRIOR[stage]}")
        L.append("Stages: hiking/easing = a move in the last 9 months and futures not pricing the reverse (late- = under 25bp more priced in 12 months); pre-hike/pre-cut = no recent move that way and 25bp or more priced within 6 months; hold = neither. Monthly-average futures against today's EFFR, so good to about 10bp.")
    except Exception as e:  # noqa: BLE001
        L.append(f"CYCLE: not available ({type(e).__name__})")
    try:  # one row a day, so the weekly review can join a card's open date to the state it was written under
        hp = os.path.join(outdir, "credit_cycle_history.csv")
        rows = [r for r in (open(hp).read().splitlines() if os.path.exists(hp) else []) if r and not r.startswith(("date", today))]
        f3 = lambda x, d: "" if x is None else f"{x:.{d}f}"  # noqa: E731
        rows.append(f"{today},{asof or ''},{f3(hy, 2)},{f3(d6, 0)},{f3(vz, 2)},{state},{stage}")
        with open(hp, "w") as f:
            f.write("date,oas_asof,hy_oas,d6m_bp,vix_z250,credit,cycle\n" + "\n".join(rows[-400:]) + "\n")
    except Exception:  # noqa: BLE001
        pass
    return L, f"{state}/{stage}"


# ---------------------------------------------------------------- I. dollar drivers (added 23 Nov 2026)
# What is driving USD, every morning: 2y rate differentials and how much of the move they explain, USD's sign on
# equity down days, the "sell America" signature, Asia exporter FX against SOX, CFTC and DTCC positioning, and a
# mechanical tag. The digest makes the regime call itself; the tag is a starting point, never the call.
# Treasury retired the daily-treasury-rates.csv/{year}/all link (404 from 1 Dec 2026); the year archive and the
# current-month file below are what its TextView page now downloads.
TREASURY_YEAR = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
                 "daily-treasury-rate-archives/par-yield-curve-rates-{y}.csv")
TREASURY_MONTH = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
                  "current-month/par-yield-curve/csv/current-month.csv")
ECB_2Y = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?format=csvdata&startPeriod={s}"
MOF_CUR = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv"
MOF_ALL = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv"
# TFF codes, contract size in the foreign currency, Yahoo pair, True when the pair is quoted XXXUSD
CFTC_FX = [("EUR", "099741", 125000, "EURUSD=X", True), ("JPY", "097741", 12500000, "JPY=X", False),
           ("GBP", "096742", 62500, "GBPUSD=X", True), ("AUD", "232741", 100000, "AUDUSD=X", True),
           ("CAD", "090741", 100000, "CAD=X", False), ("CHF", "092741", 125000, "CHF=X", False),
           ("NZD", "112741", 100000, "NZDUSD=X", True)]
BARS = {}  # label -> Yahoo daily rows, filled by section A


def _ust2y():
    out = {}
    urls = [TREASURY_YEAR.format(y=y) for y in (NOW.year - 1, NOW.year)] + [TREASURY_MONTH]
    for u in urls:
        try:
            data = get(u, timeout=40).decode("utf-8-sig")
            for r in csv.DictReader(io.StringIO(data)):
                try:
                    day = dt.datetime.strptime(r["Date"].strip(), "%m/%d/%Y").date()
                    value = float(r["2 Yr"])
                    if day <= NOW.date() and math.isfinite(value):
                        out[day.isoformat()] = value
                except (KeyError, TypeError, ValueError, AttributeError):
                    continue
        except Exception:  # A late or malformed annual file must not suppress the monthly CSV.
            continue
    dates = sorted(dt.date.fromisoformat(day) for day in out)
    if len(dates) < 2 or any((b - a).days > 7 for a, b in zip(dates, dates[1:])):
        raise ValueError("insufficient or disconnected US 2y history")
    return out


def _ecb2y():
    s = (NOW - dt.timedelta(days=400)).strftime("%Y-%m-%d")
    rd = csv.DictReader(io.StringIO(get(ECB_2Y.format(s=s), timeout=40).decode()))
    return {r["TIME_PERIOD"]: float(r["OBS_VALUE"]) for r in rd if r.get("OBS_VALUE")}


def _jgb2y(outdir):
    """MOF: the month file every day, the 1974-on file only when the cache is short (it is 1.2 MB)."""
    cp = os.path.join(outdir, "jgb2y_history.csv")
    out = {}
    if os.path.exists(cp):
        for ln in open(cp).read().splitlines()[1:]:
            d, _, v = ln.partition(",")
            out[d] = float(v)
    def parse(raw):
        for ln in raw.decode("shift_jis", "replace").splitlines():
            c = ln.split(",")
            m = re.match(r"(\d{4})/(\d{1,2})/(\d{1,2})$", c[0].strip())
            if m and len(c) > 2:
                try:
                    out[f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}"] = float(c[2])
                except ValueError:
                    pass
    cut = (NOW - dt.timedelta(days=380)).strftime("%Y-%m-%d")
    if sum(1 for d in out if d >= cut) < 200:
        try:
            parse(get(MOF_ALL, timeout=60))
        except Exception:  # noqa: BLE001
            pass
    parse(get(MOF_CUR, timeout=30))
    keep = sorted(d for d in out if d >= (NOW - dt.timedelta(days=800)).strftime("%Y-%m-%d"))
    with open(cp, "w") as f:
        f.write("date,jgb2y\n" + "".join(f"{d},{out[d]}\n" for d in keep))
    return {d: out[d] for d in keep}


TE_2Y = {"EUR": "germany", "JPY": "japan"}  # live 2y used only to bring the official series up to date


CAL_2Y = {"US": "UST", "EUR": "EU", "JPY": "JP"}


def _bdays_after(a, b, cal=None):
    """weekdays_between for ISO dates."""
    return weekdays_between(dt.date.fromisoformat(a), dt.date.fromisoformat(b), cal)


def _splice_live(name, o2):
    """ECB publishes day T's AAA curve at noon CET on T+1 and MOF day T's JGB curve at 08:30 JST on T+1, so at the
    06:52 SGT build both end one business day before the latest US Treasury print. When the live Trading Economics 2y
    (Bund for EUR, JGB for JPY) is dated exactly one business day after the official last print, add its day change
    to that print (the level stays on the official basis). Returns (spliced date or None, note)."""
    last = max(o2)
    try:
        rows = [r for r in _te_page(None, TE_2Y[name]) if r[0] == "2Y"]
    except Exception as e:  # noqa: BLE001
        return None, f"live 2y not available ({type(e).__name__})"
    if not rows:
        return None, "live 2y not on the page"
    _t, y, chg, _m, day = rows[0]
    d = _te_date(day)
    if not d or d <= last:
        return None, None
    if _bdays_after(last, d, CAL_2Y[name]) != 1 or abs(chg) > 0.25:
        return None, f"live 2y {d} {y:.3f}% (day {chg * 100:+.1f}bp) not spliced: not one business day after {last}" if abs(chg) <= 0.25 else f"live 2y day change {chg * 100:+.1f}bp rejected as implausible"
    o2[d] = round(o2[last] + chg, 4)
    return d, f"official {last} + live day change {chg * 100:+.1f}bp (Trading Economics {y:.3f}%)"


def _ffill_diff(us, o2):
    """USD minus other 2y in bp on every date either side publishes, each side carried from its own last print, so a
    US holiday or a one-day publication lag no longer pulls the whole differential back to the last shared date."""
    start = max(min(us), min(o2))
    cal = sorted(k for k in set(us) | set(o2) if k >= start)
    d = {}
    a, b = us[max(k for k in us if k <= start)], o2[max(k for k in o2 if k <= start)]
    for k in cal:
        a, b = us.get(k, a), o2.get(k, b)
        d[k] = (a - b) * 100
    return cal, d


def _bars(label, sym):
    if sym.endswith("=X") and FXNY.get(label):
        return dict(FXNY[label])  # section A's 17:00 New York closes (hourly bars), so A and I measure the same move
    rows = BARS.get(label)
    if not rows:
        _, rows = yahoo_chart(sym)
    if sym.endswith("=X"):
        # Yahoo's completed FX daily bars are a snapshot at 00:00 London (open == close), about two hours after the New
        # York close of the previous session; only the live bar's close moves. So session D's close is the open of the
        # bar after D, dated by the London date, and the live bar keeps its own close. Unshifted, FX lagged every US
        # series by a day in winter (EURUSD vs the 2y USD-EUR diff: corr 0.02 daily, -0.37 shifted, 2021-2026; fixed
        # 4 Dec 2026, same fix as drivers_live/build.py).
        ldn = ZoneInfo("Europe/London")
        days = [dt.datetime.fromtimestamp(r[0], ldn).strftime("%Y-%m-%d") for r in rows]
        return {d: (rows[i + 1][1] if i + 1 < len(rows) else rows[i][4]) for i, d in enumerate(days)}
    return {dt.datetime.fromtimestamp(r[0], dt.timezone.utc).strftime("%Y-%m-%d"): r[4] for r in rows}


def _rets(series, dates):
    """% returns between consecutive dates of a common calendar."""
    return [(series[dates[i]] / series[dates[i - 1]] - 1) * 100 for i in range(1, len(dates))]


def _ols(x, y):
    n = len(x)
    if n < 8:
        return None, None
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    if sxx <= 0 or syy <= 0:
        return None, None
    return sxy / sxx, sxy / math.sqrt(sxx * syy)


def _pct(xs, x):
    return 100.0 * sum(1 for v in xs if v <= x) / len(xs) if xs else None


def _rr25(dlines):
    """RR25 per pair from section D's implied vol table (+ = base-currency calls over)."""
    out = {}
    for ln in dlines:
        m = re.match(r"([A-Z]{6})(?: \[5d\])? \| fwd .*?RR25 ([+-]?\d+\.\d+) ±(\d+\.\d+)", ln.replace("USDCNH/CNY [5d]", "USDCNY [5d]"))
        if m:
            out[m[1]] = (float(m[2]), float(m[3]))
    return out


_CFTC_SPOT = {}  # daily spot per currency, read once for both counts


def _cftc_usd(dataset="yw9f-hn96"):
    """Net USD from the TFF report: futures and options combined (owner's words, 2 Jan 2027); "gpe5-46if" = futures only."""
    since = (NOW - dt.timedelta(days=3 * 365 + 60)).strftime("%Y-%m-%d")
    codes = ",".join(f"'{c}'" for _, c, _, _, _ in CFTC_FX)
    cols = "cftc_contract_market_code,report_date_as_yyyy_mm_dd,lev_money_positions_long,lev_money_positions_short,asset_mgr_positions_long,asset_mgr_positions_short"
    where = urllib.parse.quote(f"cftc_contract_market_code in({codes}) and report_date_as_yyyy_mm_dd>'{since}'")
    data = json.loads(get(f"https://publicreporting.cftc.gov/resource/{dataset}.json?$select={cols}&$where={where}&$limit=20000", timeout=90, tries=2))
    spot = _CFTC_SPOT
    for ccy, _, _, sym, _ in CFTC_FX:
        if ccy in spot:
            continue
        _, rows = yahoo_chart(sym, rng="5y", interval="1d")
        spot[ccy] = [(dt.datetime.fromtimestamp(r[0], dt.timezone.utc).strftime("%Y-%m-%d"), r[4]) for r in rows]
    meta = {c: (ccy, size, xxxusd) for ccy, c, size, _, xxxusd in CFTC_FX}
    agg = {}  # date -> {"lev": usd bn, "am": usd bn, "n": ccys}
    for r in data:
        ccy, size, xxxusd = meta[r["cftc_contract_market_code"]]
        d = r["report_date_as_yyyy_mm_dd"][:10]
        s = _asof(spot[ccy], d)
        if not s:
            continue
        fields = ("lev_money_positions_long", "lev_money_positions_short",
                  "asset_mgr_positions_long", "asset_mgr_positions_short")
        if any(r.get(field) in (None, "") for field in fields):
            continue
        usd_per_ccy = s if xxxusd else 1.0 / s
        a = agg.setdefault(d, {"lev": 0.0, "am": 0.0, "n": 0})
        a["n"] += 1
        for k, lc, sc in (("lev", "lev_money_positions_long", "lev_money_positions_short"), ("am", "asset_mgr_positions_long", "asset_mgr_positions_short")):
            net = float(r.get(lc) or 0) - float(r.get(sc) or 0)
            a[k] -= net * size * usd_per_ccy / 1e9  # long foreign currency = short USD
    return [(d, agg[d]) for d in sorted(agg) if agg[d]["n"] == len(CFTC_FX)]

WINDOWS = ((1, "1d"), (3, "3d"), (5, "1w"))


def _windows(W):
    """One row per driver, three columns: the same attribution over 1, 3 and 5 sessions to the last common close."""
    L = ["WINDOWS (1d | 3d | 1w, each to the last close both series share; a 1d read is noisy, the 1w one carries more weight):"]
    for name in ("EUR", "JPY"):
        if name not in W:
            continue
        d, px, usd_base, beta = W[name]
        cal = sorted(k for k in d if k in px)
        cells = []
        for n, nm in WINDOWS:
            if len(cal) <= n:
                cells.append(f"{nm} n/a"); continue
            mv = (px[cal[-1]] / px[cal[-1 - n]] - 1) * 100 * (1 if usd_base else -1)
            dd = d[cal[-1]] - d[cal[-1 - n]]
            cells.append(f"{nm} USD {fmt(mv, 2)}%, diff {fmt(dd, 0)}bp, rates {fmt(beta * dd if beta is not None else None, 2)}%")
        L.append(f"- USD vs {name} (to {cal[-1]}): " + " | ".join(cells))
    dxy = _bars("DXY", "DX-Y.NYB")
    for eq_name, sym in (("SPX", "^GSPC"), ("SOX", "^SOX")):
        eq = _bars(eq_name, sym)
        cal = sorted(set(dxy) & set(eq))
        cells = []
        for n, nm in WINDOWS:
            u = (dxy[cal[-1]] / dxy[cal[-1 - n]] - 1) * 100
            e = (eq[cal[-1]] / eq[cal[-1 - n]] - 1) * 100
            how = "hedge" if (e <= -0.5 and u > 0.05) else "falls with it" if (e <= -0.5 and u < -0.05) else "risk-on, USD down" if (e >= 0.5 and u < -0.05) else "risk-on, USD up" if (e >= 0.5 and u > 0.05) else "quiet"
            cells.append(f"{nm} DXY {fmt(u, 2)}% / {eq_name} {fmt(e, 1)}% ({how})")
        L.append(f"- DXY vs {eq_name} (to {cal[-1]}): " + " | ".join(cells))
    for label in ("USDKRW", "USDTWD"):
        if label not in W:
            continue
        px, sox, beta, sd = W[label]
        cal = sorted(set(px) & set(sox))
        cells = []
        for n, nm in WINDOWS:
            act = (px[cal[-1]] / px[cal[-1 - n]] - 1) * 100
            fit = beta * (sox[cal[-1]] / sox[cal[-1 - n]] - 1) * 100 if beta is not None else None
            z = (act - fit) / (sd * math.sqrt(n)) if fit is not None and sd else None
            cells.append(f"{nm} {fmt(act, 2)}% vs SOX-implied {fmt(fit, 2)}% (z {fmt(z, 1)})")
        L.append(f"- {label} vs SOX (to {cal[-1]}): " + " | ".join(cells))
    return L


def section_i(outdir, dlines):
    L = ["## I. DOLLAR DRIVERS (rule on the Takeaways' DOLLAR DRIVERS block; US Treasury, ECB AAA curve, Japan MOF, Yahoo daily closes, CFTC TFF, DTCC section D; evidence, never a gate)"]
    tag_bits, row, W = [], {}, {}  # W: series kept for the 1d / 3d / 1w window table
    # 1. 2y differentials
    diffs = {}
    try:
        us = _ust2y()
        others = {}
        for name, fn in (("EUR", _ecb2y), ("JPY", lambda: _jgb2y(outdir))):
            try:
                others[name] = fn()
            except Exception as e:  # noqa: BLE001
                L.append(f"RATES {name}: 2y not available ({type(e).__name__})")
        eur_px, jpy_px = _bars("EURUSD", "EURUSD=X"), _bars("USDJPY", "JPY=X")
        asof, stale = [], []
        for name, o2, px, usd_base in (("EUR", others.get("EUR"), eur_px, False), ("JPY", others.get("JPY"), jpy_px, True)):
            if not o2:
                continue
            off_last = max(o2)
            sp, note = _splice_live(name, o2)
            dates, d = _ffill_diff(us, o2)  # bp, freshest print of each leg
            last = dates[-1]
            ref = max([k for k in px if k <= NOW.strftime("%Y-%m-%d")] + [last, expected_session(NOW.timestamp(), NY, True, cal="FX").isoformat()])  # last FX close the move is measured to
            lag_us, lag_o = _bdays_after(max(us), ref, CAL_2Y["US"]), _bdays_after(max(o2), ref, CAL_2Y[name])
            src = {"EUR": "ECB AAA", "JPY": "MOF"}[name]
            asof.append(f"USD-{name} to {last} (US {max(us)} Treasury{'' if lag_us <= 1 else f', {lag_us} business days old'}; "
                        f"{name} {max(o2)} {'via ' + note if sp else src}{'' if lag_o <= 1 else f', {lag_o} business days old'})"
                        + (f" [{note}]" if note and not sp else ""))
            for leg, lg, dd in (("US", lag_us, max(us)), (name, lag_o, max(o2))):
                if lg > 1:
                    stale.append(f"{leg} 2y last print {dd} is {lg} business days before the {ref} FX close")
            ch = lambda n: d[last] - d[dates[-1 - n]] if len(dates) > n else None  # noqa: E731
            pct1y = _pct([d[k] for k in dates[-250:]], d[last])
            # rate model: daily pair % move on daily diff change, last 120 common days, USD-up sign
            cd = [k for k in dates if k in px][-121:]
            x = [d[cd[i]] - d[cd[i - 1]] for i in range(1, len(cd))]
            y = [(px[cd[i]] / px[cd[i - 1]] - 1) * 100 * (1 if usd_base else -1) for i in range(1, len(cd))]
            beta, corr = _ols(x, y)
            fit = act = None
            if beta is not None and len(cd) > 21:
                fit = beta * (d[cd[-1]] - d[cd[-22]])
                act = (px[cd[-1]] / px[cd[-22]] - 1) * 100 * (1 if usd_base else -1)
            W[name] = (d, px, usd_base, beta)
            diffs[name] = dict(last=last, lvl=d[last], d1=ch(1), d5=ch(5), d21=ch(21), fit=fit, act=act, corr=corr)
            L.append(f"RATES USD-{name} 2y: {d[last]:+.0f}bp ({last}; US {us[max(us)]:.2f}% {max(us)}, {name} {o2[max(o2)]:.2f}% {max(o2)}) · 1d {fmt(ch(1), 0)} · 1w {fmt(ch(5), 0)} · 1m {fmt(ch(21), 0)}bp · 1y pct {pct1y:.0f}"
                     f" · USD vs {name} 1m {fmt(act, 2)}%, of which the rate model explains {fmt(fit, 2)}% (daily fit over 120 days, corr {fmt(corr, 2)}; the rest is risk premium, flows or the other side's story)")
            row[f"diff_{name.lower()}"] = f"{d[last]:.0f}"
        L.append(f"US 2y as of {max(us)}: {us[max(us)]:.2f}%. Each differential uses the freshest print of each leg (a leg with no print that day is carried from its last one); "
                 "ECB and MOF publish a day late, so their latest day is taken from the live Trading Economics 2y day change on top of the official last print.")
        missing = [name for name in ("EUR", "JPY") if name not in diffs]
        if missing:
            asof.append("MISSING " + ", ".join(missing))
        if stale:
            asof.append("STALE: " + "; ".join(stale) + " (print the as-of date in red)")
        elif not missing:
            asof.append("FRESH (every leg within one business day)")
        L.append("RATES AS-OF: " + " · ".join(asof))
        agree = [k for k, v in diffs.items() if v["d21"] is not None and v["act"] is not None and v["d21"] * v["act"] > 0 and abs(v["act"]) >= 0.3]
        against = [k for k, v in diffs.items() if v["d21"] is not None and v["act"] is not None and v["d21"] * v["act"] < 0 and abs(v["act"]) >= 0.3]
        if agree:
            tag_bits.append(f"rates-led vs {'/'.join(agree)}")
        if against:
            tag_bits.append(f"against rates vs {'/'.join(against)}")
    except Exception as e:  # noqa: BLE001
        L.append(f"RATES: not available ({type(e).__name__})")
    # 2. USD on equity down days, sell-America days
    hedge20 = hedge60 = None
    try:
        dxy, spx, sox, tnx = _bars("DXY", "DX-Y.NYB"), _bars("SPX", "^GSPC"), _bars("SOX", "^SOX"), _bars("UST10Y", "^TNX")
        for eq_name, eq in (("SPX", spx), ("SOX", sox)):
            cal = sorted(set(dxy) & set(eq))
            parts = []
            for w in (20, 60):
                c = cal[-(w + 1):]
                er, ur = _rets(eq, c), _rets(dxy, c)
                dn = [(a, b) for a, b in zip(er, ur) if a < 0]
                b_dn, _ = _ols([a for a, _ in dn], [b for _, b in dn])
                _, corr = _ols(er, ur)
                big = [b for a, b in zip(er, ur) if a <= (-1.0 if eq_name == "SPX" else -2.0)]
                hedge = -b_dn if b_dn is not None else None  # DXY % per -1% equity
                if eq_name == "SPX":
                    hedge20, hedge60 = (hedge, hedge60) if w == 20 else (hedge20, hedge)
                parts.append(f"{w}d: DXY per -1% {eq_name} on its down days {fmt(hedge, 2)}% ({len(dn)} days), all-day corr {fmt(corr, 2)}, "
                             f"on {eq_name} {'-1' if eq_name == 'SPX' else '-2'}% days DXY up {sum(1 for b in big if b > 0)} of {len(big)}")
            L.append(f"RISK BETA {eq_name} (to {cal[-1]}): " + " · ".join(parts))
        cal = sorted(set(dxy) & set(spx) & set(tnx))[-21:]
        sa = [cal[i] for i in range(1, len(cal)) if spx[cal[i]] < spx[cal[i - 1]] * 0.995 and tnx[cal[i]] > tnx[cal[i - 1]] and dxy[cal[i]] < dxy[cal[i - 1]]]
        L.append(f"SELL-AMERICA DAYS (SPX -0.5% or worse, UST 10y yield up, DXY down; last 20 sessions): {len(sa)}" + (f" ({', '.join(sa)})" if sa else ""))
        row.update(hedge20=fmt(hedge20, 2), hedge60=fmt(hedge60, 2), sell_america=str(len(sa)))
        if hedge60 is not None and hedge60 >= 0.10:
            tag_bits.append("risk-off hedge (60d)")
        if hedge20 is not None and hedge20 <= -0.10:
            tag_bits.append("hedge broken (20d)")
        if len(sa) >= 3:
            tag_bits.append(f"sell-America days {len(sa)}")
    except Exception as e:  # noqa: BLE001
        L.append(f"RISK BETA: not available ({type(e).__name__})")
    # 3. Asia exporter FX against SOX
    try:
        sox = _bars("SOX", "^SOX")
        for label, sym in (("USDKRW", "KRW=X"), ("USDTWD", "TWD=X")):
            px = _bars(label, sym)
            cal = sorted(set(px) & set(sox))[-61:]
            s_r, f_r = _rets(sox, cal), _rets(px, cal)
            beta, corr = _ols(s_r, f_r)
            W[label] = (px, sox, beta, _sd([b - beta * a for a, b in zip(s_r, f_r)]) if beta is not None else None)
            res = [b - beta * a for a, b in zip(s_r, f_r)] if beta is not None else []
            sd = _sd(res) if res else float("nan")
            bits = []
            for n, nm in ((5, "1w"), (21, "1m")):
                act = (px[cal[-1]] / px[cal[-1 - n]] - 1) * 100
                fit = beta * (sox[cal[-1]] / sox[cal[-1 - n]] - 1) * 100 if beta is not None else None
                z = (act - fit) / (sd * math.sqrt(n)) if fit is not None and sd == sd and sd > 0 else None
                bits.append(f"{nm} {label} {fmt(act, 2)}% vs SOX-implied {fmt(fit, 2)}% (residual z {fmt(z, 1)})")
                if nm == "1m":
                    row[f"{label.lower()}_resz"] = fmt(z, 1)
            L.append(f"ASIA vs SOX {label} (60d to {cal[-1]}): beta {fmt(beta, 3)} (USD{label[3:]} % per +1% SOX), corr {fmt(corr, 2)} · " + " · ".join(bits))
    except Exception as e:  # noqa: BLE001
        L.append(f"ASIA vs SOX: not available ({type(e).__name__})")
    # 4. positioning
    try:
        cf = _cftc_usd()
        d, last = cf[-1]
        # Twice-weekly COT from 14 Dec 2026 (Monday and Wednesday positions): percentiles use one report per
        # Monday-Sunday week (the last; the newest report is always the last point); 1w/4w = the report nearest
        # 7/28 days back, within three days.
        wk = []
        for dd, v in cf:
            if wk and dt.date.fromisoformat(wk[-1][0]).isocalendar()[:2] == dt.date.fromisoformat(dd).isocalendar()[:2]:
                wk[-1] = (dd, v)
            else:
                wk.append((dd, v))

        def _back(days):
            t = dt.date.fromisoformat(d) - dt.timedelta(days=days)
            near = [(abs((dt.date.fromisoformat(x) - t).days), x, v) for x, v in cf[:-1]
                    if abs((dt.date.fromisoformat(x) - t).days) <= 3]
            return min(near, key=lambda z: (z[0], z[1]))[2] if near else None
        b1, b4 = _back(7), _back(28)
        try:  # the comparison beside it, against its own history; it can never block the main count
            alone = {}
            for dd, v in _cftc_usd("gpe5-46if"):
                alone[dt.date.fromisoformat(dd).isocalendar()[:2]] = (dd, v)
            alone = list(alone.values())
            alone = alone if alone[-1][0] == d else None
        except Exception:  # noqa: BLE001
            alone = None
        for k, nm in (("lev", "leveraged funds"), ("am", "asset managers")):
            xs = [v[k] for _, v in wk][-157:]
            w1 = last[k] - b1[k] if b1 else None
            w4 = last[k] - b4[k] if b4 else None
            beside = ""
            if alone:
                f = [v[k] for _, v in alone][-157:]
                beside = f" · futures only {f[-1]:+.1f}bn (3y pct {_pct(f, f[-1]):.0f})" + (" SIDES DIFFER" if f[-1] * last[k] < 0 else "")
            L.append(f"CFTC net USD vs 7 G10 currencies, futures and options, {nm}: {last[k]:+.1f}bn ({d}) · 1w {fmt(w1, 1)} · 4w {fmt(w4, 1)}bn · 3y pct {_pct(xs, last[k]):.0f}{beside}")
            row[f"cftc_{k}"] = f"{last[k]:.1f}"
            row[f"cftc_{k}_pct"] = f"{_pct(xs, last[k]):.0f}"
        p = _pct([v["lev"] for _, v in wk][-157:], last["lev"])
        if p >= 90 or p <= 10:
            tag_bits.append(f"CFTC USD {'long' if p >= 90 else 'short'} extreme (lev funds pct {p:.0f})")
    except Exception as e:  # noqa: BLE001
        L.append(f"CFTC: not available ({type(e).__name__})")
    rr = _rr25(dlines)
    usd_rr = [(-v[0] if pair[3:] == "USD" else v[0], v[1], pair) for pair, v in rr.items() if "USD" in pair]
    if usd_rr:
        avg = sum(v for v, _, _ in usd_rr) / len(usd_rr)
        L.append("OPTIONS (section D RR25, signed so + = USD calls over): " + " · ".join(f"{pr} {v:+.2f}±{se:.2f}" for v, se, pr in usd_rr) + f" · average {avg:+.2f}")
        row["usd_rr_avg"] = f"{avg:.2f}"
    else:
        L.append("OPTIONS: no RR25 in section D today")
    try:
        L.extend(_windows(W))
    except Exception as e:  # noqa: BLE001
        L.append(f"WINDOWS: not available ({type(e).__name__})")
    tag = "; ".join(tag_bits) or "no driver clears its bar"
    L.append(f"TAG (mechanical): {tag}")
    L.append("Tag bars: rates-led = the 2y differential moved the same way as USD over 1m against that currency (USD move 0.3% or more); "
             "against rates = USD moved the other way; risk-off hedge = DXY rises 0.10% or more per -1% SPX on SPX down days over 60 sessions; "
             "hedge broken = DXY falls 0.10% or more per -1% SPX over 20 sessions; sell-America days 3 or more of 20; CFTC extreme = leveraged funds at the 3-year 10th or 90th percentile. "
             "Foreign selling of US assets has no daily public print (TIC is monthly, two months late): the hedge-broken and sell-America lines are its price signature, nothing more.")
    try:
        hp = os.path.join(outdir, "dollar_history.csv")
        today = NOW.strftime("%Y-%m-%d")
        cols = ["diff_eur", "diff_jpy", "hedge20", "hedge60", "sell_america", "usdkrw_resz", "usdtwd_resz", "cftc_lev", "cftc_lev_pct", "cftc_am", "cftc_am_pct", "usd_rr_avg"]
        rows = [r for r in (open(hp).read().splitlines() if os.path.exists(hp) else []) if r and not r.startswith(("date", today))]
        rows.append(",".join([today] + [row.get(c, "") for c in cols] + [tag.replace(",", ";")]))
        with open(hp, "w") as f:
            f.write("date," + ",".join(cols) + ",tag\n" + "\n".join(rows[-400:]) + "\n")
    except Exception:  # noqa: BLE001
        pass
    return L, tag[:100]


# ---------------------------------------------------------------- J. Asia rates
# Added 26 Nov 2026 (owner's ask: Asia rates were missing from the Takeaways while MYR, THB, TWD, SGD and JPY rates
# rallied hard). Government bonds from official sources where a keyless daily series exists (Japan MOF, Bank of Korea
# ECOS, ChinaMoney CGB curve), Trading Economics' public country pages for the rest; swaps from US-reported DTCC
# prints (the only free daily IRS/NDIRS source found); commentary from central-bank RSS, ING Think and Google News.
# UST beta split for the 10Y govvies (R39 line h): 5-session OLS slope on the UST 10Y close of the last US date strictly
# before each Asian date, and the sd of the 5-session residual, both from the Astra A3 study (2010-2026, official curves,
# rolling 250 sessions, verified 26 Nov 2026). Full-sample result: local residual moves did NOT revert (0 of 93 cells at
# BH q<=0.10), so the split is attribution, never a fade signal. Frozen as of 2026-11-25; refresh from a re-run.
ASIA_BETA_ASOF = "2026-11-25"
ASIA_BETA = {"JP": (0.519, 5.76), "KR": (0.661, 8.93), "CN": (0.059, 1.84), "SG": (0.618, 7.36), "HK": (0.667, 6.07),
             "IN": (0.390, 7.33), "MY": (0.245, 6.13), "TW": (0.050, 4.88), "PH": (0.238, 14.70)}
ASIA_HIST = "asia_rates_history.csv"          # date,kind,market,tenor,source,value  (kind gov | swap | gov_d1)
ASIA_KEEP_DAYS = 400
GOV_SHOW = {"JP": ("2Y", "5Y", "10Y", "30Y"), "KR": ("3Y", "5Y", "10Y", "30Y"), "CN": ("2Y", "5Y", "10Y", "30Y"),
            "SG": ("2Y", "5Y", "10Y", "30Y"), "IN": ("2Y", "5Y", "10Y", "30Y"), "ID": ("3Y", "5Y", "10Y", "30Y"),
            "MY": ("10Y",), "TH": ("10Y",), "TW": ("10Y",), "PH": ("10Y",), "HK": ("10Y",)}
GOV_NAME = {"JP": "JGB", "KR": "KTB", "CN": "CGB", "SG": "SGS", "IN": "IGB", "ID": "INDOGB", "MY": "MGS", "TH": "ThaiGB",
            "TW": "TGB", "PH": "RPGB", "HK": "HKGB"}
TE_SLUG = {"JP": "japan", "KR": "south-korea", "CN": "china", "SG": "singapore", "IN": "india", "ID": "indonesia",
           "MY": "malaysia", "TH": "thailand", "TW": "taiwan", "PH": "philippines", "HK": "hong-kong"}
ECOS = ("https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/817Y002/D/{s}/{e}/{code}")  # BOK's public sample key: 10 rows a call
ECOS_CODES = {"3Y": "010200000", "5Y": "010200001", "10Y": "010210000", "30Y": "010230000"}
CHINAMONEY = ("https://www.chinamoney.com.cn/ags/ms/cm-u-bk-currency/ClsYldCurvHis?lang=CN&reference=1&bondType=CYCC000"
              "&startDate={s}&endDate={e}&termId=10&pageNum={p}&pageSize=50")
# DTCC rates: (label, notional currency, underlier test). Fixed-float or OIS swaps, outright, spot or IMM start.
SWAP_IDX = [("JPY TONA OIS", "JPY", re.compile(r"TONA", re.I)), ("SGD SORA OIS", "SGD", re.compile(r"SORA", re.I)),
            ("KRW CD NDIRS", "KRW", re.compile(r"\bCD\b", re.I)), ("TWD TAIBOR NDIRS", "TWD", re.compile(r"TAIBOR", re.I)),
            ("CNY 7d repo IRS", "CNY", re.compile(r"REPO", re.I)), ("THB THOR OIS", "THB", re.compile(r"THOR", re.I)),
            ("MYR KLIBOR NDIRS", "MYR", re.compile(r"KLIBOR", re.I)), ("HKD HIBOR IRS", "HKD", re.compile(r"HIBOR", re.I)),
            ("INR MIBOR OIS", "INR", re.compile(r"MIBOR|MIOIS|FBIL", re.I))]
SWAP_TENORS = (1, 2, 3, 5, 10)
SWAP_BACKFILL = 9                             # UTC weekdays of full-day files fetched when the history is short
SWAP_GOV = {"JPY TONA OIS": "JP", "SGD SORA OIS": "SG", "KRW CD NDIRS": "KR", "CNY 7d repo IRS": "CN", "THB THOR OIS": "TH",
            "MYR KLIBOR NDIRS": "MY", "TWD TAIBOR NDIRS": "TW", "HKD HIBOR IRS": "HK", "INR MIBOR OIS": "IN"}
RATE_WORDS = re.compile(r"\b(bonds?|yields?|jgbs?|mgs|sgs|ktbs?|gilts?|curve|swaps?|auctions?|debt|treasur\w*|"
                        r"notes?|sukuk|duration|rate cuts?|rate hikes?|easing|policy rate|repo)\b", re.I)
ASIA_PRESS = [  # (market, Google News query, title must also name the market)
    ("JP", '(JGB OR "Japanese government bond" OR "Japan bond") yields', re.compile(r"\b(japan\w*|jgbs?|boj|tokyo)\b", re.I)),
    ("KR", '(Korea OR Korean) (bond OR "treasury bond" OR KTB) yields', re.compile(r"\b(korea\w*|ktbs?|bok|seoul)\b", re.I)),
    ("CN", '(China OR Chinese) (bond yields OR "government bond" OR CGB)', re.compile(r"\b(china|chinese|cgbs?|pboc|beijing)\b", re.I)),
    ("IN", '(India OR Indian) (bond yields OR "government bond" OR gilt)', re.compile(r"\b(india\w*|rbi|g-sec\w*|gilt\w*)\b", re.I)),
    ("ID", '(Indonesia OR Indonesian) (bond yields OR "government bonds" OR SBN)', re.compile(r"\b(indonesia\w*|sbn|bank indonesia)\b", re.I)),
    ("PH", '(Philippine OR Philippines) (bond yields OR treasury bonds OR "T-bond")', re.compile(r"\b(philippin\w*|bsp|bureau of the treasury)\b", re.I)),
    ("MY", '(Malaysia OR Malaysian) (bond OR MGS OR GII) yields', re.compile(r"\b(malaysia\w*|mgs|gii|bnm|ringgit)\b", re.I)),
    ("TH", '(Thai OR Thailand) (bond yields OR "government bonds")', re.compile(r"\b(thai\w*|bot)\b", re.I)),
    ("TW", '(Taiwan OR Taiwanese) (bond yields OR "government bonds")', re.compile(r"\b(taiwan\w*|cbc)\b", re.I)),
    ("SG", '(Singapore OR SGS OR MAS) (bond OR "government securities" OR SORA) yields', re.compile(r"\b(singapore\w*|sgs|mas|sora)\b", re.I)),
    ("ALL", '"Asian bonds" OR "Asia rates" OR "Asian government bonds"', re.compile(r"\b(asia\w*|emerging)\b", re.I)),
]
OFFICIAL_FEEDS = [  # (label, url, title filter, hours)
    ("BOJ", "https://www.boj.or.jp/en/rss/whatsnew.xml",
     re.compile(r"JGB|bond|purchase|outright|operation|monetary policy|statement|minutes|opinions|outlook|governor|deputy", re.I), 48),
    ("RBI", "https://services.rbi.org.in/content/api/v1/listing/items?page=1&per_page=40&sort=newest&lang=en&content_type=press_releases",
     re.compile(r"^(?!.*(full auction result|overnight variable rate repo)).*(auction|government stock|g-sec|treasury bill|omo|open market|liquidity|monetary policy|switch|buyback|state development)", re.I), 48),
]
RESEARCH_FEEDS = [
    ("ING Think", "https://think.ing.com/rss/",
     re.compile(r"\b(asia\w*|japan|boj|korea\w*|china|pboc|india\w*|rbi|indonesia\w*|philippin\w*|malaysia\w*|thai\w*|taiwan\w*|singapore\w*|mas|yen|won|rupee|ringgit|baht|asean)\b", re.I), 48),
]


def _rbi_rows(body):
    """(title, time, link, day only) from the Reserve Bank of India's own list. India time without a zone; 11:00:00 and
    00:00:00 stand for "only the day is known"."""
    out = []
    for it in json.loads(body)["items"]:
        if not (it.get("title") and it.get("date_iso")):
            continue
        when = dt.datetime.fromisoformat(it["date_iso"]).replace(tzinfo=ZoneInfo("Asia/Kolkata"))
        out.append((it["title"].strip(), when, "https://www.rbi.org.in/" + (it.get("slug") or f"press-releases#{it.get('nid')}").lstrip("/"), f"{when:%H:%M:%S}" in ("00:00:00", "11:00:00")))
    return out


def _rss_rows(body):
    """(title, time, link, day only) for every dated item of an RSS feed."""
    out = []
    for it in ET.fromstring(body).iter("item"):
        try:
            when = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "")
        except Exception:  # noqa: BLE001
            continue
        out.append((html.unescape((it.findtext("title") or "").strip()), when if when.tzinfo else when.replace(tzinfo=dt.timezone.utc),
                    (it.findtext("link") or "").strip(), False))
    return out


def _asia_hist_load(path):
    H = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path)):
            try:
                H[(r["kind"], r["market"], r["tenor"])] = H.get((r["kind"], r["market"], r["tenor"]), {})
                H[(r["kind"], r["market"], r["tenor"])][r["date"]] = (float(r["value"]), r["source"])
            except (KeyError, ValueError):
                continue
    return H


def _asia_hist_save(path, H):
    cut = (NOW - dt.timedelta(days=ASIA_KEEP_DAYS)).strftime("%Y-%m-%d")
    with open(path, "w") as f:
        f.write("date,kind,market,tenor,source,value\n")
        for (kind, mkt, ten), ser in sorted(H.items()):
            for d in sorted(ser):
                if d >= cut:
                    v, src = ser[d]
                    f.write(f"{d},{kind},{mkt},{ten},{src},{round(v, 5)}\n")


def _put(H, kind, mkt, ten, d, v, src):
    H.setdefault((kind, mkt, ten), {})[d] = (float(v), src)


def _chg(ser, n=None, days=None):
    """Change in bp from a {date: (value, src)} series: n observations back, or the last observation at least `days`
    calendar days before the latest. None when the history is too short."""
    ds = sorted(ser)
    if len(ds) < 2:
        return None
    last = ds[-1]
    if n is not None:
        return (ser[last][0] - ser[ds[-1 - n]][0]) * 100 if len(ds) > n else None
    cut = (dt.date.fromisoformat(last) - dt.timedelta(days=days)).isoformat()
    old = [d for d in ds if d <= cut]
    if not old or (dt.date.fromisoformat(last) - dt.date.fromisoformat(old[-1])).days > days + 4:
        return None
    return (ser[last][0] - ser[old[-1]][0]) * 100


def _sess_chg(idx_days, sr, asof, k):
    """A16 PY03: change in bp of a tenor between `asof` and the index's k-th report day before it; None when the
    tenor did not print (3+) on both days."""
    ds = [d for d in idx_days if d <= asof]
    if len(ds) <= k or ds[-1] != asof or asof not in sr or ds[-1 - k] not in sr:
        return None
    return (sr[asof][0] - sr[ds[-1 - k]][0]) * 100


def _sig(ser, k=5, need=30):
    """The latest k-observation change in units of the series' own k-observation changes (last 250 obs), or None."""
    ds = sorted(ser)[-251:]
    if len(ds) < need + k:
        return None
    v = [ser[d][0] for d in ds]
    xs = [(v[i] - v[i - k]) * 100 for i in range(k, len(v))]
    sd = _sd(xs[:-1])
    return xs[-1] / sd if sd else None


def _bp(x, d=1):
    return "n/a" if x is None else f"{x:+.{d}f}"


def _gov_mof(H):
    """Japan MOF JGB curve (official, published the same Tokyo evening)."""
    def parse(raw):
        n = 0
        hdr = None
        for ln in raw.decode("shift_jis", "replace").splitlines():
            c = [x.strip() for x in ln.split(",")]
            if c and c[0] == "Date":
                hdr = c
                continue
            m = re.match(r"(\d{4})/(\d{1,2})/(\d{1,2})$", c[0]) if c else None
            if not (m and hdr):
                continue
            d = f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}"
            for ten in ("2Y", "5Y", "10Y", "30Y"):
                try:
                    _put(H, "gov", "JP", ten, d, float(c[hdr.index(ten)]), "MOF")
                    n += 1
                except (ValueError, IndexError):
                    pass
        return n
    ser = H.get(("gov", "JP", "10Y"), {})
    if sum(1 for d in ser if d >= (NOW - dt.timedelta(days=45)).strftime("%Y-%m-%d")) < 20:
        try:
            parse(get(MOF_ALL, timeout=60))
        except Exception:  # noqa: BLE001
            pass
    return parse(get(MOF_CUR, timeout=30))


def _gov_ecos(H):
    """Bank of Korea ECOS daily market rates (KTB final yields, KOFIA basis; same-day)."""
    n = 0
    short = len(H.get(("gov", "KR", "10Y"), {})) < 40
    wins = range(7 if short else 1)  # 13-day windows (at most 10 rows each, the sample key's cap), back 90 days once
    for ten, code in ECOS_CODES.items():
      for w in wins:
        e = (NOW.astimezone(SGT) - dt.timedelta(days=13 * w)).strftime("%Y%m%d")
        s = (NOW.astimezone(SGT) - dt.timedelta(days=13 * w + 12)).strftime("%Y%m%d")
        d = json.loads(get(ECOS.format(s=s, e=e, code=code), timeout=30))
        for r in (d.get("StatisticSearch") or {}).get("row") or []:
            t = r.get("TIME") or ""
            try:
                _put(H, "gov", "KR", ten, f"{t[:4]}-{t[4:6]}-{t[6:8]}", float(r["DATA_VALUE"]), "BOK ECOS")
                n += 1
            except (KeyError, ValueError):
                pass
    return n


def _gov_chinamoney(H):
    """ChinaMoney (CFETS) CGB yield curve: a date range, paged (the CN view honours the range; the EN view gives one day)."""
    ser = H.get(("gov", "CN", "10Y"), {})
    today = NOW.astimezone(SGT).date()
    start = today - dt.timedelta(days=30 if len(ser) < 20 else 6)  # the site serves at most one month a query
    n, page, pages = 0, 1, 1
    while page <= pages and page <= 12:
        d = json.loads(get(CHINAMONEY.format(s=start.isoformat(), e=today.isoformat(), p=page), timeout=30, tries=2))
        pages = int((d.get("data") or {}).get("pageTotal") or 1)
        for r in (d.get("records") or []):
            ten = {"2.0": "2Y", "3.0": "3Y", "5.0": "5Y", "10.0": "10Y", "30.0": "30Y"}.get(r.get("yearTermStr"))
            try:
                if ten:
                    _put(H, "gov", "CN", ten, r["newDateValueCN"], float(r["maturityYieldStr"]), "ChinaMoney")
                    n += 1
            except (KeyError, ValueError):
                pass
        page += 1
    if not n:
        raise ValueError((d.get("data") or {}).get("message") or "no rows")
    return n


def _te_page(mkt, slug=None):
    """Trading Economics country bond table: [(tenor, yield, day chg in pp, month chg in pp, 'Mon/DD')]."""
    t = get(f"https://tradingeconomics.com/{slug or TE_SLUG[mkt]}/government-bond-yield", timeout=30, tries=2).decode("utf-8", "replace")
    i = t.find("<table")
    j = t.find("</table>", i)
    out = []
    for r in re.findall(r"<tr.*?</tr>", t[i:j], re.S):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
        if len(cells) < 7 or cells[0] == "Bonds":
            continue
        m = re.search(r"(\d+)([YMW])$", cells[0])
        if not m:
            continue
        ten = {"52W": "1Y", "12M": "1Y"}.get(m[1] + m[2], m[1] + m[2])
        try:
            out.append((ten, float(cells[1]), float(cells[3].rstrip("%")), float(cells[4].rstrip("%")), cells[6]))
        except ValueError:
            continue
    # the headline 10Y carries three decimals in the page's chart metadata
    m = re.search(r'TEChartsMeta = \[\{"value":([0-9.]+)', t)
    if m:
        out = [(a, float(m[1]) if a == "10Y" else b, c, d, e) for a, b, c, d, e in out]
    return out


def _te_date(s):
    """'Nov/25' -> ISO date in the current or previous year (never in the future)."""
    try:
        d = dt.datetime.strptime(s + f"/{NOW.year}", "%b/%d/%Y").date()
    except ValueError:
        return None
    if d > NOW.astimezone(SGT).date() + dt.timedelta(days=1):
        d = d.replace(year=d.year - 1)
    return d.isoformat()


def _swap_rows(rows, day_iso):
    """Median fixed rate per (index, tenor) from one UTC day of DTCC rates rows."""
    buckets = {}
    for r in rows:
        if r.get("Action type") != "NEWT" or r.get("Event type") not in ("TRAD", ""):
            continue
        if (r.get("Package indicator") or "").upper() == "TRUE" or (r.get("Non-standardized term indicator") or "").upper() == "TRUE":
            continue
        prod = r.get("Product name") or r.get("UPI FISN") or ""
        if "Swap" not in prod or "Flt Flt" in prod or "/O " in prod:
            continue
        ccy = r.get("Notional currency-Leg 1") or ""
        und = r.get("UPI Underlier Name") or r.get("Underlier ID-Leg 2") or ""
        lab = next((x for x, c, rx in SWAP_IDX if c == ccy and rx.search(und)), None)
        if not lab:
            continue
        fx = r.get("Fixed rate-Leg 1") or r.get("Fixed rate-Leg 2") or ""
        try:
            rate = float(fx) * 100
            ex = dt.date.fromisoformat((r.get("Execution Timestamp") or "")[:10])
            eff = dt.date.fromisoformat(r["Effective Date"][:10])
            mat = dt.date.fromisoformat(r["Expiration Date"][:10])
        except (KeyError, ValueError):
            continue
        if ex.isoformat() != day_iso or not (-3 <= (eff - ex).days <= 35) or not (-2.0 < rate < 25.0):
            continue
        yrs = (mat - eff).days / 365.25
        ten = next((t for t in SWAP_TENORS if abs(yrs - t) <= (0.06 if t == 1 else 0.1)), None)
        if ten:
            buckets.setdefault((lab, f"{ten}Y"), []).append(rate)
    out = {}
    for k, xs in buckets.items():
        med = _median(xs)
        xs = [x for x in xs if abs(x - med) <= 0.30]  # off-market prints (old trades booked, packages missed) out
        if xs:
            out[k] = (_median(xs), len(xs))
    return out


def _dtcc_rates_day(day):
    """Rows of one UTC day of DTCC CFTC rates: the full-day file, or the intraday files when it is not out yet."""
    try:
        name = f"CFTC_CUMULATIVE_RATES_{day:%Y_%m_%d}.zip"
        z = zipfile.ZipFile(io.BytesIO(get(f"{DTCC_API}/report/cumulative/cftc/{name}", timeout=120, tries=2)))
        return csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8", errors="replace")), "full day"
    except Exception:  # noqa: BLE001
        rows, end, n = dtcc_slices(day, kind="RATES", key="CFTC_IR")
        return rows, f"intraday to {end} ({n} files)"


def _beta_split(H):
    """J4: each 10Y govvy's last 5-session move split into UST beta and local residual, with the residual z."""
    ust = {d: (v, "") for d, v in _bars("UST10Y", "^TNX").items()}
    ud = sorted(ust)

    def uprior(d):
        old = [x for x in ud if x < d]
        return ust[old[-1]][0] if old and (dt.date.fromisoformat(d) - dt.date.fromisoformat(old[-1])).days <= 7 else None
    out = [f"### J4. UST BETA SPLIT, 10Y (last 5 sessions, bp; beta and residual sd from the 2010-2026 study, as of "
           f"{ASIA_BETA_ASOF}; UST = 10Y close of the last US date before each Asian date; local = move minus beta x UST; "
           "z = local / its usual size. ATTRIBUTION ONLY: local moves did not revert in the study, 0 of 93 cells)",
           "market | move | UST | beta | UST part | local | local z | window"]
    for mkt, (beta, sd) in ASIA_BETA.items():
        ser = H.get(("gov", mkt, "10Y"), {})
        ds = sorted(ser)
        if len(ds) < 6:
            continue
        t, t5 = ds[-1], ds[-6]
        if not 5 <= (dt.date.fromisoformat(t) - dt.date.fromisoformat(t5)).days <= 10:
            continue
        u1, u0 = uprior(t), uprior(t5)
        if u1 is None or u0 is None:
            continue
        da, du = (ser[t][0] - ser[t5][0]) * 100, (u1 - u0) * 100
        loc = da - beta * du
        out.append(f"{GOV_NAME[mkt]} | {da:+.1f} | {du:+.1f} | {beta:.2f} | {beta * du:+.1f} | {loc:+.1f} | {loc / sd:+.1f} | {t5} to {t}")
    return out if len(out) > 2 else []


def section_j(outdir):
    L = ["## J. ASIA RATES (govvies and swaps; added 26 Nov 2026. Official curves: Japan MOF, Bank of Korea ECOS, "
         "ChinaMoney CGB; Trading Economics country pages for the other markets; swaps = median fixed rate of US-reported "
         "DTCC prints, spot or IMM start, outright only; evidence, never a gate)"]
    path = os.path.join(outdir, ASIA_HIST)
    H = _asia_hist_load(path)
    failed, gov_n = [], 0
    for mkt, fn in (("JP", _gov_mof), ("KR", _gov_ecos), ("CN", _gov_chinamoney)):
        try:
            gov_n += fn(H)
        except Exception as e:  # noqa: BLE001
            failed.append(f"{mkt} official ({type(e).__name__})")
    TE = {}

    def te(mkt):
        try:
            return mkt, _te_page(mkt)
        except Exception as e:  # noqa: BLE001
            return mkt, e
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        for mkt, res in ex.map(te, list(TE_SLUG)):
            if isinstance(res, Exception):
                failed.append(f"TE {mkt} ({type(res).__name__})")
                continue
            TE[mkt] = {r[0]: r for r in res}
            if mkt in ("JP", "KR", "CN"):
                continue
            for ten, y, d1, m1, ds in res:
                d = _te_date(ds)
                if d and ten in GOV_SHOW.get(mkt, ()):
                    _put(H, "gov", mkt, ten, d, y, "TE")
                    _put(H, "gov_d1", mkt, ten, d, d1, "TE")  # TE's own day change (pp), exact to 0.1bp

    # swaps: backfill full-day files for the UTC weekdays not held, then the latest day
    swap_note = ""
    held = set()
    for (kind, _m, _t), ser in H.items():
        if kind == "swapday":
            held |= {d for d, (v, _s) in ser.items() if v >= 1}
    latest = NOW.date() if NOW.hour >= SLICE_FROM_HOUR else NOW.date() - dt.timedelta(days=1)
    days, d = [], latest
    while len(days) < SWAP_BACKFILL:
        if d.weekday() < 5 and not closed("FX", d):
            days.append(d)
        d -= dt.timedelta(days=1)
    for day in sorted(days):
        if day.isoformat() in held and day != latest:
            continue
        try:
            rows, how = _dtcc_rates_day(day)
            got = _swap_rows(rows, day.isoformat())
            for (lab, ten), (v, n) in got.items():
                _put(H, "swap", lab, ten, day.isoformat(), v, f"DTCC n={n}")
            # a day read, even a holiday with no prints; 0 = read from the intraday files, re-read whole at the next build
            _put(H, "swapday", "DTCC", "-", day.isoformat(), 1 if how == "full day" else 0, "read")
            if day == latest:
                swap_note = f"{day:%a %d %b} UTC, {how}"
        except Exception as e:  # noqa: BLE001
            if day == latest:
                failed.append(f"DTCC rates {day} ({type(e).__name__})")
    _asia_hist_save(path, H)

    # ---- government bonds table
    L.append("### J1. GOVERNMENT BONDS (yield %, changes in bp; 1w = vs the last close at least 7 days before; "
             "1m = vs 30 days before, or Trading Economics' own month change while the history is short; sig = the 1w change in units of its own past 1w changes, "
             "when 30+ days are held; TE levels print to 0.01, so a TE 3d/1w change is good to about 1bp)")
    L.append("market | tenor | yield | 1d | 3d | 1w | 1m | sig | as of | src")
    movers = []
    as_of_max = ""
    for mkt, tens in GOV_SHOW.items():
        for ten in tens:
            ser = H.get(("gov", mkt, ten), {})
            if not ser:
                continue
            last = max(ser)
            v, src = ser[last]
            d1 = _chg(ser, n=1)
            d1te = H.get(("gov_d1", mkt, ten), {}).get(last)
            if src == "TE" and d1te is not None:
                d1 = d1te[0] * 100
            d3, w1 = _chg(ser, n=3), _chg(ser, days=7)
            te_row = TE.get(mkt, {}).get(ten)
            m1 = _chg(ser, days=30)
            if m1 is None and te_row:
                m1 = te_row[3] * 100
            sg = _sig(ser)
            stale = _gov_stale(last, mkt)
            L.append(f"{GOV_NAME[mkt]} | {ten} | {v:.3f} | {_bp(d1)} | {_bp(d3)} | {_bp(w1)} | {_bp(m1)} | "
                     f"{'n/a' if sg is None else f'{sg:+.1f}'} | {last}{' STALE' if stale else ''} | {src}")
            as_of_max = max(as_of_max, last)
            if not stale:
                movers.append((f"{GOV_NAME[mkt]} {ten}", d1, d3, w1))
    # curve: 2s10s (or 3s10s) per market, 1w change
    curve = []
    for mkt, tens in GOV_SHOW.items():
        short = next((t for t in ("2Y", "3Y") if t in tens), None)
        a, b = H.get(("gov", mkt, short), {}), H.get(("gov", mkt, "10Y"), {})
        com = sorted(set(a) & set(b))
        if short and len(com) >= 2:
            sp = {d: (b[d][0] - a[d][0], "") for d in com}  # 10y minus short, in %
            curve.append(f"{GOV_NAME[mkt]} {short[:-1]}s10s {sp[com[-1]][0] * 100:+.0f}bp "
                         f"(1d {_bp(_chg(sp, n=1), 0)}, 1w {_bp(_chg(sp, days=7), 0)})")
    if curve:
        L.append("CURVES: " + " · ".join(curve))

    # ---- swaps table
    L.append(f"### J2. SWAPS (DTCC US-reported prints, {swap_note or 'latest day not read'}; rate = median fixed rate %, "
             "n = prints kept; changes in bp between daily medians of days with 3+ prints; thin = under 3 prints today; "
             "CHECK = the day's change sits 10bp+ apart from the same index's other tenors (likely off-market prints); thin and CHECK rows are left out of MOVERS and never cited; "
             "swap-gov = swap minus the same-tenor government yield where both print)")
    L.append("index | tenor | rate | n | 1d | 3d | 1w | swap-gov | as of")
    def _n(src):
        x = src.split("n=")[-1]
        return int(x) if x.isdigit() else 0
    for lab, _c, _rx in SWAP_IDX:
        # A16 PY03: 1d and 3d changes run between the same report days for every tenor: the index's own days (any
        # tenor printed). A tenor thin on the reference day has no change, rather than a longer window that made a
        # flat 3Y read +40bp and CHECK.
        idx_days = sorted({d for t in SWAP_TENORS for d in H.get(("swap", lab, f"{t}Y"), {})})
        sess_chg = lambda sr, asof, k, _days=idx_days: _sess_chg(_days, sr, asof, k)  # noqa: E731
        # day changes of the other tenors of this index, for the curve-consistency check below
        d1s = {}
        for t in SWAP_TENORS:
            sr = {d: v for d, v in H.get(("swap", lab, f"{t}Y"), {}).items() if _n(v[1]) >= 3}
            if sr and max(sr) == latest.isoformat():
                d1s[t] = sess_chg(sr, latest.isoformat(), 1)
        for t in SWAP_TENORS:
            ten = f"{t}Y"
            ser = H.get(("swap", lab, ten), {})
            if not ser:
                continue
            last = max(ser)
            v, src = ser[last]
            n = src.split("n=")[-1]
            if (latest - dt.date.fromisoformat(last)).days > 6:
                continue
            g = H.get(("gov", SWAP_GOV.get(lab, ""), ten), {})
            gd = max((d for d in g if d <= last), default=None)
            sg = f"{(v - g[gd][0]) * 100:+.0f}bp" if gd and (dt.date.fromisoformat(last) - dt.date.fromisoformat(gd)).days <= 3 else ""
            # changes only between days with 3+ prints: a 1- or 2-print day is often one off-market trade (27 Nov: SORA 3Y "-46 1w")
            sr = {d: x for d, x in ser.items() if _n(x[1]) >= 3}
            d1, d3, w1 = (sess_chg(sr, last, 1), sess_chg(sr, last, 3), _chg(sr, days=7)) if last in sr else (None, None, None)
            thin = " thin" if n.isdigit() and int(n) < 3 else ""
            others = [x for k, x in d1s.items() if k != t and x is not None]
            if not thin and d1 is not None and len(others) >= 2 and abs(d1 - _median(others)) > 10:
                thin = " CHECK"  # moved 10bp+ apart from its own curve on the day (27 Nov: MYR 2Y +21 with 1Y/5Y +1/+2)
            L.append(f"{lab} | {ten} | {v:.3f} | {n}{thin} | {_bp(d1)} | {_bp(d3)} | {_bp(w1)} | {sg} | {last}"
                     f"{'' if last == latest.isoformat() else ' (no prints on ' + latest.isoformat() + ')'}")
            if not thin and last == latest.isoformat():
                movers.append((f"{lab} {ten}", d1, d3, w1))

    # ---- UST beta split (10Y)
    try:
        L.extend(_beta_split(H))
    except Exception as e:  # noqa: BLE001
        failed.append(f"beta split ({type(e).__name__})")

    # ---- movers summary, put right under the heading
    summ = []
    for k, lab in ((1, "1d"), (2, "3d"), (3, "1w")):
        xs = [(m[k], m[0]) for m in movers if m[k] is not None]
        if xs:
            xs.sort()
            rally = ", ".join(f"{n} {x:+.0f}" for x, n in xs[:4] if x <= -0.5)
            sell = ", ".join(f"{n} {x:+.0f}" for x, n in xs[::-1][:3] if x >= 0.5)
            summ.append(f"{lab}: rallied most {rally or 'none'}; sold off most {sell or 'none'}")
    L[1:1] = ["MOVERS (bp; govvies and liquid swaps): " + " | ".join(summ) if summ else "MOVERS: none computed"]

    # ---- commentary
    L.append("### J3. ASIA RATES COMMENTARY (leads with links where the feed gives one; a headline is never a level or a fact by itself)")
    ncom = 0
    for label, url, rx, hours in OFFICIAL_FEEDS + RESEARCH_FEEDS:
        try:
            # the hour in the address: the RBI's servers can hand out a list that is hours old
            rows = _rbi_rows(get(f"{url}&t={NOW:%Y%m%d%H}", timeout=25, tries=2)) if label == "RBI" else _rss_rows(get(url, timeout=25, tries=2))
        except Exception as e:  # noqa: BLE001
            failed.append(f"{label} RSS ({type(e).__name__})")
            continue
        since = NOW - dt.timedelta(hours=hours)
        items = [(when, title, link, day) for title, when, link, day in rows if since <= when <= NOW and rx.search(title)]
        for when, title, link, day in sorted(items, reverse=True)[:4]:
            stamp = f"{when:%d %b} (day only)" if day else f"{when.astimezone(SGT):%d %b %H:%M} SGT"
            L.append(f"- {stamp} · {label} · {title} · {link}")
            ncom += 1
    seen = set()

    def press(job):
        mkt, q, rx = job
        try:
            root = ET.fromstring(get("https://news.google.com/rss/search?" + urllib.parse.urlencode(
                {"q": q + " when:2d", "hl": "en-US", "gl": "US", "ceid": "US:en"}), timeout=25, tries=2))
            return mkt, rx, root, None
        except Exception as e:  # noqa: BLE001
            return mkt, rx, None, e
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        res = list(ex.map(press, ASIA_PRESS))
    since = NOW - dt.timedelta(hours=36)
    for mkt, rx, root, err in res:
        if err is not None:
            failed.append(f"news {mkt} ({type(err).__name__})")
            continue
        items = []
        for it in root.iter("item"):
            title = html.unescape((it.findtext("title") or "").strip())
            src = (it.find("source").text or "").strip() if it.find("source") is not None else ""
            if src:
                title = re.sub(r"\s+-\s+" + re.escape(src) + r"$", "", title)
            try:
                when = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "")
            except Exception:  # noqa: BLE001
                continue
            key = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()[:70]
            if when.tzinfo is None:
                when = when.replace(tzinfo=dt.timezone.utc)
            if not since <= when <= NOW or key in seen or not RATE_WORDS.search(title) or not rx.search(title) or "TradingView" in src:
                continue
            if re.search(r"\b(reit|dividend|stock price|shares? price|ipo|mortgage|seasonal returns|fund)\b|\(0P", title, re.I):
                continue
            seen.add(key)
            items.append((when, title, src))
        for when, title, src in sorted(items, reverse=True)[:2 if mkt != "ALL" else 3]:
            L.append(f"- {when.astimezone(SGT):%d %b %H:%M} SGT · {mkt} · {src or 'Google News'} · {title}")
            ncom += 1
    L.append(f"J status: {gov_n} official curve points read · TE {len(TE)} of {len(TE_SLUG)} pages · swaps {swap_note or 'none'} · "
             f"{ncom} commentary lines" + (f" · failed: {', '.join(failed)}" if failed else ""))
    ng = sum(1 for x in L if x.count(" | ") == 9 and not x.startswith("market"))
    ns = sum(1 for x in L if x.count(" | ") == 8 and not x.startswith("index"))
    return L, f"{ng} govvy + {ns} swap lines, govvies to {as_of_max or 'n/a'}"


# ---------------------------------------------------------------- K. facts block (13 Dec 2026, owner's yes)
# Every number a digest is most likely to get wrong, built by code: the US curve and real yields from the Treasury's
# own daily files, policy rates in force from the central banks (BIS through the Countries tab where no direct series
# is read, with a flag when a scheduled meeting falls after that reading), and which releases are out or still due
# by the build clock. Written for the Gemini Carbon Takeaways (it had printed stale real yields, wrong policy rates and
# unreleased prints); any reader may use it.
RAW_GH = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/"
TREASURY_CURVE = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
                  "all/{ym}?type={kind}&field_tdr_date_value_month={ym}&page&_format=csv")
K_DIRECT = [  # label, country name in the Countries tab, fetcher name
    ("Fed funds target", "United States", "fed"), ("ECB deposit rate", "Euro area", "ecb"),
    ("BoE Bank Rate", "United Kingdom", "boe"), ("RBA cash rate target", "Australia", "rba"),
    ("BoC overnight target", "Canada", "boc"),
]
K_OLD_DAYS = 45  # a reading older than this is flagged even with no meeting on the calendar
K_RULES = """K4. HOW TO USE (any digest; written for Gemini Carbon on the owner's ask, 13 Dec 2026)
1. LEVELS: every level and 1d change comes from section A (markets, contract named), K1 (US curve, 2s10s, real yields), H (Fed cycle) or J (Asia government yields). Print the number, its date and its sign as given there. A change is always against the same series' previous session, never against a figure from another source. A K1 line marked STALE is (unverified): do not print it as today's level.
2. POLICY RATES: from K2 only. A row marked MEETING SINCE, DECISION TODAY or OLD READING is not confirmed: say so, or cite the central bank's own statement.
3. RELEASES: report a print as out only when K3 lists it OUT or you cite the publisher's own dated release. DUE means pending: no actual, no beat or miss. A prior is never an actual. A release K3 does not list is unknown to this block: treat its number as unverified unless you cite the publisher.
4. Any number not in A, H, J or K: print its source beside it and the word (unverified).
5. If the first line of this pack does not carry today's date, open with "facts block stale (<build date>)" and mark every level (unverified)."""


def _treasury_month(kind, ym):
    out = {}
    data = get(TREASURY_CURVE.format(ym=ym, kind=kind), timeout=40).decode("utf-8-sig")
    for r in csv.DictReader(io.StringIO(data)):
        try:
            day = dt.datetime.strptime(r["Date"].strip(), "%m/%d/%Y").date()
        except (KeyError, ValueError, AttributeError):
            continue
        row = {}
        for k, v in r.items():
            try:
                row[k.strip().upper().replace(" ", "")] = float(v)
            except (TypeError, ValueError, AttributeError):
                continue
        out[day] = row
    return out


def treasury_curve(kind):
    """date -> {'2YR': 4.70, '10YR': ...} for this month and last (a new month's file starts empty)."""
    first = NOW.astimezone(NY).date().replace(day=1)
    prev = first - dt.timedelta(days=1)
    out = {}
    for d in (prev, first):
        try:
            out.update(_treasury_month(kind, f"{d:%Y%m}"))
        except Exception:  # noqa: BLE001  (one month missing still leaves the other)
            continue
    return {k: v for k, v in out.items() if k <= NOW.astimezone(NY).date()}


def k_expected_ust(now):
    """The last US session whose Treasury curve should be out: today in New York once it is 18:00 there on a weekday,
    else the previous weekday."""
    ny = now.astimezone(NY)
    d = ny.date()
    if d.weekday() < 5 and ny.hour >= 18 and not closed("UST", d):
        return d
    return prev_weekday(d, "UST")


def k_stale(last, expected):
    """'' when the curve reaches the expected session, else a flag that makes its numbers unverified."""
    n = weekdays_between(last, expected, "UST")
    if n <= 0:
        return ""
    return (f"STALE by {n} d (last {last.isoformat()}, expected {expected.isoformat()}; holiday or late file): "
            "treat these as (unverified) and do not print them as today's levels · ")


def k_curve_lines(nom, real, expected=None):
    """nom/real: date -> row. Two latest dates of each; changes in bp against the same file's previous date.
    Each curve is checked on its own against the expected session; a lagging one is flagged stale."""
    expected = expected or k_expected_ust(NOW)
    L = []
    if len(nom) >= 2:
        d1, d0 = sorted(nom)[-1], sorted(nom)[-2]
        a, b = nom[d1], nom[d0]
        parts = []
        for col, name in (("2YR", "2Y"), ("5YR", "5Y"), ("10YR", "10Y"), ("30YR", "30Y")):
            if col in a and col in b:
                parts.append(f"{name} {a[col]:.2f}% ({(a[col] - b[col]) * 100:+.0f}bp)")
        if all(c in a and c in b for c in ("2YR", "10YR")):
            s1, s0 = (a["10YR"] - a["2YR"]) * 100, (b["10YR"] - b["2YR"]) * 100
            parts.append(f"2s10s {s1:+.0f}bp (prior {s0:+.0f}bp, {s1 - s0:+.0f}bp)")
        L.append(f"UST nominal, close {d1.isoformat()} vs {d0.isoformat()}: " + k_stale(d1, expected) + " · ".join(parts))
    else:
        L.append("UST nominal: Treasury file unavailable")
    if len(real) >= 2:
        d1, d0 = sorted(real)[-1], sorted(real)[-2]
        a, b = real[d1], real[d0]
        parts = []
        for col, name in (("5YR", "5Y real"), ("10YR", "10Y real"), ("30YR", "30Y real")):
            if col in a and col in b:
                parts.append(f"{name} {a[col]:.2f}% ({(a[col] - b[col]) * 100:+.0f}bp)")
        if d1 in nom and d0 in nom and "10YR" in nom[d1] and "10YR" in a and d0 in nom and "10YR" in nom[d0] and "10YR" in b:
            be1, be0 = nom[d1]["10YR"] - a["10YR"], nom[d0]["10YR"] - b["10YR"]
            parts.append(f"10Y breakeven {be1:.2f}% ({(be1 - be0) * 100:+.0f}bp)")
        L.append(f"UST real (TIPS par), close {d1.isoformat()} vs {d0.isoformat()}: " + k_stale(d1, expected) + " · ".join(parts))
    else:
        L.append("UST real: Treasury file unavailable")
    return L


def _last_change(series):
    """[(date str, value)] ascending -> (value now, date it took effect, value before) or None."""
    s = [(d, v) for d, v in series if v is not None and math.isfinite(v)]
    if not s:
        return None
    now = s[-1][1]
    for i in range(len(s) - 1, 0, -1):
        if s[i - 1][1] != now:
            return now, s[i][0], s[i - 1][1]
    return now, s[0][0], None


def _rate_fed():
    up = fred_series("DFEDTARU", "2024-01-01")
    lo = dict(fred_series("DFEDTARL", "2024-01-01"))
    today = NOW.astimezone(NY).date().isoformat()
    up = [(d, v) for d, v in up if d <= today]
    lc = _last_change(up)
    if not lc:
        raise ValueError("no Fed target")
    lower = lo.get(up[-1][0])
    lvl = f"{lower:.2f}-{lc[0]:.2f}%" if lower is not None else f"upper {lc[0]:.2f}%"
    before = None
    if lc[2] is not None:  # the range before the last move: the day before it took effect
        prior_day = max((d for d, _ in up if d < lc[1]), default=None)
        lo_b = lo.get(prior_day) if prior_day else None
        before = f"{lo_b:.2f}-{lc[2]:.2f}%" if lo_b is not None else f"upper {lc[2]:.2f}%"
    return lvl, up[-1][0], lc[1], before, "FRED DFEDTARL/DFEDTARU"


def _rate_ecb():
    t = get("https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?startPeriod=2024-01-01&format=csvdata").decode()
    rows = []
    for r in csv.DictReader(io.StringIO(t)):
        try:
            rows.append((r["TIME_PERIOD"], float(r["OBS_VALUE"])))
        except (KeyError, ValueError):
            continue
    rows.sort()
    lc = _last_change(rows)
    return f"{lc[0]:.2f}%", rows[-1][0], lc[1], lc[2], "ECB data portal FM DFR"


def _rate_boe():
    t = get("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/2024"
            "&Dateto=now&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y").decode()
    rows = []
    for ln in t.splitlines()[1:]:
        d, _, v = ln.partition(",")
        try:
            rows.append((dt.datetime.strptime(d.strip(), "%d %b %Y").date().isoformat(), float(v)))
        except ValueError:
            continue
    rows.sort()
    lc = _last_change(rows)
    return f"{lc[0]:.2f}%", rows[-1][0], lc[1], lc[2], "BoE database IUDBEDR"


def _rate_rba():
    t = get("https://www.rba.gov.au/statistics/tables/csv/f1-data.csv").decode("utf-8-sig", "replace")
    rows = []
    for r in csv.reader(io.StringIO(t)):
        if len(r) < 2:
            continue
        try:
            d = dt.datetime.strptime(r[0].strip(), "%d-%b-%Y").date().isoformat()
            rows.append((d, float(r[1])))
        except ValueError:
            continue
    rows.sort()
    lc = _last_change(rows)
    return f"{lc[0]:.2f}%", rows[-1][0], lc[1], lc[2], "RBA F1 cash rate target (daily)"


def _rate_boc():
    j = json.loads(get("https://www.bankofcanada.ca/valet/observations/V39079/json?start_date=2024-01-01").decode())
    rows = sorted((o["d"], float(o["V39079"]["v"])) for o in j.get("observations", []) if o.get("V39079", {}).get("v"))
    lc = _last_change(rows)
    return f"{lc[0]:.2f}%", rows[-1][0], lc[1], lc[2], "Bank of Canada Valet V39079"


K_FETCH = {"fed": _rate_fed, "ecb": _rate_ecb, "boe": _rate_boe, "rba": _rate_rba, "boc": _rate_boc}


def k_meetings(cal_csv):
    """Countries tab calendar.csv text -> {country: [meeting dates]} from its policy_rate rows."""
    out = {}
    for r in csv.DictReader(io.StringIO(cal_csv)):
        if r.get("indicator") == "policy_rate":
            try:
                out.setdefault(r["country"], set()).add(dt.date.fromisoformat(r["release_date"]))
            except (KeyError, ValueError):
                continue
    return {c: sorted(v) for c, v in out.items()}


K_EFFECT_LAG = {"Euro area": 7}  # days from the decision until the daily series can show it (the ECB: next Wednesday)


def k_meeting_flag(country, reading, meetings, today, changed=None):
    """'' or a flag when a scheduled meeting falls on or after the reading date (up to today), or is today.

    A reading taken on the meeting day can still show the old rate (the ECB's decision of 17 Dec 2026 took effect
    23 Dec), so a meeting on the reading date counts unless the series already changed on or after that meeting
    (`changed`, the date the current level took effect, known for the direct series only). The ECB's daily series goes on
    printing the old rate until the new one takes effect, so there a reading inside that gap is flagged too."""
    ms = meetings.get(country, [])
    lag = dt.timedelta(days=K_EFFECT_LAG.get(country, 0) if changed else 0)
    since = [m for m in ms if reading - lag <= m < today and not (changed and changed >= m)]
    if since:
        return (f"MEETING SINCE: {since[-1].isoformat()} is on or after this reading (a decision can take effect days "
                "later); confirm the decision before citing")
    if today in ms:
        return f"DECISION TODAY {today.isoformat()} (local): pending until the central bank publishes"
    if (today - reading).days > K_OLD_DAYS:
        return f"OLD READING ({(today - reading).days} d): confirm with the central bank before citing"
    return ""


def k_cal_from_csv(cal_csv):
    """Countries tab calendar.csv (publisher local times) -> release dicts with the SGT time, one per release."""
    out, seen = [], set()
    for r in csv.DictReader(io.StringIO(cal_csv)):
        if r.get("indicator") in ("next_meeting", "rates_curve_policy_rate"):
            continue
        try:
            day = dt.date.fromisoformat(r["release_date"])
        except (KeyError, ValueError):
            continue
        ev = (r.get("publisher_event") or r.get("indicator") or "").strip()
        if r.get("indicator") == "policy_rate":
            ev = "policy decision"
        key = (r.get("country"), ev, day)
        if key in seen:
            continue
        seen.add(key)
        t, tz, when = (r.get("release_time_local") or "").strip(), (r.get("tz") or "").strip(), None
        if t and tz:
            try:
                hh, mm = (int(v) for v in t.split(":"))
                when = dt.datetime(day.year, day.month, day.day, hh, mm, tzinfo=ZoneInfo(tz)).astimezone(SGT)
            except (ValueError, KeyError, Exception):  # noqa: BLE001  (an unknown zone or a bad time keeps the date only)
                when = None
        out.append({"c": r.get("country", "?"), "d": (when.date() if when else day), "when": when, "ev": ev,
                    "per": (r.get("period_covered") or "").strip()})
    return out


def k_cal_from_json(cal):
    """The Countries tab snapshot's own list (times already SGT; it drops days before yesterday)."""
    out = []
    for x in cal:
        try:
            day = dt.date.fromisoformat(x["d"])
        except (KeyError, ValueError):
            continue
        when = None
        if (x.get("t") or "").strip():
            try:
                hh, mm = (int(v) for v in x["t"].split(":"))
                when = dt.datetime(day.year, day.month, day.day, hh, mm, tzinfo=SGT)
            except ValueError:
                pass
        out.append({"c": x.get("c", "?"), "d": day, "when": when, "ev": (x.get("ev") or "").strip(), "per": x.get("per") or ""})
    return out


K_STATS = re.compile(r"central bank survey|national summary data|weekly report|analytical accounts|balance sheet|"
                     r"weekly financial statement|accounts \(every ten days\)|^H\.\d|factors affecting reserve|"
                     r"assets and liabilities of commercial banks|banks and money|release calendar", re.I)


def k_release_lines(rel, built, back_h=72, ahead_h=24, cap=30):
    """Release dicts -> OUT / DUE / TODAY lines around the build time (SGT); balance-sheet statistics are counted
    in one line, not listed."""
    out_l, due_l, undated, nstat = [], [], [], 0
    lo, hi = built - dt.timedelta(hours=back_h), built + dt.timedelta(hours=ahead_h)
    for x in rel:
        if K_STATS.search(x["ev"]):
            nstat += 1
            continue
        name = f"{x['c']} · {x['ev']}" + (f" ({x['per']})" if x.get("per") else "")
        when, day = x.get("when"), x["d"]
        if when:
            if lo <= when <= built:
                out_l.append((when, f"OUT {when:%a %d %b %H:%M} SGT · {name}"))
            elif built < when <= hi:
                due_l.append((when, f"DUE {when:%a %d %b %H:%M} SGT · {name}"))
        elif day == built.date():
            undated.append(f"TODAY, time not published · {name} (pending until the publisher shows it)")
        elif lo.date() <= day < built.date():
            out_l.append((dt.datetime(day.year, day.month, day.day, tzinfo=SGT), f"OUT {day:%a %d %b} (time not published) · {name}"))
    out_l.sort(); due_l.sort()
    L = [v for _, v in out_l][-cap:] + [v for _, v in due_l][:cap] + undated[:cap]
    if nstat:
        L.append(f"({nstat} central-bank balance-sheet and money statistics in the calendar are not listed)")
    return L, len(out_l), len(due_l) + len(undated)


def section_k():
    built = NOW.astimezone(SGT)
    L = ["## K. FACTS BLOCK (code-built; US Treasury, FRED, ECB, BoE, RBA, BoC, BIS via the Countries tab, Countries tab "
         "release calendar; read K4 before citing any level, policy rate or release)"]
    st = []
    # K1
    L.append("### K1. US CURVE AND REAL YIELDS (US Treasury daily par yield files; changes vs the file's previous date)")
    try:
        nom, real = treasury_curve("daily_treasury_yield_curve"), treasury_curve("daily_treasury_real_yield_curve")
        L += k_curve_lines(nom, real)
        st.append(f"curve to {max(nom).isoformat() if nom else 'n/a'}")
    except Exception as e:  # noqa: BLE001
        L.append(f"K1 failed ({type(e).__name__})"); st.append("curve failed")
    # K2
    L.append("### K2. POLICY RATES IN FORCE (direct series where read; others BIS via the Countries tab, with the "
             "date of that reading)")
    today = built.date()
    try:
        cal_csv = get(RAW_GH + "main/countries/calendar.csv", timeout=40).decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        cal_csv = ""
    meetings = k_meetings(cal_csv) if cal_csv else {}
    try:
        cj = json.loads(get(RAW_GH + "countries-data/countries.json", timeout=60).decode())
    except Exception:  # noqa: BLE001
        cj = {}
    direct_done, nrate = set(), 0
    for label, country, key in K_DIRECT:
        try:
            lvl, asof, since, before, src = K_FETCH[key]()
            prev = "" if before is None else (f", from {before}" if isinstance(before, str) else f", from {before:.2f}%")
            flag = k_meeting_flag(country, dt.date.fromisoformat(asof), meetings, today, dt.date.fromisoformat(since))
            L.append(f"{country} · {label} {lvl} · in force since {since}{prev} · read {asof} · {src}" + (f" · {flag}" if flag else ""))
            direct_done.add(country); nrate += 1
        except Exception as e:  # noqa: BLE001
            L.append(f"{country} · {label}: direct read failed ({type(e).__name__}); see the BIS row below if any")
    rows = [r for r in cj.get("rows", []) if r.get("i") == "policy_rate" and r.get("c") not in direct_done]
    for r in sorted(rows, key=lambda r: r.get("c", "")):
        try:
            reading = dt.date.fromisoformat(r["d"])
            flag = k_meeting_flag(r["c"], reading, meetings, today)
            age = (today - reading).days
            L.append(f"{r['c']} · policy rate {float(r['v']):.2f}% · reading {reading.isoformat()} ({age} d old) · "
                     f"{r.get('ag', 'BIS')}" + (f" · {flag}" if flag else ""))
            nrate += 1
        except (KeyError, TypeError, ValueError):
            continue
    if not rows:
        L.append("Countries tab policy rates unavailable: any other policy rate is (unverified)")
    st.append(f"{nrate} policy rates")
    # K3
    L.append(f"### K3. RELEASES BY THE BUILD CLOCK ({built:%d %b %H:%M} SGT; Countries tab release calendar, 20 countries, "
             "publisher calendars; OUT = scheduled time passed, the number itself is not here; DUE = pending)")
    rel = k_cal_from_csv(cal_csv) if cal_csv else []
    rl, n_out, n_due = k_release_lines(rel or k_cal_from_json(cj.get("cal", [])), built)
    L += rl or ["Release calendar unavailable: treat every print as (unverified) unless you cite the publisher"]
    st.append(f"releases {n_out} out/{n_due} due")
    L.append(K_RULES)
    return L, " · ".join(st)


LAGGARDS_URL = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/drivers-data/laggards.json"


def section_l():
    """L: laggard scan (14 Dec 2026, owner's ask, rule R90) read from the Drivers job's laggards.json."""
    L = ["## L. LAGGARD SCAN (Drivers job, drivers_live/laggard.py; rates = 1Y/2Y swap/OIS medians from the DTCC public "
         "tape, FX = USD pairs at 17:00 New York, + = USD up; residual z vs a vol-adjusted beta-weighted peer basket over 1w/1m/3m (each move in its own realised sd); "
         "a flag for judgment, never a gate; base rates in docs/laggard_scan.md)"]
    d = json.loads(get(f"{LAGGARDS_URL}?t={int(NOW.timestamp())}", timeout=30, tries=3))
    built = dt.datetime.fromisoformat(d["built_at"])
    age = (NOW - built).total_seconds() / 3600
    L.append(f"Built {built.astimezone(SGT):%a %d %b %H:%M} SGT" + (f" — STALE by {age / 24:.1f} days, cite nothing from L"
                                                                    if age > 30 else ""))

    def one(r, kind, tag):
        v, t = r["h"][r["horizon"]], r.get("trigger") or {}
        u, dp = ("bp", 0) if kind == "bp" else ("%", 2)
        lv = (lambda x: "n/a" if x is None else f"{x:.3f}%") if kind == "bp" else (lambda x: "n/a" if x is None else f"{x:.4f}" if x < 100 else f"{x:.2f}")
        thin = f"; DTCC prints 5d {r['prints_5d']}{' THIN' if r['prints_5d'] < 10 else ''}" if "prints_5d" in r else ""
        return (f"{tag} {r['key']} {r['horizon']}: moved {v['move']:+.{dp}f}{u} vs peers' plain average {v['peer']:+.{dp}f}{u} (vol-adj beta {r['beta']}, "
                f"expected {v['expected']:+.{dp}f}{u}, residual z {v['z']:+.1f}, to {v['date']}) | catch-up {r['direction']} | "
                f"{t.get('status', 'no trigger')}: {t.get('rule', '')} = MA5 {lv(t.get('ma5'))}, prior 5d {lv(t.get('prior5_low'))}"
                f" to {lv(t.get('prior5_high'))}, last {lv(t.get('last'))} ({t.get('date', 'n/a')}){thin}")
    # Observation freshness per row (Codex P1, 14 Dec): a fresh build can still hold old market data when a
    # source stops, so each row's own observation date is checked against the last completed weekday session.
    exp_s = prev_weekday(NOW.astimezone(dt.timezone.utc).date(), "FX")

    def obs_of(r):
        return r.get("obs_date") or (r.get("h", {}).get(r.get("horizon") or "", {}) or {}).get("date")

    def overdue(r):
        try:
            return weekdays_between(dt.date.fromisoformat(obs_of(r)), exp_s, "FX")
        except (TypeError, ValueError):
            return 99
    stale = []
    n = 0
    for kind, tag, rows in [("bp", "RATES", r) for _, r in sorted((d.get("rates") or {}).items())] + [("%", "FX", d.get("fx") or [])]:
        for r in rows:
            if r.get("flag") == "stale" or (r.get("flag") in ("laggard", "thin", "near") and overdue(r) > 1):
                stale.append(f"{r['key']} (last own data {obs_of(r) or 'n/a'}, {overdue(r)} sessions behind)")
            elif r.get("flag") == "laggard":
                L.append(one(r, kind, tag)); n += 1
    if not n:
        L.append("No laggard clears the bar (|residual z| >= 1.5 against a peer move of 1 sd or more).")
    thin = [r["key"] for rows in (d.get("rates") or {}).values() for r in rows if r.get("flag") == "thin" and overdue(r) <= 1]
    if thin:
        L.append("Thin tape, not a flag (fewer than 10 DTCC prints in 5 days; check a second source first): " + ", ".join(thin))
    near = [r for rows in (d.get("rates") or {}).values() for r in rows if r.get("flag") == "near" and overdue(r) <= 1]
    near += [r for r in d.get("fx") or [] if r.get("flag") == "near" and overdue(r) <= 1]
    if near:
        L.append("Near the bar, watch only (residual z 1.0-1.5 against the peers' move): " + ", ".join(
            f"{r['key']} {r['horizon']} z {r['h'][r['horizon']]['z']:+.1f}" for r in near))
    lead = [r["key"] for rows in (d.get("rates") or {}).values() for r in rows if r.get("flag") == "leader"]
    lead += [r["key"] for r in d.get("fx") or [] if r.get("flag") == "leader"]
    if lead:
        L.append("Leaders (ran ahead of peers; no catch-up read): " + ", ".join(lead))
    if stale:
        L.append(f"STALE, not ARMED (the market's own data stopped before the last completed session {exp_s}; cite nothing, "
                 "check the source): " + ", ".join(stale))
    if d.get("failures"):
        L.append("Not loaded: " + "; ".join(d["failures"]))
    return L, (f"{n} laggards" + (f", {len(stale)} stale" if stale else "") if age <= 30 else "stale")


# ---------------------------------------------------------------- R. G7 + Asia government yield board (R99)
G7_HIST = "g7_rates_history.csv"   # same layout as ASIA_HIST: date,kind,market,tenor,source,value (kind gov | gov_d1)
# The current Federal bond of each tenor (Bundesbank BBSSY, Frankfurt midday), the level the market quotes and the one
# hybrid/market_sources.py uses. Until 1 Jan 2027 this read BBSIS, the fitted zero-coupon curve, 8bp higher at 10Y.
BUNDESBANK = "https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.{key}.A?format=csv&lastNObservations={n}"
BUND_KEYS = {"2Y": "A610.000000WT0202", "5Y": "A620.000000WT0505", "10Y": "A630.000000WT1010", "30Y": "A640.000000WT3030"}
BUND_SRC = "Bundesbank bond"
BOE_IADB = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom={f}"
            "&Dateto=now&SeriesCodes=IUDSNPY,IUDMNPY,IUDLNPY&CSVF=TN&UsingCodes=Y")
RBA_F2 = "https://www.rba.gov.au/statistics/tables/csv/f2-data.csv"
BOC_VALET = "https://www.bankofcanada.ca/valet/observations/{codes}/json?recent={n}"
BOC_CODES = {"BD.CDN.2YR.DQ.YLD": "2Y", "BD.CDN.5YR.DQ.YLD": "5Y", "BD.CDN.10YR.DQ.YLD": "10Y", "BD.CDN.LONG.DQ.YLD": "30Y"}
# Board rows: (market, tenors). G7+ from official publishers (NZ and UK 2Y from Trading Economics); Asia rows come
# from section J's history (official JP/KR/CN, TE for the rest).
R_BOARD = [("US", ("2Y", "5Y", "10Y", "30Y")), ("DE", ("2Y", "5Y", "10Y", "30Y")), ("UK", ("2Y", "5Y", "10Y", "20Y")),
           ("JP", ("2Y", "5Y", "10Y", "30Y")), ("AU", ("2Y", "3Y", "5Y", "10Y")), ("NZ", ("2Y", "5Y", "10Y")),
           ("CA", ("2Y", "5Y", "10Y", "30Y")), ("KR", ("3Y", "10Y")), ("IN", ("2Y", "10Y")), ("SG", ("2Y", "10Y")),
           ("CN", ("2Y", "10Y")), ("TW", ("10Y",)), ("TH", ("10Y",)), ("MY", ("10Y",)), ("ID", ("10Y",)),
           ("PH", ("10Y",)), ("HK", ("10Y",))]
# Normal publication lag in weekdays (BoE, RBA F2 and BoC files arrive one to two business days after the close):
# printed beside a BEHIND row as information; a row is BEHIND whenever the last completed close is missing.
R_LAG = {"BoE": 2, "RBA F2": 2, "Bank of Canada": 2}
R_NAME = {"US": "UST", "DE": "Bund", "UK": "Gilt", "JP": "JGB", "AU": "ACGB", "NZ": "NZGB", "CA": "GoC", **GOV_NAME}
R_CURVES = [("US", "2Y", "10Y"), ("US", "5Y", "30Y"), ("DE", "2Y", "10Y"), ("UK", "2Y", "10Y"), ("JP", "2Y", "10Y"),
            ("JP", "10Y", "30Y"), ("AU", "3Y", "10Y"), ("NZ", "2Y", "10Y"), ("CA", "2Y", "10Y"), ("KR", "3Y", "10Y"),
            ("IN", "2Y", "10Y"), ("SG", "2Y", "10Y")]


def _r_official(H, short):
    """Official G7+ closes into H; `short` = history too short, so fetch about a year back. Returns failures."""
    failed = []
    # US Treasury par curve (month files)
    try:
        first = NOW.astimezone(NY).date().replace(day=1)
        months = [first]
        for _ in range(13 if short else 1):
            months.append((months[-1] - dt.timedelta(days=1)).replace(day=1))
        for m in months:
            try:
                curve = _treasury_month("daily_treasury_yield_curve", f"{m:%Y%m}")
            except urllib.error.HTTPError as e:
                if m == first and e.code == 404 and NOW.astimezone(NY).day <= 5:
                    continue   # the new month's file appears with its first close; last month still has to be read
                raise
            for day, row in curve.items():
                for ten, col in (("2Y", "2YR"), ("5Y", "5YR"), ("10Y", "10YR"), ("30Y", "30YR")):
                    if col in row:
                        _put(H, "gov", "US", ten, day.isoformat(), row[col], "US Treasury")
    except Exception as e:  # noqa: BLE001
        failed.append(f"US Treasury ({type(e).__name__})")
    # Germany: yield of the current Federal bond of each tenor. Stored rows of another source (the zero-coupon curve
    # read until 1 Jan 2027) are dropped once the bond's own history is in, so no change mixes two definitions.
    for ten, key in BUND_KEYS.items():
        try:
            held = H.get(("gov", "DE", ten), {})
            full = sum(src == BUND_SRC for _v, src in held.values()) < 120
            raw = get(BUNDESBANK.format(key=key, n=420 if full else 15), timeout=40).decode("utf-8", "replace")
            rows = re.findall(r"^(\d{4}-\d{2}-\d{2});(-?\d+,\d+)", raw, re.M)
            if not rows:
                raise ValueError("no rows")
            for d in [d for d, (_v, src) in held.items() if src != BUND_SRC]:
                del held[d]
            for d, v in rows:
                _put(H, "gov", "DE", ten, d, float(v.replace(",", ".")), BUND_SRC)
        except Exception as e:  # noqa: BLE001
            failed.append(f"DE {ten} Bundesbank ({type(e).__name__})")
    # UK: Bank of England nominal par yields 5Y/10Y/20Y (published about two days late)
    try:
        f = (NOW - dt.timedelta(days=400 if short else 20)).strftime("%d/%b/%Y")
        raw = get(BOE_IADB.format(f=f), timeout=40).decode("utf-8", "replace")
        for r in csv.DictReader(io.StringIO(raw)):
            try:
                d = dt.datetime.strptime(r["DATE"].strip(), "%d %b %Y").date().isoformat()
            except (KeyError, ValueError):
                continue
            for code, ten in (("IUDSNPY", "5Y"), ("IUDMNPY", "10Y"), ("IUDLNPY", "20Y")):
                try:
                    _put(H, "gov", "UK", ten, d, float(r[code]), "BoE")
                except (KeyError, TypeError, ValueError):
                    pass
    except Exception as e:  # noqa: BLE001
        failed.append(f"UK BoE ({type(e).__name__})")
    # Australia: RBA F2 (interpolated benchmark yields, published next business day)
    try:
        raw = get(RBA_F2, timeout=60).decode("utf-8-sig", "replace")
        cut = (NOW - dt.timedelta(days=400)).date()
        ids = None
        for c in csv.reader(io.StringIO(raw)):
            if c and c[0] == "Series ID":
                ids = c
                continue
            if not (ids and c):
                continue
            try:
                d = dt.datetime.strptime(c[0], "%d-%b-%Y").date()
            except ValueError:
                continue
            if d < cut:
                continue
            for sid, ten in (("FCMYGBAG2D", "2Y"), ("FCMYGBAG3D", "3Y"), ("FCMYGBAG5D", "5Y"), ("FCMYGBAG10D", "10Y")):
                try:
                    _put(H, "gov", "AU", ten, d.isoformat(), float(c[ids.index(sid)]), "RBA F2")
                except (ValueError, IndexError):
                    pass
    except Exception as e:  # noqa: BLE001
        failed.append(f"AU RBA ({type(e).__name__})")
    # Canada: Bank of Canada Valet benchmark bond yields
    try:
        d = json.loads(get(BOC_VALET.format(codes=",".join(BOC_CODES), n=300 if short else 15), timeout=40))
        for o in d.get("observations") or []:
            for code, ten in BOC_CODES.items():
                try:
                    _put(H, "gov", "CA", ten, o["d"], float(o[code]["v"]), "Bank of Canada")
                except (KeyError, TypeError, ValueError):
                    pass
    except Exception as e:  # noqa: BLE001
        failed.append(f"CA BoC ({type(e).__name__})")
    # New Zealand (RBNZ refuses cloud clients) and the UK 2Y: Trading Economics, levels to 0.01
    # TE prints the live quote. A session still open at build time (NZ at 06:38 SGT is mid-morning) is never stored as
    # a close: its previous close (quote minus TE's own day change) goes in under the previous weekday instead.
    for mkt, slug, keep in (("NZ", "new-zealand", ("2Y", "5Y", "10Y")), ("UK", "united-kingdom", ("2Y",))):
        try:
            for ten, y, d1, _m1, ds in _te_page(mkt, slug):
                d = _te_date(ds)
                if not (d and ten in keep):
                    continue
                if _r_session_closed(mkt, d):
                    _put(H, "gov", mkt, ten, d, y, "TE")
                    _put(H, "gov_d1", mkt, ten, d, d1, "TE")
                else:
                    prev = prev_weekday(dt.date.fromisoformat(d), mkt)
                    _put(H, "gov", mkt, ten, prev.isoformat(), round(y - d1, 4), "TE")
        except Exception as e:  # noqa: BLE001
            failed.append(f"{mkt} TE ({type(e).__name__})")
    return failed


R_CLOSE = {"NZ": ("Pacific/Auckland", 17, 0), "UK": ("Europe/London", 16, 30)}


def _r_session_closed(mkt, date_iso, now=None):
    """True once the market's local session for `date_iso` has closed (TE rows only)."""
    tz, hh, mm = R_CLOSE[mkt]
    z = ZoneInfo(tz)
    close = dt.datetime.combine(dt.date.fromisoformat(date_iso), dt.time(hh, mm), z)
    return (now or NOW) >= close


def _r_stats(ser):
    """Board statistics of a {date: (value, src)} series (values in %)."""
    ds = sorted(ser)
    v = [ser[d][0] for d in ds]
    out = {"last": v[-1], "date": ds[-1], "src": ser[ds[-1]][1], "n": len(v)}
    out["d1"] = (v[-1] - v[-2]) * 100 if len(v) > 1 else None
    out["w1"], out["m1"], out["m3"] = _chg(ser, days=7), _chg(ser, days=30), _chg(ser, days=91)
    out["sig"] = _sig(ser)
    ch = [abs(v[i] - v[i - 1]) * 100 for i in range(max(1, len(v) - 20), len(v))]
    out["mad"] = sum(ch) / len(ch) if len(ch) >= 10 else None
    out["ma20"] = sum(v[-20:]) / 20 if len(v) >= 20 else None
    out["ma100"] = sum(v[-100:]) / 100 if len(v) >= 100 else None
    yr = v[-250:]
    out["pct"] = (100 * sum(1 for x in yr if x <= v[-1]) / len(yr)) if len(yr) >= 120 else None
    if len(v) >= 6:
        lo, hi = min(v[-6:-1]), max(v[-6:-1])
        out["turn"] = "above prior 5d high" if v[-1] > hi else "below prior 5d low" if v[-1] < lo else "inside prior 5d range"
    else:
        out["turn"] = "n/a"
    return out


def _r_overdue(date_iso, mkt=None):
    """Sessions of the market between a close and the last completed weekday before the build (SGT)."""
    cal = "UST" if mkt == "US" else mkt if mkt in HOLS else "FX"  # no list held: 25 December and 1 January only
    try:
        d = dt.date.fromisoformat(date_iso)
    except (TypeError, ValueError):
        return 99
    return weekdays_between(d, prev_weekday(NOW.astimezone(SGT).date(), cal), cal)


def _gov_stale(last, mkt):
    """Older than four days with a session of its own market missing since: a long holiday alone is not late data."""
    return (NOW.astimezone(SGT).date() - dt.date.fromisoformat(last)).days > 4 and _r_overdue(last, mkt) > 0


def section_r(outdir):
    """R: one board of government yields for the R99 universe and the YIELD MARKS that daily-close YLD:<code> cards
    are filled and marked on. US/DE/UK/AU/CA official; NZ and UK 2Y Trading Economics; Asia from section J's history."""
    L = ["## R. RATES BOARD G7 + ASIA AND YIELD MARKS (added 19 Dec 2026, rule R99; official closes: US Treasury par curve, "
         "Bundesbank current bonds, Bank of England par yields (about two days late), RBA F2, Bank of Canada; NZ and UK 2Y Trading "
         "Economics; Asia rows from section J (MOF, BOK ECOS, ChinaMoney, Trading Economics). Yield %, changes bp; "
         "evidence, never a gate)"]
    path = os.path.join(outdir, G7_HIST)
    H = _asia_hist_load(path)
    short = len(H.get(("gov", "DE", "10Y"), {})) < 120
    failed = _r_official(H, short)
    _asia_hist_save(path, H)
    A = _asia_hist_load(os.path.join(outdir, ASIA_HIST))
    for (kind, mkt, ten), ser in A.items():
        if kind == "gov" and any(m == mkt for m, _t in R_BOARD) and mkt not in ("US", "DE", "UK", "AU", "NZ", "CA"):
            H[(kind, mkt, ten)] = ser
    L.append("### R1. BOARD (1w/1m/3m = vs the last close 7/30/91 days before; sig = 1w change in units of its own 1w "
             "changes; trend = MA20 vs MA100 of the yield; turn = close vs the prior 5 closes; MAD20 = mean absolute daily "
             "change over 20 closes, bp; floor = R99's stop floor 1.5 x MAD20; pct = 1y percentile of the level)")
    L.append("code | yield | as of | 1d | 1w | 1m | 3m | sig | trend | turn | MAD20 | floor | pct | src")
    marks, stats, stale, movers = [], {}, [], []
    for mkt, tens in R_BOARD:
        for ten in tens:
            ser = H.get(("gov", mkt, ten), {})
            if not ser:
                continue
            s = _r_stats(ser)
            code = f"{mkt}{ten}"
            stats[code] = s
            dp = 3 if mkt == "JP" else 2
            od = _r_overdue(s["date"], mkt)
            if od >= 1:
                lag = R_LAG.get(s["src"], 0)
                stale.append(f"{code} (last {s['date']}, {od} session{'s' if od > 1 else ''} behind"
                             + (", within the publisher's normal lag" if od <= lag else "") + ")")
            trend = ("n/a" if s["ma100"] is None else "up" if s["ma20"] > s["ma100"] else "down")
            def fm(x, f):
                return "n/a" if x is None else format(x, f)
            floor = None if s["mad"] is None else 1.5 * s["mad"]
            L.append(f"{code} {R_NAME.get(mkt, mkt)} | {s['last']:.{dp}f} | {s['date']} | {_bp(s['d1'])} | {_bp(s['w1'])} | "
                     f"{_bp(s['m1'])} | {_bp(s['m3'])} | {fm(s['sig'], '+.1f')} | {trend} | {s['turn']} | "
                     f"{fm(s['mad'], '.1f')} | {fm(floor, '.1f')} | {fm(s['pct'], '.0f')} | {s['src']}")
            marks.append(f"YLD|{code}|{s['date']}|{s['last']:.3f}|{s['src']}")
            if s["sig"] is not None and abs(s["sig"]) >= 1.5 and od == 0:
                movers.append((abs(s["sig"]), f"{code} 1w {_bp(s['w1'])}bp (sig {s['sig']:+.1f})"))
    L.append("MOVERS (|sig| >= 1.5, current rows): " + (", ".join(m for _a, m in sorted(movers, reverse=True)) or "none"))
    L.append("### R2. CURVES AND SPREADS TO UST 10Y (bp; changes over the same windows, on dates both legs printed)")

    def spread(a, b):
        sa, sb = H.get(a, {}), H.get(b, {})
        common = {d: ((sa[d][0] - sb[d][0]), "x") for d in sa if d in sb}
        return common
    for mkt, t1, t2 in R_CURVES:
        sp = spread(("gov", mkt, t2), ("gov", mkt, t1))
        if len(sp) >= 2:
            s = _r_stats(sp)
            L.append(f"{mkt} {t1}{t2.rstrip('Y')} | {s['last'] * 100:+.0f} | {s['date']} | 1w {_bp(s['w1'], 0)} | 1m {_bp(s['m1'], 0)} | 3m {_bp(s['m3'], 0)}")
    for mkt, _t in R_BOARD:
        if mkt == "US":
            continue
        sp = spread(("gov", mkt, "10Y"), ("gov", "US", "10Y"))
        if len(sp) >= 2:
            s = _r_stats(sp)
            L.append(f"{mkt}10Y-US10Y | {s['last'] * 100:+.0f} | {s['date']} | 1w {_bp(s['w1'], 0)} | 1m {_bp(s['m1'], 0)} | 3m {_bp(s['m3'], 0)}")
    L.append("### R3. YIELD MARKS (machine lines for R99 YLD:<code> cards: YLD|code|close date|close %|publisher; "
             "fill, stop and target are tested on these daily closes only; a code not listed has no mark today)")
    L += marks
    if stale:
        L.append("BEHIND (no close yet for the last completed weekday session; BoE, RBA F2 and BoC normally publish one "
                 "to two weekdays late): cite the level with its date, never as today's; a YLD card on it is filled, "
                 "stopped or marked only at a newer close: " + ", ".join(stale))
    if failed:
        L.append("Not loaded: " + "; ".join(failed))
    status = f"{len(marks)} yields" + (f", {len(stale)} behind" if stale else "") + (f", {len(failed)} failed" if failed else "")
    return L, status


# ---------------------------------------------------------------- assemble
HOW_TO = """HOW TO USE (Macro Takeaways; part of STEP 2 item 1, added 1 Nov 2026 at Mayank's request; this file is data from a pre-run script, its numbers carry their sources)
1. TAPE: take the TAPE strip levels from section A with the quote times printed there; web-search only a level that is missing here or flagged "stale by N d" or SELF-CHECK FAIL (a row flagged "market closed" shows that market's last session: cite it with its date). Reconcile source-quoted levels against A as before.
2. PRICE ACTION: every theme and every trade card names its main proxy's line from A in one clause: trend (vs MA50/MA200), the 1w move in sigma, ext, and any flag, e.g. "price: above 50/200, 1w +1.8 sigma, ext +1.9, 20d HIGH". A BUILD-UP flag is the trade_book_spec washout screen's test on the same bars; price alone is never crowding.
3. POSITIONING BUILD-UP: undo Drive's backslash escapes in the section C query (\\_ to _, \\* to *, and so on: the query itself has no backslash), then run it with execute_sql (project diiwqbxyhtgvozhncoef) in the same pass as R02. In each theme's Positioning line cite the series for its market whose 4-week change |d4| is 25 points or more, as "<series>: 3y pct <pct> (4w <d4>)". A build-up is not an extreme: R02 alone decides HARD POSITIONING and R09's crowd field.
4. PARTICIPATION: from section B cite, in the Positioning line of a theme or on a card whose proxy is one of these futures, the price/OI read and volume vs its 20-day average. A move on falling OI (short covering, long liquidation) is weaker evidence of conviction than one on rising OI.
5. FX OPTIONS: from section D cite, on FX themes and FX cards, the pair's option notional vs its 20-day average and the base-call share against its 20-day share (a demand-for-calls proxy, not a risk reversal), and any large strike expiring before the card's horizon within about 1% of spot. On an R01 convexity card name a large strike or expiry near its strike or barrier. US-reported trades only: say "DTCC sample" when you cite it. IMPLIED VOL (added 10 Nov 2026): the last table of D gives, per pair, ATM implied vol by tenor, a 25-delta risk-reversal proxy (RR25, + = base-currency calls over) and the parity-implied forward drift, all backed out of the premiums on DTCC prints. For the R10 pricer it is an implied vol with its source and time: for a pair it prints, pass vol = the ATM of the tenor nearest the expiry (atm, rr25 and bf25 when all three are printed, with bf_type smile) in place of rv20, and print "vol <x>% DTCC-implied <date>"; a same-day broker or exchange vol found on the web is printed beside it as a cross-check. Cite a vol or skew CHANGE only when it carries a star; an unstarred change is noise. Never fill a tenor or a pair the table does not print. It is a US-reported sample that runs to the day and time in its header (the New York session just ended when D's Latest line names the intraday files, one session older when it names only the full-day file), good to about half a vol, not a broker run.
6. HEADLINES: section E is a lead list for the COMPLETENESS SWEEP's reconcile step (completeness_sweep_spec B): a material headline the feeds missed is checked at its source and only then added with "[sweep]" and its link (for a line printed without a link, search the title and cite the source's own link). A headline is never a fact, a number or an odds arrow by itself.
7. DISCLOSED SHORTS (added 1 Nov 2026, reference only): section F lists the most shorted Japanese and Australian names. Cite it only on a card or theme whose proxy is one of those names or a Nikkei/ASX single-stock expression, as "JFSA/ASIC shorts: <name> <pct>% (<funds> funds, 1w chg)". Never a reason for an index or FX view by itself.
8. FUNDAMENTALS (added 6 Nov 2026): section G is the weekly fundamentals pack (inflation, cycle, trade, reserves, credit, real rates for G10 and Asia). Follow its own HOW TO USE: a slow anchor for each theme's top-down view and its risks line, never a trigger, never a reason to raise p.
9. CREDIT AND CYCLE (added 16 Nov 2026, rule R22): section H gives one CREDIT line (HY OAS, its 6-month change, the VIX z-score and a state) and one CYCLE line (Fed target, last move, what fed funds futures price, a stage and the book prior for it). R22 says where they print. Evidence lines only: never a gate, never a reason by themselves to raise or lower p. Since 14 Dec 2026 section H also carries a FUNDING line (SOFR vs IORB, SOFR99 tail, ON RRP, standing repo take-up, reserves, 3m CP-bill) and a CREDIT 2 line (IG and EM corporate OAS, HY 1m, KRE and BIZD against SPY over a week) with a calm/watch/stress state: the Fable run's daily CREDIT, FUNDING AND LIQUIDITY check (R82 part C) starts from them; copy, never rebuild.
10. DOLLAR DRIVERS (added 23 Nov 2026): section I gives the inputs of the DOLLAR DRIVERS block that the rule of that name prints: 2y differentials of USD against EUR and JPY with their changes and how much of USD's 1m move a rate model explains, USD's sign on SPX and SOX down days over 20 and 60 sessions, sell-America days, KRW and TWD against SOX, CFTC net USD and the DTCC skew signed to USD, and a mechanical TAG. The run makes the regime call; the TAG is where it starts, and the call says where it departs from it.
11. ASIA RATES (added 26 Nov 2026, owner's ask): section J gives Asia government bond yields (JGB, KTB, CGB, SGS, IGB, INDOGB, MGS, ThaiGB, TGB, RPGB, HKGB) and swap rates from DTCC prints (JPY TONA, SGD SORA, KRW CD, TWD TAIBOR, CNY repo, THB THOR, MYR KLIBOR, HKD HIBOR), each with 1d | 3d | 1w changes in bp, a MOVERS line, curve changes, swap-minus-govvy spreads and a commentary list (central banks, ING Think, press). The rule of that name says where the block prints. Cite levels and changes from J only, with its as-of dates; a commentary line is a lead, checked at its source before it carries a claim; "n/a" stays n/a, never filled from the web. A swap row marked thin or CHECK is never cited, in MOVERS or anywhere else.
12. Footer line: "Market pack: <build time> · A <n> assets · B <n> futures · D <DTCC date> · E <n> headlines · G <fund pack date> · H <credit state>/<cycle stage> · I <tag> · J <status> · K <status> · L <status> · R <status>", or "Market pack: not found / stale (<date>)" if the file is missing or built more than 20 hours before the run; then fall back to web-searched TAPE levels and skip items 2 to 11.
13. FACTS BLOCK (added 13 Dec 2026): section K holds the US curve and real yields from the Treasury, policy rates in force and which releases are out or still due by the build clock, with its own HOW TO USE (K4). Where K and a web figure differ, K wins unless you cite the publisher.
14. LAGGARD SCAN (added 14 Dec 2026, owner's ask, rule R90): section L lists markets whose 1w, 1m or 3m move lags what their beta to a peer basket implied (1Y/2Y swap/OIS rates from DTCC prints, USD pairs at 17:00 New York), the catch-up direction, and the momentum-turn trigger (a close beyond MA5 or the prior 5-day close range that way) with its levels and ARMED/TRIGGERED status. The rule of that name says where it prints. Copy the levels from L; a THIN row (fewer than 10 DTCC prints in 5 days) is named as thin; a STALE L is not cited.
15. RATES BOARD AND YIELD MARKS (added 19 Dec 2026, owner's ask, rule R99): section R prints one board of government yields for the R99 universe (US, Bund, Gilt, JGB, ACGB, NZGB, Canada, KTB, IGB, SGS, CGB and other Asia 10Y) with 1d/1w/1m/3m changes, sig, MA20 vs MA100 trend, the 5-day turn, MAD20 and R99's stop floor, curves and 10Y spreads to UST (R2), and R3 YIELD MARKS: the official daily closes that YLD:<code> cards fill, mark, stop and target on. Copy levels and dates from R; a BEHIND row is cited with its date and a YLD card on it waits; MOVERS lists current rows only; a code R3 does not list has no mark today."""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=".")
    ap.add_argument("--sql", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "posbuild.sql"))
    ap.add_argument("--skip", default="", help="comma list of sections to skip, e.g. D,E")
    ap.add_argument("--fund", default="/mnt/project-files/fundpack/fund_pack_latest.md", help="weekly fundamentals pack to copy in as section G")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    skip = set(a.skip.upper().split(",")) if a.skip else set()
    built = NOW.astimezone(SGT)
    parts, status = [], {}
    if "A" not in skip:
        sec, status["A"] = section_a()
        if not status["A"]:
            raise SystemExit("market pack unavailable: zero price-action coverage")
        parts += [""] + sec
    if "B" not in skip:
        sec, status["B"] = section_b(a.out); parts += [""] + sec
    sql = open(a.sql).read().strip() if os.path.exists(a.sql) else "-- posbuild.sql missing"
    parts += ["", "## C. POSITIONING BUILD-UP (run this read-only query with execute_sql, project diiwqbxyhtgvozhncoef)",
              "Output lines: market | series | freq | as-of | pct = 3y percentile now | d1 = change vs 1 week (monthly: 1 obs) | d4 = change vs 4 weeks (monthly: 3 obs); sorted by |d4|.",
              "```sql", sql, "```"]
    dsec = []
    if "D" not in skip:
        sec, status["D"] = section_d(a.out); parts += [""] + sec; dsec = sec
    if "E" not in skip:
        sec, status["E"] = section_e(); parts += [""] + sec
    if "F" not in skip:
        sec, status["F"] = section_f(a.out); parts += [""] + sec
    if "H" not in skip:
        sec, status["H"] = section_h(a.out); parts += [""] + sec
    if "I" not in skip:
        sec, status["I"] = section_i(a.out, dsec); parts += [""] + sec
    if "J" not in skip:
        try:
            sec, status["J"] = section_j(a.out)
        except Exception as e:  # noqa: BLE001  (a new section never stops the pack)
            sec, status["J"] = [f"## J. ASIA RATES: failed ({type(e).__name__}: {e})"], "failed"
        parts += [""] + sec
    if "K" not in skip:
        try:
            sec, status["K"] = section_k()
        except Exception as e:  # noqa: BLE001  (a new section never stops the pack)
            sec, status["K"] = [f"## K. FACTS BLOCK: failed ({type(e).__name__}: {e})"], "failed"
        parts += [""] + sec
    if "L" not in skip:
        try:
            sec, status["L"] = section_l()
        except Exception as e:  # noqa: BLE001  (a new section never stops the pack)
            sec, status["L"] = [f"## L. LAGGARD SCAN: failed ({type(e).__name__}: {e})"], "failed"
        parts += [""] + sec
    if "R" not in skip:
        try:
            sec, status["R"] = section_r(a.out)
        except Exception as e:  # noqa: BLE001  (a new section never stops the pack)
            sec, status["R"] = [f"## R. RATES BOARD: failed ({type(e).__name__}: {e})"], "failed"
        parts += [""] + sec
    if "G" not in skip:
        sec, status["G"] = section_g(a.fund); parts += [""] + sec
    head = [f"MARKET PACK — built {built:%a %d %b %Y %H:%M} SGT · A {status.get('A', 0)} assets · "
            f"B {status.get('B', 0)} futures · D {status.get('D') or 'n/a'} · E {status.get('E', 0)} headlines · F {status.get('F', 0)} short names · G {status.get('G') or 'n/a'} · H {status.get('H') or 'n/a'} · I {status.get('I') or 'n/a'} · J {status.get('J') or 'n/a'} · K {status.get('K') or 'n/a'} · L {status.get('L') or 'n/a'} · R {status.get('R') or 'n/a'}",
            "Sources: Yahoo Finance (delayed quotes and daily bars), DTCC public swap data (CFTC FX), public RSS, QuiVad (JFSA/ASIC short registers), fundamentals pack (IMF, OECD, Eurostat, BIS, FRED; weekly), FRED daily (HY OAS, Fed target, EFFR), US Treasury, ECB and Japan MOF 2y yields, CFTC TFF; Asia rates from Japan MOF, Bank of Korea ECOS, ChinaMoney, Trading Economics, DTCC rates prints, BOJ/RBI/ING RSS and Google News. G7 yields (section R) from the US Treasury, Bundesbank, Bank of England, RBA, Bank of Canada and Trading Economics. "
            "Built by scripts/marketpack/marketpack.py in mayank201181/Claudemacrotrades.", "", HOW_TO]
    if built.date() > HOLS_END - dt.timedelta(days=30):
        head.insert(1, f"HOLIDAY TABLE ENDS {HOLS_END}: after it a closed market reads as stale. Extend HOLS in marketpack.py.")
    if "A" not in skip:  # fix 5: every 1d in A against an independent 5-day fetch; failures go to the top of the pack
        fails, n = self_check()
        head[2:2] = fails
        mismatches = sum(x.startswith("SELF-CHECK FAIL ") for x in fails)
        agreed = max(0, n - len(fails))
        total = max(len(A_CHECK), n, len(fails))
        unavailable = total - agreed - mismatches
        parts[1:1] = [f"A self-check: {agreed}/{total} rows' 1d agree with an independent 5-day fetch"
                      f" · {agreed + mismatches} compared · {mismatches} mismatched · {unavailable} unavailable"
                      + (f" · {len(fails)} line(s) at the top of the pack" if fails else "")]
    text = "\n".join(head + parts) + "\n"
    path = os.path.join(a.out, "market_pack_latest.md")
    with open(path, "w") as f:
        f.write(text)
    print(f"ok: {path} {len(text.encode())} bytes · " + " · ".join(f"{k} {v}" for k, v in status.items()))


if __name__ == "__main__":
    main()
