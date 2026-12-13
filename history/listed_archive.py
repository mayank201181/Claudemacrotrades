"""Unadjusted local cash-index history. Never use an ETF, futures or a rebased chart."""
from datetime import date, datetime
from html import unescape
import json
import re
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from .sources import _raw

# Public dataset linked by Hang Seng Indexes' HSTECH page. Its price
# index is 02083.00. Gross and net return variants have different codes.
HSI = ("https://www.hsi.com.hk/api/wsit-hsi-ddoc-ea-public-website-proxy/v1/product-data/pub/"
       "indexes/metadata/v2?data=valueHistoryPub&language=en-hk&indexCodes=02083.00")
PSE = "https://frames.pse.com.ph/compositeSector"
NAVER = "https://finance.naver.com/sise/sise_index.naver?code=KPI200"
ARCHIVES = {
    "HSTECH": ("Hang Seng Indexes", "02083.00", HSI, "Hang Seng TECH Index · 02083.00, daily price-index close."),
    "KOSPI200": ("Naver Finance", "KPI200", NAVER, "KPI200 · 코스피200 daily cash index."),
    "PSEI": ("Philippine Stock Exchange", "PSEI", PSE, "Select PSEi INDEX on the PSE composite chart."),
}


def provenance(key):
    if key not in ARCHIVES:
        return {}
    publisher, ticker, link, note = ARCHIVES[key]
    return dict(prefix=publisher, prefix_url=link, prefix_note=note,
                second=publisher, second_symbol=ticker, second_feed="listed_archive",
                accuracy_reference=True,  # Same-cut cash closes, scored only on the native side.
                second_source_url=link, second_source_note=note,
                licence=f"Yahoo Finance and {publisher}. Private reference, review terms before redistribution.")


def _add(rows, day, values):
    row = _raw(day.isoformat(), values)
    if not row or day in rows:
        raise ValueError("Bad or duplicate cash-index session")
    rows[day] = row


def _hstech(get, lo, hi):
    payload = json.loads(get(HSI))
    (series,) = payload["data"]
    if (payload["code"], series["indexCode"], series["indexName"]) != (
            "0", "02083.00", "Hang Seng TECH Index"):
        raise ValueError("Wrong Hang Seng price index")
    rows = {}
    for entry in series["valueHistory"]:
        day = date.fromisoformat(entry["date"])
        if max(lo, date(2020, 7, 27)) <= day <= hi:
            _add(rows, day, [None, None, None, float(entry["close"])])
    return sorted(rows.values())


def _naver(get, lo, hi):
    # KPI200 origin 2006-01-03. Each request must stay below Naver's
    # 3,000-record limit. Require the exact code and Korean cash-index name.
    rows = {}
    first = max(lo, date(2006, 1, 1))
    while first <= hi:
        last = min(date(first.year + 8, 12, 31), hi)
        url = ("https://fchart.stock.naver.com/sise.nhn?symbol=KPI200&timeframe=day"
               f"&startTime={first:%Y%m%d}&endTime={last:%Y%m%d}&requestType=1")
        chart = ElementTree.fromstring(get(url).decode("euc-kr")).find("chartdata")
        if (chart is None or chart.get("symbol") != "KPI200" or chart.get("name") != "코스피200"
                or chart.get("timeframe") != "day" or chart.get("count") != str(len(chart))
                or not 0 < len(chart) < 3000):
            raise ValueError("Wrong or truncated KOSPI 200 archive")
        for child in chart:
            stamp, o, h, l, c, _volume = child.attrib["data"].split("|")
            day = datetime.strptime(stamp, "%Y%m%d").date()
            if not first <= day <= last:
                raise ValueError("Wrong KOSPI 200 window")
            _add(rows, day, [float(v) for v in (o, h, l, c)])
        first = date(last.year + 1, 1, 1)
    return sorted(rows.values())


def _pse(get, lo, hi):
    html = get(PSE).decode("utf-8")

    def field(name):
        found = re.findall(rf'id="PSEI-value-{name}"[^>]*value="([^"]+)"', html)
        if len(found) != 1:
            raise ValueError("Missing or duplicate PSEi chart")
        (value,) = json.loads(unescape(found[0]))
        return value

    info = field("keys")
    if (info["name"], info["full_name"], info["type"], info["exchange"]) != (
            "PSEI", "PSEi INDEX", "index", "PSE"):
        raise ValueError("Wrong PSE index")
    rows = {}
    for entry in field("values"):
        day = datetime.fromtimestamp(entry["time"], ZoneInfo("Asia/Manila")).date()
        if lo <= day <= hi:
            _add(rows, day, [entry[k] for k in ("open", "high", "low", "close")])
    return sorted(rows.values())


def fetch(get, key, lo, hi):
    return {"HSTECH": _hstech, "KOSPI200": _naver, "PSEI": _pse}[key](get, lo, hi)
