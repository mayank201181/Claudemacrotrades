"""TREND LABELS (spec v1, approved 12 Dec 2026): primary trend, short trend with ATR hysteresis, a momentum state
machine and a one-line read per asset, plus the "Reversals today" block for the Macro Takeaways.

Spec: https://claude.ai/artifact/CLMHW2Z7NeV8gvwjax3wr3 (MacroDesk trend and momentum labels: spec v1). It sits
beside the TM1 monitor (dash.trend_state), which keeps running because R10, R21 and the macro sleeve read it.

Python standard library only, so it runs in the GitHub job and inside a Takeaways run alike:
    python3 -I trendlabels.py --out DIR     writes DIR/labels.json and DIR/report.txt
    python3 -I trendlabels.py --reversals   prints the REVERSALS TODAY block only
    python3 -I trendlabels.py --table       prints the whole table

Rules (spec section 2), per asset on daily bars, C close, H/L bar high/low, ATR = 20-day mean true range:
  primary  = sign(MA20 - MA100)
  short    = sign(MA5 - MA35) with hysteresis: flips up only when MA5 - MA35 > +b*ATR, down only below -b*ATR
  momentum = C < prior 5-day low: -2 (turned down); C > prior 5-day high: +2 (turned up);
             else C < MA5 - m*ATR: -1; C > MA5 + m*ATR: +1; else keep the previous state, except a turned
             state (+-2) falls back one step when C recrosses MA5.
  b = m = 0.5 for FX and DXY, 0.25 for equities, rates and commodities.
  Close-only series (yields from Treasury, MOF, ECB): true range = |C - C_prev| and the turn line is the prior
  5-day closing extreme.
Read tag: short = primary and momentum with it: Trend intact; short = primary and momentum softening or turned:
  Pullback in trend (dip, resumes in trending regimes) when ER60 > its 3-year median, else (ranging regime: watch);
  short against primary, momentum with short: Counter-trend move running; momentum turned: Counter-trend move
  fading: risk of resuming primary trend. Asia FX pullbacks add "momentum turns are mostly noise".
  Not in the spec, decided here: short against primary with momentum only softening reads "Counter-trend move
  running (momentum softening)".

Data (spec section 4): futures for WTI, Brent, natural gas, gold, silver, copper (Yahoo front contract, OHLC; roll
days are real jumps); index OHLC for equities; FX daily OHLC on the 17:00 New York roll built from Yahoo hourly bars
(IBKR is not reachable from the cloud, so the NY close quote stands in, as the spec allows); US Treasury par curve
(home.treasury.gov, same day) for UST 2/5/10/30Y; MOF 10Y column for JGB10Y; ECB AAA 10Y for EUR10Y_AAA; CSI300:
Yahoo serves one bar for the index, so the 510300.SS ETF's bars carry the history, scaled to the index on the last
common date (every rule here is scale-free) and the index's own last close is shown. Every row carries its own
last-bar date and how many completed sessions it is behind; anything behind is greyed on the dashboard.
"""
import argparse
import csv
import datetime as dt
import io
import json
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

UA = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}
SPEC = "https://claude.ai/artifact/CLMHW2Z7NeV8gvwjax3wr3"
VERSION = "TL1"
NY = ZoneInfo("America/New_York")
UTC = dt.timezone.utc
ASIA_FX = {"USDCNH", "USDKRW", "USDINR", "USDSGD", "USDTWD", "USDIDR"}

# asset_id, class, source, symbol, decimals, exchange tz, close hh:mm, what "up" means
def _fx(a, s, dp, base, quote):
    return dict(id=a, cls="fx", src="yahoo_fx", sym=s, dp=dp, tz="America/New_York", close="17:00",
                up=f"{base} up vs {quote}")


def _eq(a, s, tz, close):
    return dict(id=a, cls="equities", src="yahoo", sym=s, dp=2, tz=tz, close=close, up="index up")


def _cm(a, s, dp):
    return dict(id=a, cls="commodities", src="yahoo", sym=s, dp=dp, tz="America/New_York", close="17:00", up="price up")


def _ust(a, col):
    return dict(id=a, cls="rates", src="treasury", sym=col, dp=2, tz="America/New_York", close="18:00", up="yield up")


