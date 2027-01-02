"""Drivers tab, live (4 Dec 2026, owner's ask: the tab should show what is driving the dollar and other assets now).

Descriptive only: rolling correlations, betas and a small regression per target, each compared with its own
five-year history. No backtest, no edge verdict, nothing here moves a card. Published as derived statistics only
(moves, correlations, betas, percentiles); raw price series are not published.

Sources: Yahoo FX hourly with a fixed historical proxy, daily DXY, equities, oil, gold, VIX, UST 10y, US Treasury par curve (US 2y, with FRED
DGS2 for history), ECB AAA curve 2y (EUR), Japan MOF JGB 2y (JPY), CFTC TFF futures and options combined (net USD vs 7 G10 currencies).

Run: python -m drivers_live.build --out out
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from drivers_live import rmb
from scripts.freshness import is_session, prior_close, symbol_calendar
from scripts.trendlabels.trendlabels import nikkei_closes

NOW = datetime.now(timezone.utc)
HIST_YEARS = 5          # comparison window for percentiles
SHORT, LONG = 20, 60    # rolling windows (sessions)
UA_PLAIN = {"query1.finance.yahoo.com": "Mozilla/5.0", "query2.finance.yahoo.com": "Mozilla/5.0",
            "fred.stlouisfed.org": "python-requests/2.32.3"}
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36"

# key: (label, yahoo symbol, kind)  kind px = % change, yld = change in bp (Yahoo quotes ^TNX in %), lvl = point change
YAHOO = {
    "DXY": ("DXY", "DX-Y.NYB", "px"), "EURUSD": ("EURUSD", "EURUSD=X", "px"), "USDJPY": ("USDJPY", "JPY=X", "px"),
    "GBPUSD": ("GBPUSD", "GBPUSD=X", "px"), "AUDUSD": ("AUDUSD", "AUDUSD=X", "px"), "USDCAD": ("USDCAD", "CAD=X", "px"),
    "USDCNY": ("USDCNY", "CNY=X", "px"), "USDCNH": ("USDCNH", "CNH=X", "px"),
    "USDKRW": ("USDKRW", "KRW=X", "px"), "USDTWD": ("USDTWD", "TWD=X", "px"),
    "USDSGD": ("USDSGD", "SGD=X", "px"), "USDINR": ("USDINR", "INR=X", "px"), "USDIDR": ("USDIDR", "IDR=X", "px"),
    "GOLD": ("Gold", "GC=F", "px"), "SPX": ("S&P 500", "^GSPC", "px"), "SOX": ("SOX semis", "^SOX", "px"),
    "NKY": ("Nikkei 225", "^N225", "px"),
    "BRENT": ("Brent", "BZ=F", "px"), "VIX": ("VIX", "^VIX", "lvl"), "UST10": ("UST 10y", "^TNX", "yld"),
    "COPPER": ("Copper", "HG=F", "px"),
}

# Targets shown on the tab. usd_up: +1 when a rise in the quote is USD up (or the asset up for non-FX).
TARGETS = [
    ("DXY", "Dollar index", "usd"), ("EURUSD", "EURUSD", "g10"), ("USDJPY", "USDJPY", "g10"),
    ("GBPUSD", "GBPUSD", "g10"), ("AUDUSD", "AUDUSD", "g10"), ("USDCAD", "USDCAD", "g10"),
    ("USDCNY", "USDCNY", "asia"), ("USDCNH", "USDCNH", "asia"),
    ("USDKRW", "USDKRW", "asia"), ("USDTWD", "USDTWD", "asia"),
    ("USDSGD", "USDSGD", "asia"), ("USDINR", "USDINR", "asia"), ("USDIDR", "USDIDR", "asia"),
    ("GOLD", "Gold", "other"), ("SPX", "S&P 500", "other"), ("NKY", "Nikkei 225", "other"),
]
# Drivers per target (keys into the driver table). "DIFF_EUR"/"DIFF_JPY" are the 2y USD minus EUR/JPY differentials.
BASE_DRIVERS = ["US2Y", "UST10", "SPX", "SOX", "VIX", "BRENT", "GOLD", "COPPER"]
EXTRA = {
    "DXY": ["DIFF_EUR", "DIFF_JPY"], "EURUSD": ["DIFF_EUR"], "USDJPY": ["DIFF_JPY", "NKY"],
    "USDCNY": ["DXY"], "USDCNH": ["DXY"],
    "USDKRW": ["DXY", "USDCNY"], "USDTWD": ["DXY", "USDCNY"], "USDSGD": ["DXY", "USDCNY"],
    "USDINR": ["DXY"], "USDIDR": ["DXY", "USDCNY"], "AUDUSD": ["USDCNY"], "GBPUSD": [], "USDCAD": [],
    "GOLD": ["DXY"], "SPX": ["DXY"], "NKY": ["USDJPY"],
}
# Small multivariate model per target for the 1m attribution: rates leg, equities, oil, plus CNY for Asia.
# "A|B" = use A, or B when A did not load today.
MODEL = {
    "DXY": ["DIFF_EUR|US2Y", "SPX", "BRENT"], "EURUSD": ["DIFF_EUR|US2Y", "SPX", "BRENT"], "USDJPY": ["DIFF_JPY|US2Y", "SPX", "BRENT"],
    "GBPUSD": ["US2Y", "SPX", "BRENT"], "AUDUSD": ["US2Y", "SPX", "COPPER", "USDCNY"], "USDCAD": ["US2Y", "SPX", "BRENT"],
    "USDCNY": ["US2Y", "SPX", "DXY"], "USDCNH": ["US2Y", "SPX", "DXY"],
    "USDKRW": ["SOX", "USDCNY", "DXY"], "USDTWD": ["SOX", "USDCNY", "DXY"],
    "USDSGD": ["USDCNY", "DXY", "SPX"], "USDINR": ["DXY", "BRENT", "SPX"], "USDIDR": ["DXY", "USDCNY", "SPX"],
    "GOLD": ["UST10", "DXY", "SPX"], "SPX": ["UST10", "VIX", "BRENT"], "NKY": ["USDJPY", "SPX", "SOX"],
}
DRIVER_NAME = {"US2Y": "US 2y", "DIFF_EUR": "2y USD-EUR diff", "DIFF_JPY": "2y USD-JPY diff"}
DRIVER_UNIT = {"px": "%", "yld": "bp", "lvl": "pt", "bp": "bp"}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def get(url, timeout=60, tries=3):
    host = urllib.parse.urlsplit(url).hostname or ""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA_PLAIN.get(host, UA), "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(3.0 * (i + 1))
    raise last


# ------------------------------------------------------------------ fetchers
def yahoo_chart(sym, query, *, timeout=60, tries=3):
    path = f"/v8/finance/chart/{urllib.parse.quote(sym)}?{query}&includePrePost=false"
    try:
        body = get("https://query1.finance.yahoo.com" + path, timeout=timeout, tries=tries)
    except Exception:
        body = get("https://query2.finance.yahoo.com" + path, timeout=timeout, tries=tries)
    return json.loads(body)["chart"]["result"][0]


# Fixed boundary, covering today's 120-session fit. A rolling boundary would
# rewrite observed closes as proxies. No private data stored on a public runner.
FX_NATIVE_FROM = date(2026, 6, 1)
NY = ZoneInfo("America/New_York")


def completed_fx_series(daily, hourly, now, *, symbol=None):
    # Before the fixed cutover only, use the following calendar day's open.
    # A Monday open cannot stand in for Friday.
    q = daily["indicators"]["quote"][0]
    days = pd.to_datetime(daily["timestamp"], unit="s", utc=True).tz_convert(
        daily["meta"].get("exchangeTimezoneName") or "UTC"
    ).date
    opens = pd.Series(q["open"], index=pd.Index(days, name="date"), dtype="float64")
    opens = opens[[d.weekday() < 5 for d in days]]
    opens = opens[~opens.index.duplicated(keep="first")].sort_index()
    historical = pd.Series({
        d: opens.get(d + timedelta(days=1))
        for d in opens.index if d < FX_NATIVE_FROM and is_session("FX", d)
    }, dtype="float64").dropna().rename_axis("date")
    observed = observed_fx_series(hourly, now, FX_NATIVE_FROM, symbol)
    return pd.concat([historical, observed]).sort_index()


def observed_fx_series(hourly, now, first, symbol):
    is_rmb = symbol in ("CNH=X", "CNY=X")
    if is_rmb:
        rmb.validate_hourly(hourly, symbol)
    closes = {}
    quote = hourly.get("indicators", {}).get("quote", [{}])[0]
    for ts, close in zip(hourly.get("timestamp", []), quote.get("close", []), strict=True):
        start = datetime.fromtimestamp(ts, timezone.utc).astimezone(NY)
        closing_hour = (start.hour, start.minute, start.second) == (16, 0, 0)
        finished = start + timedelta(hours=1) <= now
        if (closing_hour and finished and start.date() >= first and is_session("FX", start.date())
                and close is not None and np.isfinite(close)):
            if is_rmb and not rmb.price(close):
                continue
            if is_rmb and start.date() in closes and close != closes[start.date()]:
                raise ValueError("Conflicting RMB closing hour")
            closes[start.date()] = close
    return pd.Series(closes, dtype="float64", name="close").rename_axis("date").sort_index()


def venue_close(key):
    """Venue time zone and regular close (hour, minute) used for a Drivers daily bar."""
    zone = ZoneInfo("Asia/Tokyo") if key == "NKY" else NY
    return zone, ((15, 30) if key == "NKY" else (16, 0) if key in ("SPX", "SOX") else (17, 0))


def completed_day(key, now, meta=None):
    """Last eligible date at the venue, including the current session only after close."""
    zone, (h, m) = venue_close(key)
    local = now.astimezone(zone)
    close = local.replace(hour=h, minute=m, second=0, microsecond=0)
    regular = ((meta or {}).get("currentTradingPeriod") or {}).get("regular") or {}
    if regular.get("end"):
        # Use the publisher's session end for shortened days only. After the bell
        # Yahoo can already describe tomorrow's session, so require same date.
        # For CME futures and DX-Y.NYB Yahoo reports the whole calendar day
        # (00:00-23:59 New York), which must not push the 17:00 close later
        # (16 Dec 2026: Gold, DXY, Brent, Copper read one session behind).
        end = datetime.fromtimestamp(regular["end"], zone)
        if end.date() == local.date() and end.hour >= 12 and end < close:
            close = end
    boundary = local.date() + timedelta(days=int(local >= close))
    return prior_close(boundary, symbol_calendar(key, "drivers"), "daily")


def yahoo(sym):
    if sym == "CNH=X":
        # The offshore target has no daily proxy and never borrows onshore history.
        hourly = yahoo_chart(sym, "range=2y&interval=60m", timeout=20, tries=2)
        series = observed_fx_series(hourly, NOW, date.min, sym)
        if series.empty:
            raise ValueError("No verified offshore close")
        return series
    res = yahoo_chart(sym, "range=10y&interval=1d")
    if sym.endswith("=X"):
        first = datetime.combine(FX_NATIVE_FROM, datetime.min.time(), tzinfo=NY)
        interval = f"period1={int(first.timestamp())}&period2={int(NOW.timestamp())}&interval=60m"
        # Match both RMB request windows. Keep the fixed onshore native
        # cutover and reject mismatched metadata on either hourly series.
        if sym == "CNY=X":
            interval = "range=2y&interval=60m"
        hourly = yahoo_chart(sym, interval, timeout=20, tries=2)
        series = completed_fx_series(res, hourly, NOW, symbol=sym)
        if series.empty or series.index[-1] < FX_NATIVE_FROM:
            raise ValueError("No verified NY close in hourly FX history")
        return series
    key = next(k for k, (_, code, _) in YAHOO.items() if code == sym)

    def hourly():
        return yahoo_chart(sym, "range=5d&interval=60m", timeout=20, tries=2)
    return completed_daily_series(res, key, NOW, hourly)


def hourly_session_close(hourly, key, day, now):
    """Close of the last finished 60m bar that covers the venue close on `day`, else None."""
    meta = hourly.get("meta") or {}
    if meta.get("symbol") != YAHOO[key][1] or meta.get("dataGranularity") not in ("60m", "1h"):
        return None
    zone, (h, m) = venue_close(key)
    close = datetime.combine(day, datetime.min.time(), tzinfo=zone).replace(hour=h, minute=m)
    quote = (hourly.get("indicators", {}).get("quote") or [{}])[0]
    last = None
    for ts, px in zip(hourly.get("timestamp") or [], quote.get("close") or [], strict=True):
        start = datetime.fromtimestamp(ts, timezone.utc).astimezone(zone)
        if (start.date() == day and close - timedelta(hours=1) <= start < close and min(start + timedelta(hours=1), close) <= now
                and px is not None and np.isfinite(px) and px > 0):
            last = float(px)
    return last


def completed_daily_series(res, key, now, hourly=None):
    """Completed daily closes for a non-FX Drivers instrument."""
    if YAHOO[key][1].endswith("=X"):
        raise ValueError("FX requires hourly quotes")
    tz = res["meta"].get("exchangeTimezoneName") or "UTC"
    stamps = pd.to_datetime(res.get("timestamp", []), unit="s", utc=True).tz_convert(tz)
    _, close_hm = venue_close(key)
    # Yahoo appends the live bar of the next futures session (CME, ICE DX) stamped
    # on the current date after the 17:00 close; it is not that date's close.
    keep = [close_hm != (17, 0) or (t.hour, t.minute) < close_hm for t in stamps]
    s = pd.Series(res["indicators"]["quote"][0]["close"], index=pd.Index(stamps.date, name="date"), dtype="float64")[keep].dropna()
    due = completed_day(key, now, res["meta"])
    calendar = symbol_calendar(key, "drivers")
    s = s[~s.index.duplicated(keep="last")].sort_index()
    s = s[[d <= due and is_session(calendar, d) for d in s.index]]
    # After Tokyo closes the prior session can still be missing. That
    # session is the endpoint shared with US inputs until New York closes.
    # Check both sessions with a single hourly request.
    missing = [day for day in (prior_close(due, calendar, "daily"), due) if day not in s.index]
    if key == "NKY" and hourly is not None and missing:
        try:
            official = nikkei_closes()
            for day in [d for d in missing if d in official]:
                s.loc[day] = official[day]
                missing.remove(day)
                log("filled", key, day, "from the Nikkei daily file")
        except Exception as e:  # noqa: BLE001
            log("Nikkei daily file failed", type(e).__name__)
        s = s.sort_index()
    if hourly is not None and missing:
        try:
            bars = hourly()
            for day in missing:
                px = hourly_session_close(bars, key, day, now)
                if px is not None:
                    s.loc[day] = px
                    log("filled", key, day, "from the 60m bar at the close")
        except Exception as e:  # noqa: BLE001
            log("hourly close fill failed", key, e)
        s = s.sort_index()
    if s.empty:
        raise ValueError("No completed session")
    return s


def ust2y():
    out = {}
    try:
        for ln in get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2&cosd={NOW.year - HIST_YEARS - 1}-01-01").decode().splitlines()[1:]:
            d, _, v = ln.partition(",")
            try:
                out[date.fromisoformat(d)] = float(v)
            except ValueError:
                pass
    except Exception as e:  # noqa: BLE001
        log("FRED DGS2 failed", e)
    urls = [("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/"
             f"par-yield-curve-rates-{y}.csv") for y in (NOW.year - 1, NOW.year)]
    urls.append("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/current-month/par-yield-curve/csv/current-month.csv")
    for u in urls:
        try:
            t = get(u, timeout=40, tries=2).decode("utf-8", "replace").splitlines()
        except Exception as e:  # noqa: BLE001
            log("Treasury", u, e)
            continue
        hdr = [h.strip('"') for h in t[0].split(",")]
        if "2 Yr" not in hdr:
            continue
        i = hdr.index("2 Yr")
        for ln in t[1:]:
            c = ln.split(",")
            try:
                m, dd, yy = c[0].strip('"').split("/")
                out[date(int(yy), int(m), int(dd))] = float(c[i])
            except (ValueError, IndexError):
                continue
    return pd.Series(out, dtype="float64").sort_index()


def ecb2y():
    s = f"{NOW.year - HIST_YEARS - 1}-01-01"
    path = f"/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?format=csvdata&startPeriod={s}"
    try:
        raw = get("https://data-api.ecb.europa.eu" + path, timeout=90, tries=4)
    except Exception:  # noqa: BLE001  (the ECB API answers 503 now and then; the old host still serves the same data)
        raw = get("https://sdw-wsrest.ecb.europa.eu" + path, timeout=90, tries=3)
    rd = csv.DictReader(io.StringIO(raw.decode()))
    return pd.Series({date.fromisoformat(r["TIME_PERIOD"]): float(r["OBS_VALUE"]) for r in rd if r.get("OBS_VALUE")}, dtype="float64").sort_index()


def jgb2y():
    out = {}

    def parse(raw):
        for ln in raw.decode("shift_jis", "replace").splitlines():
            c = ln.split(",")
            m = re.match(r"(\d{4})/(\d{1,2})/(\d{1,2})$", c[0].strip())
            if m and len(c) > 2:
                try:
                    out[date(int(m[1]), int(m[2]), int(m[3]))] = float(c[2])
                except ValueError:
                    pass
    parse(get("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv", timeout=120))
    parse(get("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv"))
    s = pd.Series(out, dtype="float64").sort_index()
    return s[s.index >= date(NOW.year - HIST_YEARS - 1, 1, 1)]


CFTC_FX = [("EUR", "099741", 125000, "EURUSD", True), ("JPY", "097741", 12500000, "USDJPY", False),
           ("GBP", "096742", 62500, "GBPUSD", True), ("AUD", "232741", 100000, "AUDUSD", True),
           ("CAD", "090741", 100000, "USDCAD", False), ("CHF", "092741", 125000, None, False),
           ("NZD", "112741", 100000, None, True)]


def cftc_usd(px):
    """Futures and options combined (owner's words, 2 Jan 2027), with the futures-only count beside it in `fut`."""
    extra = {"CHF": yahoo("CHF=X"), "NZD": yahoo("NZDUSD=X")}
    out = cftc_count(px, extra, "yw9f-hn96")
    try:  # the comparison can never block the main count
        alone = cftc_count(px, extra, "gpe5-46if")
    except Exception as e:  # noqa: BLE001
        print(f"CFTC futures only unavailable ({type(e).__name__})")
        return out
    for k, v in out.items():
        if alone[k]["as_of"] == v["as_of"]:
            v["fut"] = {f: alone[k][f] for f in ("usd_bn", "pct_3y")}
    return out


def cftc_count(px, extra, dataset):
    """Net USD of leveraged funds and asset managers vs the 7 G10 currencies, USD bn at weekly spot (as market pack I)."""
    since = (NOW - timedelta(days=3 * 365 + 60)).strftime("%Y-%m-%d")
    codes = ",".join(f"'{c}'" for _, c, _, _, _ in CFTC_FX)
    cols = ("cftc_contract_market_code,report_date_as_yyyy_mm_dd,lev_money_positions_long,lev_money_positions_short,"
            "asset_mgr_positions_long,asset_mgr_positions_short")
    where = urllib.parse.quote(f"cftc_contract_market_code in({codes}) and report_date_as_yyyy_mm_dd>'{since}'")
    data = json.loads(get(f"https://publicreporting.cftc.gov/resource/{dataset}.json?$select={cols}&$where={where}&$limit=20000", timeout=120, tries=2))
    meta = {c: (ccy, size, key, xxxusd) for ccy, c, size, key, xxxusd in CFTC_FX}
    agg, seen, duplicate = {}, set(), set()
    for r in data:
        ccy, size, key, xxxusd = meta[r["cftc_contract_market_code"]]
        s = (px[key] if key else extra[ccy]).dropna()
        d = date.fromisoformat(r["report_date_as_yyyy_mm_dd"][:10])
        key_date = (d, r["cftc_contract_market_code"])
        if key_date in seen:
            duplicate.add(d)
        seen.add(key_date)
        s = s[s.index <= d]
        if s.empty or any(r.get(f) in (None, "") for f in cols.split(",")[2:]):
            continue
        # A stopped quote cannot price a new weekly position. Before
        # hourly coverage, the proxy intentionally skips some weekdays.
        if d >= FX_NATIVE_FROM and s.index[-1] != prior_close(d + timedelta(days=1), "FX", "daily"):
            continue
        usd_per = float(s.iloc[-1]) if xxxusd else 1.0 / float(s.iloc[-1])
        if not math.isfinite(usd_per) or usd_per <= 0:
            continue
        a = agg.setdefault(d, {"lev": 0.0, "am": 0.0, "codes": set()})
        a["codes"].add(key_date[1])
        for k, lc, sc in (("lev", "lev_money_positions_long", "lev_money_positions_short"),
                          ("am", "asset_mgr_positions_long", "asset_mgr_positions_short")):
            a[k] -= (float(r[lc]) - float(r[sc])) * size * usd_per / 1e9
    complete = {d: a for d, a in agg.items() if d not in duplicate
                and a["codes"] == set(meta) and all(math.isfinite(a[k]) for k in ("lev", "am"))}
    rows = sorted(complete.items())
    if len(rows) < 10 or rows[-1][0] != max(d for d, _ in seen):
        raise ValueError("incomplete CFTC coverage")
    # Twice-weekly COT from 14 Dec 2026 (Monday and Wednesday positions): statistics use one report per
    # Monday-Sunday week (the last), so 52 points stay a year; the newest report is always the last point.
    weekly = []
    for d, v in rows:
        if weekly and weekly[-1][0].isocalendar()[:2] == d.isocalendar()[:2]:
            weekly[-1] = (d, v)
        else:
            weekly.append((d, v))
    out = {}
    for k in ("lev", "am"):
        # Match market pack I. The extra 60 days in the query are a
        # coverage buffer, not part of the three-year comparison.
        xs = [v[k] for _, v in weekly[-157:]]
        last = xs[-1]

        def change(weeks):
            # the report nearest `weeks` weeks before the newest, within three days either side
            target = rows[-1][0] - timedelta(weeks=weeks)
            near = [(abs((d - target).days), d) for d, _ in rows[:-1] if abs((d - target).days) <= 3]
            prior = complete.get(min(near)[1]) if near else None
            return round(last - prior[k], 1) if prior else None

        out[k] = {"as_of": rows[-1][0].isoformat(), "usd_bn": round(last, 1),
                  "chg_1w": change(1), "chg_4w": change(4),
                  "pct_3y": round(100.0 * sum(1 for v in xs if v <= last) / len(xs)),
                  "spark": [round(v, 1) for v in xs[-52:]]}
    return out


# ------------------------------------------------------------------ maths
def changes(s, kind):
    """Daily change on the series' own calendar: % for prices, bp for yields (Yahoo ^TNX is in %), points for levels."""
    if kind == "px":
        return (s / s.shift(1) - 1) * 100
    if kind == "yld":
        return (s - s.shift(1)) * 100
    if kind == "bp":
        return s - s.shift(1)
    return s - s.shift(1)


def window_move(s, kind, n):
    s = s.dropna()
    if len(s) <= n:
        return None
    a, b = float(s.iloc[-1 - n]), float(s.iloc[-1])
    v = (b / a - 1) * 100 if kind == "px" else (b - a) * (100 if kind == "yld" else 1)
    return round(v, 3)


def pct_rank(hist, x):
    h = np.asarray([v for v in hist if np.isfinite(v)])
    if not len(h) or x is None or not np.isfinite(x):
        return None
    return int(round(100.0 * (h <= x).sum() / len(h)))


def rnd(x, p=3):
    return None if x is None or not np.isfinite(x) else round(float(x), p)


def aligned(levels, kinds, keys):
    """Daily changes over the dates where every series has a print (changes between consecutive common dates)."""
    df = pd.DataFrame({k: levels[k] for k in keys}).dropna()
    return pd.DataFrame({k: changes(df[k], kinds[k]) for k in keys}).dropna()


def linked_weights(returns):
    """Translate daily percentage-point contributions to initial-notional units."""
    return (1 + returns / 100).cumprod().shift(1, fill_value=1)


def fit_model(y, x):
    """Fit on the supplied common changes only. Attribution leaves the intercept in the residual."""
    design = np.column_stack([np.ones(len(y)), x])
    b, _, rank, _ = np.linalg.lstsq(design, y, rcond=None)
    return b, y - design @ b, rank == design.shape[1]


def prior_fits(ch):
    """The preceding five slope vectors, in model.drivers order, dated by the last fitted change.

    The divergence board freezes slopes before each measured move. No proxy FX
    history qualifies, including the base of the first return in each fit.
    """
    fx = any(YAHOO.get(k, ("", ""))[1].endswith("=X") for k in ch.columns)
    fits = {}
    for stop in range(max(LONG + 1, len(ch) - 5), len(ch)):
        if fx and pd.Timestamp(ch.index[stop - LONG - 1]).date() < FX_NATIVE_FROM:
            continue
        w = ch.iloc[stop - LONG:stop].to_numpy()
        b, _, full_rank = fit_model(w[:, 0], w[:, 1:])
        if full_rank and np.isfinite(b).all():
            fits[pd.Timestamp(ch.index[stop - 1]).date().isoformat()] = [rnd(v, 8) for v in b[1:]]
    return fits


def weekly_spark(series, n_weeks=52):
    s = series.dropna()
    if s.empty:
        return []
    pts = s.iloc[::-5][:n_weeks][::-1]
    return [rnd(v, 2) for v in pts.values]


def session_moves(key, levels, kind, now):
    """A one-session return requires the actual preceding close on that venue's calendar."""
    calendar = symbol_calendar(key, "drivers")
    cut = completed_day(key, now)
    if isinstance(levels.index, pd.DatetimeIndex):
        levels = levels.set_axis(levels.index.date)
    s = levels.loc[:cut].tail(2 * LONG + 20)
    if YAHOO.get(key, ("", ""))[1].endswith("=X"):
        s = s.loc[FX_NATIVE_FROM:]
    s = s[[is_session(calendar, d) for d in s.index]]
    previous = [prior_close(d, calendar, "daily") for d in s.index]
    # Insert a gap before differencing when a scheduled close is missing.
    # Never shift rows of a panel already intersected with Tokyo.
    daily = changes(s.reindex(sorted(set(s.index) | set(previous))), kind).reindex(s.index)
    return daily.replace([np.inf, -np.inf], np.nan)


def tokyo_pairs(target, levels, kinds, keys, now):
    """Use the same Tokyo sessions in both rankings and in both linked decompositions."""
    y = session_moves(target, levels[target], kinds[target], now)
    known, later, missing = {}, {}, []
    for k in keys:
        if k not in levels:
            missing.append(k)
            continue
        calendar = symbol_calendar(k, "drivers")
        r = session_moves(k, levels[k], kinds[k], now)
        prior = [prior_close(d, calendar, "daily") for d in y.index]
        # A same-date observation is later than Tokyo. The last session
        # already completed in NY is strictly earlier, even across US holidays.
        p, q = r.reindex(prior).set_axis(y.index), r.reindex(y.index)
        if (p.notna() & q.notna() & y.notna()).sum() < LONG:
            missing.append(k)
            continue
        known[k], later[k] = p, q
    a, b = pd.DataFrame(known, index=y.index), pd.DataFrame(later, index=y.index)
    sample = y[y.notna() & a.notna().all(axis=1) & b.notna().all(axis=1)].tail(LONG)
    out = dict(n=len(sample) if known else 0, missing=missing, rows=[])
    if out["n"] < LONG or not sample.std() > 0:
        return dict(out, reason="Insufficient matched changes or no Tokyo variation")
    idx = sample.index
    a, b = a.loc[idx], b.loc[idx]
    ra, rb = a.corrwith(sample), b.corrwith(sample)
    valid = np.isfinite(ra) & np.isfinite(rb)
    pa, pb = [r[valid].abs().rank(ascending=False, method="min") for r in (ra, rb)]
    out.update(first=str(idx[0]), to=str(idx[-1]), start=str(idx[-21]))
    out["missing"].extend(ra.index[~valid])
    for k in pa.sort_values().index:
        calendar = symbol_calendar(k, "drivers")
        out["rows"].append(dict(key=k, known=rnd(ra[k], 4), later=rnd(rb[k], 4),
                                rank_known=int(pa[k]), rank_later=int(pb[k]), shift=int(pb[k]-pa[k]),
                                prior_first=str(prior_close(idx[0], calendar, "daily")),
                                prior_start=str(prior_close(idx[-21], calendar, "daily")),
                                prior_last=str(prior_close(idx[-1], calendar, "daily"))))
    factors = MODEL[target]
    if set(factors) - set(pa.index):
        return dict(out, reason="Missing model factor " + ", ".join(sorted(set(factors) - set(pa.index))))
    w = linked_weights(sample.iloc[-21:])
    actual = w.dot(sample.iloc[-21:])
    ranks = []
    for side, panel in (("known", a), ("later", b)):
        x = panel[factors]
        beta, _, full = fit_model(sample.to_numpy(), x.to_numpy())
        if not full or not np.isfinite(beta).all():
            return dict(out, reason="Singular factor fit", model=None)
        # Both panels use the same linked target returns, excluding unpaired days.
        pp = beta[1:] * w.dot(x.iloc[-21:]).to_numpy()
        ranks.append(pd.Series(abs(pp), index=factors).rank(ascending=False, method="min"))
        out.setdefault("model", dict(actual=rnd(actual, 4)))[side] = dict(
            **{k: rnd(v, 4) for k, v in zip(factors, pp)}, residual=rnd(actual - pp.sum(), 4))
    out["model"]["rank_change"] = (ranks[1] - ranks[0]).astype(int).to_dict()
    return out


def freeze_comparison(target, levels, ch, model, now):
    """Hold the prior 60-change fit fixed throughout the same linked 21 changes."""
    expected = [choice.split("|")[0] for choice in MODEL[target]]
    for k in expected:
        if k not in levels or (model and k not in model["drivers"]):
            return dict(reason=f"Missing {k} or changed driver selection")
    if not model or model["drivers"] != expected or len(ch) < LONG + 22:
        shortest = min([target] + expected, key=lambda k: levels[k].count())
        return dict(reason=f"Insufficient joint history (shortest series: {shortest})")
    keys = [target] + expected
    first, base, end = ch.index[-LONG-22], ch.index[-22], ch.index[-1]
    calendars = [symbol_calendar(k, "drivers") for k in keys]
    limit = min(completed_day(k, now) for k in keys)
    if end > limit:
        return dict(reason="Unfinished joint session")
    # Calendar holidays do not indicate lost coverage. A missed scheduled
    # observation inside either window does, even if the joint history resumes.
    for k in keys:
        if YAHOO.get(k, ("", ""))[1].endswith("=X") and first < FX_NATIVE_FROM:
            return dict(reason=f"{k} uses proxy history before {FX_NATIVE_FROM}")
    for day in reversed(pd.date_range(first, limit).date):
        if all(is_session(c, day) for c in calendars):
            for k in keys:
                if not np.isfinite(levels[k].get(day, np.nan)):
                    return dict(reason=f"Missing {k} on {day}")
    previous, rolling = ch.iloc[-LONG-21:-21], ch.tail(LONG)
    weights = linked_weights(ch[target].tail(21))
    exposure = weights.dot(ch[expected].tail(21))
    slopes = []
    for fit in (previous, rolling):
        b, _, full = fit_model(fit[target].to_numpy(), fit[expected].to_numpy())
        if not full or not np.isfinite(b).all() or not fit[target].std() > 0:
            return dict(reason="Singular fit or flat target")
        slopes.append(b[1:])
    parts = []
    for k, frozen, current in zip(expected, *slopes):
        parts.append(dict(key=k, beta=rnd(frozen, 6), contrib=rnd(frozen * exposure[k]),
                          shift=rnd(current - frozen, 6),
                          scaled=rnd((current - frozen) * previous[k].std(), 6)))
    predicted = sum(p["contrib"] for p in parts)
    residual = rnd(weights.dot(ch[target].tail(21)) - predicted)
    return dict(first=str(first), base=str(base), to=str(end), parts=parts, fit=rnd(predicted),
                residual=residual, delta=rnd(model["resid_1m"] - residual),
                largest=max(parts, key=lambda p: abs(p["shift"]))["key"],
                largest_scaled=max(parts, key=lambda p: abs(p["scaled"]))["key"])


# ------------------------------------------------------------------ build
def build(out_dir):
    levels, kinds, names, failures = {}, {}, {}, []
    for key, (label, sym, kind) in YAHOO.items():
        try:
            s = yahoo(sym)
            levels[key], kinds[key], names[key] = s, kind, label
            log("ok", key, len(s), s.index[-1])
        except Exception as e:  # noqa: BLE001
            failures.append(f"{label} ({sym}): {type(e).__name__}")
            log("fail", key, e)
        time.sleep(0.6)
    # Rates
    rates_note = []
    try:
        us = ust2y()
        levels["US2Y"], kinds["US2Y"], names["US2Y"] = us, "yld", "US 2y"
    except Exception as e:  # noqa: BLE001
        us = None
        failures.append(f"US 2y: {type(e).__name__}")
    for key, fn, src in (("DIFF_EUR", ecb2y, "ECB AAA"), ("DIFF_JPY", jgb2y, "Japan MOF")):
        if us is None or us.empty:
            break
        try:
            o = fn()
            # Use only joint observations. A forward-filled leg gives the
            # differential, regressions and correlations an unearned date.
            rates = pd.concat([us, o], axis=1).dropna().sort_index()
            if rates.empty:
                raise ValueError("No same-session 2y observations")
            diff = (rates.iloc[:, 0] - rates.iloc[:, 1]) * 100
            levels[key], kinds[key], names[key] = diff, "bp", DRIVER_NAME[key]
            rates_note.append({"pair": key[-3:], "source": src, "us_last": us.index[-1].isoformat(), "other_last": o.index[-1].isoformat(),
                               "us_2y": rnd(rates.iloc[-1, 0], 3), "other_2y": rnd(rates.iloc[-1, 1], 3)})
        except Exception as e:  # noqa: BLE001
            failures.append(f"{DRIVER_NAME[key]} ({src}): {type(e).__name__}")
            log("fail", key, e)

    hist_start = (NOW - timedelta(days=365 * HIST_YEARS)).date()
    targets_out = []
    for tkey, tname, group in TARGETS:
        if tkey not in levels:
            continue
        drv_keys = [k for k in BASE_DRIVERS + EXTRA.get(tkey, []) if k in levels and k != tkey]
        tmoves = {n: window_move(levels[tkey], kinds[tkey], k) for n, k in (("1d", 1), ("1w", 5), ("1m", 21), ("3m", 63))}
        rows = []
        for dk in drv_keys:
            ch = aligned(levels, kinds, [tkey, dk])
            if len(ch) < LONG + 30:
                continue
            y, x = ch[tkey], ch[dk]
            c20, c60 = y.rolling(SHORT).corr(x), y.rolling(LONG).corr(x)
            b60 = y.rolling(LONG).cov(x) / x.rolling(LONG).var()
            h = c60[c60.index >= hist_start]
            last_c60, last_c20 = float(c60.iloc[-1]), float(c20.iloc[-1])
            c60_1m = float(c60.iloc[-22]) if len(c60) > 22 else None
            r2_hist = (h ** 2)
            rows.append({
                "key": dk, "name": names[dk], "unit": DRIVER_UNIT[kinds[dk]],
                "corr20": rnd(last_c20, 2), "corr60": rnd(last_c60, 2), "corr60_1m_ago": rnd(c60_1m, 2),
                "corr60_med5y": rnd(float(h.median()), 2) if len(h) else None,
                "corr60_pct5y": pct_rank(h.values, last_c60),
                "strength_pct5y": pct_rank(r2_hist.values, last_c60 ** 2),
                "beta60": rnd(float(b60.iloc[-1]), 4),
                "driver_1w": window_move(levels[dk], kinds[dk], 5), "driver_1m": window_move(levels[dk], kinds[dk], 21),
                "spark": weekly_spark(c60),
                "last_common": ch.index[-1].isoformat(),
            })
        rows.sort(key=lambda r: -(abs(r["corr60"] or 0)))
        # multivariate 60d model and 1m attribution
        model = ch = None
        mk = []
        for alt in MODEL.get(tkey, []):
            k = next((a for a in alt.split("|") if a in levels and a != tkey), None)
            if k:
                mk.append(k)
        if mk:
            ch = aligned(levels, kinds, [tkey] + mk)
            if len(ch) >= LONG + 300:
                Y, X = ch[tkey].values, ch[mk].values
                r2s, idx = [], ch.index
                betas_last = None
                # rolling R2 every 5 sessions over the history window (cheap), plus the last day exactly
                pos = [i for i in range(LONG, len(ch) + 1, 5) if idx[i - 1] >= hist_start] + [len(ch)]
                for i in sorted(set(pos)):
                    yy = Y[i - LONG:i]
                    b, res, _ = fit_model(yy, X[i - LONG:i])
                    tss = ((yy - yy.mean()) ** 2).sum()
                    r2s.append(1 - (res ** 2).sum() / tss if tss > 0 else np.nan)
                    if i == len(ch):
                        betas_last = b
                r2_last = r2s[-1]
                # Link each day's contribution using actual prior wealth.
                # The residual includes the intercept and unexplained returns.
                n = 21
                returns = ch[tkey].iloc[-n:]
                weights = linked_weights(returns)
                parts = []
                for j, k in enumerate(mk):
                    dx = ch[k].iloc[-n:]
                    move = ((1 + dx / 100).prod() - 1) * 100 if kinds[k] == "px" else dx.sum()
                    beta = float(betas_last[j + 1])
                    parts.append({"key": k, "name": names[k], "unit": DRIVER_UNIT[kinds[k]], "driver_move": rnd(move, 3),
                                  "beta": rnd(beta, 4), "contrib": rnd(beta * weights.dot(dx), 3)})
                act = float(weights.dot(returns))
                fit = sum(p["contrib"] or 0 for p in parts)
                model = {"drivers": mk, "r2_60": rnd(r2_last, 2), "r2_pct5y": pct_rank(r2s[:-1], r2_last),
                         "r2_med5y": rnd(float(np.nanmedian(r2s[:-1])), 2), "act_1m": rnd(act, 3), "fit_1m": rnd(fit, 3),
                         "resid_1m": rnd(act - fit, 3), "parts": parts, "sessions": n, "to": ch.index[-1].isoformat(),
                         "r2_spark": [rnd(v, 2) for v in r2s[-52:]], "prior_fits": prior_fits(ch),
                         "fit_first": ch.index[-LONG-1].isoformat()}
        targets_out.append({"key": tkey, "name": tname, "group": group, "unit": DRIVER_UNIT[kinds[tkey]],
                            "last_date": levels[tkey].index[-1].isoformat(), "moves": tmoves, "drivers": rows, "model": model})
        targets_out[-1]["freeze"] = freeze_comparison(tkey, levels, ch, model, NOW)
        if venue_close(tkey)[0].key == "Asia/Tokyo":
            targets_out[-1]["tokyo"] = tokyo_pairs(tkey, levels, kinds, BASE_DRIVERS + EXTRA[tkey], NOW)

    dollar = dollar_block(levels, kinds, rates_note, hist_start)
    try:
        dollar["cftc"] = cftc_usd(levels)
        if not all(dollar["cftc"].get(k) for k in ("lev", "am")):
            raise ValueError("incomplete CFTC coverage")
    except Exception as e:  # noqa: BLE001
        dollar["cftc"] = {"lev": None, "am": None}
        failures.append(f"CFTC: leveraged funds and asset managers unavailable ({type(e).__name__})")
        log("::warning::", failures[-1])
    dollar["regime"] = regime(dollar)

    doc = {"schema": 1, "built_at": NOW.isoformat(timespec="seconds"), "as_of": max(t["last_date"] for t in targets_out) if targets_out else None,
           "windows": {"short": SHORT, "long": LONG, "history_years": HIST_YEARS},
           "dollar": dollar, "targets": targets_out, "failures": failures,
           "input_dates": {k: values.index[-1].isoformat() for k, values in levels.items() if len(values)}}
    try:
        doc["rmb"] = rmb.compare(levels, FX_NATIVE_FROM, NOW, get)
    except Exception as error:
        log("RMB comparison unavailable", type(error).__name__)
        doc["rmb"] = None
    import os
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "drivers.json"), "w") as f:
        json.dump(doc, f, separators=(",", ":"), allow_nan=False, default=lambda o: None)
    if os.environ.get("NY17_CHECK") == "drivers":
        try:
            from pathlib import Path
            from scripts.close_inputs import public
            public("drivers", Path(out_dir), levels=levels)
        except Exception:
            log("NY17 receipt unavailable")
    log("wrote", len(targets_out), "targets;", "failures:", failures)
    return doc


