"""TREND LABELS (spec v1, approved 12 Dec 2026): primary trend, short trend with ATR hysteresis, a momentum state
machine and a one-line read per asset, plus the "Reversals today" block for the Macro Takeaways.

Spec: https://claude.ai/artifact/CLMHW2Z7NeV8gvwjax3wr3 (MacroDesk trend and momentum labels: spec v1). It sits
beside the TM1 monitor (dash.trend_state), which keeps running because R10, R21 and the macro sleeve read it.

Standalone uses only the standard library. The package entry point also uses desk calendars:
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
from collections import Counter
from http.client import HTTPException
import io
import json
import math
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

try:
    from . import trend_stats
except ImportError:  # plain script, also under python3 -I (no script dir on sys.path): load the sibling by path
    try:
        import importlib.util as _ilu
        _spec = _ilu.spec_from_file_location("trend_stats", __import__("pathlib").Path(__file__).with_name("trend_stats.py"))
        trend_stats = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(trend_stats)
    except Exception:  # noqa: BLE001  descriptive extra only; labels and reversals must still run
        trend_stats = None

UA = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}
SPEC = "https://claude.ai/artifact/CLMHW2Z7NeV8gvwjax3wr3"
VERSION = "TL1"
NY = ZoneInfo("America/New_York")
UTC = dt.timezone.utc
ASIA_FX = {"USDCNH", "USDKRW", "USDINR", "USDSGD", "USDTWD", "USDIDR"}
G10 = set("USD EUR GBP JPY CHF CAD AUD NZD NOK SEK".split())
ASIAN = set("CNH CNY HKD IDR INR KRW MYR PHP SGD THB TWD".split())

# asset_id, class, source, symbol, decimals, exchange tz, close hh:mm, what "up" means
def _fx(a, s, dp, base, quote):
    return dict(id=a, cls="fx", src="yahoo_fx", sym=s, dp=dp, tz="America/New_York", close="17:00",
                up=f"{base} up vs {quote}")


def _eq(a, s, tz, close):
    return dict(id=a, cls="equities", src="yahoo", sym=s, dp=2, tz=tz, close=close, up="index up")


def _cm(a, s, dp):
    return dict(id=a, cls="commodities", src="yahoo", sym=s, dp=dp, tz="America/New_York", close="17:00", up="price up")


def _ust(a, col):
    return dict(id=a, cls="rates", src="treasury", sym=col, dp=2, tz="America/New_York", close="17:00", up="yield up")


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
BAND = {"fx": 0.5, "equities": 0.25, "rates": 0.25, "commodities": 0.25, "ratio": 0.25}


# ---------------------------------------------------------------- calendars

def us_holidays(y, *, equity=False, futures=False):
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
    if futures:
        return {dt.date(y, 1, 1), good_friday, dt.date(y, 7, 4), nth(11, 3, 4), dt.date(y, 12, 25)}
    days = {obs(y, 1, 1), nth(1, 0, 3), nth(2, 0, 3), nth(5, 0, -1), obs(y, 6, 19), obs(y, 7, 4), nth(9, 0, 1),
            nth(10, 0, 2), obs(y, 11, 11), nth(11, 3, 4), obs(y, 12, 25), good_friday}
    if equity:
        days -= {nth(10, 0, 2), obs(y, 11, 11)}
    return days


def is_session(a, d):
    if d.weekday() >= 5:
        return False
    if __package__:
        from scripts import freshness
        ids = {"AS51": "ASX200", "TWSE": "TAIEX", "JGB10Y": "JP10Y", "EUR10Y_AAA": "EU10Y"}
        cal = ("XSIF" if a["src"] == "treasury" else "XCME" if a["cls"] == "commodities" else
               freshness.symbol_calendar(ids.get(a["id"], a["id"]), "technicals"))
        return freshness.is_session(cal, d)
    if a["src"] == "yahoo_fx" or a["id"] == "DXY":
        return (d.month, d.day) not in ((1, 1), (12, 25))
    if a["tz"] == "America/New_York":
        return d not in us_holidays(d.year, equity=a["cls"] == "equities", futures=a["cls"] == "commodities")
    return True  # standalone fallback, no local exchange calendars


def expected_session(a, now_utc):
    """The latest closed session. A publication delay never makes a missed session current."""
    tz = ZoneInfo(a["tz"])
    loc = now_utc.astimezone(tz)
    hh, mm = map(int, a["close"].split(":"))
    d = loc.date()
    if loc < dt.datetime.combine(d, dt.time(hh, mm), tz):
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


def acquisition_time():
    """Only a live post-cut build waits for delayed quotes. Replays never wait."""
    now = dt.datetime.now(UTC)
    local = now.astimezone(NY)
    if local.weekday() < 5 and local.hour == 17 and local.minute < 15:
        release = local.replace(minute=15, second=0, microsecond=0)
        time.sleep((release - local).total_seconds())
        now = dt.datetime.now(UTC)
    return now


def missing_classes(groups, fresh):
    """Spot cohorts must stand on their own, even if DXY and ETFs have arrived."""
    cohorts = {}
    for symbol, (group, spot) in groups.items():
        cohorts.setdefault(group, set()).add(symbol)
        if spot:
            legs = {symbol[:3], symbol[3:]}
            bucket = "G10 FX" if legs <= G10 else "Asia FX" if legs & ASIAN else "EM FX"
            cohorts.setdefault(bucket, set()).add(symbol)
    return {s: group for group, ids in cohorts.items() if ids.isdisjoint(fresh) for s in ids}


# ---------------------------------------------------------------- fetchers

def http(url, timeout=40, tries=3):
    err = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except (OSError, HTTPException) as e:  # network or HTTP error
            if isinstance(e, urllib.error.HTTPError) and e.code in (401, 403):
                raise RuntimeError("source_blocked") from None
            err = e
            if i + 1 < tries:
                time.sleep(2 * 2 ** i)
    raise RuntimeError(f"{url.split('/')[2]}: {err}") from err


def _num(x):
    return type(x) in (int, float) and x == x and x not in (float("inf"), float("-inf"))


def hourly_url(sym, day):
    end = int(dt.datetime.combine(day, dt.time(17), NY).timestamp())
    return (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym, safe='')}"
            f"?period1={end - 9 * 86400}&period2={end}&interval=60m")


def _observed_hours(res, sym, day, now_utc):
    """Current dated Yahoo D1 can already be the next session. Use observed hours only.

    Shared with Technicals. The six NYMEX/COMEX series have a one-hour
    maintenance break. DXY has 24 slots. Short or incomplete feeds stay
    behind until a dated, final daily bar replaces the provisional tail.
    """
    end = dt.datetime.combine(day, dt.time(17), NY)
    if now_utc < end + dt.timedelta(minutes=15) or day.weekday() >= 5:
        return None
    meta = res["meta"]
    if meta.get("symbol") != sym or meta.get("dataGranularity") not in ("1h", "60m"):
        raise ValueError("Unexpected hourly instrument or cadence")
    hours = 24 if sym == "DX-Y.NYB" else 23
    stop = int(end.timestamp())
    required = list(range(stop - hours * 3600, stop, 3600))
    q = res["indicators"]["quote"][0]
    # After a holiday the ICE index reopens at 18:00: the 17:00 slot of that Sunday is empty (27 Dec 2026).
    reopening = required[0] if sym == "DX-Y.NYB" and day.weekday() == 0 else None
    rows = {}
    for i, t in enumerate(res["timestamp"]):
        if t not in required:
            continue
        values = tuple(q[k][i] for k in ("open", "high", "low", "close"))
        if t == reopening and values == (None,) * 4:
            continue
        o, h, l, c = values
        if t in rows or not all(map(_num, values)) or not l <= min(o, c) <= max(o, c) <= h:
            return None
        rows[t] = values
    if len(rows) != hours - (reopening is not None and reopening not in rows):
        return None
    return [rows[t] for t in required if t in rows]


def _candle(hours):
    if hours:
        return hours[0][0], max(x[1] for x in hours), min(x[2] for x in hours), hours[-1][3]


def completed_overnight(res, sym, day, now_utc):
    return _candle(_observed_hours(res, sym, day, now_utc))


PROVISIONAL = "Provisional 17:00 NY close from completed hourly bars, pending daily publication"
NIKKEI = "https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_en.csv"
UNVERIFIED = "Hourly futures contract unverified against daily history or dated leg"


def dated_contract(meta):
    """Resolve only a named delivery in the correct market. No inferred front month."""
    code = meta["symbol"][:2]
    venue = {"CL": "NYM", "NG": "NYM", "BZ": "NYM", "GC": "CMX", "SI": "CMX", "HG": "CMX"}.get(code)
    name = (meta.get("shortName") or "").split()
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    if (not venue or meta.get("exchangeName") != venue or len(name) < 3 or name[-2] not in months
            or len(name[-1]) != 2 or not name[-1].isdigit()):
        return None
    return code + "FGHJKMNQUVXZ"[months.index(name[-2])] + name[-1] + "." + venue


def _early_end(meta, day, close):
    """The publisher's own end of a shortened session on `day`, or None on a full day. close: timezone-aware."""
    end = ((meta.get("currentTradingPeriod") or {}).get("regular") or {}).get("end")
    if not _num(end):
        return None
    end = dt.datetime.fromtimestamp(end, close.tzinfo)
    return end if end.date() == day and end.hour >= 12 and end < close - dt.timedelta(minutes=30) else None


