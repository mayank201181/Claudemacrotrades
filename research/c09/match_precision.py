"""Integer audit of the original one-sided matched tails on all B cells.

Rebuild each stratified law from integer date counts in replay_blocks.py.
The original archives, selection, validation and score definitions remain fixed.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from functools import lru_cache
import json
from math import comb, gcd, ulp
from multiprocessing import get_context
from pathlib import Path

import numpy as np

from replay_blocks import EPISODE
from replay_full import FORMAT, HERE, digest

RESULT = np.dtype([("p", "<f8"), ("reject_mass", "<f8"), ("minimum", "<f8"),
                   ("sign", "i1")])


@lru_cache(maxsize=250_000)
def polynomial(size, good, k):
    """Unnormalised probabilities, one integer per possible number of successes."""
    assert 0 < k <= size and 0 <= good <= size
    values = [comb(good, h)*comb(size-good, k-h) for h in range(k+1)]
    assert sum(values) == comb(size, k)
    common = gcd(*values)
    return tuple(v//common for v in values)


def law(labels):
    # Every selected date contributes its whole stratum's margins. Equal
    # margins from distinct strata are indistinguishable but independent.
    # Their multiplicity is the count of these records divided by k.
    coefficient = [1]
    den = 1
    for code, count in Counter(labels).items():
        size, good, k = code >> 24, (code >> 8) & 65535, code & 255
        copies, remainder = divmod(count, k)
        assert not remainder and copies
        factor = polynomial(size, good, k)
        for _ in range(copies):
            den *= sum(factor)
            if k == 1:
                a, b = factor
                coefficient = [a*i + b*j for i, j in zip(coefficient+[0], [0]+coefficient)]
            else:
                out = [0]*(len(coefficient)+k)
                for j, weight in enumerate(factor):
                    if weight:
                        for i, val in enumerate(coefficient):
                            out[i+j] += val*weight
                coefficient = out
    assert len(coefficient) == len(labels)+1 and sum(coefficient) == den
    return coefficient, den


def tail(labels, hits):
    weights, den = law(labels)
    assert weights[hits] > 0
    numerator = sum(weights[hits:])
    # Compare integers directly at the strict 1/20 boundary.
    relation = 20*numerator - den
    reject = 0
    minimum = 0
    for probability in reversed(weights):
        if probability and minimum == 0:
            minimum = probability
        if 20*(reject + probability) >= den:
            break
        reject += probability
    assert minimum > 0
    return numerator/den, reject/den, minimum/den, (relation > 0) - (relation < 0)


def float_tie(labels, hits):
    """Recreate c09_core.hpp binary64 operations for a *known* exact boundary.

    A single draw in each of several equal-margin strata is ordered by
    appearance. For larger draws, a repeated margin must refer to one
    stratum only, otherwise its first-occurrence order would be ambiguous.
    """
    def accumulate(seq):
        # C++ std::accumulate, not Python 3.12's compensated sum.
        total = 0.
        for x in seq:
            total += x
        return total

    c = [1.] + [0.]*len(labels)
    old = 0
    seen = set()
    freq = Counter(labels)
    for code in labels:
        size, good, k = code >> 24, (code >> 8) & 65535, code & 255
        if k > 1:
            assert freq[code] == k
            if code in seen:
                continue
            seen.add(code)
        low, high = max(0, k-size+good), min(good, k)
        if (low, high) == (0, 1):
            p = good*k/size
            for j in range(old+1, 0, -1):
                c[j] = c[j]*(1-p) + c[j-1]*p
            c[0] *= 1-p
        elif high > 0:
            mode = min(high, max(low, (k+1)*(good+1)//(size+2)))
            mass = [0.]*(high+1)
            mass[mode] = 1.
            for j in range(mode, high):
                mass[j+1] = mass[j]*(good-j)*(k-j)/((j+1)*(size-good-k+j+1))
            for j in range(mode, low, -1):
                mass[j-1] = mass[j]*j*(size-good-k+j)/((good-j+1)*(k-j+1))
            z = accumulate(mass)
            mass = [value/z for value in mass]
            for b in range(old+high, -1, -1):
                c[b] = accumulate(mass[j]*c[b-j] for j in range(max(low, b-old), min(high, b)+1))
        old += k
    assert old == len(labels)
    return (accumulate(c[hits:]) - .05)/ulp(.05)


def worker(params):
    work, destination, first, stop, start, index = params
    cells = np.memmap(work/"observed"/"rows.bin", mode="r", dtype=FORMAT)
    tape = np.memmap(work/"blocks"/"episodes.bin", mode="r", dtype=EPISODE)
    assert EPISODE.itemsize == 8 and EPISODE.fields["selected"][1] == 3
    # High five bytes of each little-endian record are k, good and size.
    position = start
    out = destination / f"b{index:02d}.bin"
    with out.open("xb") as f:
        for lo in range(first, stop, 32_768):
            block = cells[lo:min(stop, lo+32_768)]
            n, hits = block["n"].tolist(), block["hits"].tolist()
            end = position+sum(n)
            labels = (tape[position:end].view("<u8") >> 24).tolist()
            position = end
            cursor = 0
            records = []
            for k, h in zip(n, hits):
                records.append(tail(labels[cursor:cursor+k], h))
                cursor += k
            assert cursor == len(labels)
            chunk = np.asarray(records, dtype=RESULT)
            assert np.allclose(chunk["p"], block["p"], atol=1e-12, rtol=0)
            chunk.tofile(f)
    print("Integer law verified for batch", index, "rows", stop-first, flush=True)
    return index, digest(out)


def audit(work, directory, threads):
    receipt = json.loads((HERE/"archive_audit.json").read_text())
    observed = work/"observed"/"rows.bin"
    records = work/"blocks"/"episodes.bin"
    assert digest(observed) == receipt["observed_digest"]
    assert digest(records) == receipt["bootstrap_replay"]["sha256"]["episodes.bin"]
    cells = np.memmap(observed, mode="r", dtype=FORMAT)
    with (HERE/"sweep_log.csv").open() as src:
        batches = list(csv.DictReader(src))
    jobs = []
    offset = 0
    for row in batches:
        first, stop = int(row["first_cell"]), int(row["cumulative_cells"])
        batch = int(row["batch"])
        assert (cells["batch"][first:stop] == batch).all()
        jobs.append((work, directory, first, stop, offset, batch))
        offset += int(cells["n"][first:stop].sum())
    assert offset * EPISODE.itemsize == records.stat().st_size
    with get_context("spawn").Pool(threads) as pool:
        hashes = dict(pool.map(worker, sorted(jobs, key=lambda j: j[2]-j[3]), chunksize=1))
    values = []
    for job in jobs:
        i = job[-1]
        file = directory/f"b{i:02d}.bin"
        assert digest(file) == hashes[i]
        values.append(np.fromfile(file, dtype=RESULT))
    result = np.concatenate(values)
    assert len(result) == len(cells) == receipt["cells"]
    assert np.array_equal(result["p"] < .05, result["sign"] < 0)
    assert np.array_equal(result["p"] == .05, result["sign"] == 0)
    critical = (np.arange(1, len(cells)+1)/len(cells)) * .10
    assert not (np.sort(result["p"]) <= critical).any()
    counts, boundaries = [], []
    for batch in range(len(batches)+1):
        if batch:
            job = jobs[batch-1]
            lo, hi = job[2:4]
            old = int(batches[batch-1]["matched_05"])
        else:
            lo, hi = 0, len(cells)
            old = sum(int(x["matched_05"]) for x in batches)
        x, r = cells[lo:hi], result[lo:hi]
        flags = (("all", np.ones(len(x), bool)), ("event", x["forward"] == 0),
                 ("forward", x["forward"] == 1), ("rankable", x["rankable"] == 1))
        for scope, mask in flags:
            if not mask.any():
                continue
            chosen = r[mask]
            strict = int((chosen["sign"] < 0).sum())
            raw = old if scope == "all" else ""
            counts.append(dict(batch=batch, scope=scope, cells=len(chosen),
                strict_below_05=strict, exactly_05=int((chosen["sign"] == 0).sum()),
                sealed_float_below_05=raw, sealed_minus_strict=old-strict if scope == "all" else "",
                possible_below_05=int((chosen["reject_mass"] > 0).sum()),
                expected_below_05=round(float(chosen["reject_mass"].sum()), 8),
                bh_10_first_cut_possible=int((chosen["minimum"] <= critical[0]).sum())))
    ends = np.cumsum(cells["n"], dtype=np.int64)
    tape = np.memmap(records, mode="r", dtype=EPISODE)
    for idx in np.flatnonzero(result["sign"] == 0):
        x = cells[idx]
        end = ends[idx]
        labels = (tape[end-int(x["n"]):end].view("<u8") >> 24).tolist()
        distance = float_tie(labels, int(x["hits"]))
        assert distance.is_integer() and abs(distance) <= 2
        assert distance >= 0 or not x["rankable"]
        boundaries.append(dict(cell=idx, batch=x["batch"], mode="forward" if x["forward"] else "event",
                               n=x["n"], hits=x["hits"], multiyear=x["multi"],
                               rankable=x["rankable"], exact_p="1/20", binary64_ulp=int(distance)))
    for entry in counts:
        if entry["scope"] == "all":
            lost = sum(r["binary64_ulp"] < 0 for r in boundaries
                       if entry["batch"] in (0, r["batch"]))
            assert lost == entry["sealed_minus_strict"]
    for name, table in (("matched_exact", counts), ("matched_boundary", boundaries)):
        with (directory/(name+".csv")).open("x", newline="") as f:
            writer = csv.DictWriter(f, table[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
    print(json.dumps(counts[:4], indent=2))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    assert not args.private.resolve().is_relative_to(HERE.parents[1]) and args.threads > 0
    args.private.mkdir(parents=True, exist_ok=False)
    audit(args.work, args.private, args.threads)
