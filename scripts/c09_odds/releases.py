"""Public US release clocks for C09. Keep the reference month separate from the issue date."""
from __future__ import annotations

import csv
import io
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import pandas as pd
from pypdf import PdfReader

DAY = timedelta(days=1)
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
ALFRED = "https://alfred.stlouisfed.org/"
G17 = "https://www.federalreserve.gov/releases/g17/"
OECD = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,"
EIA = "https://www.eia.gov/petroleum/supply/weekly/archive/"
ISM = "https://raw.githubusercontent.com/RealMaxPower/bellwether/HEAD/data/pmi-subindices-wayback.json"


def number(x):
    value = float(x)
    if not math.isfinite(value):
        raise ValueError("Invalid observation")
    return value


def graph(raw, columns):
    """Require the requested series and vintage stamps, including on batched requests."""
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    if next(reader, None) != ["observation_date", *columns]:
        raise ValueError("Unexpected FRED columns")
    data = {col: {} for col in columns}
    for row in reader:
        d = date.fromisoformat(row[0])
        for key, x in zip(columns, row[1:], strict=True):
            if x not in ("", "."):
                data[key][d] = number(x)
    return data


def fred(get, symbol, start, day):
    raw = get(f"{FRED}{symbol}&cosd={start}&coed={day}")
    return {d: x for d, x in graph(raw, [symbol])[symbol].items() if d <= day}


def monthly(get, symbol, lag, day):
    values = fred(get, symbol, "1970-01-01" if symbol.startswith("NOC") else "2024-01-01", day)
    return {pd.Period(d, "M"): (pd.Period(d, "M").end_time.date() + lag * DAY, x)
            for d, x in values.items()}


def release_dates(get, rid, first, day):
    raw = get(f"{ALFRED}release/downloaddates?ff=txt&rid={rid}")
    dates = re.findall(rb"(?m)^\d{4}-\d\d-\d\d\r?$", raw)
    if not dates:
        raise ValueError("Missing ALFRED calendar")
    return sorted({t for x in dates if first <= (t := date.fromisoformat(x.decode().strip())) <= day})


def vintages(get, codes, stamps, start):
    """C08 batches of fully stamped ALFRED columns. Never assign a revision to a missing issue."""
    for offset in range(0, len(stamps), 6):
        pairs = [(code, d) for d in stamps[offset:offset+6] for code in codes]
        ids = ",".join(code for code, _ in pairs)
        dates = ",".join(str(d) for _, d in pairs)
        starts = ",".join(str(start if start else d - 25 * DAY) for _, d in pairs)
        raw = get(f"{ALFRED}graph/alfredgraph.csv?id={ids}&vintage_date={dates}&cosd={starts}")
        columns = [f"{code}_{d:%Y%m%d}" for code, d in pairs]
        data = graph(raw, columns)
        for (code, d), key in zip(pairs, columns):
            yield code, d, data[key]


def first_months(get, code, rid, start, day):
    """PERMIT YoY uses a same-issue base. PAYEMS supplies only the Sahm publication clock."""
    dates = release_dates(get, rid, start.start_time.date(), day)
    first = {}
    for _, issue, panel in vintages(get, [code], dates, (start - 12).start_time.date()):
        for d, x in panel.items():
            m = pd.Period(d, "M")
            age = pd.Period(issue, "M").ordinal - m.ordinal
            base = panel.get(d.replace(year=d.year-1))
            if m >= start and 1 <= age <= 4 and base and m not in first:
                first[m] = issue, 100 * (x / base - 1)
    return first


def sahm(get, start, day):
    reports = first_months(get, "PAYEMS", 50, start, day)
    data = fred(get, "SAHMREALTIME", start.start_time.date(), day)
    return {m: (issue, data[m.start_time.date()]) for m, (issue, _) in reports.items()
            if m.start_time.date() in data}


def claims(get, start, day):
    dates = release_dates(get, 180, start.start_time.date(), day)
    result = {"claims": {}, "continuing": {}}
    for code, issue, panel in vintages(get, ("ICSA", "CCSA"), dates, None):
        # Initial claims use the preceding Saturday, continuing claims one Saturday earlier.
        week = issue - ((issue.weekday() - 5) % 7 + (7 if code == "CCSA" else 0)) * DAY
        if week in panel:
            result["claims" if code == "ICSA" else "continuing"].setdefault(week, (issue, panel[week]))
    return result