def early_close(res, sym, day, now_utc, read_contract):
    """The day's bar after an early close (24 Dec 2026). Yahoo's hourly bars stop at 13:00 New York, so the full set
    never comes. Its quote stays on the last trade, which is the settlement by 17:50 (scripts/settlement.py).

    A quote from after the evening reopening belongs to the next session and is refused."""
    close = dt.datetime.combine(day, dt.time(17), NY)
    meta = res["meta"]
    end = _early_end(meta, day, close)
    stamp = meta.get("regularMarketTime")
    if not end or meta.get("symbol") != sym or now_utc < close + dt.timedelta(minutes=75) or not _num(stamp):
        return None
    # The ICE index is still computed from spot FX until just after 18:00.
    limit = close + dt.timedelta(minutes=75) if sym == "DX-Y.NYB" else close
    if not end <= dt.datetime.fromtimestamp(stamp, NY) < limit:
        return None
    # The session opened the evening before. Yahoo's day range can leave that evening out.
    start = close.timestamp() - (24 if sym == "DX-Y.NYB" else 23) * 3600

    def session(r):
        q = r["indicators"]["quote"][0]
        bars = [(t, *v) for t, *v in zip(r["timestamp"], q["open"], q["high"], q["low"], strict=True)
                if start <= t < close.timestamp() and all(map(_num, v))]
        return bars, [r["meta"].get(k) for k in ("regularMarketPrice", "regularMarketDayHigh", "regularMarketDayLow")]

    bars, quote = session(res)
    if not bars or not all(map(_num, quote)) or not quote[2] <= quote[0] <= quote[1]:
        return None
    if sym != "DX-Y.NYB":  # the front series must be one delivery through the whole session, not only at its last trade
        contract = dated_contract(meta)
        leg = contract and read_contract(contract)
        if not leg or leg["meta"].get("symbol") != contract or session(leg) != (bars, quote):
            return None
    c, first = quote[0], bars[0][1]
    h, l_ = max(quote[1], *(b[2] for b in bars)), min(quote[2], *(b[3] for b in bars))
    if not l_ <= first <= h:
        return None
    return first, h, l_, c


