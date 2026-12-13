"""Published government benchmarks. Never infer a tenor from a maturity date."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from io import StringIO
import json
import math
import re
import time

import requests
import xlrd

from .feed_tapes import NoPrints


_GAPS = {
    "BR": ((2, 5, 10), "ANBIMA lists yields by issue, without a verified daily nominal benchmark tenor."),
    "MX": ((5, 10, 30), "Banxico CF300 lists on-the-run M-bond prices and coupons without benchmark yields."),
    "ZA": ((2, 5, 10, 30), "SARB quotes individual issues. Current ZARGB republished yields are interpolated."),
    "IN": ((2, 5, 10, 30), "RBI quotes specific issues. CCIL daily tenor data were blocked (HTTP 403)."),
}
BLOCKED = {f"{country}{year}Y": reason
           for country, (years, reason) in _GAPS.items() for year in years}

HOST = "https://www.tpex.org.tw"
PAGE = HOST + "/en-us/bond/info/statistics-gb/day/ebts.html"
REPORT = "BDdys100"
TERMS = {f"TW{years}Y": years for years in (2, 5, 10, 30)}
REFRESH_DAYS = 35


def route(key):
    if key not in TERMS:
        return None
    term = TERMS[key]
    return dict(feed="em_benchmarks", source="Taipei Exchange (TPEx)", source_url=PAGE,
                symbol=f"{REPORT}:{term}Y", calendar="TWD", bar_type="close",
                source_note=f"EBTS → Daily Benchmarks Yield ({REPORT}), Year {term}. "
                            "Average Yield (%) on dates with actual transactions. "
                            "Initial collection covers up to 183 days, then appends.",
                convention="EBTS volume-weighted benchmark yield, including matched trades. "
                           "No carry on inactive days. Percent converted to bp.",
                licence="TPEx market information. Review terms before redistribution.")


def _get(url):
    # The public report directory and its static Excel files need no login,
    # session establishment or browser-specific headers.
    for attempt in range(3):
        try:
            response = requests.get(url, timeout=(5, 14), allow_redirects=False)
            response.raise_for_status()
            if response.status_code != 200 or not 0 < len(response.content) < 1_500_000:
                raise ValueError("Unexpected TPEx response")
            return response.content
        except requests.RequestException as exc:
            if attempt == 2 or (exc.response is not None and exc.response.status_code < 500):
                raise
            time.sleep(2 ** attempt)


def _files(month):
    # Use the public monthly directory as the calendar of available files.
    # Bind the path to the requested date and report, never follow a response URL.
    url = HOST + "/www/en-us/bond/govDaily?date=" + month.strftime("%Y/%m/%d").replace("/", "%2F")
    packet = json.loads(_get(url + "&fileCode=" + REPORT + "&response=json"))
    if packet.get("stat") != "ok" or not packet["date"].startswith(month.strftime("%Y%m")):
        raise ValueError("Wrong TPEx reporting month")
    table, = packet["tables"]
    if table["fields"][:2] != ["Date", "Daily Benchmarks Yield Download (XLS)"]:
        raise ValueError("Wrong TPEx report")
    result = {}
    for label, path, *_ in table["data"]:
        day = date.fromisoformat(label.replace("/", "-"))
        expected = f"/storage/bond_zone/tradeinfo/govbond/{day:%Y/%Y%m}/{REPORT}.{day:%Y%m%d}-E.xls"
        if day.replace(day=1) != month or day in result or path != expected:
            raise ValueError("Inconsistent TPEx listing")
        result[day] = HOST + expected
    return result


def _parse(raw, day):
    with xlrd.open_workbook(file_contents=raw, logfile=StringIO()) as book:
        sheet = book.sheet_by_name(REPORT)
        if (sheet.cell_value(1, 0).strip() != f"日期 Date：{day:%Y/%m/%d}" or
                sheet.row_values(3)[:3] != ["Year", "Bond", "Average Yield(%)"] or
                sheet.row_values(3)[8:10] != ["Trading Value (NTD$)", "Last Trading Date"]):
            raise ValueError("TPEx report identity or units changed")
        result, seen = {}, set()
        for n in range(4, 9):
            row = sheet.row_values(n)
            term, bond, percent = row[:3]
            amount, last = row[8:10]
            if (term not in (2, 5, 10, 20, 30) or term in seen or
                    not isinstance(amount, (int, float)) or not math.isfinite(amount) or amount < 0):
                raise ValueError("Invalid TPEx tenor or volume")
            seen.add(term)
            # The report repeats earlier trades even on zero-volume days.
            # Column 6 is a separate noon reference, also potentially stale.
            if not amount:
                continue
            if (not re.fullmatch(r"A\d{5}R?", bond) or last != day.strftime("%Y/%m/%d")
                    or not isinstance(percent, (int, float)) or not math.isfinite(percent)):
                raise ValueError("Invalid TPEx transaction")
            result[int(term)] = percent * 100
        return result


def _panel(first, last):
    files, month = {}, first.replace(day=1)
    while month <= last:
        files.update(_files(month))
        month = (month + timedelta(days=32)).replace(day=1)
    dates = sorted(day for day in files if first <= day <= last)
    if not dates or dates[-1] != last:
        raise ValueError("Latest TPEx report missing")

    def read(day):
        try:
            raw = _get(files[day])
        except requests.RequestException as exc:
            # A transient failure of a single older file must not hide a
            # verified current window. Keep the gap in the private receipt.
            if day > last - timedelta(days=REFRESH_DAYS) or (
                    exc.response is not None and exc.response.status_code < 500):
                raise
            return None
        return _parse(raw, day)

    # One workbook per reporting day contains all maturities. Acquisition,
    # schema and identity errors must not become an apparent no-print day.
    # Check recent dates first. Bound queued downloads if the site goes down.
    panel = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        newest = dates[::-1]
        for offset in range(0, len(newest), 8):
            batch = newest[offset:offset + 8]
            panel.update(zip(batch, pool.map(read, batch), strict=True))
    return panel


def fetch(ctx, spec, start, end):
    key = spec["id"]
    if key not in TERMS or spec["symbol"] != route(key)["symbol"] or spec["unit"] != "bp":
        raise ValueError("Unknown government benchmark")
    last = date.fromisoformat(end)
    # Bound a cold load instead of making thousands of single-file requests.
    # The normal append revisits 35 days even for an infrequently traded bond.
    days = 183 if ctx.full or start == "1800-01-01" else REFRESH_DAYS
    first = last - timedelta(days=days - 1)
    panel = ctx.once(("tpex-benchmarks", first, last), lambda: _panel(first, last))
    term = TERMS[key]
    gaps = [day for day, values in panel.items() if values is None]
    rows = [[day.isoformat(), None, None, None, values[term]]
            for day, values in sorted(panel.items())
            if values is not None and term in values and start <= day.isoformat() <= end]
    if not rows:
        if gaps:
            raise ValueError("Incomplete TPEx archive")
        raise NoPrints()
    warnings = [f"tpex_missing_archive_reports_{len(gaps)}_first_{min(gaps)}"] if gaps else []
    return dict(primary=rows, prefix=[], secondary=[], rolls=[], warnings=warnings)