def haven_risk(ch, hist_start):
    """DXY % per -1% SPX. Both betas describe co-movement, not a causal response.

    The original R37 slope has its own down-day intercept. The continuous
    fit pools all sessions at zero: y = a + b*x + c*min(x, 0). A separate
    down-day intercept would simply reproduce the two split-sample fits.
    This assumes continuity, not that conditioning on x alone biases OLS.
    """
    if ch.empty:
        return {}
    x, y = ch["SPX"].to_numpy(), ch["DXY"].to_numpy()

    def estimate(win, end):
        a, b = x[max(0, end-win):end], y[max(0, end-win):end]
        down = a < 0
        if down.sum() < 6 or not np.isfinite([a, b]).all():
            return None, None
        var = np.var(a[down], ddof=1)
        old = -float(np.cov(a[down], b[down])[0, 1] / var) if var else None
        if len(a) < win or (a > 0).sum() < 6:
            return old, None
        beta, _, full = fit_model(b, np.column_stack([a, np.minimum(a, 0)]))
        return old, -float(beta[1] + beta[2]) if full else None

    out = {"to": ch.index[-1].isoformat()}
    for win in (SHORT, LONG):
        old, hinge = estimate(win, len(ch))
        # Same cadence as the original 60d rank. Only earlier end dates qualify.
        hist = [estimate(win, i) for i in range(win, len(ch), 5) if ch.index[i - 1] >= hist_start]
        old_hist = [v for v, _ in hist if v is not None]
        hinge_hist = [v for _, v in hist if v is not None]
        out[f"hedge{win}"] = rnd(old)
        out[f"hinge{win}"] = rnd(hinge)
        out[f"hinge{win}_pct5y"] = pct_rank(hinge_hist, hinge)
        if win == LONG:
            out["hedge60_pct5y"] = pct_rank(old_hist, old)
            out["hedge60_med5y"] = rnd(np.median(old_hist)) if old_hist else None
    return out