def _same_after_half_day(res, leg, prior):
    """Was the front series on this delivery through a shortened prior session (24 Dec 2026)?

    That session has too few hourly bars for the full check. Its bars must stop by 14:00 New York, equal the dated
    contract's bar for bar, stay inside the daily range and end on the daily close. prior: (date, high, low, close)."""
    end = int(dt.datetime.combine(prior[0], dt.time(17), NY).timestamp())

    def bars(r):
        q = r["indicators"]["quote"][0]
        rows = zip(r["timestamp"], q["open"], q["high"], q["low"], q["close"], strict=True)
        return [x for x in rows if end - 23 * 3600 <= x[0] < end and all(map(_num, x[1:]))]

    front = bars(res)
    return (bool(front) and all(map(_num, prior[1:])) and end - 5 * 3600 <= front[-1][0] < end - 3 * 3600
            and front == bars(leg) and math.isclose(front[-1][4], prior[3], rel_tol=1e-8, abs_tol=1e-10)
            and max(x[2] for x in front) <= prior[1] and min(x[3] for x in front) >= prior[2])


def checked_overnight(res, sym, day, now_utc, prior, read_contract):
    """Reject mixed contracts. A settlement can differ from the last hourly trade."""
    hours = _observed_hours(res, sym, day, now_utc)
    if not hours:
        bar = early_close(res, sym, day, now_utc, read_contract)
        return (bar, PROVISIONAL) if bar else (None, "Incomplete hourly tail")
    if sym != "DX-Y.NYB":
        contract = dated_contract(res["meta"])
        if not contract or not prior:
            return None, UNVERIFIED
        dated = read_contract(contract)
        prev = completed_overnight(res, sym, prior[0], now_utc)
        same = (all(_num(a) and math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-10)
                    for a, b in zip(prior[1:3], prev[1:3], strict=True)) if prev
                else _same_after_half_day(res, dated, prior))
        if not same or hours != _observed_hours(dated, contract, day, now_utc):
            return None, UNVERIFIED
    return _candle(hours), PROVISIONAL


