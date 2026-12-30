"""Two archives of the same first monthly IP growth input, with no target prices.

Use the Fed's section III calculation of initial growth. On each corresponding
ALFRED issue use the prior-month denominator on that *same* issue as well.
Keep the C08 dates and magnitudes intact. No alternative event is dated.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import gzip
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import re

from curve_vintages import parse, serial
from protocol import HERE, WORK, digest
from survey_vintages import index, start
from turn_attribution import CUT, rows


def issues(src):
    checks = {r["file"]: r["sha256"] for r in rows("realtime_sources.csv")}
    assert digest(src/"govrevdata") == checks["govrevdata"]
    dates = set()
    for token in re.findall(r"\d{1,2}-[A-Za-z]+-\d{4}", (src/"g17dates").read_text()):
        try:
            stamp = datetime.strptime(token, "%d-%B-%Y").date()
        except ValueError:
            continue
        if stamp <= CUT:
            dates.add(stamp)
    normalized = "".join(f"{d}\n" for d in sorted(dates))
    assert sha256(normalized.encode()).hexdigest() == checks["g17dates"]
    for name, phrase in (("g20251203", "in September after"), ("g20251223", "both October and November")):
        assert phrase in (src/name).read_text() and sha256(phrase.encode()).hexdigest() == checks[name]
    board = {}
    for stamp in sorted(dates):
        if stamp < date(1972, 3, 1):
            continue
        for lag in ((3,) if stamp == date(2025, 12, 3) else
                    (2, 1) if stamp == date(2025, 12, 23) else (1,)):
            k = index(stamp)-lag
            assert k not in board
            board[k] = stamp
    # Keep each new reference once. Restrict to months where G.17 has
    # both the initial current print and its same-issue prior denominator.
    first, high, revisions = {}, None, 0
    for file in sorted(k for k in checks if k.startswith("vintages/")):
        assert digest(src/file) == checks[file]
        stamp = date.fromisoformat(Path(file).stem)
        header, *lines = (src/file).read_text().splitlines()
        assert header == "observation_date,INDPRO_"+stamp.strftime("%Y%m%d")
        data = {index(d): x for d, x in parse(lines).items()}
        top = max(data)
        if high is not None and top <= high:
            revisions += 1
            continue
        for k in range(high+1 if high else top, top+1):
            if k in board:
                first[k] = stamp, data[k], data[k-1]
                assert abs((stamp-board[k]).days) <= 6
        high = top
    assert len(board) == 658 and board.keys() == first.keys() and revisions == 28
    return board, first


def revision_history(path):
    releases = {"init": {}, "rev1": {}}
    for line in path.read_text().splitlines():
        key = line[:25].strip().strip('"').lower()
        if key not in ("init.b50001.s", "rev1.b50001.s"):
            continue
        year = int(line[25:29])
        for m in range(12):
            value = line[29+10*m:39+10*m].strip()
            if value.lower() not in ("na", ""):
                table = releases[key.split(".")[0]]
                assert year*12+m not in table
                table[year*12+m] = Decimal(value)
    return releases["init"], releases["rev1"]


def interval(x, y, a, b):
    """All ratios consistent with nearest rounding at each printed precision."""
    assert x > a > 0 and y > b > 0
    return (x-a)/(y+b), (x+a)/(y-b)


def monthly(src):
    initial, prior = revision_history(src/"govrevdata")
    board, first = issues(src)
    assert set(board) == {t for t in initial if t-1 in prior}
    pairs, data = {}, []
    for t, released in sorted(board.items()):
        d, u, v = first[t]
        a, b = initial[t], prior[t-1]
        pairs[t] = a/b, u/v
        # The Board notes one decimal of source precision before 1992
        # even when trailing zeros are printed in the revision file.
        w = Decimal(".05") if start(t).year < 1992 else Decimal(".00005")
        p, q = interval(a, b, w, w)
        dx, dy = (Decimal(".5").scaleb(x.as_tuple().exponent) for x in (u, v))
        s, z = interval(u, v, dx, dy)
        rounded = [((k-1)*100).quantize(Decimal(".1"), rounding=ROUND_HALF_UP) for k in pairs[t]]
        data.append(dict(reference=start(t), board=released, alfred=d, stamp_gap=(d-released).days,
                         same_pair=int(a == u and b == v), same_change_tenth_pp=int(rounded[0] == rounded[1]),
                         overlaps_at_printed_precision=int(max(p, s) <= min(q, z)),
                         absolute_change_gap_pp=float(100*abs(a/b-u/v))))
    return pairs, data


def chained(changes):
    return {k: 100*(prod(changes[t] for t in range(k-11, k+1))-1)
            for k in changes if all(t in changes for t in range(k-11, k+1))}


def classify(q, k, values):
    if q == "Q12":
        smooth = [round(sum(values[t-i] for i in range(3))/3, 10) for t in range(k-4, k+1)]
        centre = smooth.pop(2)
        return int(centre < min(smooth))-int(centre > max(smooth))
    assert q == "Q10"
    step = [values[t]-values[t-3] for t in range(k-37, k+1)]
    before, now = [round(step[i]-sum(step[i-36:i])/36, 10) for i in (36, 37)]
    return int(before <= 0 < now)-int(now < 0 <= before)


def verify(work):
    pairs, data = monthly(work/"usmacro")
    original, comparison = [chained({k: v[i] for k, v in pairs.items()}) for i in (0, 1)]
    assert len(original) == len(comparison) == 647
    dates = {r["reference"]: r for r in data}
    g17 = {k: v["board"] for k, v in dates.items()}
    mirror = {k: v["alfred"] for k, v in dates.items()}
    c08 = work/"research"/"c08"/"lead_calendar.csv.gz"
    assert digest(c08) == json.loads((HERE/"manifest.json").read_text())["c08_sha256"][c08.name]
    with gzip.open(c08, "rt") as f:
        old = {(r["month"], r["available"], r["direction"]) for r in csv.DictReader(f)
               if r["series"] == "IP_USA" and r["eligible"] == "1"}
    assert digest(HERE/"discovery_clocks.csv.gz") == json.loads(
        (HERE/"grid_receipt.json").read_text())["sha256"]["discovery_clocks.csv.gz"]
    anchors = {r["release"] for r in rows("episodes.csv") if r["lead"] == "L3" and r["release"]}
    alarms = {r["first_release"] for r in rows("alarm_dates.csv") if r["lead"] == "L3"}
    assigned = {(r["id"], r["turn_1"]): r["sample"] for r in rows("turn_attribution.csv")
                if r["id"] in ("Q10", "Q12") and r["turn_1"]}
    checks = []
    for r in rows("discovery_clocks.csv.gz"):
        if r["signal"] not in ("1382", "1373") or r["eligible"] != "1":
            continue
        q = "Q10" if r["signal"] == "1382" else "Q12"
        ref, pub = date.fromisoformat(r["month"]), date.fromisoformat(r["available"])
        k = index(ref)
        if q == "Q12":
            old.remove((str(ref), str(pub), r["direction"]))
        assert g17[ref] == pub
        a, b = [classify(q, k, v) for v in (original, comparison)]
        assert a == int(r["direction"]), (r["signal"], ref)
        checks.append(dict(id=q, signal=r["signal"], reference=ref, scheduled=pub, alfred=mirror[ref],
                           direction=a, mirror_direction=b, same=int(a == b),
                           l3_assigned=int(q == "Q12" and str(pub) in anchors),
                           l3_first=int(q == "Q12" and str(pub) in alarms),
                           map_use=assigned.get((q, str(pub)), "")))
    assert not old and sum(r["l3_assigned"] for r in checks) == len(anchors)
    return data, checks


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    data, signs = verify(args.work)
    print(len(data), "same-month ratios,", len(signs), "assessments")
    for k in ("same_pair", "same_change_tenth_pp", "overlaps_at_printed_precision", "stamp_gap"):
        print(k, Counter(x[k] for x in data))
    print("Signs", Counter((x["id"], x["same"]) for x in signs))
    for file, records in (("ip_months.csv", data), ("ip_signs.csv", signs)):
        body = serial(records)
        path = HERE/file
        if args.check:
            assert path.read_bytes() == body
        else:
            path.write_bytes(body)


if __name__ == "__main__":
    main()
