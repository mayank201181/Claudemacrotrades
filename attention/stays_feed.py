"""Daily closes for attention.stays, about two years per market, from public quotes. Standard library only.

Currencies close at 17:00 New York: Yahoo's hourly bars, never its daily FX close (it is struck at another hour). Spot
gold and silver use Dukascopy's hourly bids at the same cut. Funds, indices, volatility and front futures use Yahoo's
daily bars, US yields the Treasury's par curve. A market that cannot be read is left out. No price leaves this job.
"""
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from functools import cache
import csv
import io
import json
import math
from statistics import median
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from .feeds import last_close
from .place import YAHOO as LISTED, _fx, _session

NY = ZoneInfo("America/New_York")
Bars = namedtuple("Bars", "days close high low")
YAHOO = {**LISTED, **dict(pair.split("|") for pair in """SILVER_FUT|SI=F GOLD_FUT|GC=F COPPER|HG=F WTI|CL=F BRENT|BZ=F
    NATGAS|NG=F DXY|DX-Y.NYB VIX|^VIX VXN|^VXN OVX|^OVX SPX|^GSPC NDX|^NDX RTY|^RUT N225|^N225 HSI|^HSI HSCEI|^HSCE
    KOSPI|^KS11 NIFTY|^NSEI TAIEX|^TWII ASX200|^AXJO SX5E|^STOXX50E FTSE|^FTSE STI|^STI DAX|^GDAXI BOVESPA|^BVSP
    CPER|CPER GLD|GLD TLT|TLT USO|USO EWZ|EWZ""".split())}
SHUT = ("12-25", "01-01")  # Yahoo still prints hourly bars, the market has no session
NOON = 19                  # noon New York, in hours since the session began at 17:00
METALS = ("XAUUSD", "XAGUSD")
YIELDS = {"US2Y": ("2 Yr",), "US5Y": ("5 Yr",), "US10Y": ("10 Yr",), "US30Y": ("30 Yr",), "US2Y10Y": ("10 Yr", "2 Yr"),
          "US2Y30Y": ("30 Yr", "2 Yr"), "US5Y30Y": ("30 Yr", "5 Yr")}
# The study counted these on the European Central Bank's midday fixing. A 17:00 New York close is another series, and
# on 24 December 2026 it gave a different day count, so they are left out rather than mixed.
FIXINGS = {"USDIDR", "USDMYR"}
# Our dollar basket: weights from July 2026, per cent (research/c23_inputs). It follows a published composition. It is
# not that index, and the page calls it "our dollar basket".
BASKET = {"EURUSD": -29.01, "USDJPY": 12.80, "USDCAD": 11.01, "USDMXN": 9.83, "GBPUSD": -8.98, "USDCNH": 7.00,
          "USDCHF": 5.41, "AUDUSD": -4.37, "USDKRW": 3.22, "USDINR": 3.14, "USDSGD": 2.73, "USDTWD": 2.50}


def get(url, **headers):
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0", **headers}), timeout=20) as f:
        return f.read(8_000_000)


@cache
def _yahoo(symbol, span, interval):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol)}?range={span}&interval={interval}"
    result = json.loads(get(url))["chart"]["result"][0]
    q = result["indicators"]["quote"][0]
    return [bar for bar in zip(result["timestamp"], q["high"], q["low"], q["close"]) if None not in bar]