def nikkei_closes():
    """{date: close} from Nikkei's own daily file. Yahoo leaves the last close empty until the next evening, and its last
    hourly bar misses the closing auction (0.2% off on 24 Dec 2026)."""
    rows = csv.DictReader(io.StringIO(http(NIKKEI, timeout=15, tries=2).decode("cp932", errors="replace")))
    return {dt.date.fromisoformat(r["Date of Data"].replace("/", "-")): float(r["Close"]) for r in rows
            if (r["Date of Data"] or "")[:1].isdigit()}


def close_before_live_session(sym, day, tz, close, live):
    """(close, high, low) of the last session once the next one trades. Yahoo leaves that daily bar empty all day while
    its quote has moved on, so every Asian index fell a session back at the open (29 Dec 2026).

    The close is the previous close Yahoo shows against today's live bar, the range comes from the day's hourly bars.
    The last of those must end within 0.5% of it, which also shows that the close belongs to `day`. The range needs
    every hourly slot that earlier sessions show, up to the close; otherwise the day gets its close alone, as Seoul
    always does (Yahoo has no bar for its last half hour)."""
    def read(query):
        res = json.loads(http(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}?{query}"))
        res = res["chart"]["result"][0]
        if res["meta"].get("symbol") != sym:
            raise ValueError("Unexpected index")
        q = res["indicators"]["quote"][0]
        rows = zip(res["timestamp"], q["high"], q["low"], q["close"], strict=True)
        return res["meta"], [(dt.datetime.fromtimestamp(t, tz), *v) for t, *v in rows]

    meta, today = read("range=1d&interval=1d")
    prev = meta.get("chartPreviousClose")
    if not _num(prev) or prev <= 0 or [x[0].date() for x in today] != [live]:
        return None
    month = [x for x in read("range=1mo&interval=60m")[1] if x[0].date() < live and all(map(_num, x[1:]))]
    hours = [x for x in month if x[0].date() >= day]
    end = dt.datetime.combine(day, close, tz)
    if (not hours or any(x[0].date() != day for x in hours) or hours[-1][0] < end - dt.timedelta(minutes=95)
            or not math.isclose(hours[-1][3], prev, rel_tol=0.005)):
        return None
    earlier = {x[0].date() for x in month} - {day}
    seen = Counter(x[0].time() for x in month if x[0].date() != day)
    # Nine days in ten: a half day lacks some slots, and Shanghai's midday break shows a bar only on some days.
    usual = {slot for slot, n in seen.items() if n >= 0.9 * len(earlier)}
    if len(earlier) < 10 or not usual <= {x[0].time() for x in hours} or hours[-1][0] + dt.timedelta(hours=1) < end:
        return prev, None, None
    return prev, max(prev, *(x[1] for x in hours)), min(prev, *(x[2] for x in hours))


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
    if meta.get("symbol") != sym:
        raise ValueError("Unexpected daily instrument")
    overnight = a["cls"] == "commodities" or a["id"] == "DXY"
    market_time = meta.get("regularMarketTime")
    quote = dt.datetime.fromtimestamp(market_time, tz) if _num(market_time) else None
    ts = res.get("timestamp") or []
    bars = {}
    for i, t in enumerate(ts):
        d = dt.datetime.fromtimestamp(t, tz).date()
        if d > exp or d.weekday() >= 5:
            continue
        if overnight and d == exp and d == now_utc.astimezone(NY).date():
            continue
        c, h, l_ = q["close"][i], q["high"][i], q["low"][i]
        # Yahoo often leaves the latest daily bar's close empty for hours after the session (11 Dec 2026: Nikkei,
        # Euro Stoxx, 510300.SS) while meta carries it: fill that one bar from regularMarketPrice/DayHigh/DayLow when
        # meta's quote time falls in the same session date. This is why TM1 read equities a day late.
        # HK's closing auction terminates at a random point from 16:08
        # through 16:10. A new, still-empty index slot can already follow d.
        auction = dt.time(16, 8) if a["id"] in {"HSI", "HSCEI"} else dt.time.fromisoformat(a["close"])
        floor = dt.datetime.combine(d, auction, ZoneInfo(a["tz"]))
        early = _early_end(meta, d, floor)
        if early and now_utc >= early + dt.timedelta(minutes=30):
            floor = early  # a half day, such as Hong Kong on 24 and 31 December
        if (not overnight and not _num(c) and d == exp and _num(meta.get("regularMarketPrice"))
                and quote and quote.date() == d and quote <= now_utc
                and quote >= floor):
            c, h, l_ = meta["regularMarketPrice"], meta.get("regularMarketDayHigh"), meta.get("regularMarketDayLow")
        if sym == "^N225" and not _num(c) and d == exp:
            try:
                c = nikkei_closes().get(d)
            except (RuntimeError, KeyError, ValueError):
                pass  # the session stays behind, as before
        if not _num(c) or c <= 0 and a["cls"] != "commodities":
            continue
        ok = _num(h) and _num(l_) and h >= c >= l_
        bars[d] = (c, h if ok else None, l_ if ok else None)
    if a["cls"] == "equities" and exp not in bars and quote and quote.date() > exp:
        try:
            bar = close_before_live_session(sym, exp, tz, dt.time.fromisoformat(a["close"]), quote.date())
        except (OSError, RuntimeError, KeyError, ValueError, IndexError, TypeError):
            bar = None  # the session stays behind, as before
        if bar:
            bars[exp] = bar
    if overnight and exp not in bars:
        try:
            def read(symbol):
                return json.loads(http(hourly_url(symbol, exp)))["chart"]["result"][0]
            prior = (max(bars), *bars[max(bars)][1:], bars[max(bars)][0]) if bars else None
            bar, meta["tail_note"] = checked_overnight(read(sym), sym, exp, now_utc, prior, read)
        except (OSError, RuntimeError, KeyError, ValueError, IndexError, TypeError) as exc:
            bar = None
            meta["tail_note"] = "source_blocked" if str(exc) == "source_blocked" else "hourly tail unavailable"
        if bar:
            bars[exp] = (bar[3], bar[1], bar[2])
    return [(d, *bars[d]) for d in sorted(bars)], res["meta"]


def yahoo_fx_ny(sym, now_utc):
    """Daily OHLC on the 17:00 New York roll from Yahoo hourly bars: session D runs from 17:00 New York on the
    weekday before to 17:00 on D; open/high/low/close = first open, max high, min low, last close. A session is kept
    once it has ended. Require the final hour, except thin INR/IDR/BRL,
    for which the original post-noon quote rule is retained and disclosed."""
    j = json.loads(http(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}"
                        "?range=730d&interval=1h"))
    res = j["chart"]["result"][0]
    if res["meta"].get("symbol") != sym or res["meta"].get("dataGranularity") not in ("1h", "60m"):
        raise ValueError("Unexpected FX instrument or cadence")
    q = res["indicators"]["quote"][0]
    thin = sym in {"INR=X", "IDR=X", "BRL=X"}
    sess = {}
    for i, t in enumerate(res.get("timestamp") or []):
        c, h, l_ = q["close"][i], q["high"][i], q["low"][i]
        if not _num(c) or c <= 0:
            continue
        loc = dt.datetime.fromtimestamp(t, NY)
        if loc.minute or loc.second:
            continue
        d = loc.date() + dt.timedelta(days=1 if loc.hour >= 17 else 0)
        if d.weekday() >= 5:
            continue
        end = dt.datetime.combine(d, dt.time(17, 0), NY)
        if end > now_utc:
            continue
        s = sess.setdefault(d, {"c": None, "t": -1, "h": None, "l": None, "late": False})
        if t > s["t"]:
            s["c"], s["t"] = c, t
        hh = h if _num(h) and h > 0 else c
        ll = l_ if _num(l_) and l_ > 0 else c
        s["h"] = hh if s["h"] is None else max(s["h"], hh)
        s["l"] = ll if s["l"] is None else min(s["l"], ll)
        if loc.hour == 16 or (thin and 12 <= loc.hour < 17):
            s["late"] = True
    bars = [(d, s["c"], s["h"], s["l"]) for d, s in sorted(sess.items()) if s["late"]]
    if bars:
        hour = dt.datetime.fromtimestamp(sess[bars[-1][0]]["t"], NY).hour
        if hour < 16:
            res["meta"]["tail_note"] = f"thin FX, last observed bar starts {hour:02d}:00 NY vs 16:00"
    return bars, res["meta"]


