"""Compare two completed discovery streams without opening any rank or holdout file.

Pass --private with the directory made by replay_full.py, --production with
the fixed-width discovery input file, --work with the staged input root and
--out with a new report directory.
The comparator never imports or executes the discovery sweep implementation.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

from replay_full import DRAWS, FORMAT, HERE, digest

# Deliberately expose only counts, unadjusted statistics and era/eligibility flags.
FLOATS = ["expected", "p", "t", "sr", "skew", "kurt", "se"]
INTS = ["active", "n", "hits", "multi", "free", "pool", "pool_hits",
        "era_ok", "era_pos", "rankable"]
REFERENCE = np.dtype({"names": FLOATS + INTS, "itemsize": 128,
                      "formats": ["<f8"] * len(FLOATS) + ["<i4"] * len(INTS),
                      "offsets": [*range(0, 56, 8), *range(64, 100, 4), 120]})
TOLERANCE = 1e-12
CHUNK = 65_536


def write_csv(path, rows):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for r in rows:
            writer.writerow({k: format(float(v), ".14g") if isinstance(v, float) else v
                             for k, v in r.items()})


class Agreement:
    """Track absolute error before rounding and missing masks separately."""
    def __init__(self, tag):
        self.tag = tag
        self.shared = dict.fromkeys(FLOATS + INTS, 0)
        self.mask = dict.fromkeys(FLOATS + INTS, 0)
        self.maxima = dict.fromkeys(FLOATS + INTS, 0.)
        self.failures = dict.fromkeys(FLOATS + INTS, 0)
        self.cells = self.mismatches = 0

    def compare(self, x, y):
        self.cells += len(x)
        any_error = np.zeros(len(x), bool)
        for field in FLOATS + INTS:
            left, right = x[field], y[field]
            if field in FLOATS:
                assert not np.isinf(left).any() and not np.isinf(right).any()
                different = np.isnan(left) != np.isnan(right)
                mask = np.isfinite(left) & np.isfinite(right)
                self.mask[field] += int(np.count_nonzero(different))
                self.shared[field] += int(np.count_nonzero(mask))
                error = np.where(mask, np.abs(left - right), 0.)
                bad = different | (error > TOLERANCE)
            else:
                self.shared[field] += len(left)
                error = np.abs(left.astype(np.int64) - right)
                bad = error != 0
            self.maxima[field] = max(self.maxima[field], float(error.max()))
            self.failures[field] += int(np.count_nonzero(bad))
            any_error |= bad
        self.mismatches += int(np.count_nonzero(any_error))
        return np.flatnonzero(any_error)

    def merge(self, other):
        self.cells += other.cells
        self.mismatches += other.mismatches
        for field in self.shared:
            self.shared[field] += other.shared[field]
            self.mask[field] += other.mask[field]
            self.failures[field] += other.failures[field]
            self.maxima[field] = max(self.maxima[field], other.maxima[field])

    def rows(self):
        for field in self.shared:
            yield dict(batch=self.tag, cells=self.cells, field=field, both_defined=self.shared[field],
                       both_missing=self.cells - self.shared[field] - self.mask[field],
                       missing_disagreements=self.mask[field], max_abs_error=self.maxima[field],
                       tolerance=TOLERANCE if field in FLOATS else 0,
                       total_disagreements=self.failures[field])


class Simulation:
    """Summarise finite Monte Carlo discrepancies without regarding cells as independent."""
    def __init__(self, size):
        self.errors = np.zeros((3, size))
        self.p = np.zeros(size)
        self.var_mean = np.zeros(size)
        self.measured = np.zeros(size, bool)
        self.qualified = np.zeros(size, bool)
        self.forward = np.zeros(size, bool)

    def add(self, block, x):
        n = x["n"].astype(float)
        support = n > 0
        assert np.all(x["draw_total"] <= n * DRAWS)
        assert np.all(x["exceed"] <= DRAWS)
        assert np.all((x["p"] >= 0) & (x["p"] <= 1))
        assert np.all(x["exact_var"] >= 0)
        assert np.all(x["hits"] <= n) and np.all(n <= x["active"])
        assert np.all(x["active"] <= x["pool"])
        assert np.all(x["multi"] <= x["free"]) and np.all(x["free"] <= n)
        assert np.array_equal(x["rankable"], (n >= 10) & (x["multi"] >= 5))
        assert np.all((x["era_pos"] & ~x["era_ok"]) == 0)
        assert np.all((x["forward"] == 1) | (x["era_ok"] == 0))
        assert np.all(x["p"][~support] == 1)
        # Degenerate conditional laws can never create simulation noise.
        fixed = support & (x["exact_var"] == 0)
        assert np.all(x["exceed"][fixed] == DRAWS)
        assert np.all(x["draw_total"][fixed] == DRAWS * x["expected"][fixed])
        self.measured[block] = support
        self.qualified[block] = x["rankable"]
        self.forward[block] = x["forward"]
        self.p[block] = x["p"]
        safe_n = np.maximum(n, 1.)
        self.var_mean[block] = x["exact_var"] / safe_n ** 2 / DRAWS
        self.errors[0, block] = (x["draw_total"] / DRAWS - x["expected"]) / safe_n
        self.errors[1, block] = x["exceed"] / DRAWS - x["p"]
        self.errors[2, block] = (1 + x["exceed"]) / (DRAWS + 1) - x["p"]

    def summarize(self, batch, label, subset, locations):
        denominator = len(subset)
        ids = subset & self.measured[locations]
        count = int(np.count_nonzero(ids))
        if not count:
            return
        p = self.p[locations][ids]
        # The first two estimators are unbiased. The third adds a pseudocount.
        for j, name in enumerate(("matched_rate", "raw_tail", "plus_one_tail")):
            bias = 0.
            if j == 0:
                target_mse = self.var_mean[locations][ids].mean()
            elif j == 1:
                target_mse = (p * (1 - p)).mean() / DRAWS
            else:
                bias = (1 - p).mean() / (DRAWS + 1)
                target_mse = ((DRAWS * p + (1 - p)) * (1 - p)).mean() / (DRAWS + 1) ** 2
            delta = self.errors[j, locations][ids]
            absolute = np.abs(delta)
            quantiles = np.quantile(absolute, [.5, .90, .95, .99], method="linear")
            yield dict(batch=batch, scope=label, estimator=name,
                       universe=denominator, measured_cells=count,
                       draws_per_cell=DRAWS, simulated_samples=count * DRAWS,
                       mean_error=float(delta.mean()), expected_mean_error=float(bias),
                       rmse=float(np.sqrt(np.square(delta).mean())),
                       expected_rmse=float(np.sqrt(target_mse)),
                       mean_absolute_error=float(absolute.mean()),
                       p50_abs=float(quantiles[0]), p90_abs=float(quantiles[1]),
                       p95_abs=float(quantiles[2]), p99_abs=float(quantiles[3]),
                       max_abs=float(absolute.max()))

    def global_summaries(self):
        all_rows = slice(None)
        for label, mask in (("measurable", self.measured), ("rankable", self.qualified),
                            ("event", ~self.forward), ("forward", self.forward),
                            ("exact_below_0.05", self.p < .05),
                            ("interior_tail", (self.p > 0) & (self.p < 1))):
            yield from self.summarize("all", label, mask, all_rows)


def compare(private, production, out, phase_file):
    assert sys.byteorder == "little"
    seal = json.loads((private / "receipt.json").read_text())
    ledger = json.loads((HERE / "grid.json").read_text())
    count = ledger["cells"]
    assert count == seal["cells"] == 11_350_976 and not seal["sample"]
    for name, expected in seal["code"].items():
        assert digest(HERE / name) == expected
    source = private / "rows.bin"
    assert digest(source) == seal["rows_sha256"]
    assert source.stat().st_size == count * FORMAT.itemsize
    assert production.stat().st_size == count * REFERENCE.itemsize
    out.mkdir(parents=True, exist_ok=False)
    audit = Agreement("all")
    placebo = Simulation(count)
    by_batch, mc, issues = [], [], {}
    offset = 0
    with source.open("rb") as tape, production.open("rb") as ref:
        for panel in ledger["batches"]:
            group = Agreement(panel["batch"])
            stop = offset + panel["cells"]
            for start in range(offset, stop, CHUNK):
                length = min(stop - start, CHUNK)
                segment = slice(start, start + length)
                x = np.fromfile(tape, FORMAT, count=length)
                y = np.fromfile(ref, REFERENCE, count=length)
                assert np.array_equal(x["cell"], np.arange(start, start + length))
                assert np.all(x["batch"] == group.tag)
                placebo.add(segment, x)
                for i in group.compare(x, y):
                    if len(issues) < 10_000:
                        c = int(x["cell"][i])
                        issues[c] = x[i].copy(), y[i].copy()
            assert group.cells == panel["cells"]
            assert int(placebo.forward[offset:stop].sum()) == panel["forward"]
            by_batch.extend(group.rows())
            mc.extend(placebo.summarize(group.tag, "measurable", placebo.measured[offset:stop],
                                        slice(offset, stop)))
            audit.merge(group)
            print(f"Batch {group.tag} checked {group.cells} rows with {group.mismatches} differences")
            offset = stop
    assert offset == count and audit.cells == count
    write_csv(out / "replay_full_agreement.csv", [*audit.rows(), *by_batch])
    write_csv(out / "replay_full_mc.csv", [*placebo.global_summaries(), *mc])
    print(f"All batches, {audit.cells} rows, {audit.mismatches} rows outside tolerance")
    print(f"{placebo.measured.sum()} measured, {placebo.qualified.sum()} rankable")
    if audit.mismatches:
        # Preserve the absolute-tolerance failures. Check standardized moments
        # separately against rational arithmetic, without dropping a row.
        if any(audit.failures[k] for k in INTS + ["p", "expected", "se", "t"]):
            raise ValueError("Discrepancy in counts, tails or bootstrap inputs")
        if any(audit.mask.values()) or audit.mismatches != len(issues):
            raise ValueError("Different missing masks or more than 10,000 cells to review")
        if digest(phase_file) != seal["phase"]:
            raise ValueError("Different phase file supplied for the precision review")
        from replay_full_precision import review
        del placebo
        detail = list(review(issues, phase_file, TOLERANCE))
        write_csv(out / "replay_full_precision.csv", detail)
        print("Rational review written for all affected cells")
        return audit.mismatches
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--production", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if compare(args.private, args.production, args.out,
               args.work / "research" / "c08" / "phase_changes.csv.gz"):
        print("Inspect the reported above-tolerance differences before relying on this replay")
