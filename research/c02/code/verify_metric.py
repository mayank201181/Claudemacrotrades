"""Independent audit of saved C02 scores. This script cannot make forecasts.

Usage: python verify_metric.py LEDGER_DIR [scores.csv] [candidates.csv]
The named directory must contain development.csv and holdout.csv.
Only the Python standard library and scipy.special are needed.
"""

from __future__ import annotations

import argparse
import csv
import math
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from scipy.special import betaincc


SPLITS = ("development", "development_ex", "holdout", "full", "full_ex")
THIN = {"paye_flash", "paye_revision"}
TOL = 1e-8
MISSING = {"", "na", "n/a", "nan", "none", "null"}
NO = float("nan")


def read(file):
    with Path(file).open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def month(ym):
    year, m = map(int, ym.split("-"))
    if not (1 <= m <= 12 and f"{year:04}-{m:02}" == ym):
        raise ValueError(f"Invalid reference month {ym}")
    return 12 * year + m - 1


def number(x):
    return NO if x is None or x.strip().lower() in MISSING else float(x)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def direction(x):
    return 1 if x > 1e-10 else -1 if x < -1e-10 else 0


def tick(x, payroll):
    # Round the decimal from the ledger itself, including negative half-ties.
    return int((Decimal(str(x)) * (1 if payroll else 10)).quantize(1, rounding=ROUND_HALF_UP))


def dm(candidate, comparator):
    """Two-sided studentised DM using a moving-sum identity for Bartlett(3)."""
    n = len(candidate)
    if n < 5:
        return NO, NO
    delta = {m: comparator[m] ** 2 - e ** 2 for m, e in candidate.items()}
    if min(delta.values()) == max(delta.values()):
        return NO, NO
    mean = math.fsum(delta.values()) / n
    # Sum the squared four-month moving sums, accounting for edge windows
    # and treating missing calendar months as zeros after centring. Each
    # pair separated by j<4 months is then included exactly 4-j times.
    blocks = defaultdict(list)
    for m, d in delta.items():
        for k in range(4):
            blocks[m + k].append(d - mean)
    omega = math.fsum(math.fsum(block) ** 2 for block in blocks.values()) / (4 * n)
    if omega <= 0:
        return NO, NO
    z = mean * math.sqrt((n - 1) / omega)
    p = betaincc(0.5, 0.5 * (n - 1), z * z / (z * z + n - 1))
    return z, float(p)


def bh(test_p):
    """Benjamini-Hochberg via the number of p values below each cutoff."""
    p = {k: v if math.isfinite(v) else 1.0 for k, v in test_p.items()}
    n = len(p)
    adjusted = {q: min(1.0, n * q / sum(x <= q for x in p.values())) for q in p.values()}
    return {k: min(v for q, v in adjusted.items() if q >= x) for k, x in p.items()}


def registry(file):
    models, ends = defaultdict(dict), {}
    for r in read(file):
        name, model = r["target"], r["model"]
        check(model not in models[name], f"Duplicate registry row {name}/{model}")
        models[name][model] = r["role"]
        end = month(r["reference_end"])
        check(ends.setdefault(name, end) == end, f"Differing reference months for {name}")
    return models, ends


def ledgers(directory, models, ends):
    book = defaultdict(dict)
    for split in ("development", "holdout"):
        for row in read(Path(directory) / f"{split}.csv"):
            name, model = row["target"], row["model"]
            m = month(row["origin"])
            key = (name, model, row["origin"])
            check(name in models and model in models[name], f"Unknown ledger row {key}")
            start = month("2016-01" if name == "paye_revised_proxy" else "2012-01")
            check(start <= m < ends[name], f"Outside registered date range {key}")
            check((m >= month("2024-01")) == (split == "holdout"), f"Wrong split {key}")
            f, a, p, e = (number(row[c]) for c in ("forecast", "actual", "previous", "error"))
            check(all(math.isfinite(v) for v in (a, p)), f"Missing actual/prior {key}")
            if math.isnan(f) and name in THIN and model == "seasonal_rw":
                check(math.isnan(e), f"Error without forecast {key}")
                continue
            check(math.isfinite(f) and abs((f - a) - e) <= TOL, f"Inconsistent error {key}")
            if model == "rw":
                check(abs(f - p) <= TOL, f"RW does not equal previous {key}")
            entry = book[name].setdefault(m, (a, p, {}))
            check(max(abs(entry[0] - a), abs(entry[1] - p)) <= TOL, f"Different targets {key}")
            check(model not in entry[2], f"Duplicate ledger row {key}")
            entry[2][model] = f
    for name, variants in models.items():
        observations = book[name]
        if name not in THIN:
            start = month("2016-01" if name == "paye_revised_proxy" else "2012-01")
            check(set(observations) == set(range(start, ends[name])), f"Missing months in {name}")
        for m, (_, prior, forecasts) in observations.items():
            missing = set(variants) - set(forecasts)
            check(not missing or (name in THIN and missing == {"seasonal_rw"}),
                  f"Incomplete ledger {name} month {m} missing {sorted(missing)}")
            if m - 1 in observations:
                check(abs(prior - observations[m - 1][0]) <= TOL,
                      f"Previous print inconsistent for {name} month {m}")
    return book