def treasury(now_utc):
    """US Treasury daily par yield curve, the four years to date: {column: [(date, yield)]}."""
    # No new annual file is due before the first completed SIFMA session.
    last = expected_session(_ust("UST10Y", "10 Yr"), now_utc)
    rows = {}
    for yr in range(last.year - 3, last.year + 1):
        try:
            txt = http("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates"
                       f".csv/{yr}/all?type=daily_treasury_yield_curve&field_tdr_date_value={yr}&page&_format=csv").decode()
        except (RuntimeError, urllib.error.HTTPError) as exc:
            # A late January file leaves December's dated close visibly stale.
            # Keep access denials, missing history and other errors fatal.
            if yr != last.year or last.month != 1 or getattr(exc.__cause__ or exc, "code", None) != 404:
                raise
            continue
        for r in csv.DictReader(io.StringIO(txt)):
            d = dt.datetime.strptime(r["Date"], "%m/%d/%Y").date()
            if d <= last:
                rows[d] = r
    out = {}
    for col in ("2 Yr", "5 Yr", "10 Yr", "30 Yr"):
        out[col] = [(d, float(rows[d][col]), None, None) for d in sorted(rows) if (rows[d].get(col) or "").strip()]
    return out


def mof(now_utc=None):
    base = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate"
    bars = {}
    for url in (f"{base}/historical/jgbcme_all.csv", f"{base}/jgbcme.csv"):
        try:
            raw = http(url)
        except (OSError, RuntimeError) as exc:
            if url.endswith("jgbcme.csv") or str(exc) == "source_blocked":
                raise
            print("::warning::MOF history unavailable. Trying the current publication only.", file=sys.stderr)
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
            except (ValueError, IndexError):
                # Era-dated pre-2019 observations and footnotes are outside
                # the history. Never silently drop a malformed modern date.
                if r and r[0].strip()[:4].isdigit():
                    raise ValueError("Invalid MOF observation date") from None
                continue
            v = (r[ci] if ci < len(r) else "").strip()
            if v not in ("", "-"):
                bars[d] = float(v)
    cut = (now_utc or dt.datetime.now(UTC)).date() - dt.timedelta(days=5 * 366)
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
        bars, meta = yahoo_fx_ny(a["sym"], now_utc)
        return bars, f"Yahoo {a['sym']} hourly, 17:00 NY roll", meta.get("tail_note")
    if a["src"] == "yahoo":
        bars, meta = yahoo_daily(a["sym"], now_utc, a)
        return bars, f"Yahoo {a['sym']}", meta.get("tail_note")
    if a["src"] == "treasury":
        if "ust" not in cache:
            cache["ust"] = treasury(now_utc)
        return cache["ust"][a["sym"]], f"US Treasury par curve {a['sym']}", "close only"
    if a["src"] == "mof":
        return mof(now_utc), "MOF JGB curve 10Y", "close only"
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
        # H/L already substitute the close on each fixing. Never select earlier
        # extrema using the presence of a close-only tail later in the sample.
        hi5, lo5 = max(H[i - 5:i]), min(L_[i - 5:i])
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
        if r["primary"]:
            relative = "with" if r["short"] == r["primary"] else "against"
            context = f"{relative} the {'up' if r['primary'] > 0 else 'down'} primary trend"
        else:
            context = "primary trend unavailable" if r["primary"] is None else "primary trend flat"
        out.append(f"short trend flipped {'up' if r['short'] > 0 else 'down'} ({context})")
    if r["mom"] == -2 * r["short"] and prev["mom"] != r["mom"]:
        out.append(f"momentum turned {'down' if r['mom'] < 0 else 'up'} against the short trend "
                   f"({'below the prior 5-day low' if r['mom'] < 0 else 'above the prior 5-day high'})")
    if r["primary"] is not None and prev["primary"] is not None and r["primary"] != prev["primary"]:
        change = {1: "flipped up", -1: "flipped down", 0: "is now flat"}[r["primary"]]
        out.append(f"primary trend (MA20 vs MA100) {change}")
    return out