ASSETS = [
    _fx("USDJPY", "JPY=X", 3, "USD", "JPY"), _fx("EURUSD", "EURUSD=X", 5, "EUR", "USD"),
    _fx("GBPUSD", "GBPUSD=X", 5, "GBP", "USD"), _fx("AUDUSD", "AUDUSD=X", 5, "AUD", "USD"),
    _fx("NZDUSD", "NZDUSD=X", 5, "NZD", "USD"), _fx("USDCAD", "CAD=X", 5, "USD", "CAD"),
    _fx("USDCHF", "CHF=X", 5, "USD", "CHF"), _fx("USDCNH", "CNH=X", 4, "USD", "CNH"),
    _fx("USDKRW", "KRW=X", 2, "USD", "KRW"), _fx("USDINR", "INR=X", 3, "USD", "INR"),
    _fx("USDSGD", "SGD=X", 4, "USD", "SGD"), _fx("USDTWD", "TWD=X", 3, "USD", "TWD"),
    _fx("USDIDR", "IDR=X", 0, "USD", "IDR"), _fx("EURJPY", "EURJPY=X", 3, "EUR", "JPY"),
    _fx("AUDJPY", "AUDJPY=X", 3, "AUD", "JPY"),
    _fx("USDMXN", "MXN=X", 4, "USD", "MXN"), _fx("USDBRL", "BRL=X", 4, "USD", "BRL"),
    _fx("USDZAR", "ZAR=X", 4, "USD", "ZAR"),
    dict(id="DXY", cls="fx", src="yahoo", sym="DX-Y.NYB", dp=3, tz="America/New_York", close="17:00", up="USD up"),
    _ust("UST2Y", "2 Yr"), _ust("UST5Y", "5 Yr"), _ust("UST10Y", "10 Yr"), _ust("UST30Y", "30 Yr"),
    dict(id="EUR10Y_AAA", cls="rates", src="ecb", sym="YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y", dp=3,
         tz="Europe/Berlin", close="18:00", up="yield up"),
    dict(id="JGB10Y", cls="rates", src="mof", sym="10Y", dp=3, tz="Asia/Tokyo", close="18:00", up="yield up"),
    _cm("WTI", "CL=F", 2), _cm("BRENT", "BZ=F", 2), _cm("NATGAS", "NG=F", 3), _cm("GOLD", "GC=F", 1),
    _cm("SILVER", "SI=F", 3), _cm("COPPER", "HG=F", 4),
    _eq("SPX", "^GSPC", "America/New_York", "16:00"), _eq("NDX", "^NDX", "America/New_York", "16:00"),
    _eq("SX5E", "^STOXX50E", "Europe/Berlin", "17:30"), _eq("NKY", "^N225", "Asia/Tokyo", "15:30"),
    _eq("HSI", "^HSI", "Asia/Hong_Kong", "16:10"), _eq("HSCEI", "^HSCE", "Asia/Hong_Kong", "16:10"),
    _eq("KOSPI", "^KS11", "Asia/Seoul", "15:30"), _eq("TWSE", "^TWII", "Asia/Taipei", "13:30"),
    _eq("AS51", "^AXJO", "Australia/Sydney", "16:10"), _eq("NIFTY", "^NSEI", "Asia/Kolkata", "15:30"),
    dict(id="CSI300", cls="equities", src="csi300", sym="510300.SS", dp=2, tz="Asia/Shanghai", close="15:00",
         up="index up"),
]
BAND = {"fx": 0.5, "equities": 0.25, "rates": 0.25, "commodities": 0.25}


# ---------------------------------------------------------------- calendars

def us_holidays(y):
    """US federal holidays on observed dates, plus Good Friday (NYSE shut)."""
    def nth(m, dow, n):
        if n > 0:
            d = dt.date(y, m, 1)
            return d + dt.timedelta(days=(dow - d.weekday()) % 7 + 7 * (n - 1))
        d = (dt.date(y, m + 1, 1) if m < 12 else dt.date(y + 1, 1, 1)) - dt.timedelta(days=1)
        return d - dt.timedelta(days=(d.weekday() - dow) % 7)

    def obs(yy, m, d):
        x = dt.date(yy, m, d)
        return x - dt.timedelta(days=1) if x.weekday() == 5 else x + dt.timedelta(days=1) if x.weekday() == 6 else x
    a, b, c = y % 19, y // 100, y % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m_ = (a + 11 * h + 22 * l_) // 451
    month, day = (h + l_ - 7 * m_ + 114) // 31, (h + l_ - 7 * m_ + 114) % 31 + 1
    good_friday = dt.date(y, month, day) - dt.timedelta(days=2)
    days = {obs(y, 1, 1), nth(1, 0, 3), nth(2, 0, 3), nth(5, 0, -1), obs(y, 6, 19), obs(y, 7, 4), nth(9, 0, 1),
            nth(10, 0, 2), obs(y, 11, 11), nth(11, 3, 4), obs(y, 12, 25), good_friday}
    return days


