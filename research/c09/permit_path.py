"""Audit the publication history and rounding margins of the original Q09 input.

Only the predictor is traced. Each comparison uses exactly the same reference
months. Never substitute a different issue into the scored condition.
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from datetime import date
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from control_dates import encode
from permit_audit import (
    CUT,
    HERE,
    STAMP,
    assigned,
    check,
    history,
    issued,
    month,
    observations,
    rows,
    single_vintage,
    start,
)
from protocol import WORK

LOW = month("1998-01-01")
BEGIN = month("1999-07-01")
LAST = month("2026-10-01")
HALF = Fraction(1, 2)
FLANKS = (0, 1, 3, 4)


def archives(work):
    """Bind every longer query to its original short extract or dated assignment."""
    folder = work / "release-audit" / "standard"
    pins = {
        date.fromisoformat(Path(r["file"]).stem): r
        for r in rows(HERE / "release_inputs.csv.gz")
        if r["file"].startswith("PERMIT/")
    }
    dates = set(pins) | {decision for _, decision, _, _, _, verified in assigned() if verified}
    assert len(pins) == 643 and len(dates) == 654
    panels, files = {}, []
    for path in sorted((work / "permit-path" / "issues").glob("*.json")):
        for url, body in json.loads(path.read_text()).items():
            stamp = parse_qs(urlparse(url).query)["vintage_date"]
            d = date.fromisoformat(stamp[0])
            end = min(month(d) - 1, LAST)
            assert d in dates and d not in panels
            assert url == f"{STAMP}id=PERMIT&vintage_date={d}&cosd={start(LOW)}&coed={start(end)}"
            header = "PERMIT_" + d.strftime("%Y%m%d")
            series = history(body, header)
            assert set(series) == set(range(LOW, max(series) + 1)) and max(series) <= end
            assert all(x.denominator == 1 for x in series.values())
            if d in pins:
                pin = pins[d]
                prior = history(check(folder / pin["file"], pin["sha256"]).read_text(), header)
                assert prior and prior.items() <= series.items()
            panels[d] = series
            files.append(
                dict(
                    issue=d,
                    release=int(d in pins),
                    last=start(max(series)),
                    months=len(series),
                    url=url,
                    sha256=sha256(body.encode()).hexdigest(),
                )
            )
    assert panels.keys() == dates
    for (d, k), short in observations(work / "permit-vintages" / "issues").items():
        # The earliest issue also contains the earlier proxy era.
        assert all(panels[d].get(t) == x for t, x in short.items() if t >= LOW)
    _, latest = issued(work)
    assert panels[CUT].items() <= latest.items()
    return dict(sorted(panels.items())), sorted(files, key=lambda r: r["issue"])


def annual_pairs(panel, k):
    return [(panel[t], panel[t - 12]) for t in range(k - 6, k + 1)]


def change(pair):
    x, y = pair
    return 100 * (x / y - 1)


def assess(pairs):
    """Five trailing means using the seven published changes."""
    assert len(pairs) == 7
    y = list(map(change, pairs))
    sm = [round(sum(y[i : i + 3]) / 3, 10) for i in range(5)]
    middle = sm.pop(2)
    return int(middle < min(sm)) - int(middle > max(sm))


def margins(pairs, side):
    """Smallest oriented flank-minus-centre gap and its lower rounding bound.

    A positive gap favours the assigned turn. Cancel repeated terms first.
    The seven different current months and their year-ago denominators do
    not repeat, so each remaining input can take its own rounding endpoint.
    """
    assert side in (-1, 1) and len(pairs) == 7
    y = []
    for x, z in pairs:
        assert min(x, z) > HALF
        y.append((change((x - HALF, z + HALF)), change((x, z)), change((x + HALF, z - HALF))))
    gaps = []
    for j in FLANKS:
        weights = [side * (int(j <= t < j + 3) - int(2 <= t < 5)) for t in range(7)]
        value = sum(w * v[1] for w, v in zip(weights, y, strict=True)) / 3
        low = sum(w * v[1 - w] for w, v in zip(weights, y, strict=True)) / 3
        assert low <= value
        gaps.append((value, low))
    return min(a for a, _ in gaps), min(b for _, b in gaps)


def published(panels, files):
    first = {}
    for item in files:
        if not item["release"]:
            continue
        d = item["issue"]
        series = panels[d]
        for k in range(max(BEGIN, month(d) - 4), month(d)):
            if k in series:
                first.setdefault(k, (d, series[k], series[k - 12]))
    assert set(first) == set(range(BEGIN, LAST + 1))
    return first


def original(first):
    path = HERE / "discovery_clocks.csv.gz"
    check(path, json.loads((HERE / "grid_receipt.json").read_text())["sha256"][path.name])
    with gzip.open(path, "rt") as f:
        fixed = {}
        for line in f:
            if line.startswith("2378,"):
                _, ref, d, side, eligible = line.split(",")
                if int(eligible):
                    fixed[date.fromisoformat(d)] = (month(ref), int(side))
    latest = {}
    for k in sorted(first):
        if k < BEGIN + 6:
            continue
        stamp = max(first[t][0] for t in range(k - 6, k + 1))
        # Keep only the latest complete assessment when two months arrive together.
        latest[stamp] = k
    assert latest == {t: k for t, (k, _) in fixed.items()} and len(fixed) == 318
    return fixed


def metric(v):
    return f"{float(v):.8f}"


def trace(panels, first):
    fixed = original(first)
    uses = {t: (kind, d, k, side) for kind, d, t, k, side, eligible in assigned() if eligible}
    assert len(uses) == 13
    stop = date(2026, 12, 31)
    assessment, history_rows = [], []
    for stamp, (k, side) in fixed.items():
        frozen = [first[j][1:] for j in range(k - 6, k + 1)]
        assert assess(frozen) == side
        issue = annual_pairs(panels[stamp], k)
        cut = annual_pairs(panels[CUT], k)
        on_issue = assess(issue)
        at_cut = assess(cut)
        assert on_issue == single_vintage(panels[stamp], k) and at_cut == single_vintage(panels[CUT], k)
        kind, decision, as_k, as_side = uses.get(stamp, ("", None, k, side))
        assert (k, side) == (as_k, as_side)
        if decision:
            at_decision = single_vintage(panels[decision], k)
            assert on_issue == side
        else:
            at_decision = ""
        inside = 30 <= (CUT - stamp).days <= 270
        at_end = 30 <= (stop - stamp).days <= 270
        info = dict(
            reference=start(k),
            scheduled=stamp,
            assigned=kind,
            decision=decision,
            frozen=side,
            on_issue=on_issue,
            at_decision=at_decision,
            at_cut=at_cut,
            age_days=(CUT - stamp).days,
            in_cut=int(inside),
            in_december_end=int(at_end),
        )
        for tag, pairs in (("frozen", frozen), ("issue", issue), ("cut", cut)):
            gap, bound = map(metric, margins(pairs, side)) if side else ("", "")
            info[tag + "_gap_pp"] = gap
            info[tag + "_lower_pp"] = bound
        if side:
            assert float(info["frozen_gap_pp"]) > 0
        assessment.append(info)
        if side or inside or at_end:
            previous = None
            for d, panel in panels.items():
                if d < stamp:
                    continue
                sign = single_vintage(panel, k)
                assert sign in (-1, 0, 1)
                if d == stamp or previous != sign or d in {decision, CUT}:
                    history_rows.append(
                        dict(
                            reference=start(k),
                            scheduled=stamp,
                            asof=d,
                            sign=sign,
                            changed=int(previous is not None and sign != previous),
                        )
                    )
                previous = sign
    assert (sum(r["in_cut"] for r in assessment), sum(r["in_december_end"] for r in assessment)) == (7, 8)
    return assessment, history_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=WORK)
    parser.add_argument("--check", action="store_true")
    opt = parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    panels, files = archives(opt.work)
    first = published(panels, files)
    assessment, changes = trace(panels, first)
    print(len(first), "initial observations", Counter(r["frozen"] for r in assessment))
    for filename, records in (
        ("permit_editions.csv.gz", files),
        ("permit_assessments.csv", assessment),
        ("permit_changes.csv", changes),
    ):
        out = HERE / filename
        body = encode(records)
        if opt.check:
            raw = out.read_bytes()
            assert (gzip.decompress(raw) if filename.endswith(".gz") else raw) == body
        else:
            out.write_bytes(gzip.compress(body, mtime=0) if filename.endswith(".gz") else body)
        print(filename, len(records))


if __name__ == "__main__":
    main()