def fmt(x, dp):
    return "NA" if x is None else f"{x:,.{dp}f}"


def make_row(a, bars, source, note, now_utc, *, expected=None, behind=None):
    """Build one row. Combined-market callers supply the common-session clock."""
    if len(bars) < 140:
        raise RuntimeError(f"only {len(bars)} daily bars")
    hist, close_only = compute(a, bars)
    r, prev = hist[-1], hist[-2] if len(hist) > 1 else None
    exp = expected if expected is not None else expected_session(a, now_utc)
    if behind is None:
        behind = sessions_behind(a, r["date"], exp)
    p = r["primary"] or 0
    row = dict(
        asset=a["id"], cls=a["cls"], asia_fx=a["id"] in ASIA_FX, up_means=a["up"], dp=a["dp"], source=source,
        as_of=now_utc.isoformat(), last_bar_date=r["date"].isoformat(),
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
    try:
        # Yield spreads (US2Y10Y, US_JP_2Y, ...) are built in bp by ratio_rows: measure them in native bp, never in %
        # of a level near 0 and never x100 like outright yields (Codex P1, PR #550).
        kind = "bp" if a["cls"] != "rates" and "in bp" in (a.get("up") or "") else a["cls"]
        row["stats"] = trend_stats.stats(hist, kind, row["changes"]) if trend_stats else None
    except Exception as e:  # noqa: BLE001  descriptive extra: never blocks the labels
        row["stats"] = None
        row["stats_error"] = type(e).__name__
    if note:
        row["note"] = note
    return row


def _collect(assets, now_utc, rows, errors, accepted):
    # Don't reuse a stale annual Treasury response in the next attempt.
    cache = {}
    for a in assets:
        symbol = a["id"]
        try:
            bars, src, note = fetch(a, now_utc, cache)
            if a["src"] in ("yahoo", "yahoo_fx", "csi300"):
                time.sleep(0.4)
            expected = expected_session(a, now_utc)
            bars = [bar for bar in bars if bar[0] <= expected]
            if any(x[0] >= y[0] for x, y in zip(bars, bars[1:])):
                raise ValueError("Unordered daily observations")
            row = make_row(a, bars, src, note, now_utc, expected=expected)
            if symbol not in rows or row["last_date"] >= rows[symbol]["last_date"]:
                rows[symbol], accepted[symbol] = row, bars
                errors.pop(symbol, None)
        except Exception as exc:
            if symbol not in rows:
                # A provider error or parse failure may embed a price or a response body.
                errors[symbol] = "source_blocked" if str(exc) == "source_blocked" else type(exc).__name__


def build(now_utc=None, *, bars_by_id=None, live=False):
    """Optionally return the same in-memory inputs to the summary builder, never to the public JSON."""
    now_utc = now_utc or (acquisition_time() if live else dt.datetime.now(UTC))
    if now_utc.tzinfo is None:
        raise ValueError("Timezone required")
    now_utc = now_utc.astimezone(UTC).replace(microsecond=0)
    records, errors, accepted = {}, {}, {}
    late = []
    _collect(ASSETS, now_utc, records, errors, accepted)
    if live:
        groups = {a["id"]: (a["cls"], a["src"] == "yahoo_fx") for a in ASSETS}
        for pause in (15, 45, None):
            fresh = {k for k, v in records.items() if not v["stale"]}
            missing = missing_classes(groups, fresh)
            # A row that has not arrived at all is asked for until the last pass. On 30 Dec 2026 one retry was not
            # enough twice in a row, for a different FX pair each time.
            pending = [a for a in ASSETS if a["id"] not in fresh and errors.get(a["id"]) != "source_blocked"
                       and (a["id"] in missing or a["id"] not in records or (pause == 15 and a["src"].startswith("yahoo")))]
            if pause is None or not pending:
                # Publish anyway: a shortened session or a blocked source cannot be fixed by waiting,
                # and every row already carries its own last_date and sessions_behind (stale rows are greyed).
                late = sorted(set(missing.values()))
                break
            time.sleep(pause)
            _collect(pending, now_utc, records, errors, accepted)
    if bars_by_id is not None:
        bars_by_id.update(accepted)
    rows = [records[a["id"]] for a in ASSETS if a["id"] in records]
    sgt = (now_utc + dt.timedelta(hours=8)).date()
    return dict(version=VERSION, spec=SPEC, run_date=sgt.isoformat(), generated_utc=now_utc.isoformat(),
                n_assets=len(ASSETS), n_rows=len(rows), n_stale=sum(r["stale"] for r in rows), late_cohorts=late, errors=errors,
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
                        as_of=r.get("as_of"), last_bar_date=r["last_date"], sessions_behind=r["sessions_behind"],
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
    now = dt.datetime.fromisoformat(args.now) if args.now else None
    if now is not None and now.tzinfo is None:
        ap.error("--now needs a timezone")
    doc = build(now, live=bool(args.out) and now is None)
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
