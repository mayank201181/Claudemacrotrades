"""Source checks for assigned initial and continuing claims dates, with no return inputs.

Compare the first prints as assembled by C08 with a single history available on
the same day. Use calendar mirrors only where a C08 Labor Department report has
no ALFRED advance print. Never use a calendar entry to replace an observed issue.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import date, datetime, timedelta
from fractions import Fraction
import gzip
from hashlib import sha256
import io
from itertools import product
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
CODES = {"1893": "ICSA", "1894": "CCSA"}
FIRST = {"ICSA": date(2009, 5, 28), "CCSA": date(2009, 9, 10)}
CUT = date(2026, 12, 16)
DAY = timedelta(days=1)
ARCHIVE = "d865b884e11760b0e2463df0b5f7d386b8dd5ae81de453ae511f2a6817499ed8"
ALFRED = "https://alfred.stlouisfed.org/graph/alfredgraph.csv?"


def month(t):
    return t.year * 12 + t.month - 1


def start(k):
    return date(k // 12, k % 12 + 1, 1)


def end(k):
    return start(k + 1) - DAY


def read(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", newline="") as f:
        yield from csv.DictReader(f)


def checked(path, sha):
    assert sha256(path.read_bytes()).hexdigest() == sha, path
    return path


def week(code, t):
    # Each Thursday's continuing-claims reference is one week older.
    assert code in FIRST
    return t - ((t.weekday() - 5) % 7 + (7 if code == "CCSA" else 0)) * DAY


def aggregate(weekly):
    groups = defaultdict(list)
    for t, x in weekly.items():
        assert t.weekday() == 5 and x > 0
        groups[month(t)].append((t, x))
    return {
        k: Fraction(sum(x for _, x in items), len(items))
        for k, items in groups.items()
        if len(items) >= 3 and end(k) - max(items)[0] <= 7 * DAY
    }


def turn(monthly, k):
    """Use the original negative orientation, so -1 is an upturn in claims growth."""
    if not all(j in monthly and j - 12 in monthly for j in range(k - 6, k + 1)):
        return None
    y = [100 * (monthly[j] / monthly[j - 12] - 1) for j in range(k - 6, k + 1)]
    sm = [round(sum(y[i : i + 3]) / 3, 10) for i in range(5)]
    centre = sm.pop(2)
    return int(centre > max(sm)) - int(centre < min(sm))


def clocks():
    path = HERE / "discovery_clocks.csv.gz"
    checked(path, json.loads((HERE / "grid_receipt.json").read_bytes())["sha256"][path.name])
    tape = defaultdict(dict)
    with gzip.open(path, "rt") as f:
        for line in f:
            if not line.startswith(("1893,", "1894,")):
                continue
            signal, ref, t, side, flag = line.split(",")
            code, issue = CODES[signal], date.fromisoformat(t)
            assert issue not in tape[code] and issue <= CUT
            tape[code][issue] = (month(date.fromisoformat(ref)), int(side), int(flag))
    return tape


def calendar_inputs(work):
    """Isolate weekly USD entries from the two already archived calendar mirrors."""
    hashes = {x["file"]: x["sha256"] for x in read(HERE / "realtime_sources.csv")}
    root = work / "usmacro"
    labels = {"Initial Jobless Claims": "ICSA", "Continuing Jobless Claims": "CCSA"}
    ff, calendar = {}, {}
    with checked(root / "gb_events.csv", hashes["gb_events.csv"]).open() as f:
        for stamp, currency, _, event, value, *_ in csv.reader(f):
            if currency == "USD" and event == "Unemployment Claims":
                key = ("ICSA", date.fromisoformat(stamp[:10]))
                assert key not in ff and value.endswith("K")
                ff[key] = int(value[:-1]) * 1000
    for year in range(2007, CUT.year + 1):
        name = f"calendar-{year}.csv"
        for x in read(checked(root / name, hashes[name])):
            e = x["Event"].strip()
            if x["Cur."] != "USD" or e not in labels or not x["Actual"]:
                continue
            key = (labels[e], date.fromisoformat(x["Date"]))
            v = x["Actual"].replace(",", "")
            assert key not in calendar and v.endswith("K")
            units = Fraction(v[:-1]) * 1000
            assert units.denominator == 1
            # One legacy calendar entry shows a negative change, impossible as a weekly count.
            if units <= 0:
                assert key == ("ICSA", date(2008, 10, 16))
                continue
            calendar[key] = int(units)
    assert max(t for _, t in ff.keys() | calendar.keys()) <= CUT
    return ff, calendar


def advance(work):
    """The same release 180 dates, ALFRED weekly files and original DOL inventory."""
    raw = work / "release-audit" / "standard"
    hashes = {r["file"]: r["sha256"] for r in read(HERE / "release_inputs.csv.gz")}
    source = work / "research" / "c08" / "alt_inputs.csv.gz"
    dol = set()
    for r in read(checked(source, ARCHIVE)):
        m = re.fullmatch(r"dol(\d{6})\.txt", r["path"])
        if m:
            dol.add(datetime.strptime(m[1], "%m%d%y").date())
    dates = checked(raw / "dates/180.txt", hashes["dates/180.txt"]).read_text().splitlines()
    actual, prefix = {}, {}
    for path, digest in hashes.items():
        if not path.startswith("vintages/"):
            continue
        for r in read(checked(raw / path, digest)):
            ref = date.fromisoformat(r.pop("observation_date"))
            for key, value in r.items():
                if value in ("", "."):
                    continue
                code, day = key.split("_")
                t = date.fromisoformat(day)
                assert str(t) in dates and t <= CUT
                if ref == week(code, t):
                    assert actual.setdefault((code, t), int(value)) == int(value)
    for code in FIRST:
        p = f"fred/{code}.csv"
        prefix[code] = {
            date.fromisoformat(x["observation_date"]): int(x[code]) for x in read(checked(raw / p, hashes[p]))
        }
        assert max(prefix[code]) + 7 * DAY == week(code, min(dol))
        assert min(t for c, t in actual if c == code) == FIRST[code]
    return dol, actual, prefix


def missing_reports(work, tape):
    """Bounds over *all* available calendar values for every missing press issue."""
    dol, actual, prefix = advance(work)
    ff, calendar = calendar_inputs(work)
    for name, other in [("calendar", calendar), ("Forex Factory", ff)]:
        overlap = actual.keys() & other.keys()
        bad = sorted((code, str(t)) for code, t in overlap if actual[code, t] != other[code, t])
        print(name, "weekly overlaps", len(overlap), "conflicts", bad)
    live = {code: {**prefix[code]} for code in FIRST}
    for (code, t), x in actual.items():
        live[code][week(code, t)] = x
    absent = {(code, t) for code in FIRST for t in dol if (code, t) not in actual}
    choices = {key: sorted({src[key] for src in (ff, calendar) if key in src}) for key in absent}
    updated = []
    for r in read(HERE / "release_gaps.csv"):
        code = CODES[r["signal"]]
        t = date.fromisoformat(r["available"])
        k, side, quality = tape[code][t]
        assert r["reference"] == str(start(k)) and int(r["signed_turn"]) == abs(side)
        required = sorted(
            key for key in absent if key[0] == code and k - month(week(*key)) in (*range(7), *range(12, 19))
        )
        assert len(required) == int(r["archive_issues"]) and str(required[0][1]) == r["first_issue"]
        assert str(required[-1][1]) == r["last_issue"]
        count = sum(not choices[key] for key in required)
        multi = sum(len(choices[key]) > 1 for key in required)
        tests = 0
        if count == 0:
            fixed = {ref: x for ref, x in live[code].items() if k - 18 <= month(ref) <= k}
            for values in product(*(choices[key] for key in required)):
                add = {week(*key): x for key, x in zip(required, values, strict=True)}
                assert not add.keys() & fixed.keys()
                tests += 1
                assert turn(aggregate(fixed | add), k) == side, (r, tests)
            assert quality == 1
        updated.append(
            dict(
                signal=r["signal"],
                reference=r["reference"],
                available=t,
                side=side,
                uses=r["selected_uses"],
                missing_from_alfred=len(required),
                uncovered=count,
                conflicting=multi,
                combinations_checked=tests,
                evidence="calendar" if tests else "original_only",
            )
        )
    return updated, prefix, absent


def histories(folder):
    """Load only hashed, as-of truncated ALFRED snapshots. Keep one-week gap probes separate."""
    bodies = {}
    for p in sorted(folder.glob("*.json")):
        captures = json.loads(p.read_bytes())
        assert not captures.keys() & bodies.keys()
        bodies.update(captures)
    out = {}
    probes = set()
    for file in read(HERE / "claims_issues.csv.gz"):
        url = file["url"]
        assert url.startswith(ALFRED)
        params = parse_qs(urlparse(url).query)
        code = params["id"][0]
        stamp, low, high = (date.fromisoformat(params[k][0]) for k in ("vintage_date", "cosd", "coed"))
        assert FIRST[code] <= stamp <= CUT and low <= high < stamp
        body = bodies[url]
        assert sha256(body.encode()).hexdigest() == file["sha256"]
        it = csv.reader(body.splitlines())
        assert next(it) == ["observation_date", code + "_" + stamp.strftime("%Y%m%d")]
        data = {}
        for key, value in it:
            ref = date.fromisoformat(key)
            assert low <= ref <= high and ref.weekday() == 5 and ref not in data
            if value not in ("", "."):
                data[ref] = int(value)
        assert max(data) < stamp
        if (high - low).days == 30:
            assert (stamp - high).days in (1, 6) and max(data) < week(code, high)
            probes.add((code, high, (stamp - high).days))
        else:
            key = (code, stamp, month(low), month(high))
            assert key not in out and low == start(month(low)) and high == end(month(high))
            out[key] = aggregate(data)
    return out, probes


def audit(work):
    tape = clocks()
    gaps, prefix, absent = missing_reports(work, tape)
    snapshots, probes = histories(work / "claim-vintages" / "issues")
    assert probes == {(c, d, n) for c, d in absent if d >= FIRST[c] for n in (1, 6)}
    g = {(CODES[r["signal"]], r["available"]): r["evidence"] for r in gaps}
    used = set()

    def get(c, stamp, low, high):
        key = (c, stamp, low, high)
        used.add(key)
        return snapshots[key]

    checks = []
    for r in read(HERE / "turn_attribution.csv"):
        signal = r["signal_1"]
        if signal not in CODES or r["sample"] != "discovery":
            continue
        c = CODES[signal]
        t, d = date.fromisoformat(r["turn_1"]), date.fromisoformat(r["decision"])
        k, side, quality = tape[c][t]
        assert side == int(r["side_1"]) == -1 and t < d <= CUT
        window = {
            stamp: rec[0] for stamp, rec in tape[c].items() if r["earliest"] <= str(stamp) <= r["latest"]
        }
        assert t in window and len(window) == int(r["reports_1"])
        source = g.get((c, t), "alfred" if quality else "revised_prefix")
        first = max(t, FIRST[c])
        assigned = turn(get(c, first, k - 18, k), k)
        latest = turn(aggregate(prefix[c]) if source == "revised_prefix" else get(c, CUT, k - 18, k), k)
        assert assigned is not None and latest is not None
        if source == "revised_prefix":
            assert latest == side
        same, at_decision, decision, unobserved = [], [], None, []
        if first == t:
            edition = get(c, d, min(window.values()) - 18, max(window.values()))
            decision = turn(edition, k)
            assert decision == turn(get(c, d, k - 18, k), k)
            for stamp, j in sorted(window.items()):
                exact = turn(get(c, stamp, j - 18, j), j)
                frozen = turn(edition, j)
                assert frozen is not None
                if exact is None:
                    assert stamp != t
                    unobserved.append(str(stamp))
                if exact == side:
                    same.append(str(stamp))
                if frozen == side:
                    at_decision.append(str(stamp))
        checks.append(
            dict(
                id=r["id"],
                decision=d,
                series=c,
                turn=t,
                reference=start(k),
                first_print_evidence=source,
                sealed_sign=side,
                earliest_snapshot=first,
                snapshot_sign=assigned,
                decision_sign=decision,
                revised_sign=latest,
                assessments=len(window),
                scheduled_checked=len(window) - len(unobserved) if first == t else 0,
                decision_checked=len(window) if first == t else 0,
                incomplete_issues="|".join(unobserved),
                scheduled_support="|".join(same),
                decision_support="|".join(at_decision),
            )
        )
    assert used == snapshots.keys()
    return gaps, checks


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    gaps, checks = audit(args.work)
    for stem, rows, n in [("claims_gaps", gaps, 254), ("claims_audit", checks, 87)]:
        assert len(rows) == n
        body = io.StringIO()
        w = csv.DictWriter(body, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        path = HERE / (stem + ".csv")
        if args.write:
            path.write_bytes(body.getvalue().encode())
        else:
            assert path.read_bytes() == body.getvalue().encode()
    print("Checked 254 incomplete claim histories and 87 existing turn assignments.")


if __name__ == "__main__":
    main()
