"""Post-seal comparisons for independent order, neighbours and discovery outcomes.

The order is formed in replay_order.py, which never loads a proposed order.
Here we compare that sealed order and the independently calculated factors
with the main discovery run. No transfer or active-condition file is used.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from replay_order import (HERE, TOL, all_forward, digest, neighbour_groups, read_inputs,
                          utility)
from replicate_b import run as raw_replay


def full_order(work, receipt):
    ds = work / "discovery"
    layout, ptr, ids, target, signals, targets = all_forward()
    labels = neighbour_groups(layout, signals, targets, ptr, target)
    total = json.loads((HERE / "grid.json").read_text())["cells"]
    x = read_inputs(work, ids, total)
    ranking, approved, factors = utility(layout, ptr, ids, target, signals, targets, labels, x)
    ordered_sha = hashlib.sha256(approved.astype("<u4").tobytes()).hexdigest()
    assert ordered_sha == receipt["ordered_ids_uint32le_sha256"]
    unfiltered = (x["n"] >= 2) & (x["multi"] >= 1)
    rankable = (x["n"] >= 10) & (x["multi"] >= 5)
    positive = x["gain"] > x["n"] * TOL
    near = np.load(ds / "near.npy", mmap_mode="r")
    for key, included in (("measured", unfiltered), ("positive", unfiltered & positive),
                          ("strong", rankable), ("strong_positive", rankable & positive)):
        counts = np.bincount(labels[included], minlength=int(labels.max())+1)
        for start in range(0, len(ids), 131072):
            loc = slice(start, start + 131072)
            reconstructed = counts[labels[loc]] - included[loc].astype(int)
            assert np.array_equal(near[key][ids[loc]], reconstructed), (key, start)
    print(f"All four neighbour counts agree across {len(ids):,} prospective cells")
    primary = np.load(ds / "utility.npy", mmap_mode="r")[ids]
    universe = np.flatnonzero(primary > 0)
    assert np.array_equal(ids[universe], np.sort(approved))
    ordered = universe[np.lexsort((ids[universe], -x["n"][universe], -primary[universe]))]
    difference = np.abs(primary[np.searchsorted(ids, approved)] - factors["utility"][ranking])
    assert np.max(difference) <= TOL
    print(f"Eligible set {len(approved):,}, max absolute utility difference {difference.max():.8g}")
    apart = np.flatnonzero(approved != ids[ordered])
    print(f"Differences in uncapped positions {len(apart)}")
    if len(apart):
        print(f"First difference at position {apart[0]+1}, last at {apart[-1]+1}")
        displacement = np.abs(primary[ordered][apart] - factors["utility"][ranking][apart])
        print(f"Largest gap at a different position {displacement.max():.12g}")
        assert displacement.max() <= TOL
        inspected = receipt["selected"] + sum(receipt["skipped"].values())
        assert apart[0] + 1 > inspected



def selected(work, folder):
    reference = pd.read_csv(work / "discovery" / "locked_questions.csv", float_precision="round_trip")
    audit = pd.read_csv(folder / "replay_order.csv", float_precision="round_trip")
    assert np.array_equal(reference.cell, audit.cell)
    for left, right in (("order", "discovery_rank"), ("uncapped_rank", "raw_order"),
                        ("instrument", "market"), ("family", "target_family"),
                        ("n", "n_episodes"), ("multi", "multiyear"), ("neighbours", "neighbours"),
                        ("positive", "agree"), ("rankable_neighbours", "rankable_neighbours"),
                        ("positive_rankable", "rankable_agree")):
        assert np.array_equal(audit[left], reference[right]), left
    for field in ("selection_p", "bh_q", "rw_p", "utility"):
        assert np.max(np.abs(audit[field] - reference[field])) <= TOL, field
    print(f"All {len(audit)} positions confirmed, worst utility gap "
          f"{max(abs(audit.utility-reference.utility)):.10g}")
    return reference


def observations(work, new_directory, original):
    # Return to native prices and historical clocks, separate from the
    # signed panels used for the utility and month-overlap check.
    raw_replay(work, new_directory, original.cell.tolist())
    replay = pd.read_csv(new_directory / "independent.csv", float_precision="round_trip")
    assert np.array_equal(original.cell, replay.cell)
    for left, right in (("n", "n_episodes"), ("observed", "n_events"),
                        ("free", "multiyear"), ("hits", "hits"), ("pool", "n_base")):
        assert np.array_equal(replay[left], original[right]), left
    for left, right in (("p", "placebo_p"), ("hit", "hit_rate"),
                        ("matched", "matched"), ("base", "base")):
        assert np.max(np.abs(replay[left]-original[right])) <= TOL, left
    assert np.max(np.abs(replay.lift-original.lift_pp/100)) <= TOL
    with np.load(new_directory / "independent.npz") as draws:
        assert np.array_equal(draws["cell"], replay.cell)
        cut = replay.score.to_numpy()[:, None]-TOL
        for key, size, tail in (("shift", "rotation_n", "marginal_rotation_p"),
                                ("state", "state_perm_rankable", "state_perm_p")):
            data = draws[key]
            valid = np.ones(len(data), bool) if key == "shift" else original.state.ne("all").to_numpy()
            finite = np.isfinite(data).sum(axis=1)
            p = ((data >= cut).sum(axis=1)+1)/1001
            assert np.array_equal(finite[valid], original[size].to_numpy()[valid])
            assert np.max(np.abs(p[valid]-original[tail].to_numpy()[valid])) <= TOL
    print(f"Verified {len(replay)} raw discovery replays with their row-level placebos")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--order", required=True, type=Path)
    parser.add_argument("--recheck", required=True, type=Path)
    options = parser.parse_args()
    receipt = json.loads((options.order / "receipt.json").read_text())
    assert digest(options.order / "replay_order.csv") == receipt["table_sha256"]
    assert digest(HERE / "replay_order.py") == receipt["script_sha256"]
    full_order(options.work, receipt)
    rows = selected(options.work, options.order)
    observations(options.work, options.recheck, rows)
