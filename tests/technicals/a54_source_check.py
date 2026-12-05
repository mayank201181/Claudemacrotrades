"""Reproduce the HUF 5Y BIRS comparison on private source inputs. Output contains no rate levels.

PYTHONPATH=. python tests/technicals/a54_source_check.py --mnb BIRS.xls --dtcc-dir /private/cftc

Use DTCC CFTC cumulative RATES daily ZIPs covering Oct 11–Dec 4 2026. The first/last
execution dates compared are inside the archive window. Subsequent lifecycle reports
are applied through the last supplied ZIP. MNB source percent and SDR decimal coupons
are converted to bp independently. The MNB fixing need not equal a nearby execution.
"""

import argparse
import csv
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from io import TextIOWrapper
import json
from pathlib import Path
import re
import statistics
from zoneinfo import ZoneInfo
from zipfile import ZipFile

import pandas as pd

from technicals.swap_calendar import sessions


START = date(2026, 10, 13)
END = date(2026, 12, 3)
ZONE = ZoneInfo("Europe/Budapest")
UNDERLIERS = {"HUF-BUBOR", "HUF-BUBOR-Reuters"}


def fixings_and_spots(path):
    # Parse the source independently of the production parser, retaining both headers.
    table = pd.read_excel(path, sheet_name=str(START.year), header=None, engine="xlrd")
    tenor = table.columns[table.iloc[0].eq("5 years") & table.iloc[1].str.strip().eq("5 év")]
    if len(tenor) != 1:
        raise ValueError("Cannot identify English and Hungarian 5Y fixing column")
    fixes = {}
    for day, value in table.iloc[2:, [0, tenor[0]]].dropna().itertuples(index=False, name=None):
        stamp = pd.Timestamp(day).date()
        if stamp in fixes:
            raise ValueError("Duplicate MNB fixing date in comparison sheet")
        fixes[stamp] = Decimal(str(value)) * 100
    # BIRS article 3(7) specifies two Hungarian banking days. Use MNB VIBER's
    # open Saturdays and closed weekday holidays, including forward spot dates.
    dates = list(sessions(pd.Timestamp(START), pd.Timestamp(END) + pd.Timedelta(days=14)).date)
    spots = {day: settle for day, settle in zip(dates, dates[2:]) if day <= END}
    if {d for d in fixes if START <= d <= END} != set(spots):
        raise ValueError("MNB fixing dates disagree with its VIBER calendar in comparison period")
    return fixes, spots


def eligible_reports(directory):
    # Track all subsequent reports, including a correction that changes the UPI or
    # currency. Mislinked/cancelled trades and post-trade lifecycle chains are omitted.
    events = {}
    originals = set()
    required = {day.strftime("CFTC_CUMULATIVE_RATES_%Y_%m_%d.csv") for day in
                pd.date_range("2026-10-11", "2026-12-04")}
    observed = set()
    for path in sorted(directory.glob("*.zip")):
        with ZipFile(path) as archive:
            names = set(archive.namelist()) & required
            if not names:
                continue
            if len(names) != 1 or names & observed:
                raise ValueError("Duplicate or ambiguous CFTC cumulative RATES zip")
            observed.update(names)
            with archive.open(names.pop()) as stream:
                rows = csv.DictReader(TextIOWrapper(stream, encoding="utf-8-sig"))
                for row in rows:
                    action, event = row["Action type"], row["Event type"]
                    huf = row["UPI FISN"] == "NA/Swap Fxd Flt HUF" and row["UPI Underlier Name"] in UNDERLIERS
                    parent = row["Original Dissemination Identifier"]
                    if action == "NEWT" and event == "TRAD" and huf and not parent:
                        originals.add(int(row["Dissemination Identifier"]))
                    elif not parent:
                        continue
                    ident = int(row["Dissemination Identifier"])
                    entry = (int(parent) if parent else None, action, row if huf else None)
                    if ident in events and events[ident] != entry:
                        raise ValueError("Conflicting DTCC dissemination identifiers in archive")
                    events[ident] = entry

    if observed != required:
        raise ValueError("Incomplete set of 55 CFTC cumulative RATES archives")
    active = {}
    parents = {}
    excluded = set()
    for ident, (parent, action, row) in sorted(events.items()):
        if ident in originals:
            parents[ident] = ident
            active[ident] = row
        elif parent in parents:
            root = parents[ident] = parents[parent]
            if action == "CORR":
                # Corrected fields replace the original economic report; retain the root only once.
                active[root] = row
            else:
                # EROR/CANC suppress the report. Exclude amendments, novations,
                # terminations and other ambiguous post-trade events conservatively.
                excluded.add(root)
    return ((ident, row) for ident, row in active.items() if row is not None and ident not in excluded)


