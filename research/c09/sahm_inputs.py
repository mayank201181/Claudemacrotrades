"""Reconstruct the real-time Sahm input from individual unemployment vintages.

The source ledger, C08 lag convention and turns are fixed. This check uses
no market returns or validation files and never fills a missing report.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date
from decimal import Decimal
import gzip
import io
from pathlib import Path

from curve_vintages import parse
from protocol import HERE, WORK, digest
from replay_releases import vintage
from survey_vintages import URL, direction, index, load_inputs, start
from turn_attribution import rows

SOURCE = "SAHMREALTIME"
BEGIN = date(1970, 1, 1)
END = date(2026, 11, 1)


def indicator(values, month):
    # Work with tenths and integer sums. The current three months are
    # compared with 12 *prior* overlapping three-month periods.
    periods = range(month-14, month+1)
    if not all(k in values for k in periods):
        return None
    v = [values[k]*10 for k in periods]
    assert all(x == int(x) for x in v)
    sums = [sum(v[i:i+3]) for i in range(13)]
    return round(Decimal(int(sums[12]-min(sums[:12])))/30, 2)


def originals(work):
    root = work/"release-audit"/"standard"
    files = {}
    for r in rows("release_inputs.csv.gz"):
        file = r["file"]
        if file in ("dates/50.txt", "fred/SAHMREALTIME.csv", "fred/PAYEMS.csv") or file.startswith("PAYEMS/"):
            path = root/file
            assert digest(path) == r["sha256"]
            files[file] = path
    _, first = vintage(files, "PAYEMS", 50, 30)
    clock = {t: d for t, d in first.items() if BEGIN <= t <= END}
    assert set(clock) == {start(k) for k in range(index(BEGIN), index(END)+1)}
    header, *body = files["fred/SAHMREALTIME.csv"].read_text().splitlines()
    assert header == "observation_date,"+SOURCE
    return clock, {index(t): x for t, x in parse(body).items()}


def official(work):
    # Separately check the most recent value in the archived indicator
    # releases once the indicator itself existed.
    pins = {r["url"]: r["sha256"] for r in rows("survey_inputs.csv.gz")
            if r["series"] == SOURCE and r["stage"] == "scheduled"}
    issues = {}
    for (code, d, t), (url, sha, values) in load_inputs(work/"survey-audit"/"issues").items():
        if code == SOURCE:
            assert pins.pop(url) == sha and t not in issues
            issues[t] = d, values[index(t)]
    assert not pins and len(issues) == 81
    return issues


def build(work, folder):
    clock, raw = originals(work)
    direct = official(work)
    inputs = load_inputs(folder)
    turns = {date.fromisoformat(r["reference"]): r for r in rows("survey_vintages.csv") if r["id"] == "Q15"}
    later = {date.fromisoformat(r["month"]): r for r in rows("common_clocks.csv.gz") if r["signal"] == "2474"}
    assert len(turns) == 670 and len(later) == 598
    calculated, history, result = {}, {}, []
    for t, issue in sorted(clock.items()):
        k = index(t)
        url, sha, values = inputs.pop(("UNRATE", issue, t))
        assert url == f"{URL}?id=UNRATE&vintage_date={issue}&cosd={start(k-14)}&coed={t}"
        assert t < issue and set(values) <= set(range(k-14, k+1))
        missing = sorted(set(range(k-14, k+1)) - values.keys())
        est = indicator(values, k)
        if est is not None:
            assert k in raw
            calculated[k] = est
        history[k] = None if est is None or k not in raw else int(raw[k] == est)
        record = turns.pop(t, None)
        original = reconstructed = same_inputs = None
        decision = None
        if record:
            assert record["scheduled"] == str(issue)
            original = int(record["sealed_sign"])
            assert original == direction("2474", raw, k)
            reconstructed = direction("2474", calculated, k)
            if reconstructed is not None:
                same_inputs = sum(history[m] for m in range(k-6, k+1))
            decision = record["decision_dates"]
        common = later.pop(t, None)
        if common:
            assert record and date.fromisoformat(common["available"]) == issue
            assert original == int(common["direction"])
        if t in direct:
            day, value = direct[t]
            assert record and day == issue and value == raw[k]
        result.append(dict(reference=t, scheduled=issue, observations=len(values),
                           missing="|".join(str(start(m)) for m in missing),
                           source_present=int(k in raw), official_issue=int(t in direct),
                           agrees=history[k], clock_1970=int(bool(record)), clock_1976=int(bool(common)),
                           original_direction=original, reconstructed_direction=reconstructed,
                           equal_inputs=same_inputs, decision=decision, url=url, sha256=sha))
    assert not turns and not later and not inputs and direct.keys() <= clock.keys()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=WORK)
    parser.add_argument("--issues", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Run without optimization")
    result = build(args.work, args.issues or args.work/"sahm-audit"/"issues")
    print("Reference months", Counter(r["agrees"] for r in result))
    for field in ("clock_1970", "clock_1976", "decision"):
        subset = [r for r in result if r[field]]
        print(field, len(subset), Counter("missing" if r["reconstructed_direction"] is None else
              "same" if r["original_direction"] == r["reconstructed_direction"] else "changed" for r in subset))
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(result[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(result)
    path = HERE/"sahm_history.csv.gz"
    if args.check:
        assert gzip.decompress(path.read_bytes()) == out.getvalue().encode()
    else:
        path.write_bytes(gzip.compress(out.getvalue().encode(), mtime=0))


if __name__ == "__main__":
    main()
