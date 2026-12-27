"""Public pages and market calendars. Readers get bytes only, never a session."""
from __future__ import annotations

import csv
import io
import json
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import lru_cache
from html import unescape
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.etree import ElementTree

import holidays

from .model import DAY, NY, business, last_close, number, website

RAW = "https://raw.githubusercontent.com/"
DESK = RAW + "sanderdayan1982/mesa-macro-fx/main/"
ECB_FX = "https://data-api.ecb.europa.eu/service/data/EXR/D..EUR.SP00.A?lastNObservations=5&format=csvdata"
CLOSE = "https://query1.finance.yahoo.com/v8/finance/chart/{}=X?range=1mo&interval=1h"


@dataclass
class Report:
    """A parsed publication can have no future events. An empty page must fail."""
    rows: list[dict] = field(default_factory=list)
    as_of: str | None = None
    coverage: str = ""
    url: str | None = None


def require(ok, message):
    if not ok:
        raise ValueError(message)


def download(url):
    req = Request(website(url), headers={"User-Agent": "Mozilla/5.0 (compatible; public calendar reader)"})
    for attempt in range(2):
        try:
            with urlopen(req, timeout=25) as f:
                website(f.geturl())
                data = f.read(64_000_001)
            require(len(data) <= 64_000_000 and data.strip(), "empty or oversized page")
            return data
        except (OSError, ValueError) as exc:
            if attempt or isinstance(exc, HTTPError) and exc.code in (400, 401, 403, 404):
                raise
            time.sleep(1)


def text(data):
    return data.decode("utf-8-sig")


def table(data):
    rows = list(csv.DictReader(io.StringIO(text(data), newline="")))
    require(rows, "empty table")
    return rows


def prose(data):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", text(data))).split())


def xml(data):
    require(b"<!DOCTYPE" not in data.upper(), "unexpected doctype")
    return ElementTree.fromstring(data)


@lru_cache
def closed(ccy, year):
    args = {"years": [year - 1, year, year + 1]}
    if ccy == "GBP":
        return holidays.UK(subdiv="England", **args)
    if ccy == "JPY":
        extra = {date(y, m, d) for y in args["years"] for m, d in ((1, 2), (1, 3), (12, 31))}
        return extra.union(holidays.JP(**args))
    if ccy == "AUD":
        return holidays.AU(subdiv="NSW", **args)
    if ccy == "CAD":
        return holidays.CA(subdiv="ON", **args)
    if ccy == "CHF":
        return holidays.CH(subdiv="ZH", **args)
    if ccy == "EUR":
        return holidays.financial_holidays("XECB", **args)
    if ccy == "USD":
        # Fedwire stays open Friday for a Saturday federal holiday.
        base = holidays.US(observed=False, **args)
        return set(base).union(d + DAY for d in base if d.weekday() == 6)
    raise ValueError("missing payment calendar")


def following(d, ccy):
    while d.weekday() >= 5 or d in closed(ccy, d.year):
        d += DAY
    return d


def ecb_rates(now, get):
    """Use one dated European Central Bank reference set. No mixed-day crosses."""
    end = last_close(now)
    rates = {}
    for r in table(get(ECB_FX)):
        d = date.fromisoformat(r["TIME_PERIOD"])
        if (end - 7 * DAY <= d <= end and r["CURRENCY_DENOM"] == "EUR"
                and r["EXR_TYPE"] == "SP00" and r["EXR_SUFFIX"] == "A" and r["OBS_VALUE"]
                and d >= rates.get(r["CURRENCY"], (0, date.min))[1]):
            rates[r["CURRENCY"]] = (number(r["OBS_VALUE"]), d)
    usd, d = rates["USD"]
    rates["EUR"] = (1, d)
    require(len(rates) > 10, "incomplete reference set")
    return {c: (usd / v, str(d), "European Central Bank") for c, (v, day) in rates.items()
            if v and day == d and c != "TWD"}


def conversion(now, get, ccy):
    """The completed 16:00 to 17:00 New York hour, in dollars per unit."""
    direct = ccy in ("EUR", "GBP", "AUD", "NZD")
    symbol = ccy + ("USD" if direct else "")
    url = CLOSE.format(symbol)
    z = json.loads(get(url))["chart"]["result"][0]
    meta = z["meta"]
    require(meta["symbol"] in (symbol + "=X", "USD" + ccy + "=X") and
            meta["currency"] == ("USD" if direct else ccy), "wrong currency")
    bars = zip(z["timestamp"], z["indicators"]["quote"][0]["close"], strict=True)
    end = last_close(now)
    valid = []
    for ts, value in bars:
        t = datetime.fromtimestamp(ts, NY)
        if (value and business(t.date()) and t.hour == 16 and t.minute == 0
                and end - 7 * DAY <= t.date() <= end):
            valid.append((t.date(), number(value)))
    d, price = max(valid)
    return (price if direct else 1 / price), str(d), "Yahoo Finance at the New York close"
