"""Compare independent C09 null draws with the completed discovery computation.

The resampling code runs separately. This programme first validates its receipt.
For each disagreement in the recorded leaders it checks the other cell against
the corresponding independently reconstructed draw, including numerical ties.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import numpy as np

from replay_full import HERE, digest
from replay_null import N, RECORD

TOL = 1e-12
METRICS = ("rot_n", "rot_ex", "perm_n", "perm_ex")
# Only the unadjusted hit count, opportunity count, matched expectation and
# multiyear status plus these four simulation counts are used from this file.
PRODUCTION = np.dtype({"itemsize": 128,
                       "names": ["expected", "n", "hits", "multi", *METRICS],
                       "formats": ["<f8"] + ["<i4"] * 7,
                       "offsets": [0, 68, 72, 76, 100, 104, 108, 112]})


def load_table(name):
    with name.open(newline="") as file:
        return list(csv.DictReader(file))


def write_table(name, items):
    with name.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(items[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(items)


def validate(private):
    receipt = json.loads((private / "receipt.json").read_text())
    assert receipt["grid"] == digest(HERE / "grid.json")
    for key, value in receipt["sha256"].items():
        assert digest(private / key) == value
    for key, value in receipt["code"].items():
        assert digest(HERE / key) == value
    assert (private / "per_cell.bin").stat().st_size == receipt["records"] * RECORD.itemsize
    return receipt


def sample(work, private):
    ids = np.array([int(r["cell"]) for r in load_table(HERE / "audit_cells.csv")])
    assert (ids[1:] > ids[:-1]).all()
    examples = np.fromfile(private / "detail.f64", dtype="<f8").reshape(len(ids), 2, N)
    with np.load(work / "discovery" / "sample.npz") as data:
        indices = np.argsort(data["cell"])
        assert np.array_equal(ids, data["cell"][indices])
        for j, field in enumerate(("shift", "state")):
            computed, reference = examples[:, j], data[field][indices]
            assert np.array_equal(np.isnan(computed), np.isnan(reference))
            delta = np.abs(computed - reference)
            maximum = np.nanmax(delta)
            print(f"{field} audit slots {delta.size}, defined {np.isfinite(delta).sum()}, "
                  f"largest absolute difference {maximum:.8g}")
            assert maximum <= TOL


def leaders(private, out):
    proposed = load_table(HERE / "null_top3_b.csv")
    reconstructed = load_table(private / "leaders.csv")
    assert len(proposed) == len(reconstructed) == N+1
    ties = defaultdict(dict)
    for row in load_table(private / "ties.csv"):
        ties[int(row["draw"])][int(row["cell"])] = float(row["score"])
    maxima = []
    details, changed = [], []
    for j, (own, main) in enumerate(zip(reconstructed, proposed, strict=True)):
        assert int(own["draw"]) == int(main["draw"]) == j
        if j:
            maxima.append(float(own["rank_1"]))
        ids = [int(own[f"cell_{k}"]) for k in range(1, 4)]
        assert len(set(ids)) == 3
        max_gap = 0.
        switched = 0
        for k in range(1, 4):
            replay_id = ids[k-1]
            main_id = int(main[f"cell_{k}"])
            a, b = float(own[f"rank_{k}"]), float(main[f"rank_{k}"])
            assert abs(a-b) <= TOL and ties[j][replay_id] == a
            other = ties[j].get(main_id)
            assert other is not None, (j, main_id)
            assert abs(other-a) <= TOL and abs(other-b) <= TOL
            max_gap = max(max_gap, abs(a-b))
            if replay_id != main_id:
                switched += 1
                changed.append(dict(draw=j, rank=k, independent_cell=replay_id, original_cell=main_id,
                                    score=a, original_score=b, independently_rescored_original=other,
                                    abs_gap_on_same_clock=abs(a-other)))
        sum_diff = abs(float(own["sum3"])-float(main["sum3"]))
        assert sum_diff <= TOL
        third = float(own["rank_3"])
        assert all(v >= third-TOL for v in ties[j].values())
        details.append(dict(draw=j, max_abs_score_difference=max_gap, abs_sum_difference=sum_diff,
                            cell_differences=switched, cells_at_or_above_third=len(ties[j])))
    write_table(out / "replay_null_draws.csv", details)
    if changed:
        write_table(out / "replay_null_ties.csv", changed)
    print(f"Leader ID differences {len(changed)}, max absolute score gap "
          f"{max(r['max_abs_score_difference'] for r in details):.8g}, max sum gap "
          f"{max(r['abs_sum_difference'] for r in details):.8g}")
    return np.sort(np.asarray(maxima))


def aggregate(x, y, selected, sorted_maxima):
    available = (y["n"] >= 10) & (y["multi"] >= 5)
    values = (y["hits"]-y["expected"])/(y["n"]+10)
    delta = np.where(available, np.abs(x["score"]-values), 0.)
    differs = np.isfinite(x["score"]) != available
    assert np.array_equal(np.isnan(x["score"]), ~np.isfinite(x["score"]))
    assert np.all(x["rot_ex"] <= x["rot_n"]) and np.all(x["perm_ex"] <= x["perm_n"])
    assert np.all(x["perm_n"] <= N) and np.all(x["rot_n"] <= N)
    # The first row in null_top3_b is observed and does not enter the empirical tail.
    extremes = np.where(available, N-np.searchsorted(sorted_maxima, x["score"]-TOL), N)
    flags = {name: x[name] != y[name] for name in METRICS}
    flags.update(select_ex=extremes != selected, eligibility=differs, score=delta > TOL)
    totals = dict(cells=len(x), eligible=int(available.sum()),
                  rotations=int(x["rot_n"].sum()), rotation_exceedances=int(x["rot_ex"].sum()),
                  states=int(x["perm_n"].sum()), state_exceedances=int(x["perm_ex"].sum()),
                  selection_exceedances=int(extremes.sum()), max_abs_score_difference=float(delta.max()))
    for name, mismatch in flags.items():
        totals[name+"_differences"] = int(mismatch.sum())
    return totals, flags


def merge(stats):
    keys = stats[0].keys()
    return {key: (max(item[key] for item in stats) if key.startswith("max_")
                  else sum(item[key] for item in stats)) for key in keys}


def counts(work, private, out, sorted_maxima):
    ledger = json.loads((HERE / "grid.json").read_text())
    adjusted = np.load(work / "discovery" / "adjusted.npy", mmap_mode="r")
    assert len(adjusted) == ledger["cells"]
    summaries = []
    affected = []
    offset = 0
    with (private / "per_cell.bin").open("rb") as ours, \
            (work / "discovery" / "universe.bin").open("rb") as reference:
        for group in ledger["batches"]:
            tag = group["batch"]
            chunks = []
            stop = offset + group["cells"]
            while offset < stop:
                end = min(stop, offset+100_000)
                rows = np.fromfile(ours, RECORD, count=end-offset)
                original = np.fromfile(reference, PRODUCTION, count=end-offset)
                selected = adjusted["select_ex"][offset:end]
                assert len(rows) == len(original) == len(selected) == end-offset
                stats, masks = aggregate(rows, original, selected, sorted_maxima)
                for name, mask in masks.items():
                    if stats[name+"_differences"] and len(affected) < 5000:
                        affected.extend(dict(cell=int(i)+offset, field=name)
                                        for i in np.flatnonzero(mask)[:5000-len(affected)])
                chunks.append(stats)
                offset = end
            summaries.append(merge(chunks))
            assert summaries[-1]["cells"] == group["cells"] and tag == len(summaries)
        assert not ours.read(1) and not reference.read(1) and offset == ledger["cells"]
    combined = merge(summaries)
    summary = [dict(batch="all", **combined)]
    summary.extend(dict(batch=k, **s) for k, s in enumerate(summaries, start=1))
    write_table(out / "replay_null_counts.csv", summary)
    print(combined)
    if affected:
        write_table(out / "private_ids.csv", affected)
        raise ValueError("Review discovery-null differences")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--private", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    sealed = validate(args.private)
    sample(args.work, args.private)
    if not sealed["sample"]:
        if not args.out:
            parser.error("Please supply --out for the full comparison")
        args.out.mkdir(parents=True, exist_ok=False)
        maxima = leaders(args.private, args.out)
        counts(args.work, args.private, args.out, maxima)
