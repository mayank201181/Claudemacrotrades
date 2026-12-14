"""Reuse the Countries map and parsers. Restrict reads to approved daily market rows."""
from __future__ import annotations

import copy
import csv
from datetime import date, datetime, timedelta
from functools import lru_cache
import importlib
import json
import math
import re
import time
import threading
from urllib.error import HTTPError
from urllib.parse import urlsplit

from hybrid import transport
from .blocked import SourceBlocked

# SWEA group 7 (domestic), and groups 99 and 100 (international bonds).
# https://www.riksbank.se/en-gb/statistics/interest-rates-and-exchange-rates/retrieving-interest-rates-and-exchange-rates-via-api/series-for-the-api/
SWEA = "https://api.riksbank.se/swea/v1/Observations/"


class SweaTransport(transport.Transport):
    """One five-per-minute budget for all History calls to SWEA, including retries."""

    def __init__(self, **options):
        super().__init__(**options)
        self.pace = threading.Lock()

    def slot(self, group):
        if group != "api.riksbank.se":
            raise ValueError("Unexpected SWEA host")
        with self.pace:
            super().slot(group)
            with self.lock:
                self.next[group] = max(self.next.get(group, 0), self.clock() + 12.2)


SWEA_CLIENT = SweaTransport()
CODES = {
    "Australia": "AU", "Brazil": "BR", "Canada": "CA", "China": "CN",
    "Euro area": "EU", "Germany": "DE", "India": "IN", "Indonesia": "ID",
    "Malaysia": "MY", "Mexico": "MX", "New Zealand": "NZ", "Philippines": "PH",
    "Singapore": "SG", "South Korea": "KR", "Switzerland": "CH", "Taiwan": "TW",
    "Thailand": "TH", "United Kingdom": "UK", "United States": "US",
}


@lru_cache(maxsize=1)
def mapping():
    from countries import fetch_all
    return {
        f"{CODES[r['country']]}.{r['indicator']}": r
        for r in fetch_all.read_map()
        if r["country"] in CODES and r["frequency"].startswith("daily")
        and r["block"] in {"rates_curve", "markets", "financial_conditions"}
        and re.fullmatch(r"yield_(?:2|5|10|30)y|real_yield_10y|breakeven_10y|"
                         r"overnight_fix|interbank_3m|ois_meeting_[1-4]|equity_index|equity_volatility",
                         r["indicator"])
    }


@lru_cache(maxsize=64)
def _body(key):
    from countries import fetch_all
    body, info = fetch_all.request_body(key)
    host = urlsplit(key[1]).hostname
    if host in {"www.rbnz.govt.nz", "rbnz.govt.nz"} and info.get("http") == 403:
        raise SourceBlocked("http_403", "RBNZ denied access to the B2 closing rates workbook")
    if info.get("http") not in (None, 200):
        raise HTTPError(key[1], info["http"], "Countries provider unavailable", {}, None)
    if info.get("error") or info.get("http") != 200 or not body:
        raise ValueError("No response from Countries provider")
    return body


def _points(symbol, start, end):
    if re.fullmatch(r"SEGVB(?:2|5|7|10)YC|(?:GB|FR|DE)GVB(?:5|10)Y|NOGVB10Y", symbol):
        body = SWEA_CLIENT.fetch(SWEA + symbol + "/" + start + "/" + end, timeout=40,
                                 headers={"User-Agent": "MacroDesk/1.0"})
        return [(r["date"], float(r["value"])) for r in json.loads(body) if r.get("value") is not None]

    from countries import fetch_all
    row = copy.deepcopy(mapping()[symbol])
    parser = importlib.import_module(row["module"])
    body = _body(fetch_all.spec(row))
    if row["discover"]:
        dest = parser.discover(body, row)
        if dest != row["params"].get("detail") and not re.fullmatch(
            r"https://www\.niftyindices\.com/Daily_Snapshot/ind_close_all_\d{8}\.csv", dest
        ):
            raise ValueError("Unrecognised market report")
        body = _body(fetch_all.spec(row, dest))
    return parser.parse(body, row)


def _estr(end, warnings):
    """Bound the official series to its inception and this run's acquisition cut."""
    from countries import fetch_all
    row = mapping()["EU.overnight_fix"]
    start = "2019-10-01"
    if end < start:
        return []
    url = row["url"].split("?")[0] + f"?startPeriod={start}&endPeriod={end}&format=csvdata"
    for attempt in range(2):
        body, info = fetch_all.request_body(fetch_all.spec(row, url))
        status = info.get("http")
        if status == 200 and body and not info.get("error"):
            break
        if not attempt and status in {None, 408, 500, 502, 503, 504}:
            time.sleep(1)
            continue
        if status not in (None, 200):
            raise HTTPError(url, status, "ECB unavailable", {}, None)
        if status is None:
            raise ConnectionError("ECB network error")
        raise ValueError("Empty ECB response")

    points = {}
    for r in csv.DictReader(body.decode("utf-8-sig").splitlines()):
        if (r["KEY"], r["UNIT_MEASURE"], r["UNIT_MULT"], r["OBS_STATUS"]) != (
                "EST.B.EU000A2X2A25.WT", "PC", "0", "A"):
            raise ValueError("Unexpected ECB fixing or units")
        stamp = r["TIME_PERIOD"]
        if not start <= stamp <= end or stamp in points:
            raise ValueError("Unexpected ECB fixing date")
        points[stamp] = float(r["OBS_VALUE"])
    if start not in points:
        raise ValueError("Missing ECB series inception")
    if attempt and warnings is not None:
        warnings.append("ecb_retry")
    return sorted(points.items())