def is_session(a, d):
    if d.weekday() >= 5:
        return False
    if a["src"] != "yahoo_fx" and a["tz"] == "America/New_York":
        return d not in us_holidays(d.year)  # US-listed and Treasury: NY business days
    return True  # spot FX and other exchanges: weekdays (no local holiday tables; a holiday reads one session behind)


def expected_session(a, now_utc):
    """The latest session whose close (+15 min) has passed at now_utc, in the asset's own calendar."""
    tz = ZoneInfo(a["tz"])
    loc = now_utc.astimezone(tz)
    hh, mm = map(int, a["close"].split(":"))
    d = loc.date()
    if loc < dt.datetime.combine(d, dt.time(hh, mm), tz) + dt.timedelta(minutes=15):
        d -= dt.timedelta(days=1)
    while not is_session(a, d):
        d -= dt.timedelta(days=1)
    return d


def sessions_behind(a, last, expected):
    n, d = 0, expected
    while d > last:
        if is_session(a, d):
            n += 1
        d -= dt.timedelta(days=1)
    return n


# ---------------------------------------------------------------- fetchers

def http(url, timeout=40, tries=3):
    err = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except Exception as e:  # network or HTTP error: retry with backoff
            err = e
            time.sleep(2 * 2 ** i)
    raise RuntimeError(f"{url.split('/')[2]}: {err}")


def _num(x):
    return isinstance(x, (int, float)) and x == x and x not in (float("inf"), float("-inf"))


def yahoo_daily(sym, now_utc, a, years=5):
    """Daily OHLC bars dated in the exchange's time zone; a bar is kept once its session has closed."""
    p2 = int(now_utc.timestamp())
    p1 = p2 - int(years * 365.25 * 86400)
    j = json.loads(http(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}"
                        f"?period1={p1}&period2={p2}&interval=1d"))
    res = j["chart"]["result"][0]
    tz = ZoneInfo(res["meta"].get("exchangeTimezoneName") or a["tz"])
    q = res["indicators"]["quote"][0]
    exp = expected_session(a, now_utc)
    meta = res["meta"]
    ts = res.get("timestamp") or []
    bars = {}
    for i, t in enumerate(ts):
        c, h, l_ = q["close"][i], q["high"][i], q["low"][i]
        # Yahoo often leaves the latest daily bar's close empty for hours after the session (11 Dec 2026: Nikkei,
        # Euro Stoxx, 510300.SS) while meta carries it: fill that one bar from regularMarketPrice/DayHigh/DayLow when
        # meta's quote time falls in the same session date. This is why TM1 read equities a day late.
        if not _num(c) and i == len(ts) - 1 and _num(meta.get("regularMarketPrice")) and _num(meta.get("regularMarketTime")) \
                and dt.datetime.fromtimestamp(meta["regularMarketTime"], tz).date() == dt.datetime.fromtimestamp(t, tz).date():
            c, h, l_ = meta["regularMarketPrice"], meta.get("regularMarketDayHigh"), meta.get("regularMarketDayLow")
        if not _num(c) or c <= 0:
            continue
        d = dt.datetime.fromtimestamp(t, tz).date()
        if d > exp or d.weekday() >= 5:
            continue  # today's unfinished bar, or a weekend print
        ok = _num(h) and _num(l_) and h >= l_ > 0
        bars[d] = (c, h if ok else None, l_ if ok else None)
    return [(d, *bars[d]) for d in sorted(bars)], res["meta"]


