"""Reconcile existing US survey turns against stored reports and earlier histories.

A sign in a revised series, a sign in the whole history available on a date,
and a sign using one separately retained value per month need not coincide.
Read predictor histories only. Never replace an input or evaluate a return.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
import gzip
from pathlib import Path
from zoneinfo import ZoneInfo

from curve_vintages import serial
from protocol import HERE, WORK, digest
from survey_vintages import CHECK, URL, direction, index, load_inputs, start
from turn_attribution import rows

ACTIVITY = CHECK["938"][1]
ORDERS = CHECK["1498"][1]
NEW_YORK = ZoneInfo("America/New_York")
OECD = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI,4.0/USA.M.BCICP.IX._Z.AA.IX._Z.H?format=csvfile"
OLD_HASH = "7c52f786cb02df8279a804352d4475a495bf8ff77548c0612648c62231f18e8e"


def calendars(work):
    pins = {r["file"]: r["sha256"] for r in rows("realtime_sources.csv")}

    def source(name):
        path = work / "usmacro" / name
        assert digest(path) == pins[name]
        return path.open(encoding="utf-8-sig", newline="")

    ff, inv, orders = {}, {}, {}

    def insert(panel, stamp, value):
        ref = index(stamp)
        assert ref not in panel and stamp.weekday() in (3, 4)
        panel[ref] = stamp.date(), Decimal(value)

    with source("gb_events.csv") as f:
        for r in csv.reader(f):
            if len(r) > 4 and r[1] == "USD" and r[3] == "Philly Fed Manufacturing Index" and r[4]:
                insert(ff, datetime.fromisoformat(r[0]).astimezone(NEW_YORK), r[4])
    for y in range(2007, 2027):
        with source(f"calendar-{y}.csv") as f:
            for r in csv.DictReader(f):
                label, _, month = r["Event"].partition(" (")
                if r["Cur."] != "USD" or label.strip() not in (
                    "Philadelphia Fed Manufacturing Index",
                    "Philly Fed New Orders",
                ):
                    continue
                if r["Time"] == "17:00":
                    assert r["Date"].endswith("-01")
                    continue
                stamp = (
                    datetime.fromisoformat(r["Date"] + "T" + r["Time"])
                    .replace(tzinfo=ZoneInfo("Asia/Singapore"))
                    .astimezone(NEW_YORK)
                )
                assert (stamp.hour, stamp.minute) in ((8, 30), (10, 0), (11, 0))
                assert not month or stamp.strftime("%b)") == month
                insert(orders if "Orders" in label else inv, stamp, r["Actual"])
    assert (len(ff), len(inv), len(orders)) == (239, 222, 143)
    assert all(d == ff[t][0] for panel in (inv, orders) for t, (d, _) in panel.items())
    assert [start(t) for t in inv if inv[t] != ff[t]] == [date(2008, 3, 1)]
    return ff, inv, orders


def monthly_reports(folder, ff, orders):
    """Request the survey month on each reporting date. Check late issues one day at a time."""
    raw = load_inputs(folder)
    files, observations, used = [], defaultdict(dict), set()
    for code, begin in ((ACTIVITY, date(2015, 4, 16)), (ORDERS, date(2020, 7, 23))):
        for k, (d, _) in sorted(ff.items()):
            month = start(k)
            if month < start(index(begin)):
                continue
            day = max(d, begin)
            # Three single-month requests did not contain the requested observation.
            # Include the previous month to anchor those otherwise empty responses.
            lagged = month == date(2022, 11, 1) or code == ACTIVITY and month == date(2015, 5, 1)
            end = start(k + 1) + timedelta(days=6) if lagged else day
            while day <= end:
                key = code, day, month
                url, sha, panel = raw[key]
                assert url == f"{URL}?id={code}&vintage_date={day}&cosd={start(k - int(lagged))}&coed={month}"
                assert set(panel) <= {k - 1, k}
                used.add(key)
                files.append(
                    dict(
                        series=code, reference=month, asof=day, available=int(k in panel), url=url, sha256=sha
                    )
                )
                if k in panel:
                    observations[code].setdefault(k, (day, panel[k]))
                day += timedelta(days=1)
    assert used == raw.keys() and len(files) == 274
    for code, calendar, total in ((ACTIVITY, ff, 139), (ORDERS, orders, 77)):
        result = observations[code]
        assert len(result) == total
        for k, (stamp, value) in result.items():
            assert ff[k][0] <= stamp <= start(k + 1) + timedelta(days=6)
            if k in calendar:
                assert calendar[k][1] == value
    return observations, files


def prior_states():
    """All admissible combinations of most recent turn, its age, and age of the prior opposite.

    Age is in monthly assessments at the next candidate. Offsets >=15 are
    equivalent. Include no previous turn and a missing opposite turn.
    """
    return {(0, 15, 15)} | {
        (side, age, older) for side in (-1, 1) for age in range(1, 16) for older in range(min(age + 4, 15), 16)
    }


def update(states, candidate):
    after, signs = set(), set()
    for side, ago, older in states:
        if candidate and candidate != side and ago >= 4 and older >= 15:
            signs.add(candidate)
            after.add((candidate, 1, min(15, ago + 1)))
        else:
            signs.add(0)
            after.add((side, min(15, ago + 1), min(15, older + 1)))
    return after, signs


def bb4(panel, *, complete=False):
    """Keep the original 4-month confirmation and phase and 15-month full cycle."""
    states = {(0, 15, 15)} if complete else prior_states()
    assert len(panel) == max(panel) - min(panel) + 1
    out = {}
    for t in range(min(panel) + 22, max(panel) + 1):
        changes = [panel[j] - panel[j - 12] for j in range(t - 10, t + 1)]
        sm = [round(sum(changes[j : j + 3]) / 3, 10) for j in range(9)]
        candidate = 0
        if sm.index(min(sm)) == 4 and max(sm[5:]) > sm[4]:
            candidate = 1
        elif sm.index(max(sm)) == 4 and min(sm[5:]) < sm[4]:
            candidate = -1
        states, signs = update(states, candidate)
        out[t] = candidate, signs, len(states)
    return out


def older_bci(old, work):
    current = work / "sources" / "bci.csv"
    assert digest(old) == OLD_HASH
    assert digest(current) == next(
        r["sha256"] for r in rows("external_sources.csv") if r["series"] == "BCI_USA"
    )

    def values(path):
        with path.open(encoding="utf-8-sig") as f:
            return {
                index(date.fromisoformat(r["TIME_PERIOD"] + "-01")): Decimal(r["OBS_VALUE"])
                for r in csv.DictReader(f)
                if r["REF_AREA"] == "USA"
                and r["MEASURE"] == "BCICP"
                and r["METHODOLOGY"] == "H"
                and r["ADJUSTMENT"] == "AA"
            }

    a, b = values(old), values(current)
    assert len(a) == 889 and all(a[k] != b[k] for k in a)
    return {k: (None, v) for k, v in a.items()}


def asof(root, stage, day):
    item = next(r for r in rows("survey_inputs.csv.gz") if r["series"] == ORDERS and r["asof"] == day)
    assert item["stage"] == stage
    key = ORDERS, date.fromisoformat(day), date(2026, 10, 1)
    link, sha, panel = load_inputs(root)[key]
    assert item["url"] == link and item["sha256"] == sha and min(panel) == 1970 * 12
    return {k: (None, v) for k, v in panel.items()}


def compare(source, signal, series):
    values = {k: v for k, (_, v) in series.items()}
    full = source.startswith("asof_")
    orders = bb4(values, complete=full) if signal == "1498" else {}
    for r in rows("survey_vintages.csv"):
        if r["signal"] != signal:
            continue
        t = index(date.fromisoformat(r["reference"]))
        if t not in series:
            continue
        event = series[t][0]
        if event:
            assert event <= date.fromisoformat(r["scheduled"])
        if signal == "1498":
            if t not in orders or full and t < 2024 * 12:
                continue
            raw, possible, states = orders[t]
            if full:
                assert {direction(signal, values, t)} == possible
        else:
            raw = direction(signal, values, t)
            if raw is None:
                continue
            possible, states = {raw}, 1
        out = {
            k: r[k]
            for k in ("id", "reference", "scheduled", "sealed_sign", "asof_sign", "onset_uses", "cut_uses")
        }
        yield dict(
            **out,
            source=source,
            last_report=event,
            candidate=raw,
            possible="|".join(map(str, sorted(possible))),
            states_after=states,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--monthly", type=Path, required=True)
    p.add_argument("--issues", type=Path, required=True)
    p.add_argument("--decisions", type=Path, required=True)
    p.add_argument("--oecd", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    ff, inv, orders = calendars(args.work)
    saved, files = monthly_reports(args.monthly, ff, orders)
    files.append(dict(series="BCICP", reference="", asof="", available="", url=OECD, sha256=OLD_HASH))
    table = []
    for key in ("938", "953"):
        for label, data in (("FF", ff), ("Investing", inv), ("saved_ALFRED", saved[ACTIVITY])):
            table.extend(compare(label, key, data))
    for label, data in (
        ("Investing", orders),
        ("saved_ALFRED", saved[ORDERS]),
        ("asof_2026-11-07", asof(args.issues, "scheduled", "2026-11-07")),
        ("asof_2026-12-16", asof(args.decisions, "decision", "2026-12-16")),
    ):
        table.extend(compare(label, "1498", data))
    table.extend(compare("OECD_4.0", "396", older_bci(args.oecd, args.work)))
    for name, products in (("survey_reports.csv.gz", files), ("survey_history.csv.gz", table)):
        path = HERE / name
        body = serial(products)
        if args.check:
            assert gzip.decompress(path.read_bytes()) == body
        else:
            path.write_bytes(gzip.compress(body, mtime=0))
        print(name, len(products))


if __name__ == "__main__":
    main()