def nonzero(value):
    if not value:
        return False
    try:
        return Decimal(value.replace(",", "")) != 0
    except InvalidOperation:
        return True


def match(row, spots):
    if ({row["Notional currency-Leg 1"], row["Notional currency-Leg 2"]} != {"HUF"}
            or {row["Settlement currency-Leg 1"], row["Settlement currency-Leg 2"]} - {"", "HUF"}
            or "HUF" not in (row["Settlement currency-Leg 1"], row["Settlement currency-Leg 2"])):
        return None
    if row["Package indicator"].upper() != "FALSE" or row["Embedded Option type"] not in ("", "NONE"):
        return None
    if any(row[k].upper() not in ("", "FALSE") for k in
           ("Non-standardized term indicator", "Amendment indicator", "Post-priced swap indicator",
            "Prime brokerage transaction indicator", "Custom basket indicator")):
        return None
    if any(row[k] for k in ("Package transaction price", "Package transaction spread", "Option Type",
                            "Option Style", "First exercise date", "Other payment type")):
        return None
    if any(nonzero(row[k]) for k in ("Other payment amount", "Spread-Leg 1", "Spread-Leg 2",
                                     "Option Premium Amount", "Call amount", "Put amount", "Strike Price")):
        return None
    # Require matching non-capped scalar notionals. Exclude any explicit notional schedule.
    notional = row["Notional amount-Leg 1"].replace(",", "")
    if (not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", notional) or Decimal(notional) <= 0
            or row["Notional amount-Leg 1"] != row["Notional amount-Leg 2"]):
        return None
    if any(row[f"{column}-Leg {leg}"] for leg in (1, 2) for column in (
            "Notional amount in effect on associated effective date", "Effective date of the notional amount",
            "End date of the notional amount")):
        return None
    fixed = [n for n in (1, 2) if row[f"Fixed rate-Leg {n}"]]
    if len(fixed) != 1:
        return None
    f = fixed[0]
    v = 3 - f
    terms = {
        f"Fixed rate day count convention-leg {f}": "A005",
        f"Fixed rate payment frequency period-Leg {f}": "YEAR",
        f"Fixed rate payment frequency period multiplier-Leg {f}": "1",
        f"Floating rate day count convention-leg {v}": "A004",
        f"Floating rate reset frequency period-leg {v}": "MNTH",
        f"Floating rate reset frequency period multiplier-leg {v}": "6",
        f"Floating rate payment frequency period-Leg {v}": "MNTH",
        f"Floating rate payment frequency period multiplier-Leg {v}": "6",
    }
    if any(row[field] != expected for field, expected in terms.items()):
        return None
    if not all(row[k] for k in ("Execution Timestamp", "Effective Date", "Expiration Date")):
        return None
    execution = datetime.fromisoformat(row["Execution Timestamp"])
    if execution.tzinfo is None:
        return None
    stamp = execution.astimezone(ZONE)
    day = stamp.date()
    effective = date.fromisoformat(row["Effective Date"])
    if spots.get(day) != effective:
        return None
    # Keep exact calendar five-year anniversaries only: no inference about future
    # holiday adjustments or rounded tenors, no perpetual/open-ended contracts.
    expires = date.fromisoformat(row["Expiration Date"])
    if expires != (pd.Timestamp(effective) + pd.DateOffset(years=5)).date():
        return None
    seconds = abs((stamp - datetime.combine(day, time(11), tzinfo=ZONE)).total_seconds())
    if seconds > 120 * 60:
        return None
    return day, seconds, stamp, Decimal(row[f"Fixed rate-Leg {f}"]) * 10_000


def run(mnb, directory):
    fixes, spots = fixings_and_spots(mnb)
    closest = {}
    for ident, row in eligible_reports(directory):
        point = match(row, spots)
        if point:
            day, seconds, stamp, coupon = point
            key = (seconds, stamp, ident)
            if day not in closest or key < closest[day][0]:
                closest[day] = (key, coupon)
    seed, n = 20261205, 10
    if len(closest) < n:
        raise ValueError(f"Only {len(closest)} independently comparable fixing dates")
    selected = sorted(pd.Series(sorted(closest)).sample(n=n, random_state=seed))
    errors = [abs(closest[day][1] - fixes[day]) for day in selected]
    return {
        "currency": "HUF", "eligible_dates": len(closest), "n": n, "seed": seed,
        "sample_dates": [d.isoformat() for d in selected],
        "median_absolute_bp": float(statistics.median(errors)), "max_absolute_bp": float(max(errors)),
        "max_distance_minutes": round(max(closest[d][0][0] for d in selected) / 60, 2),
        "limitation": "Disseminated terms only; blank schedule and optionality fields cannot prove undisclosed terms.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mnb", type=Path, required=True)
    parser.add_argument("--dtcc-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.mnb, args.dtcc_dir), sort_keys=True))
