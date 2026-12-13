"""HKD government benchmark closes, in the desk's legacy basis-point units."""
from datetime import date
from io import StringIO
from math import isfinite

import xlrd

from hybrid import transport


HKGB = "https://www.hkgb.gov.hk/en/statistics/closing.html"
DOCUMENTS = "https://www.hkgb.gov.hk/en/others/documents/"
LEGACY = DOCUMENTS + "T090403.xls"
ARCHIVE = ("https://www.hkma.gov.hk/media/eng/doc/market-data-and-statistics/"
           "monthly-statistical-bulletin/T10040301.xls")
DAILY = DOCUMENTS + "HKD_DailyClosingReferencePricings_IBPandGSBP.xls"

# The issuer designates the new benchmark separately for each tenor. See
# https://www.hkgb.gov.hk/en/statistics/statistic.html and HKMA table 9.4.3.
# Last published GBP benchmark, first IBP/GSBP benchmark (all HKD).
HANDOVER = {"HK5Y": ("2024-12-03", "2024-12-04"), "HK10Y": ("2025-01-14", "2025-01-15")}
BLOCKED = {
    "AU30Y": "RBA F2 publishes nominal 2Y, 3Y, 5Y and 10Y only. No verified official daily 30Y benchmark.",
    "NO2Y": "Norges Bank GBON publishes 3Y, 5Y, 7Y and 10Y. No 2Y generic government bond yield.",
    **dict.fromkeys(("NZ2Y", "NZ5Y", "NZ10Y"), "RBNZ B2 daily closing workbook denied anonymous access (HTTP 403)."),
}


def route(key):
    if key not in HANDOVER:
        return None
    tenor = key[2:-1] + "-year"
    note = (f"HKSAR Government owns the HKGB Closing Reference Pricings. HKD {tenor} benchmark, "
            "16:00 Hong Kong. In the HKD workbook select Benchmark issues, "
            f"{tenor}, Yield. HKMA daily tables 9.4.3 then 10.4.3.1 from {HANDOVER[key][1]} "
            "follow the government's designated benchmark.")
    return dict(feed="asia_benchmarks", source="HKGB Closing Reference Pricings",
                symbol=f"HKGB HKD {tenor}", source_url=HKGB, source_note=note,
                calendar="HKD", bar_type="close", unit="bp",
                convention="HKD government benchmark closing yield at 16:00 Hong Kong",
                licence="HKSAR Government owns the HKGB Closing Reference Pricings. "
                        "Retain attribution and review LSEG and Bloomberg terms before wider use.")


def _layout(book, url):
    """Check the specific benchmark, currency, closing section, tenor and units."""
    if url == DAILY:
        sheet = book.sheet_by_name("Daily GB Closings - Benchmark")
        if not (sheet.cell_value(0, 0).startswith("Daily HKD Institutional Government Bond Closing")
                and sheet.cell_value(2, 0) == "Benchmark issues"
                and sheet.cell_value(4, 0) == "Tenor" and sheet.cell_value(9, 0) == "Date"):
            raise ValueError("Unexpected HKGB daily benchmark sheet")
        columns = {}
        for key in HANDOVER:
            col = sheet.row_values(4).index(key[2:-1] + "-year") + 1
            if sheet.cell_value(8, col) != "Yield" or sheet.cell_value(9, col) != "(%)":
                raise ValueError("Expected a percentage yield in the HKGB benchmark pair")
            columns[key] = col
        return sheet, 0, columns

    if url == LEGACY:
        sheet = book.sheet_by_name("T9.4.3 (Benchmark yields)")
        if sheet.cell_value(10, 8) != "Closing Reference Rates" or "(percent per annum)" not in sheet.row_values(3):
            raise ValueError("Unexpected HKMA government benchmark sheet")
        day_col, first, header = 0, 8, 14
    else:
        sheet = book.sheet_by_name("T10.4.3.1 (Benchmark yields)")
        if not ("HKD-denominated bonds" in sheet.cell_value(4, 0)
                and "(percent per annum)" in sheet.row_values(4)
                and sheet.cell_value(11, 10) == "Closing Reference Pricings"):
            raise ValueError("Unexpected HKMA HKD benchmark sheet")
        day_col, first, header = 2, 10, 15
    labels = [str(v).rstrip("*") for v in sheet.row_values(header)]
    columns = {key: labels.index(key[2:-1] + "-year", first) for key in HANDOVER}
    return sheet, day_col, columns


