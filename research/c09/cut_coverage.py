"""Explain missing assessments at the cut using dates only, without imputing a report.

Use --work WORK to extract dated coverage from the pinned original captures.
The default --check run verifies the public calendar and signed US assessments.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import date, timedelta
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CUT = date(2026, 12, 16)
DAY = timedelta(days=1)
FIRST = 2024*12
STOP = 2026*12+11  # Exclusive, December still partial.
CHECK_FROM = FIRST+18
WEEKLY = {"ICSA": "1893", "CCSA": "1894"}
SURVEYS = {"EMPLOYMENT_HISTORY_USA": "864", "ORDERS_HISTORY_USA": "1554"}
LABELS = {**WEEKLY, **SURVEYS, "SAHMREALTIME": "2474"}


def month(d):
    return d.year*12+d.month-1


def begin(k):
    return date(k//12, k%12+1, 1)


def records(path):
    with (gzip.open if str(path).endswith(".gz") else open)(path, "rt", newline="") as f:
        yield from csv.DictReader(f)


def extract(work):
    observations = defaultdict(dict)
    pins = {r["file"]: r["sha256"] for r in records(HERE/"release_inputs.csv.gz")}
    root = work/"release-audit"/"standard"
    dates = root/"dates/180.txt"
    assert sha256(dates.read_bytes()).hexdigest() == pins["dates/180.txt"]
    calendar = set(dates.read_text().splitlines())
    for key, sha in pins.items():
        if not key.startswith("vintages/"):
            continue
        path = root/key
        assert sha256(path.read_bytes()).hexdigest() == sha
        for r in records(path):
            d = date.fromisoformat(r.pop("observation_date"))
            if not FIRST <= month(d) < STOP:
                continue
            for field, value in r.items():
                if value in ("", "."):
                    continue
                code, stamp = field.split("_")
                assert code in WEEKLY
                issue = date.fromisoformat(stamp)
                assert str(issue) in calendar and d < issue <= CUT
                # Allow only the designated reference week in each report.
                sat = issue-((issue.weekday()-5) % 7)*DAY
                if d == sat-(7 if code == "CCSA" else 0)*DAY:
                    observations[code][d] = min(observations[code].get(d, issue), issue)
    path = work/"inputs/usmacro_extra.csv"
    assert sha256(path.read_bytes()).hexdigest() == json.loads((HERE/"grid.json").read_bytes())["input_hashes"][path.name]
    for r in records(path):
        code, t = r["series"], date.fromisoformat(r["date"])
        if code in SURVEYS and FIRST <= month(t) < STOP:
            assert r["value"] and t not in observations[code]
            observations[code][t] = date.fromisoformat(r["available"])
    for r in records(HERE/"sahm_history.csv.gz"):
        d = date.fromisoformat(r["reference"])
        if FIRST <= month(d) < STOP and r["source_present"] == "1":
            observations["SAHMREALTIME"][d] = date.fromisoformat(r["scheduled"])
    return observations


def qualify(pairs, k, weekly):
    """Count distinct dated observations, including the end-of-month freshness check."""
    if not pairs:
        return None
    refs, releases = zip(*pairs)
    assert list(refs) == sorted(set(refs))
    assert all(month(d) == k and d <= issue <= CUT for d, issue in pairs)
    if not weekly:
        assert len(pairs) == 1
        return releases[0]
    assert all(d.weekday() == 5 for d in refs)
    if len(pairs) < 3 or begin(k+1)-DAY-refs[-1] > 7*DAY:
        return None
    return max(begin(k+1), max(releases))


def reconstruct(observations):
    """A gap can remove a year-on-year input now and again one year later."""
    out = []
    for name, code in LABELS.items():
        months = defaultdict(list)
        for d, available in sorted(observations[name].items()):
            months[month(d)].append((d, available))
        weekly = name in WEEKLY
        usable = {k: qualify(months[k], k, weekly) for k in range(FIRST, STOP)}
        for k in range(FIRST, STOP):
            row = dict(signal=code, series=name, month=str(begin(k))[:7], records=len(months[k]),
                       observations="|".join(str(d) for d, _ in months[k]),
                       dates="|".join(str(s) for _, s in months[k]), monthly_available=usable[k] or "",
                       assessed=int(k >= CHECK_FROM), gap="", year_ago_gap="", assessment="")
            if k >= CHECK_FROM:
                current = list(range(k-6, k+1))
                annual = [i-12 for i in current] if weekly else []
                for field, window in (("gap", current), ("year_ago_gap", annual)):
                    row[field] = "|".join(str(begin(i))[:7] for i in window if not usable[i])
                if not row["gap"] and not row["year_ago_gap"]:
                    ready = max(usable[i] for i in current+annual)
                    assert ready <= min(CUT, begin(k+1)+124*DAY)
                    row["assessment"] = ready
            out.append(row)
    return out


def read_calendar():
    data = defaultdict(dict)
    for r in records(HERE/"cut_coverage.csv"):
        code = r["series"]
        if r["observations"]:
            for d, t in zip(r["observations"].split("|"), r["dates"].split("|"), strict=True):
                day = date.fromisoformat(d)
                assert str(day)[:7] == r["month"] and day not in data[code]
                data[code][day] = date.fromisoformat(t)
    return data


def replay(timeline):
    ledger = {(r["signal"], r["month"]): str(r["assessment"]) for r in timeline if r["assessment"]}
    seal = json.loads((HERE/"grid_receipt.json").read_bytes())["sha256"]
    for name in ("discovery_clocks.csv.gz", "common_clocks.csv.gz"):
        path = HERE/name
        assert sha256(path.read_bytes()).hexdigest() == seal[name]
        dates = {}
        with gzip.open(path, "rt") as f:
            next(f)
            for line in f:
                code, fields = line.split(",", 1)
                if code not in LABELS.values():
                    continue
                *year, ref, issue, _, _ = fields.split(",")
                assert year in ([], ["1976"])
                if ref >= begin(CHECK_FROM).strftime("%Y%m%d"):
                    dates[code, str(date.fromisoformat(ref))[:7]] = str(date.fromisoformat(issue))
        assert dates == ledger
    return len(ledger)


def claims_floor(last_gap, reports, lag):
    # If October is the last missing denominator, the corresponding October
    # next year is missing too. The first subsequent seven-month path ends in May.
    first_ref = last_gap + 12 + 7
    return begin(first_ref), begin(first_ref+reports)+lag*DAY


def explain(r):
    """Annotate only the seven unresolved readings after status is fixed."""
    if r["status"] != "unknown":
        return ""
    q = r["id"]
    if q in ("Q02", "Q05", "Q14"):
        assert int(r["leg1_reports"]) == 4 and int(r["min_assessments"]) == 7
        return ("Fresh weekly releases exist. Missing September and October 2025 bases break the seven-month "
                "growth history again in 2026. Only four assessments fit.")
    if q in ("Q07", "Q11", "Q20"):
        return ("The subindex archive ends with September 2026, dated 8 October. "
                "Newer headline and prices data cannot fill the missing subindex.")
    assert q == "Q15" and int(r["leg1_reports"]) == 6
    return ("October 2025 is missing from the Sahm series. The seventh assessment, published 4 December, "
            "is too recent for the 30-day minimum.")


def bounds(timeline):
    """Date bounds from the gaps, never a forecast of a later release or market state."""
    for code in WEEKLY.values():
        rows = [r for r in timeline if r["signal"] == code]
        gaps = [month(date.fromisoformat(r["month"]+"-01")) for r in rows if not r["monthly_available"]]
        assert [begin(i) for i in gaps] == [date(2025, 9, 1), date(2025, 10, 1)]
        latest = max(r["assessment"] for r in rows if r["assessment"])
        first, floor = claims_floor(max(gaps), 7, 30)
        assert first == date(2027, 5, 1) and floor == date(2027, 12, 31)
        first_maturity = begin(month(first)+1)+30*DAY
        assert latest+270*DAY < first_maturity
    data = [r["assessment"] for r in timeline if r["signal"] == "2474" and r["assessment"]]
    maturity = max(data)+30*DAY
    assert maturity == date(2027, 1, 3)
    assert [sum(30*DAY <= d-s <= 270*DAY for s in data) for d in
            (CUT, date(2026, 12, 31), maturity)] == [6, 6, 7]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if not __debug__ or not (args.work or args.check):
        raise SystemExit("Enable assertions and specify --work or --check")
    timeline = reconstruct(extract(args.work) if args.work else read_calendar())
    bounds(timeline)
    n = replay(timeline)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(timeline[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(timeline)
    path = HERE/"cut_coverage.csv"
    if args.check:
        assert path.read_text() == buf.getvalue()
    else:
        path.write_text(buf.getvalue())
    print(f"{n} assessments reproduced on both starting calendars from July 2025.")


if __name__ == "__main__":
    main()