def _sgs_csv(body):
    """The same SGS 1178 fixing. BCB CSV uses semicolons and decimal commas."""
    rows = csv.DictReader(body.decode("utf-8-sig").splitlines(), delimiter=";")
    if rows.fieldnames != ["data", "valor"]:
        raise ValueError("Unexpected SGS 1178 fields")
    result = []
    for row in rows:
        value = row["valor"]
        if None in row or not re.fullmatch(r"-?\d+(?:[,.]\d+)?", value or ""):
            raise ValueError("Invalid SGS 1178 observation")
        day = datetime.strptime(row["data"], "%d/%m/%Y").date()
        result.append((day.isoformat(), float(value.replace(",", "."))))
    return sorted(result)


def _selic(start, end, warnings):
    """SGS 1178, the effective rate annualised on 252 days. Never the Copom target."""
    from countries import fetch_all
    row = mapping()["BR.overnight_fix"]
    parser = importlib.import_module(row["module"])
    base = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.1178/dados"
    inception = date(1986, 6, 4)
    lo, hi = max(inception, date.fromisoformat(start)), date.fromisoformat(end)
    if hi < lo:
        return []

    def request(url, a, b, *, dated=False):
        for attempt in range(2):
            # A large JSON response can time out. The *same* publisher,
            # series and dates also have a smaller official CSV encoding.
            compact = dated and attempt == 1
            target = url.replace("formato=json", "formato=csv") if compact else url
            body, info = fetch_all.request_body(fetch_all.spec(row, target))
            status = info.get("http")
            if status in (401, 403, 429):
                # Do not retry another encoding or range after access denial.
                raise SourceBlocked(f"http_{status}", "SGS 1178 access unavailable")
            if status == 200 and body:
                values = _sgs_csv(body) if compact else parser.parse(body, row)
                points = [(d, v) for d, v in values if str(a) <= d <= str(b)]
                if not points:
                    raise ValueError("No SGS 1178 observations in range")
                if compact and warnings is not None:
                    warnings.append("sgs1178_csv")
                return points
            if attempt or status not in {None, 408, 500, 502, 503, 504}:
                if status not in (None, 200):
                    raise HTTPError(target, status, "SGS 1178 unavailable", {}, None)
                if status is None:
                    raise ConnectionError("SGS 1178 network error")
                raise ValueError("Empty SGS 1178 response")
            time.sleep(1)

    # The BCB latest-N route accepts at most 20 observations. A 35-day
    # append normally needs a dated range, even for the first request.
    recent_url = base + "/ultimos/20?formato=json"
    if (hi - lo).days < 20:
        try:
            recent = request(recent_url, inception, hi)
            if recent[0][0] <= str(lo) and recent[-1][0] == str(hi):
                return recent
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def interval(first, last):
        url = base + f"?formato=json&dataInicial={first:%d/%m/%Y}&dataFinal={last:%d/%m/%Y}"
        block = request(url, first, last, dated=True)
        if (date.fromisoformat(block[0][0]) - first > timedelta(days=14) or
                last - date.fromisoformat(block[-1][0]) > timedelta(days=14)):
            raise ValueError("Incomplete SGS 1178 interval")
        return block

    # Stop at the first missing range. Only a cold backfill may start with
    # a shorter verified suffix. Never freeze a short recovery as an interior
    # gap when appending to existing history.
    points = []
    while hi >= lo:
        a = max(lo, date(hi.year - 9, 1, 1))
        try:
            block = interval(a, hi)
        except (OSError, ValueError, KeyError, TypeError):
            if start > str(inception) or warnings is None:
                raise
            if not points:
                try:
                    points = interval(max(a, hi - timedelta(days=45)), hi)
                except (OSError, ValueError, KeyError, TypeError):
                    points = request(recent_url, inception, hi)
                    if hi - date.fromisoformat(points[-1][0]) > timedelta(days=14):
                        raise ValueError("Stale SGS 1178 recovery")
            warnings.append("sgs1178_history_incomplete_before_" + min(d for d, _ in points))
            break
        points.extend(block)
        hi = a - timedelta(days=1)
    return sorted(points)


def closes(spec, start, end, *, warnings=None):
    """Yield levels convert from percentage points to basis points exactly once."""
    rows = {}
    if spec["symbol"] == "BR.overnight_fix":
        observations = _selic(start, end, warnings)
    elif spec["symbol"] == "EU.overnight_fix":
        observations = _estr(end, warnings)
    else:
        observations = _points(spec["symbol"], start, end)
    for d, v in observations:
        d = str(d)
        date.fromisoformat(d)
        if not start <= d <= end:
            continue
        value = float(v) * (100 if spec["unit"] == "bp" else 1)
        if not math.isfinite(value) or (d in rows and rows[d] != value):
            raise ValueError("Invalid Countries observation")
        rows[d] = value
    return [[d, None, None, None, v] for d, v in sorted(rows.items())]
