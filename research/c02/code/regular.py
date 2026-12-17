"""Published AWE proxies and three archived LMS vintages. Read pinned cache only."""

from __future__ import annotations

import csv
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd

_MONTH = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
_DATES = (date(2026, 8, 18), date(2026, 9, 15), date(2026, 10, 20))


def _monthly(path, cdid, release):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        meta = dict(next(rows) for _ in range(8))
        if (meta["CDID"] != cdid or meta["Source dataset ID"] != "LMS"
                or meta["Release date"] != release.strftime("%d-%m-%Y")):
            raise ValueError(f"Unexpected vintage {path.name}")
        data = {}
        for label, value in rows:
            match = re.fullmatch(r"(\d{4}) ([A-Z]{3})", label)
            if match:
                month = _MONTH.index(match[2]) + 1
                t = pd.Period(year=int(match[1]), month=month, freq="M")
                if t in data:
                    raise ValueError(f"Duplicate {cdid} at {t}")
                data[t] = float(value) if value else float("nan")
    result = pd.Series(data, name=cdid, dtype=float).sort_index()
    lag = 2 if cdid == "KAI9" else 3
    if result.last_valid_index() != pd.Period(release, freq="M") - lag:
        raise ValueError(f"Wrong publication lag in {path.name}")
    return result


def official_lms(cache: Path) -> dict[pd.Period, pd.DataFrame]:
    """Keyed by release month. Keep the original LMS dates for all three CDIDs."""
    output = {}
    for release in _DATES:
        month = pd.Period(release, freq="M")
        columns = [_monthly(cache / f"{c.lower()}-{month}.csv", c, release)
                   for c in ("KAI9", "MGSC", "MGRZ")]
        output[month] = pd.concat(columns, axis=1).sort_index()
    return output


def read_private(cache: Path) -> pd.Series:
    """KAJ4 at the endpoint of each dated snapshot, indexed by reference end."""
    rows = {}
    for month in range(7, 12):
        release = pd.Period(year=2026, month=month, freq="M")
        prefix = "kaj4" if month < 9 else "paye"
        archive = json.loads((cache / f"{prefix}-{release}.json").read_bytes())
        stamp = archive["generated_at"][:10]
        series, = [s for s in archive["series"] if s["id"] == "ukawxprm"]
        record = series["data"][-1]
        if (stamp != f"{release}-{'24' if month == 7 else '26'}"
                or not record["source_url"].endswith("/timeseries/kaj4/lms")
                or record["date"] != f"{release - 2}-01"):
            raise ValueError(f"Check private regular-pay archive {release}")
        rows[release - 2] = float(record["value"])
    return pd.Series(rows, name="KAJ4", dtype=float).rename_axis("reference_end")


def _calendar_prints(cache):
    # Cross-check release dates using the other archive's monthly earnings event.
    # Its bonus-inclusive growth rate is never an input.
    with (cache / "gb_events.csv").open(encoding="utf-8-sig", newline="") as f:
        dates = {r[0][:10] for r in csv.reader(f)
                 if r[1] == "GBP" and r[3] == "Average Earnings Index 3m/y"}
    files = [
        ("calendar-2013.csv", "2013-06", "2013-12"),
        ("calendar-2014.csv", "2014-01", "2014-12"),
        ("regular.csv", "2015-01", "2025-08"),
        ("calendar-2025.csv", "2025-09", "2025-12"),
        ("calendar-2026.csv", "2026-01", "2026-06"),
    ]
    points = {}
    for filename, start, end in files:
        with (cache / filename).open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if row.get("Cur.", row.get("Currency")) != "GBP":
                    continue
                event = re.fullmatch(r"Average Earnings ex Bonus(?:\s+\(([A-Za-z]{3})\))?",
                                     row["Event"].strip())
                if not event:
                    continue
                day = (row.get("Date") or row["DateTime"])[:10].replace("/", "-")
                if not start <= day[:7] <= end:
                    continue
                t = pd.Period(day, freq="M") - 2
                if day == "2020-08-11" and event[1] == "May":
                    continue  # Repeats May when June is due. Leave a gap.
                if (day not in dates or t in points
                        or (event[1] and event[1].upper() != _MONTH[t.month - 1])
                        or not re.fullmatch(r"[+-]?\d+(?:\.\d+)?%", row["Actual"])):
                    raise ValueError(f"Check ex-bonus event on {day}")
                points[t] = float(row["Actual"][:-1])
    return points