def yahoo_fx_ny(sym, now_utc):
    """Daily OHLC on the 17:00 New York roll from Yahoo hourly bars: session D runs from 17:00 New York on the
    weekday before to 17:00 on D; open/high/low/close = first open, max high, min low, last close. A session is kept
    once it has ended and has a bar starting at or after 12:00 New York."""
    j = json.loads(http(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}"
                        "?range=730d&interval=1h"))
    res = j["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    sess = {}
    for i, t in enumerate(res.get("timestamp") or []):
        c, h, l_ = q["close"][i], q["high"][i], q["low"][i]
        if not _num(c) or c <= 0:
            continue
        loc = dt.datetime.fromtimestamp(t, NY)
        d = loc.date() + dt.timedelta(days=1 if loc.hour >= 17 else 0)
        while d.weekday() >= 5:
            d += dt.timedelta(days=1)
        end = dt.datetime.combine(d, dt.time(17, 0), NY)
        if end + dt.timedelta(minutes=5) > now_utc:
            continue
        s = sess.setdefault(d, {"c": None, "t": -1, "h": None, "l": None, "late": False})
        if t > s["t"]:
            s["c"], s["t"] = c, t
        hh = h if _num(h) and h > 0 else c
        ll = l_ if _num(l_) and l_ > 0 else c
        s["h"] = hh if s["h"] is None else max(s["h"], hh)
        s["l"] = ll if s["l"] is None else min(s["l"], ll)
        if loc.hour >= 12 and loc.hour < 17:
            s["late"] = True
    return [(d, s["c"], s["h"], s["l"]) for d, s in sorted(sess.items()) if s["late"]], res["meta"]


def treasury(now_utc):
    """US Treasury daily par yield curve, the four years to date: {column: [(date, yield)]}."""
    y = now_utc.astimezone(NY).year
    rows = {}
    for yr in range(y - 3, y + 1):
        txt = http("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates"
                   f".csv/{yr}/all?type=daily_treasury_yield_curve&field_tdr_date_value={yr}&page&_format=csv").decode()
        for r in csv.DictReader(io.StringIO(txt)):
            d = dt.datetime.strptime(r["Date"], "%m/%d/%Y").date()
            rows[d] = r
    out = {}
    for col in ("2 Yr", "5 Yr", "10 Yr", "30 Yr"):
        out[col] = [(d, float(rows[d][col]), None, None) for d in sorted(rows) if (rows[d].get(col) or "").strip()]
    return out


def mof():
    base = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate"
    bars = {}
    for url in (f"{base}/historical/jgbcme_all.csv", f"{base}/jgbcme.csv"):
        try:
            raw = http(url)
        except Exception:
            if url.endswith("jgbcme.csv"):
                raise
            continue
        try:
            txt = raw.decode("utf-8")
        except UnicodeDecodeError:
            txt = raw.decode("shift_jis", "replace")
        rows = list(csv.reader(io.StringIO(txt)))
        hi = next(i for i, r in enumerate(rows) if "10Y" in [x.strip() for x in r])
        ci = [x.strip() for x in rows[hi]].index("10Y")
        for r in rows[hi + 1:]:
            try:
                y_, m_, d_ = map(int, r[0].strip().replace("-", "/").split("/"))
                d = dt.date(y_, m_, d_)
            except Exception:
                continue  # era-dated history rows (pre-2019) and notes: not needed for a 4-year window
            v = (r[ci] if ci < len(r) else "").strip()
            if v not in ("", "-"):
                bars[d] = float(v)
    cut = dt.date.today() - dt.timedelta(days=5 * 366)
    return [(d, bars[d], None, None) for d in sorted(bars) if d >= cut]


def ecb(sym, now_utc):
    start = (now_utc.date() - dt.timedelta(days=5 * 366)).isoformat()
    txt = http(f"https://data-api.ecb.europa.eu/service/data/{sym}?format=csvdata&startPeriod={start}").decode()
    out = []
    for r in csv.DictReader(io.StringIO(txt)):
        v = (r.get("OBS_VALUE") or "").strip()
        if v and v != "NaN":
            out.append((dt.date.fromisoformat(r["TIME_PERIOD"]), float(v), None, None))
    return out


def fetch(a, now_utc, cache):
    """-> bars [(date, close, high|None, low|None)], source label, note."""
    if a["src"] == "yahoo_fx":
        bars, _ = yahoo_fx_ny(a["sym"], now_utc)
        return bars, f"Yahoo {a['sym']} hourly, 17:00 NY roll", None
    if a["src"] == "yahoo":
        bars, _ = yahoo_daily(a["sym"], now_utc, a)
        return bars, f"Yahoo {a['sym']}", None
    if a["src"] == "treasury":
        if "ust" not in cache:
            cache["ust"] = treasury(now_utc)
        return cache["ust"][a["sym"]], f"US Treasury par curve {a['sym']}", "close only"
    if a["src"] == "mof":
        return mof(), "MOF JGB curve 10Y", "close only"
    if a["src"] == "ecb":
        return ecb(a["sym"], now_utc), "ECB AAA curve 10Y", "close only"
    if a["src"] == "csi300":
        etf, _ = yahoo_daily("510300.SS", now_utc, a)
        time.sleep(0.5)
        idx, _ = yahoo_daily("000300.SS", now_utc, a, years=0.1)
        common = [b for b in idx if any(e[0] == b[0] for e in etf[-5:])]
        if not common:
            raise RuntimeError("no common CSI300 index / 510300.SS date")
        d0, c0 = common[-1][0], common[-1][1]
        k = c0 / next(e[1] for e in etf if e[0] == d0)
        bars = [(d, c * k, h * k if h else None, l_ * k if l_ else None) for d, c, h, l_ in etf]
        return bars, f"CSI300 index last close; history 510300.SS x {k:.2f}", None
    raise ValueError(a["src"])


# ---------------------------------------------------------------- the rules

def sign(x):
    return 1 if x > 0 else -1 if x < 0 else 0


def sma(xs, n, i):
    return sum(xs[i - n + 1:i + 1]) / n if i >= n - 1 else None


def compute(a, bars):
    """Per-bar states over the whole history; returns the list of daily rows (only bars where ATR exists)."""
    b = BAND[a["cls"]]
    C = [x[1] for x in bars]
    H = [x[2] if x[2] is not None else x[1] for x in bars]
    L_ = [x[3] if x[3] is not None else x[1] for x in bars]
    close_only = all(x[2] is None for x in bars[-30:])
    tr = [None] + [max(H[i] - L_[i], abs(H[i] - C[i - 1]), abs(L_[i] - C[i - 1])) for i in range(1, len(C))]
    out, short, mom, er_hist = [], 0, 0, []
    days = 0
    for i in range(len(C)):
        atr = sum(tr[i - 19:i + 1]) / 20 if i >= 20 else None
        ma5, ma35, ma20, ma100 = sma(C, 5, i), sma(C, 35, i), sma(C, 20, i), sma(C, 100, i)
        er = None
        if i >= 60:
            path = sum(abs(C[j] - C[j - 1]) for j in range(i - 59, i + 1))
            er = abs(C[i] - C[i - 60]) / path if path > 0 else 0.0
            er_hist.append(er)
        if atr is None or ma35 is None or i < 6:
            continue
        spread = ma5 - ma35
        prev_short = short
        if short == 0:
            short = sign(spread) or 1
        elif short > 0 and spread < -b * atr:
            short = -1
        elif short < 0 and spread > b * atr:
            short = 1
        days = days + 1 if short == prev_short else 1
        hi5 = max(H[i - 5:i]) if not close_only else max(C[i - 5:i])
        lo5 = min(L_[i - 5:i]) if not close_only else min(C[i - 5:i])
        c = C[i]
        if c < lo5:
            mom = -2
        elif c > hi5:
            mom = 2
        elif c < ma5 - b * atr:
            mom = -1
        elif c > ma5 + b * atr:
            mom = 1
        elif mom == -2 and c > ma5:
            mom = -1
        elif mom == 2 and c < ma5:
            mom = 1
        primary = sign(ma20 - ma100) if ma100 is not None else None
        win = er_hist[-756:]
        er_med = sorted(win)[len(win) // 2] if len(win) >= 120 else None
        out.append(dict(date=bars[i][0], level=c, high=bars[i][2], low=bars[i][3], atr=atr, ma5=ma5, ma35=ma35,
                        ma20=ma20, ma100=ma100, spread_atr=spread / atr if atr else None, hi5=hi5, lo5=lo5,
                        primary=primary, short=short, short_days=days, mom=mom, er60=er, er_med=er_med,
                        er_years=round(len(win) / 252, 1)))
    return out, close_only


def mom_label(short, mom):
    rel = mom * short
    if rel > 0:
        return "Momentum up" if mom > 0 else "Momentum down"
    if rel == -1:
        return "Momentum softening"
    if rel == -2:
        return "Momentum turned"
    return "Momentum flat"


def read_tag(a, r):
    s, p, rel = r["short"], r["primary"] or r["short"], r["mom"] * r["short"]
    if s == p:
        if rel >= 0:
            return "Trend intact"
        t = "Pullback in trend"
        if r["er60"] is not None and r["er_med"] is not None:
            t += " (dip, resumes in trending regimes)" if r["er60"] > r["er_med"] else " (ranging regime: watch)"
        if a["id"] in ASIA_FX:
            t += "; momentum turns are mostly noise"
        return t
    if rel == -2:
        return "Counter-trend move fading: risk of resuming primary trend"
    if rel == -1:
        return "Counter-trend move running (momentum softening)"
    return "Counter-trend move running"


def changes(prev, r):
    """What changed on the latest session: short flip, momentum turned against the short trend, primary flip."""
    out = []
    if prev is None:
        return out
    if r["short"] != prev["short"]:
        out.append(f"short trend flipped {'up' if r['short'] > 0 else 'down'}"
                   f" ({'with' if r['short'] == r['primary'] else 'against'} the {'up' if (r['primary'] or 0) > 0 else 'down'} primary trend)")
    if r["mom"] == -2 * r["short"] and prev["mom"] != r["mom"]:
        out.append(f"momentum turned {'down' if r['mom'] < 0 else 'up'} against the short trend "
                   f"({'below the prior 5-day low' if r['mom'] < 0 else 'above the prior 5-day high'})")
    if r["primary"] is not None and prev["primary"] is not None and r["primary"] != prev["primary"]:
        out.append(f"primary trend (MA20 vs MA100) flipped {'up' if r['primary'] > 0 else 'down'}")
    return out


def fmt(x, dp):
    return "NA" if x is None else f"{x:,.{dp}f}"


def build(now_utc=None):
    now_utc = now_utc or dt.datetime.now(UTC).replace(microsecond=0)
    rows, errors, cache = [], {}, {}
    for a in ASSETS:
        try:
            bars, src, note = fetch(a, now_utc, cache)
            if a["src"] in ("yahoo", "yahoo_fx", "csi300"):
                time.sleep(0.4)
            if len(bars) < 140:
                raise RuntimeError(f"only {len(bars)} daily bars")
            hist, close_only = compute(a, bars)
            r, prev = hist[-1], hist[-2] if len(hist) > 1 else None
            exp = expected_session(a, now_utc)
            behind = sessions_behind(a, r["date"], exp)
            p = r["primary"] or 0
            row = dict(
                asset=a["id"], cls=a["cls"], asia_fx=a["id"] in ASIA_FX, up_means=a["up"], dp=a["dp"], source=src,
                close_only=close_only, last_date=r["date"].isoformat(), expected=exp.isoformat(),
                sessions_behind=behind, stale=behind > 0, level=r["level"], atr20=r["atr"],
                ma5=r["ma5"], ma35=r["ma35"], ma20=r["ma20"], ma100=r["ma100"], spread_atr=r["spread_atr"],
                prior5_high=r["hi5"], prior5_low=r["lo5"], band_atr=BAND[a["cls"]],
                primary="Up" if p > 0 else "Down" if p < 0 else "Flat",
                short="Trend up" if r["short"] > 0 else "Trend down", short_days=r["short_days"],
                momentum=mom_label(r["short"], r["mom"]), mom_state=r["mom"],
                er60=r["er60"], er60_median=r["er_med"], er_median_years=r["er_years"],
                read=read_tag(a, r), changes=changes(prev, r),
                history=[dict(d=h["date"].isoformat(), c=h["level"], p=h["primary"], s=h["short"], m=h["mom"])
                         for h in hist[-30:]],
            )
            if note:
                row["note"] = note
            rows.append(row)
        except Exception as e:
            errors[a["id"]] = f"{type(e).__name__}: {e}"[:300]
    sgt = (now_utc + dt.timedelta(hours=8)).date()
    return dict(version=VERSION, spec=SPEC, run_date=sgt.isoformat(), generated_utc=now_utc.isoformat(),
                n_assets=len(ASSETS), n_rows=len(rows), n_stale=sum(r["stale"] for r in rows), errors=errors,
                rows=rows, reversals=reversals(rows))


def reversals(rows, with_level=True):
    """REVERSALS TODAY lines: rows whose latest session changed, fresh or one session behind; fading first."""
    out = []
    for r in rows:
        if not r["changes"] or r["sessions_behind"] > 1:
            continue
        lvl = (" " + fmt(r["level"], r["dp"]) + ("%" if r["cls"] == "rates" else "")) if with_level else ""
        when = "" if r["sessions_behind"] == 0 else f" (as of {r['last_date']}, 1 session behind)"
        out.append(dict(asset=r["asset"], fading=r["read"].startswith("Counter-trend move fading"),
                        line=f"{r['asset']}{lvl}{when}: {'; '.join(r['changes'])}. {r['read']}. "
                             f"(Up = {r['up_means']}.)"))
    out.sort(key=lambda x: (not x["fading"], x["asset"]))
    return out


# Fields in price units (levels, averages, extremes, ATR, close history). The repo and its data branches are
# public: these stay out of labels.json, report.txt and the Actions log (Astra A57, 12 Dec 2026). The public file
# keeps labels, dates, staleness and unit-free ratios (spread in ATR, efficiency ratio).
PRICE_FIELDS = ("level", "atr20", "ma5", "ma35", "ma20", "ma100", "prior5_high", "prior5_low")


def public_view(doc):
    rows = []
    for r in doc["rows"]:
        q = {k: v for k, v in r.items() if k not in PRICE_FIELDS and k != "history"}
        q["history"] = [{k: v for k, v in h.items() if k != "c"} for h in r.get("history", [])]
        rows.append(q)
    out = dict(doc, rows=rows, public=True)
    out["reversals"] = reversals(doc["rows"], with_level=False)
    return out


def reversal_block(doc):
    head = f"REVERSALS TODAY (trend labels {doc['version']}, run {doc['generated_utc'][:16]}Z)"
    lines = [x["line"] for x in doc["reversals"]]
    body = lines or ["No reversals today."]
    tail = []
    if doc["errors"]:
        tail.append("Not computed: " + ", ".join(sorted(doc["errors"])))
    stale = [f"{r['asset']} ({r['last_date']})" for r in doc["rows"] if r["stale"]]
    if stale:
        tail.append("Behind the latest session: " + ", ".join(stale))
    return "\n".join([head, *[f"- {x}" for x in body], *tail])


def table(doc):
    out = [f"TREND LABELS {doc['version']} run_date {doc['run_date']} generated {doc['generated_utc']}"]
    for r in doc["rows"]:
        lvl = fmt(r.get("level"), r["dp"]) if "level" in r else "-"
        out.append(f"{r['asset']:<10} {lvl:>12} {r['last_date']}{'*' if r['stale'] else ' '} "
                   f"primary {r['primary']:<4} | {r['short']:<10} {r['short_days']:>3}d | {r['momentum']:<18} | {r['read']}")
    if doc["errors"]:
        out.append("ERRORS " + json.dumps(doc["errors"]))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out")
    ap.add_argument("--reversals", action="store_true")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--private", action="store_true", help="keep levels in --out files (never for the public branch)")
    ap.add_argument("--now", help="ISO time with zone, for a replay of the session cut (data is still live)")
    args = ap.parse_args()
    now = dt.datetime.fromisoformat(args.now).astimezone(UTC) if args.now else None
    doc = build(now)
    if args.out:
        import pathlib
        p = pathlib.Path(args.out)
        p.mkdir(parents=True, exist_ok=True)
        pub = doc if args.private else public_view(doc)
        (p / "labels.json").write_text(json.dumps(pub, default=str, separators=(",", ":")) + "\n")
        (p / "report.txt").write_text(table(pub) + "\n\n" + reversal_block(pub) + "\n")
    if args.reversals:
        print(reversal_block(doc))
    if args.table or not (args.out or args.reversals):
        print(table(doc))
        print()
        print(reversal_block(doc))
    if not doc["rows"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
