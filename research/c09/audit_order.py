"""Verify the locked discovery order with the independent public replays only.

The program never changes the shortlist. It reads neither the validation results
nor the as-of flags. The private work directory is the one in README.md.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from audit_archive import highest_scores, read_replay, step_up
from replay_full import FORMAT, HERE, check, digest
from replay_order import all_forward, neighbour_groups, read_inputs, shortlist, utility


def inputs(work, indices, total):
    read_replay(work, "observed", ["rows.bin"])
    read_replay(work, "null", ["leaders.csv"])
    read_replay(work, "blocks", ["stepdown.u16"])
    observed = np.memmap(work / "observed" / "rows.bin", mode="r", dtype=FORMAT)
    exceed = np.memmap(work / "blocks" / "stepdown.u16", mode="r", dtype="<u2")
    assert len(observed) == len(exceed) == total
    maxima = highest_scores(work)
    q = step_up(observed["p"])
    result = np.empty(len(indices), dtype=[("n", "<i2"), ("multi", "<i2"), ("gain", "<f8"),
                                           ("era_pos", "u1"), ("q", "<f8"), ("select", "<f8"),
                                           ("rw", "<f8")])
    for start in range(0, len(indices), 80_000):
        ids = indices[start:start+80_000]
        chunk = result[start:start+len(ids)]
        obs = observed[ids]
        assert (obs["forward"] == 1).all()
        for field in ("n", "multi", "era_pos"):
            chunk[field] = obs[field]
        chunk["gain"] = obs["hits"] - obs["expected"]
        chunk["q"] = q[ids]
        chunk["rw"] = (1.+exceed[ids])/2001.
        score = chunk["gain"]/(chunk["n"]+10)
        chunk["select"] = np.where(obs["rankable"] == 1,
                                   (1001-maxima.searchsorted(score-1.e-12))/1001., 1.)
    return result


def fingerprint(candidates):
    return sha256(candidates.astype("<u4").tobytes()).hexdigest()


def rebuild(work, original=None):
    ledger = check(work / "research" / "c08" / "phase_changes.csv.gz")
    grid, ptr, ids, target, signals, targets = all_forward()
    groups = neighbour_groups(grid, signals, targets, ptr, target)
    x = inputs(work, ids, ledger["cells"])
    order, candidates, terms = utility(grid, ptr, ids, target, signals, targets, groups, x)
    print("Verified scores from", len(ids), "forward cells and", int(groups.max())+1,
          "groups", flush=True)
    extra = {}
    if original is not None:
        del x
        production = read_inputs(original, ids, ledger["cells"])
        prior, earlier, values = utility(grid, ptr, ids, target, signals, targets, groups, production)
        assert fingerprint(earlier) == "6400b8a36a6a9b5e07023def31983085a45115d639fe799537aaf0067ea021b3"
        # Compare ID sets before comparing their values in ascending ID order.
        assert np.array_equal(np.sort(earlier), np.sort(candidates))
        gap = abs(values["utility"]-terms["utility"])
        changed = np.flatnonzero(candidates != earlier)
        delta = abs(values["utility"][prior[changed]]-values["utility"][order[changed]])
        assert max(gap.max(), delta.max(initial=0.)) < 1.e-12
        extra = dict(first_difference=int(changed[0])+1 if len(changed) else None,
                     different_positions=len(changed), max_utility_change=float(gap.max()),
                     max_utility_span=float(delta.max(initial=0.)))
    return order, candidates, terms, extra


def compare(work, original=None):
    order, candidates, terms, extra = rebuild(work, original)
    selected, reasons = shortlist(work, order, candidates, terms)
    # Read the earlier independent order and the immutable proposed list last.
    with (HERE/"replay_order.csv").open() as src:
        previous = list(csv.DictReader(src))
    with (HERE/"shortlist.csv").open() as src:
        locked = list(csv.DictReader(src))
    result = json.loads((HERE/"shortlist_selection.json").read_text())
    names = {"source_limit": "source", "source_family_limit": "source_asset",
             "ticker_limit": "ticker", "joint_limit": "joint", "overlap": "overlap"}
    assert {names[key]: count for key, count in reasons.items()} == result["skipped"]
    assert len(candidates) == result["forward_candidates"]
    assert len(selected) == result["taken"]
    assert selected[-1]["uncapped_rank"] == result["through_rank"]
    if extra.get("first_difference") is not None:
        assert extra["first_difference"] > result["through_rank"]
    error = 0.
    for fresh, original, expected in zip(selected, previous, locked, strict=True):
        assert fresh["cell"] == int(expected["cell"])
        assert fresh["order"] == int(expected["discovery_rank"])
        assert fresh["uncapped_rank"] == int(expected["raw_order"])
        for k, v in fresh.items():
            if isinstance(v, str):
                assert v == original[k]
            else:
                gap = abs(float(v)-float(original[k]))
                assert gap < 1.e-12, (k, fresh["order"], gap)
        error = max(error, abs(float(fresh["utility"]) - float(expected["utility"])))
        assert error < 1.e-12
    assert digest(HERE/"shortlist.csv") == "e991db29b362747cbd3fae1298ef83b306d731b238769d4775c92ac284810c2f"
    return dict(positive_rankable=len(candidates), last_uncapped=result["through_rank"],
                original_ids_and_positions=len(selected), maximum_utility_gap=error,
                onset_month_hashes_matched=len(selected), skipped=dict(reasons),
                eligible_digest=fingerprint(candidates), **extra)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--original", type=Path, help="Optional directory with original discovery binaries")
    args = parser.parse_args()
    print(json.dumps(compare(args.work, args.original), indent=2))