def read_regular(cache: Path) -> pd.Series:
    """Whole-economy three-month growth. Archive actuals proxy initial prints."""
    from inputs import ons

    points = _calendar_prints(cache)
    headlines = json.loads((cache / "regular-2026-07.json").read_bytes())
    record, = [r for r in headlines if r["published_at"] == "2026-07-21T14:00:04+08:00"
               and "UK Average Earnings (Ex-Bonus)" in r["original_title"]]
    actual = re.match(r"FinancialJuice: UK Average Earnings \(Ex-Bonus\) Actual ([+-]?\d+(?:\.\d+)?)%",
                      record["original_title"])
    if not actual:
        raise ValueError("Missing July 2026 ex-bonus release")
    points[pd.Period("2026-05", freq="M")] = float(actual[1])
    for month, snapshot in official_lms(cache).items():
        points[month - 2] = snapshot.at[month - 2, "KAI9"]
    latest, _ = ons(cache / "lms.csv.gz", "17-11-2026", "2026-09", keep=["KAI9"])
    points[latest.index[-1]] = latest.iloc[-1, 0]
    data = pd.Series(points, name="KAI9", dtype=float).sort_index().rename_axis("reference_end")
    expected = pd.period_range("2013-04", "2026-09", freq="M").drop(pd.Period("2020-06", freq="M"))
    if not data.index.equals(expected) or data.isna().any():
        raise ValueError("Unexpected ex-bonus coverage")
    return data


def secondary_regular(cache: Path) -> pd.Series:
    """Independent event archive for a frozen overlap check. Never fills gaps."""
    points = {}
    for month in pd.period_range("2023-01", "2026-04", freq="M"):
        rows = json.loads((cache / f"calendar-{month}.json").read_bytes())["body"]["result"]
        event, = [r for r in rows if r["country"] == "GB" and r["title"] == "Avg Earnings (Ex-Bonus)*"]
        t = month - 2
        period_label = f"{_MONTH[t.month - 1].title()}. {t.year}"
        if (event["date"][:7] != str(month) or event["period"] != period_label
                or event["source"] != "ONS" or event["unit"] != "%"):
            raise ValueError(f"Check second AWE calendar for {month}")
        if event["actual"] is not None:
            points[t] = float(event["actual"])
    if len(points) != 37:
        raise ValueError("Unexpected coverage of second AWE calendar")
    return pd.Series(points, name="KAI9_check", dtype=float).rename_axis("reference_end")


def read_boe_private(cache: Path) -> pd.Series:
    """Contemporaneous private regular pay citations, checked against UK release dates."""
    with (cache / "gb_events.csv").open(encoding="utf-8-sig", newline="") as f:
        releases = {
            pd.Period(row[0][:10], freq="M") - 2: row[0][:10] for row in csv.reader(f)
            if row[1] == "GBP" and row[3] == "Average Earnings Index 3m/y"
        }

    observations = {}
    register = Path(__file__).with_name("boe_private.csv")
    with register.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            t = pd.Period(row["reference_end"], freq="M")
            if (str(t - 2) != row["start_month"]
                    or row["ons_release"] != releases[t]
                    or row["next_release"] != releases[t + 1]
                    or not releases[t] <= row["boe_date"] < releases[t + 1]
                    or not row["source"].startswith("https://www.bankofengland.co.uk/")
                    or not row["locator"] or not row["basis"]):
                raise ValueError(f"Unverified private pay record at {t}")
            value = row["regular_private_3m_yoy_pct"]
            if row["status"] == "omit" and not value:
                continue
            if row["status"] != "use" or t in observations or not re.fullmatch(r"-?\d+\.\d", value):
                raise ValueError(f"Ambiguous private pay record at {t}")
            observations[t] = float(value)
    if len(observations) != 40:
        raise ValueError("Unexpected coverage of private pay reports")
    return pd.Series(observations, name="KAJ4", dtype=float).sort_index().rename_axis("reference_end")
