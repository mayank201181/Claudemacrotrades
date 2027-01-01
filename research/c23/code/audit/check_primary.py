"""Verify the public results from the dated arms and shift draws, with Python alone.

No provider histories required. The full-data audit verifies the draws themselves.
Use --before to read the pre-correction dated entries and draws from git as well.
"""

import argparse
import csv
import gzip
import io
import math
import subprocess
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import fmean, stdev

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = "4778297ddc7a40207b5a729ccc56be8eac90caad"


def load(file, old=False):
    if old:
        raw = subprocess.check_output(["git", "show", f"{ORIGINAL}:research/c23/{file}"], cwd=ROOT)
    else:
        raw = (ROOT / file).read_bytes()
    if file.endswith(".gz"):
        raw = gzip.decompress(raw)
    return csv.DictReader(io.StringIO(raw.decode()))


def near(published, expected):
    assert math.isclose(float(published), expected, abs_tol=2e-7, rel_tol=2e-7), (published, expected)


def recover(test, side, h, cells, result):
    paired = test == "C"
    sign = 1 if side == "low" else -1
    by_arm = []
    for arm in "ab":
        pool = cells[test, side, arm]
        kept = [r for r in pool if int(r["used" + h])]
        dates = {(r["market"], r["start"]): r for r in kept}
        assert len(dates) == len(kept) == int(result["n_" + arm])
        by_arm.append(dates)
    if paired:
        assert by_arm[0].keys() == by_arm[1].keys()
        assert sum(by_arm[0][k]["entry"] == by_arm[1][k]["entry"] for k in by_arm[0]) == int(
            result["same_close"]
        )
    diff = match = 0.0
    clustered = Counter()
    for arm, direction, entries in zip("ab", (1, -1), by_arm):
        rows = list(entries.values())
        wins = {k: int(sign * float(r["s" + h]) > 0) for k, r in entries.items()}
        near(result["raw_" + arm], fmean(wins.values()))
        near(result["base_" + arm], fmean(float(r["normal" + h]) for r in rows))
        near(result["mean_s_" + arm], sign * fmean(float(r["s" + h]) for r in rows))
        months = Counter(r["entry"][:7] for r in rows)
        near(result["months_" + arm], len(months))
        near(result["eff_" + arm], len(rows) ** 2 / sum(y * y for y in months.values()))
        excess = {k: wins[k] - float(r["normal" + h]) for k, r in entries.items()}
        adjusted = fmean(excess.values())
        diff += direction * adjusted
        for k, r in entries.items():
            clustered[r["entry"][:7]] += direction * (excess[k] - adjusted) / len(rows)
        comparable = [
            wins[k] - float(r["match" + h])
            for k, r in entries.items()
            if r["match" + h] and (not paired or all(group[k]["match" + h] for group in by_arm))
        ]
        assert len(comparable) == int(result["matched_n_" + arm])
        near(result["matched_excess_" + arm], fmean(comparable))
        match += direction * fmean(comparable)
    near(result["effect"], diff)
    near(result["matched_gap"], match)
    n = len(clustered)
    assert n == int(result["clusters"])
    near(result["cluster_se"], math.sqrt(sum(x * x for x in clustered.values()) * n / (n - 1)))


def check(old=False, wide=False):
    prefix = "one_atr/" if wide else ""
    data = list(load(prefix + "primary.csv", old))
    keys = {(r["test"], r["side"], r["h"]) for r in data}
    assert len(data) == 18 and keys == set(product("BCE", ("low", "high"), ("2", "5", "10")))
    cells = defaultdict(list)
    for r in load(prefix + "primary_dates.csv.gz", old):
        cells[r["test"], r["side"], r["arm"]].append(r)
    for result in data:
        recover(result["test"], result["side"], result["h"], cells, result)
    if wide:
        assert all(k not in data[0] for k in ("q", "p", "grade"))
        return
    draws = list(load("placebo.csv.gz", old))
    assert len(draws) == 2000
    p = []
    for result in data:
        key = "_".join(result[k] for k in ("test", "side", "h"))
        null = [float(row[key]) for row in draws]
        near(result["placebo_sd"], stdev(null))
        # Draws and observed contrasts use the same published precision.
        threshold = abs(float(result["effect"]))
        p.append((1 + sum(abs(x) >= threshold for x in null)) / 2001)
        near(result["p"], p[-1])
    best = 1.0
    for rank, i in reversed(list(enumerate(sorted(range(18), key=p.__getitem__), 1))):
        best = min(best, 18 * p[i] / rank)
        r = data[i]
        near(r["q"], best)
        cut = best <= 0.1 and float(r["effect"]) > 0
        both = min(float(r[x]) for x in ("early", "late")) > 0
        match = min(float(r[x]) for x in ("matched_gap", "matched_excess_a")) > 0
        expected = "D" if float(r["effect"]) < 0 else "CCBA"[sum([cut, both, match])]
        assert expected == r["grade"]
    return [row["shift"] for row in draws]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", action="store_true", help="Also verify the original git revision")
    args = parser.parse_args()
    shifts = check()
    check(wide=True)
    print("Verified both published panels, 18 p values, q values and grades.")
    if args.before:
        assert shifts == check(old=True)
        check(old=True, wide=True)
        print("Verified both earlier panels and identical rotation schedules.")