def select(name, group, data):
    for m, (a, p, forecasts) in sorted(data.items()):
        if group.startswith("development") and m >= month("2024-01"):
            continue
        if group == "holdout" and m < month("2024-01"):
            continue
        if group.endswith("_ex") and month("2020-05") <= m <= month("2021-12"):
            continue
        if not group.startswith("development") and name in THIN and "seasonal_rw" not in forecasts:
            continue
        yield m, (a, p, forecasts)


def metrics(name, model, data):
    err = {}
    raw = rounded = 0
    payroll = name.startswith("paye_")
    for m, (actual, prev, forecasts) in data.items():
        if model not in forecasts:
            continue
        f = forecasts[model]
        err[m] = f - actual
        raw += direction(f - prev) == direction(actual - prev)
        ft, at, pt = (tick(v, payroll) for v in (f, actual, prev))
        rounded += direction(ft - pt) == direction(at - pt)
    n = len(err)
    return err, dict(
        n=n,
        rmse=math.sqrt(math.fsum(x*x for x in err.values()) / n) if n else NO,
        mae=math.fsum(abs(x) for x in err.values()) / n if n else NO,
        hit=rounded/n if n else NO,
        hit_raw=raw/n if n else NO,
        bias=math.fsum(err.values()) / n if n else NO,
    )


def comparison(err, refs, other):
    if not err or other is None:
        return NO, NO, NO
    other_e = refs[other]
    rms = math.sqrt(math.fsum(other_e[m] ** 2 for m in err) / len(err))
    z, p = dm(err, other_e)
    return rms, z, p


def expected_rows(models, book):
    result, pvalues = {}, {}
    for name, variants in models.items():
        lock = None
        for split in SPLITS:
            data = dict(select(name, split, book[name]))
            errs, rows = {}, {}
            for model in variants:
                errs[model], rows[model] = metrics(name, model, data)
            full = {
                model for model, role in variants.items()
                if role == "benchmark" and data and rows[model]["n"] == len(data)
            }
            best = min(full, key=lambda x: (rows[x]["rmse"], x), default=None)
            if split == "development":
                lock = best
            fixed = None if split.startswith("development") else lock
            for model, role in variants.items():
                row = rows[model]
                b, z, p = comparison(errs[model], errs, best)
                l, _, lp = comparison(errs[model], errs, fixed if fixed in full else None)
                key = (split, name, model)
                label = ""
                if role != "benchmark" and split == "holdout":
                    pvalues[key] = p
                    label = "NO EDGE"
                    if row["rmse"] < b:
                        label = "EDGE" if p < 0.10 else "WATCH"
                row.update(role=role, panel_n=len(data), best=best or "", best_rmse=b,
                           dm=z, dm_p=p, locked=fixed or "", locked_rmse=l, locked_p=lp,
                           bh_q=NO, label=label)
                result[key] = row
    for key, q in bh(pvalues).items():
        result[key]["bh_q"] = q
    return result


def audit(directory, scores, candidates):
    models, ends = registry(candidates)
    expected = expected_rows(models, ledgers(directory, models, ends))
    mismatches = []
    count = 0
    for r in read(scores):
        key = r["split"], r["target"], r["model"]
        if key[0] not in SPLITS:
            continue
        check(key in expected, f"Unexpected or duplicate score row {key}")
        for col, want in expected.pop(key).items():
            if col == "panel_n" and col not in r:
                continue
            got = r[col]
            if isinstance(want, str):
                ok = got == want or (not want and got.strip().lower() in MISSING)
            else:
                v = number(got)
                ok = math.isnan(v) if math.isnan(want) else abs(v - want) <= TOL
            if not ok:
                mismatches.append(f"{key} {col}: reported {got!r}, independently computed {want!r}")
        count += 1
    check(not expected, f"Missing scores {list(expected)[:5]}")
    check(not mismatches, f"{len(mismatches)} differences\n" + "\n".join(mismatches[:25]))
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("scores", nargs="?", type=Path)
    parser.add_argument("candidates", nargs="?", type=Path)
    args = parser.parse_args()
    base = Path(__file__).resolve().parent.parent
    n = audit(args.directory, args.scores or base / "scores.csv", args.candidates or base / "candidates.csv")
    print(f"PASS independent audit of {n} rows across {len(SPLITS)} samples, absolute tolerance {TOL:g}")


if __name__ == "__main__":
    main()