@cache
def _dukascopy(symbol, start):
    out, cut = {}, int(datetime.now(UTC).timestamp())
    for _ in range(5):
        params = dict(path="chart/json3", instrument=symbol[:3] + "/" + symbol[3:], offer_side="BID", interval="1HOUR",
                      time_direction="P", last_update=cut * 1000, limit=5000, splits="true", stocks="true", jsonp="a45")
        raw = get("https://freeserv.dukascopy.com/2.0/index.php?" + urlencode(params),
                  Referer="https://freeserv.dukascopy.com/").decode().strip()
        rows = json.loads(raw.removeprefix("a45(").removesuffix(");"))
        out.update({ms // 1000: (hi, lo, close) for ms, _, hi, lo, close, volume in rows if volume and volume > 0})
        if not rows or min(r[0] for r in rows) // 1000 >= cut or min(out) < start:
            break
        cut = min(out)
    return [(t, *out[t]) for t in sorted(out)]


def _bars(found, due):
    days = sorted(d for d in found if d <= due)
    return Bars([str(d) for d in days], *([found[d][k] for d in days] for k in (2, 0, 1)))


def sessions(hourly, due, least):
    """Hourly bars grouped into sessions that end at 17:00 New York. Too few bars is a holiday, not a session.

    A session needs a quote from noon New York on (metals stop at 13:00 on US holidays), else its last quote is not a
    close: Yahoo lost the afternoon of 30 January 2026 in most pairs. The newest one must also run to within three hours
    of where this market's sessions usually stop. A dropped newest session shows up as a stale count on the card.
    """
    found = {}
    for t, high, low, close in hourly:
        at = datetime.fromtimestamp(t, NY) + timedelta(hours=7)
        day = at.date()
        if day.weekday() < 5 and str(day)[5:] not in SHUT and day <= due:
            hi, lo, _, n, _ = found.get(day, (high, low, close, 0, 0))
            found[day] = max(hi, high), min(lo, low), close, n + 1, at.hour
    usual, newest = median(v[4] for v in found.values()), max(found)
    return _bars({d: v for d, v in found.items() if v[3] >= least and v[4] >= NOON and (d < newest or v[4] >= usual - 3)}, due)


@cache
def _curve(due):
    out = {}
    for year in range(due.year - 2, due.year + 1):
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
               f"{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv")
        try:
            page = get(url)
        except HTTPError as exc:
            # A new year's file appears with its first close: until then the years before it stand.
            if exc.code == 404 and (due.month, due.day) < (1, 6) and year == due.year:
                continue
            raise
        for row in csv.DictReader(io.StringIO(page.decode("utf-8-sig"))):
            out[datetime.strptime(row["Date"], "%m/%d/%Y").date()] = row
    return out


def treasury(names, due):
    days, close = [], []
    for day, row in sorted(_curve(due).items()):
        if day <= due and all(row.get(k) for k in names):
            days.append(str(day))
            close.append(round(100 * (float(row[names[0]]) - (float(row[names[1]]) if len(names) > 1 else 0)), 6))
    return Bars(days, close, None, None)


def readable(market):
    return market not in FIXINGS and (market in YAHOO or market in METALS or market in YIELDS or _fx(market))


def bars(market, now):
    due = last_close(now)
    if market in YIELDS:
        return treasury(YIELDS[market], due)
    if market in METALS:
        return sessions(_dukascopy(market, now.timestamp() - 2 * 365.25 * 86400), due, 18)
    if market in YAHOO:
        symbol, found = YAHOO[market], {}
        for t, *bar in _yahoo(symbol, "5y", "1d"):
            found[_session(symbol, t)] = bar
        return _bars(found, due)
    return sessions(_yahoo(market + "=X", "2y", "60m"), due, 4)


def collect(markets, now):
    """{market: Bars}. One failed market never costs the others."""
    def read(market):
        try:
            found = bars(market, now)
            return found if len(found.days) >= 253 else None
        except Exception as exc:  # noqa: BLE001
            print("Stay skipped:", market, type(exc).__name__)
    markets = sorted(m for m in set(markets) if readable(m))
    with ThreadPoolExecutor(8) as pool:
        return {m: b for m, b in zip(markets, pool.map(read, markets)) if b}


def basket(now):
    """[(date, level)] of our dollar basket at 16:00 New York, up = stronger dollar.

    A day counts only if every currency has a quote from noon New York on (won, rupee and Taiwan dollar: from 08:00,
    their own markets have shut by then). A missed day's move is in the next full one.
    """
    due, legs, last = str(last_close(now)), {}, {}
    for pair in BASKET:
        leg = {}
        for t, _, _, close in _yahoo(pair + "=X", "2y", "60m"):
            at = datetime.fromtimestamp(t, NY)
            if at.weekday() < 5 and at.hour < 16 and str(at.date())[5:] not in SHUT:
                leg[str(at.date())] = at.hour, close
        least = 8 if pair in ("USDKRW", "USDINR", "USDTWD") else 12
        legs[pair] = {day: close for day, (hour, close) in leg.items() if hour >= least}
    level, out = 0.0, []
    for day in sorted(set.intersection(*map(set, legs.values()))):
        if day <= due:
            level += sum(w / 100 * math.log(legs[p][day] / last.get(p, legs[p][day])) for p, w in BASKET.items())
            last = {p: legs[p][day] for p in BASKET}
            out.append((day, level))
    return out


def macro(now):
    """The three daily series behind the regime of a day: VIX, our dollar basket, 2s10s in basis points."""
    out = {}
    for name, read in (("vix", lambda: list(zip(*bars("VIX", now)[:2]))), ("dollar", lambda: basket(now)),
                       ("curve", lambda: list(zip(*bars("US2Y10Y", now)[:2])))):
        try:
            out[name] = read()
        except Exception as exc:  # noqa: BLE001
            print("Regime input skipped:", name, type(exc).__name__)
            out[name] = []
    return out