def _panel(book, url):
    sheet, day_col, columns = _layout(book, url)
    values = {key: {} for key in columns}
    for i in range(sheet.nrows):
        if sheet.cell_type(i, day_col) != xlrd.XL_CELL_DATE:
            continue
        stamp = xlrd.xldate_as_datetime(sheet.cell_value(i, day_col), book.datemode).date().isoformat()
        for key, col in columns.items():
            value = sheet.cell_value(i, col)
            if value in ("", "-"):
                continue
            if sheet.cell_type(i, col) != xlrd.XL_CELL_NUMBER or not isfinite(value):
                raise ValueError("Invalid HKGB benchmark yield")
            # Table 9.4.3 repeats one month. Only identical repeats are legitimate.
            bp = value * 100
            if values[key].setdefault(stamp, bp) != bp:
                raise ValueError("Conflicting HKGB benchmark closes")
    return values


def _load(ctx, url):
    def read():
        raw = transport.get_bytes(url, timeout=60, headers={"User-Agent": "MacroDesk-History/1.0"})
        book = xlrd.open_workbook(file_contents=raw, on_demand=True, logfile=StringIO())
        try:
            return _panel(book, url)
        finally:
            book.release_resources()
    return ctx.once(("hkgb", url), read)


def fetch(ctx, spec, start, end):
    key = spec["id"]
    last_old, first_new = HANDOVER[key]
    values, warnings = {}, []
    if start <= last_old:
        old = _load(ctx, LEGACY)[key]
        if max(old) != last_old:
            raise ValueError("HKGB prior benchmark boundary changed")
        values.update(old)
    if end >= first_new:
        archive = _load(ctx, ARCHIVE)[key]
        if min(archive) != first_new:
            raise ValueError("HKGB successor benchmark boundary changed")
        values.update(archive)
        # The daily sheet covers the current month. Do not carry a close
        # over an unpublished gap at the turn of the month.
        last = max(archive)
        if end > last:
            current = _load(ctx, DAILY)[key]
            if not current or min(current) < first_new:
                raise ValueError("Missing HKGB daily closes")
            if (date.fromisoformat(min(current)) - date.fromisoformat(last)).days > 7:
                warnings.append("hkgb_monthly_archive_pending")
            for day, bp in current.items():
                if values.setdefault(day, bp) != bp:
                    raise ValueError("HKGB bulletin and daily sheet disagree")
    rows = [[day, None, None, None, value] for day, value in sorted(values.items()) if start <= day <= end]
    if not rows:
        raise ValueError("No HKGB closes in requested range")
    return dict(primary=rows, secondary=[], prefix=[], warnings=warnings, rolls=[])


def hk_reference(ctx, spec, start, end, primary):
    """Keep the ADB 10Y node in %, including when only its latest close is available."""
    from scripts.freshness import prior_close
    from .engine import compare

    ref = spec["hk_reference"]
    if (spec["id"] != "CRV_HK_GOV_10Y" or spec["unit"] != "%" or spec["source"] != "AsianBondsOnline"
            or ref["id"] != "HK10Y" or ref["unit"] != "bp" or spec["second"] != ref["source"]):
        raise ValueError("Unexpected HKGB comparison")
    batch = fetch(ctx, ref, start, end)
    other = [[day, None, None, None, bp / 100] for day, _, _, _, bp in batch["primary"]]
    warnings = list(batch["warnings"])
    if spec.get("prefix") != ref["source"] or warnings:
        return other, [], warnings

    # For a full extension of an existing ADB shard, the splice is at its
    # earliest stored observation, which may predate today's ADB snapshot.
    checks = {primary[0][0]: primary[0]}
    if spec.get("hk_boundary"):
        stamp, close = spec["hk_boundary"]
        if stamp < primary[0][0]:
            checks[stamp] = [stamp, None, None, None, close]
    by_day = {row[0]: row for row in other}
    verification = compare(spec, checks, by_day)
    if verification["overlap"] != len(checks):
        warnings.append("hkgb_boundary_no_overlap")
    elif verification["mismatches"]:
        warnings.append("hkgb_boundary_mismatch")
    elif prior_close(date.fromisoformat(min(checks)), "HKD", "daily").isoformat() not in by_day:
        warnings.append("hkgb_boundary_gap")
    # Keep the overlap in the audit. The engine admits only earlier dates
    # and never fills gaps inside the primary history with these rows.
    return other, [] if warnings else other, warnings
