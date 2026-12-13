"""Reuse the Countries map and parsers. Restrict reads to approved daily market rows."""
from __future__ import annotations

import copy
from datetime import date
from functools import lru_cache
import importlib
import json
import math
import re

from hybrid import transport

# SWEA Series for the API, group 7, Swedish government bonds.
# https://www.riksbank.se/en-gb/statistics/interest-rates-and-exchange-rates/retrieving-interest-rates-and-exchange-rates-via-api/series-for-the-api/
SWEA = "https://api.riksbank.se/swea/v1/Observations/"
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
    if info.get("error") or info.get("http") != 200 or not body:
        raise ValueError("No response from Countries provider")
    return body


def _points(symbol, start, end):
    if re.fullmatch(r"SEGVB(?:2|5|10)YC", symbol):
        body = transport.get_bytes(SWEA + symbol + "/" + start + "/" + end, timeout=25)
        return [(r["date"], float(r["value"])) for r in json.loads(body) if r.get("value") is not None]

    from countries import fetch_all
    row = copy.deepcopy(mapping()[symbol])
    parser = importlib.import_module(row["module"])
    if symbol == "BR.overnight_fix":
        # SGS limits daily requests to ten years. The Countries dashboard
        # uses just the 20 latest observations of this same annualised series.
        lo, hi = date.fromisoformat(start), date.fromisoformat(end)
        points = []
        for year in range(max(1986, lo.year), hi.year + 1, 10):
            a, b = max(lo, date(year, 1, 1)), min(hi, date(year + 9, 12, 31))
            url = (row["url"].split("/ultimos/")[0] + "?formato=json"
                   + f"&dataInicial={a:%d/%m/%Y}&dataFinal={b:%d/%m/%Y}")
            points.extend(parser.parse(_body(fetch_all.spec(row, url)), row))
        return points
    body = _body(fetch_all.spec(row))
    if row["discover"]:
        dest = parser.discover(body, row)
        if dest != row["params"].get("detail") and not re.fullmatch(
            r"https://www\.niftyindices\.com/Daily_Snapshot/ind_close_all_\d{8}\.csv", dest
        ):
            raise ValueError("Unrecognised market report")
        body = _body(fetch_all.spec(row, dest))
    return parser.parse(body, row)


def closes(spec, start, end):
    """Yield levels convert from percentage points to basis points exactly once."""
    rows = {}
    for d, v in _points(spec["symbol"], start, end):
        d = str(d)
        date.fromisoformat(d)
        if not start <= d <= end:
            continue
        value = float(v) * (100 if spec["unit"] == "bp" else 1)
        if not math.isfinite(value) or (d in rows and rows[d] != value):
            raise ValueError("Invalid Countries observation")
        rows[d] = value
    return [[d, None, None, None, v] for d, v in sorted(rows.items())]