def dollar_block(levels, kinds, rates_note, hist_start):
    out = {"rates": [], "risk": {}, "sell_america": None}
    for key, pair, usd_base in (("DIFF_EUR", "EURUSD", False), ("DIFF_JPY", "USDJPY", True)):
        if key not in levels or pair not in levels:
            continue
        d = levels[key]
        h = d[d.index >= (NOW - timedelta(days=365)).date()]
        ch = aligned(levels, kinds, [pair, key])
        if len(ch) < 21:
            continue
        # A reciprocal quote has return -r/(1+r), not -r.
        y = ch[pair] if usd_base else -ch[pair] / (1 + ch[pair] / 100)
        x = ch[key]
        b = (y.rolling(120).cov(x) / x.rolling(120).var())
        c = y.rolling(120).corr(x)
        n = 21
        weights = linked_weights(y.iloc[-n:])
        fit = float(b.iloc[-1]) * weights.dot(x.iloc[-n:])
        act = weights.dot(y.iloc[-n:])
        note = next((r for r in rates_note if r["pair"] == key[-3:]), {})
        dated_spread = d.copy()
        dated_spread.index = pd.to_datetime(dated_spread.index)
        spread_percentiles = dated_spread.rolling("365D", min_periods=20).rank(method="max", pct=True) * 100
        out["rates"].append({"ccy": key[-3:], "diff_bp": rnd(float(d.iloc[-1]), 1), "as_of": d.index[-1].isoformat(),
                             "chg_1d": window_move(d, "bp", 1), "chg_1w": window_move(d, "bp", 5), "chg_1m": rnd(x.iloc[-n:].sum(), 3), "fit_to": ch.index[-1].isoformat(),
                             "pct_1y": pct_rank(h.values, float(d.iloc[-1])),
                             "usd_1m": rnd(act, 2), "rate_model_1m": rnd(fit, 2), "corr120": rnd(float(c.iloc[-1]), 2), **note,
                             "spread_pct_spark": weekly_spark(spread_percentiles)})
    # DXY on SPX down days, 20d and 60d, with 5y percentile of the 60d read
    if "DXY" in levels and "SPX" in levels:
        out["risk"] = haven_risk(aligned(levels, kinds, ["DXY", "SPX"]), hist_start)
    if all(k in levels for k in ("DXY", "SPX", "UST10")):
        df = pd.DataFrame({k: levels[k] for k in ("DXY", "SPX", "UST10")}).dropna()
        sa = (df["SPX"] < df["SPX"].shift(1) * 0.995) & (df["UST10"] > df["UST10"].shift(1)) & (df["DXY"] < df["DXY"].shift(1))
        cnt = sa.rolling(20).sum()
        h = cnt[cnt.index >= hist_start]
        out["sell_america"] = {"count20": int(cnt.iloc[-1]), "to": cnt.index[-1].isoformat(), "dates": [d.isoformat() for d in sa.iloc[-20:][sa.iloc[-20:]].index],
                               "pct5y": pct_rank(h.values, float(cnt.iloc[-1])), "avg5y": rnd(float(h.mean()), 1)}
    return out


