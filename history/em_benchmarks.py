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
# Fetches use the public directory and the published workbook only. Leave
# headroom for occasional slow static-file responses, but bound a cold scan.
ARCHIVE_SECONDS = 600
ARCHIVE_FIRST = date(2006, 1, 1)
FULL_SECONDS = 2700


def route(key):
    if key not in TERMS:
        return None
    term = TERMS[key]
    return dict(feed="em_benchmarks", source="Taipei Exchange (TPEx)", source_url=PAGE,
                symbol=f"{REPORT}:{term}Y", calendar="TWD", bar_type="close",
                source_note=f"EBTS → Daily Benchmarks Yield ({REPORT}), Year {term}. "
                            "Average Yield (%) on dates with actual transactions. "
                            "Full runs extend the archive in stages. Sparse traded dates only.",
                convention="EBTS volume-weighted benchmark yield, including matched trades. "
                           "No carry on inactive days. Percent converted to bp.",
                licence="TPEx market information. Review terms before redistribution.")


def _get(url):
    # The public report directory and its static Excel files need no login,
    # session establishment or browser-specific headers.
    for attempt in range(3):
        try:
            response = requests.get(url, timeout=(12, 35), allow_redirects=False,
                                    headers={"User-Agent": "MacroDesk-History/1.0 (public EBTS reports)"})
            response.raise_for_status()
            if response.status_code != 200 or not 0 < len(response.content) < 1_500_000:
                raise ValueError("Unexpected TPEx response")
            return response.content
        except requests.RequestException as exc:
            if attempt == 2 or not _transient(exc):
                raise
            time.sleep(2 ** (attempt + 1))


def _transient(exc):
    if exc.response is not None:
        # Cloudflare 52x codes are origin-side outages in front of TPEx (525 =
        # origin TLS handshake failed), not an access decision. An old month
        # ends the scan at a logged boundary; a 401/403 still fails closed.
        return exc.response.status_code in {408, 500, 502, 503, 504, 520, 521, 522, 523, 524, 525, 527, 529}
    return isinstance(exc, (requests.Timeout, requests.ConnectionError))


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
        # Some historical files use spaces around date separators. Match
        # only the published layouts, never a position alone or the noon fix.
        def stamp(text):
            return re.sub(r" */ *", "/", str(text).strip())

        header = sheet.row_values(3)
        legacy = header[:3] == ["Year", "Securities", "Average Yield(%)"]
        trade = 6 if legacy and len(header) == 8 else 8
        columns = ["Amount", "Last Trade Date"] if legacy else ["Trading Value (NTD$)", "Last Trading Date"]
        if (stamp(sheet.cell_value(1, 0)) != f"日期 Date：{day:%Y/%m/%d}" or
                (not legacy and header[:3] != ["Year", "Bond", "Average Yield(%)"]) or
                header[trade:trade+2] != columns):
            raise ValueError("TPEx report identity or units changed")
        result, seen = {}, set()
        for n in range(4, 9):
            row = sheet.row_values(n)
            # Early reports predate the 30Y row and end with a footnote.
            if (legacy and day.year <= 2011 and n == 8 and seen == {2, 5, 10, 20}
                    and isinstance(row[0], str) and row[0].strip() and not any(row[1:])):
                break
            term, bond, percent = row[:3]
            amount, last = row[trade:trade+2]
            if (term not in (2, 5, 10, 20, 30) or term in seen or
                    not isinstance(amount, (int, float)) or not math.isfinite(amount) or amount < 0):
                raise ValueError("Invalid TPEx tenor or volume")
            seen.add(term)
            # The report repeats earlier trades even on zero-volume days.
            # Column 6 is a separate noon reference, also potentially stale.
            if not amount:
                continue
            if (not re.fullmatch(r"A\d{5}R?", bond) or stamp(last) != day.strftime("%Y/%m/%d")
                    or not isinstance(percent, (int, float)) or not math.isfinite(percent)):
                raise ValueError("Invalid TPEx transaction")
            result[int(term)] = percent * 100
        return result


def covered(previous):
    """Only skip an interval already covered by every validated TPEx tenor."""
    rows = [previous.get(key) for key in TERMS]
    for key, meta in zip(TERMS, rows, strict=True):
        if (not meta or not meta["rows"] or meta["status"] != "ok"
                or meta["source"] != route(key)["source"] or meta["symbol"] != route(key)["symbol"]
                or meta["unit"] != "bp"):
            return None
    left = date.fromisoformat(max(m["first"] for m in rows))
    right = date.fromisoformat(min(m["last"] for m in rows))
    return (left, right) if left < right else None


def _panel(first, last, *, resume=None):
    """Read newest months first and retain only a contiguous, validated suffix.

    A single old timeout used to fail all tenors if it was the directory,
    or risk freezing a hole if it was a workbook. Mark the boundary privately
    so a later full scan can extend left. Access refusals and schema changes
    are not missing trades. They always fail the panel.
    """
    deadline = time.monotonic() + (FULL_SECONDS if first == ARCHIVE_FIRST else ARCHIVE_SECONDS)
    required = last - timedelta(days=REFRESH_DAYS - 1)
    panel = {}

    def optional(day, exc):
        if day >= required or not _transient(exc):
            raise exc
        panel[day] = None

    def read(day):
        return _parse(_get(files[day]), day)

    # Small bounded batches coalesce the tenors and avoid hammering one host.
    with ThreadPoolExecutor(max_workers=2) as pool:
        through = last
        while through >= first:
            # Redownload the current window and each tenor's last trade
            # before skipping any interior month already covered in full.
            if resume and resume[0] <= through < min(required, resume[1]):
                through = resume[0] - timedelta(days=1)
                continue
            month = through.replace(day=1)
            if through < required and time.monotonic() >= deadline:
                panel[through] = None
                break
            try:
                files = _files(month)
            except requests.RequestException as exc:
                optional(through, exc)
                break
            if through == last and last not in files:
                raise ValueError("Latest TPEx report missing")
            newest = sorted((d for d in files if max(first, month) <= d <= through), reverse=True)
            for offset in range(0, len(newest), 2):
                batch = newest[offset:offset + 2]
                if batch[0] < required and time.monotonic() >= deadline:
                    panel[batch[0]] = None
                    return panel
                futures = {day: pool.submit(read, day) for day in batch}
                stopped = False
                for day, future in futures.items():
                    try:
                        values = future.result()
                    except requests.RequestException as exc:
                        optional(day, exc)
                        stopped = True
                        continue
                    # Consume the whole pair so an old timeout cannot mask
                    # a simultaneous denial or workbook identity error.
                    if not stopped:
                        panel[day] = values
                if stopped:
                    return panel
            through = month - timedelta(days=1)
    return panel


def fetch(ctx, spec, start, end):
    key = spec["id"]
    if key not in TERMS or spec["symbol"] != route(key)["symbol"] or spec["unit"] != "bp":
        raise ValueError("Unknown government benchmark")
    last = date.fromisoformat(end)
    if ctx.full and "tpex_covered" in spec:
        resume = spec["tpex_covered"]
        panel = ctx.once(("tpex-archive", last, resume), lambda: _panel(ARCHIVE_FIRST, last, resume=resume))
    else:
        # Bound one-off probes and first observations in append mode.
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
    warnings = [f"tpex_archive_stopped_at_{max(gaps)}"] if gaps else []
    return dict(primary=rows, prefix=[], secondary=[], rolls=[], warnings=warnings)