def production(get, day):
    raw = get(G17 + "Current/ipdisk/revh_sa.txt").decode()
    calendar = get(G17 + "release_dates.htm").decode()
    by_month = {}
    for d in set(re.findall(r"\d{1,2}-[A-Za-z]+-\d{4}", calendar)):
        issue = datetime.strptime(d, "%d-%B-%Y").date()
        if issue <= day:
            by_month.setdefault(pd.Period(issue, "M") - 1, []).append(issue)
    stamps = {m: days[0] for m, days in by_month.items() if len(days) == 1}
    # G.17 labelled the two shutdown catch-ups explicitly.
    for ref, issue in (("2025-09", "2025-12-03"), ("2025-10", "2025-12-23"), ("2025-11", "2025-12-23")):
        stamps[pd.Period(ref, "M")] = date.fromisoformat(issue)
    init, prev = {}, {}
    for line in raw.splitlines():
        tag = line[:25].strip().strip('"').lower()
        if tag not in ("init.b50001.s", "rev1.b50001.s"):
            continue
        for i in range(12):
            x = line[29 + i*10:39 + i*10].strip()
            if x.lower() not in ("na", ""):
                m = pd.Period(year=int(line[25:29]), month=i+1, freq="M")
                (init if tag.startswith("init") else prev)[m] = number(x)
    changes = {m: x / prev[m-1] for m, x in init.items() if prev.get(m-1)}
    return {m: (stamps[m], 100 * (math.prod(changes[m-i] for i in reversed(range(12))) - 1))
            for m in stamps if all(m-i in changes for i in range(12)) and stamps[m] <= day}


def oecd(get, cli):
    path = ("DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/USA.M.LI_AA.IX._T.?format=csvfile&startPeriod=2025-01"
            if cli else "DSD_STES@DF_CLI,4.1/USA.M.BCICP......?format=csvfile&startPeriod=2024-01")
    result = {}
    for r in csv.DictReader(io.StringIO(get(OECD + path).decode("utf-8-sig"))):
        if r["REF_AREA"] != "USA" or r["FREQ"] != "M" or r["UNIT_MEASURE"] != "IX" or not r["OBS_VALUE"]:
            continue
        m = pd.Period(r["TIME_PERIOD"], "M")
        if cli and r["MEASURE"] == "LI_AA":
            edition = pd.Period(datetime.strptime(r["EDITION"], "%Y%m"), "M")
            available = (edition + 1).start_time.date()
        elif (not cli and r["MEASURE"] == "BCICP" and r["ADJUSTMENT"] == "AA"
              and r["TRANSFORMATION"] == "IX" and r["METHODOLOGY"] == "H"):
            available = (m + 4).start_time.date()
        else:
            continue
        if m not in result or available < result[m][0]:
            result[m] = available, number(r["OBS_VALUE"])
    return result


def subindices(get):
    obj = json.loads(get(ISM))
    if obj["provenance"] != "wayback-archive":
        raise ValueError("Unverified ISM history")
    # The original archive omits prices paid. Only an explicit series of
    # report captures could extend it. Never use headline PMI in its place.
    fields = {"EMPLOYMENT_HISTORY_USA": "employment", "ORDERS_HISTORY_USA": "newOrders",
              "PMI": "composite", "ISM_PRICES_USA": "pricesPaid"}
    result = {k: {} for k in fields}
    for row in obj["observations"]:
        m = pd.Period(row["date"], "M")
        capture = re.search(r"/web/(\d{8})", row["sourceUrl"])
        if capture:
            stamp = max(m.end_time.date() + 8 * DAY, date.fromisoformat(capture[1]) + DAY)
            for name, field in fields.items():
                if row.get(field) is not None:
                    result[name][m] = stamp, number(row[field])
    return result


def energy_report(raw, day):
    """First column after Products Supplied in EIA WPSR table 1, never the revised week."""
    text = PdfReader(io.BytesIO(raw)).pages[0].extract_text()
    title = re.search(r"Balance Sheet, Week Ending (\d+/\d+/\d{4})", text)
    section = text.partition("Products Supplied")[2]
    line = re.search(r"(?m)^\s*\(\d+\)\s*Total\d*[ .]+([\d,]+)\s+(?:R\s+)?[\d,]+", section)
    if not (title and line):
        raise ValueError("Unrecognised EIA issue")
    week = datetime.strptime(title[1], "%m/%d/%Y").date()
    if week.weekday() != 4 or not 3 <= (day - week).days <= 12:
        raise ValueError("Invalid EIA reference week")
    return week, (day, int(line[1].replace(",", "")))


def energy(get, start, day):
    raw = get(EIA).decode()
    stamps = sorted({datetime.strptime(t, "%Y_%m_%d").date()
                     for t in re.findall(r"/archive/\d{4}/(\d{4}_\d\d_\d\d)/wpsr_", raw)})

    def issue(d):
        suffix = "download/overview.pdf" if d >= date(2026, 10, 21) else "pdf/table1.pdf"
        url = EIA + f"{d:%Y}/{d:%Y_%m_%d}/" + suffix
        return energy_report(get(url), d)

    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(pool.map(issue, (d for d in stamps if start.start_time.date() <= d <= day)))