def regime(d):
    """Mechanical tag, same bars as market pack section I / R37. A starting point, never the call."""
    bits = []
    for r in d.get("rates", []):
        if not r.get("chg_1m") or r.get("usd_1m") is None or abs(r["usd_1m"]) < 0.3:
            continue
        bits.append(("rates-led vs " if r["chg_1m"] * r["usd_1m"] > 0 else "against rates vs ") + r["ccy"])
    rk = d.get("risk", {})
    if (rk.get("hedge60") or 0) >= 0.10:
        bits.append("risk-off hedge (60d)")
    if (rk.get("hedge20") or 0) <= -0.10:
        bits.append("hedge broken (20d)")
    sa = d.get("sell_america") or {}
    if (sa.get("count20") or 0) >= 3:
        bits.append(f"sell-America days {sa['count20']}")
    lev = (d.get("cftc") or {}).get("lev")
    if lev and (lev["pct_3y"] >= 90 or lev["pct_3y"] <= 10):
        bits.append(f"CFTC USD {'long' if lev['pct_3y'] >= 90 else 'short'} extreme (lev funds pct {lev['pct_3y']})")
    return {"tag": "; ".join(bits) or "no driver clears its bar", "bits": bits}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    doc = build(a.out)
    if not doc["targets"] or len(doc["targets"]) < 8:
        log("too few targets, refusing to publish")
        sys.exit(2)
    sgt = NOW.astimezone(ZoneInfo("Asia/Singapore")).date()
    for target in doc["targets"]:
        key = target["key"]
        calendar = symbol_calendar(key, "drivers")
        expected = min(prior_close(sgt, calendar, "daily"), completed_day(key, NOW))
        observed = date.fromisoformat(target["last_date"])
        if expected <= observed <= sgt and is_session(calendar, observed):
            return
    log("No target current through its last due close, refusing to publish")
    sys.exit(2)


if __name__ == "__main__":
    main()
