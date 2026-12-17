"""Read the EIA current, previous and year-ago columns on the existing Q16 dates.

Only compare signed inputs. Preserve both missing Fridays, the seven fixed
reference months and their exact year-earlier months. Do not shift an issue
date, introduce another decision or compute a market return.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess

import pandas as pd

from curve_vintages import serial
from protocol import HERE, WORK, digest
from replay_releases import DAY, end, month, start
from turn_attribution import rows


def parse(page, stamp):
    title = re.search(r"Balance Sheet, Week Ending (\d+/\d+/\d{4})", page)
    t = datetime.strptime(title[1], "%m/%d/%Y").date()
    assert t.weekday() == 4 and 3 <= (stamp - t).days <= 12
    upper, section = page.split("Products Supplied", 1)
    heading = upper.split("Four-Week Averages")[-1].split("Crude Oil Supply")[0]
    # Several editions append a numeric footnote directly after a two-digit year.
    labels = [datetime.strptime(d, "%m/%d/%y").date() for d in re.findall(r"\d+/\d+/\d{2}", heading)]
    count = 2 if t >= date(2026, 12, 4) else 3
    assert Counter(labels) == {t: count, t - 7 * DAY: 1, t - 364 * DAY: count}
    line = re.search(r"(?m)^\s*\(\d+\)\s*Total\d*[ .]+(.*)$", section)[1]
    here, last, change, year, annual = map(int, line.replace("R ", "").replace(",", "").split()[:5])
    assert min(here, last, year) > 0
    # Two printed changes involving the same December 2023 week differ
    # from subtraction. The underlying columns themselves agree.
    for lag, delta, other in [(7, change, last), (364, annual, year)]:
        if abs(here - other - delta) > 1:
            assert t - lag * DAY == date(2023, 12, 15) and here - other - delta == 8
    return t, stamp, here, last, year


def issue(path):
    page = subprocess.check_output(["pdftotext", "-layout", "-f", "1", "-l", "1", path, "-"]).decode()
    return parse(page, date.fromisoformat(path.stem))


def sources(raw):
    name = "WRPUPUS2w.xls"
    files = []
    for r in rows("release_inputs.csv.gz"):
        if r["file"] == name or r["file"].startswith("weekly_eia/"):
            src = raw / r["file"]
            assert src.resolve().is_relative_to(raw.resolve()) and digest(src) == r["sha256"]
            if src.name == name:
                workbook = src
            else:
                files.append(src)
    data = pd.read_excel(workbook, sheet_name="Data 1", skiprows=2).iloc[:, :2].dropna()
    latest = {
        d.date(): int(v) for d, v in data.itertuples(index=False, name=None) if d.date() <= date(2026, 12, 16)
    }
    assert len(latest) == 1883
    with ThreadPoolExecutor(2) as pool:
        issues = sorted(pool.map(issue, files))
    assert len(issues) == len({r[0] for r in issues}) == 801
    prints = {t: (stamp, v) for t, stamp, v, _, _ in issues}
    by_date = defaultdict(list)
    for t, stamp, v, week, year in issues:
        by_date[t].append((stamp, v))
        by_date[t - 7 * DAY].append((stamp, week))
        by_date[t - 364 * DAY].append((stamp, year))
    assert sum(v != latest[d] for d, (_, v) in prints.items()) == 270
    for lag, col, total, changes in [(7, 3, 798, 2), (364, 4, 747, 53)]:
        paired = [r[col] == prints[r[0] - lag * DAY][1] for r in issues if r[0] - lag * DAY in prints]
        assert len(paired) == total and paired.count(False) == changes
    assert len({v for _, v in by_date[date(2023, 12, 15)]}) == 1
    for t, x in latest.items():
        if t < issues[0][0]:
            prints[t] = t + 14 * DAY, x
    assert latest.keys() - prints.keys() == {date(2022, 6, 17), date(2023, 11, 3)}
    return prints, by_date, latest, issues[0][0]


def direction(dates, values):
    """Ratio of monthly means. Exact rational comparisons avoid rounding a near tie."""
    annual = []
    for now, prior in zip(dates[7:], dates[:7], strict=True):
        avg = Fraction(sum(values[d] for d in now), len(now))
        old = Fraction(sum(values[d] for d in prior), len(prior))
        annual.append(avg / old)
    path = [sum(annual[i : i + 3]) for i in range(5)]
    middle = path.pop(2)
    return int(middle < min(path)) - int(middle > max(path))


def latest_issue(archive, stamp):
    available = [(d, v) for d, v in archive if d <= stamp]
    return max(available, default=(None, None))[1]


def check(raw):
    inputs, archive, download, boundary = sources(raw)
    current = {day: value for day, (_, value) in inputs.items()}
    groups = defaultdict(list)
    for t in sorted(current):
        groups[month(t)].append(t)
    used = {r["turn"]: r["decision"] for r in rows("release_evidence.csv") if r["signal"] == "2379"}
    file = "discovery_clocks.csv.gz"
    assert digest(HERE / file) == json.loads((HERE / "grid_receipt.json").read_bytes())["sha256"][file]
    for r in rows(file):
        if r["signal"] != "2379":
            continue
        stamp = date.fromisoformat(r["available"])
        k = month(date.fromisoformat(r["month"]))
        dates = [groups[m] for m in [*range(k - 18, k - 11), *range(k - 6, k + 1)]]
        assert all(len(g) >= 3 and (end(month(g[-1])) - g[-1]).days <= 7 for g in dates)
        weeks = [t for g in dates for t in g]
        assert max(end(k) + DAY, max(inputs[t][0] for t in weeks)) == stamp
        prefix = [t for t in weeks if t < boundary]
        assert int(r["eligible"]) == int(not prefix)
        signed = direction(dates, current)
        assert signed == int(r["direction"])
        reprinted = {d: latest_issue(archive[d], stamp) for d in weeks}
        known = {d: v for d, v in reprinted.items() if v is not None}
        assert set(weeks) - known.keys() <= set(prefix)
        assert all(current[d] == known[d] for d in prefix if d in known)
        yield dict(
            reference=start(k),
            available=stamp,
            decision=used.get(str(stamp), ""),
            direction=signed,
            weeks=len(weeks),
            workbook_prefix=len(prefix),
            prefix_reprinted=sum(d in known for d in prefix),
            changed_by_then=sum(current[d] != v for d, v in known.items()),
            asof_sign=direction(dates, known) if len(known) == len(weeks) else "",
            changed_in_workbook=sum(current[d] != download[d] for d in weeks),
            workbook_sign=direction(dates, download),
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=WORK / "release-audit" / "standard")
    p.add_argument("--out", type=Path, help="Save a new file in a scratch directory")
    args = p.parse_args()
    data = list(check(args.raw))
    if args.out:
        with args.out.open("xb") as f:
            f.write(serial(data))
    else:
        assert (HERE / "fuel_history.csv").read_bytes() == serial(data)
    print("Assessments", len(data), "fully dated", sum(x["asof_sign"] != "" for x in data))
    print("Mapped uses", sum(bool(x["decision"]) for x in data))


if __name__ == "__main__":
    main()
