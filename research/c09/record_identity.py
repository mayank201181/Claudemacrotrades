"""Compare observed date sets and the fixed rotation inputs, retaining every trial.

Run after the public binary, observed and null replays, with their common
--work directory. --private must be new. --write updates two public summaries.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import io
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from audit_archive import read_replay
from replay_binary import INPUT
from replay_full import HERE, FORMAT, check, digest

GROUPS = ("counts", "members", "complete", "design")
OUTPUT = np.dtype([("expected", "<f8")] + [(k, "<i4") for k in ("design", "counts", "members", "complete")]
                  + [(k, "<u2") for k in "target active pool pool_hits n hits multi support".split()])


def verify(work):
    plan = check(work/"research"/"c08"/"phase_changes.csv.gz")
    assert digest(work/"binary"/"inputs.bin") == INPUT
    obs = read_replay(work, "observed", ["rows.bin"])
    null = read_replay(work, "null", ["leaders.csv", "ties.csv"])
    assert not obs["sample"] and not null["sample"] and plan["cells"] == obs["cells"] == null["records"]
    receipt = json.loads((HERE/"discovery_receipt.json").read_bytes())["sha256"]
    for file in ("c09_core.hpp", "null_top3_b.csv"):
        assert digest(HERE/file) == receipt[file]
    assert null["sha256"]["ties.csv"] == "7cb0b88ac8256e664a73eb713273671ed5c695b1a829d4984bd23514baac157b"


def run(work, private, threads):
    private.mkdir(parents=True, exist_ok=False)
    with (work/"null"/"ties.csv").open() as f, (private/"ties.txt").open("x") as out:
        for r in csv.DictReader(f):
            print(int(r["draw"]), int(r["cell"]), file=out)
    subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-O3", "-fopenmp",
                    HERE/"record_identity.cpp", "-o", private/"core"], check=True)
    subprocess.run(["env", f"OMP_NUM_THREADS={threads}", private/"core", work/"binary"/"inputs.bin",
                    private/"ties.txt", private], check=True)


def entries(work, private):
    assert OUTPUT.itemsize == 40
    audit = np.memmap(private/"records.bin", dtype=OUTPUT, mode="r")
    ref = np.memmap(work/"observed"/"rows.bin", dtype=FORMAT, mode="r")
    assert len(audit) == len(ref) == 11_350_976
    for k in ("active", "pool", "pool_hits", "n", "hits", "multi"):
        assert np.array_equal(ref[k], audit[k]), k
    assert np.allclose(ref["expected"], audit["expected"], rtol=0, atol=1e-12)
    assert np.all((audit["support"] >= ref["n"]) & (audit["support"] <= ref["pool"]))
    # Within-target representative IDs are global cell numbers. Verify
    # nesting explicitly, including empty cells where there is no match.
    for first in range(0, len(audit), 100_000):
        ids = np.arange(first, min(first+100_000, len(audit)))
        reps = audit["design"][ids]
        assert ((reps >= 0) & (reps <= ids)).all()
        assert np.array_equal(audit["design"][reps], reps)
        assert np.array_equal(audit["complete"][reps], audit["complete"][ids])
        assert np.array_equal(audit["target"][reps], audit["target"][ids])
        nonempty = ref["n"][ids] > 0
        for name in GROUPS[:3]:
            assert np.all(audit[name][ids[~nonempty]] == -1)
        active = ids[nonempty]
        for name, coarser in zip(GROUPS[:3], ("target", "counts", "members")):
            v = audit[name][active]
            assert np.all((v >= 0) & (v <= active))
            assert np.array_equal(audit[name][v], v)
            assert np.array_equal(audit[coarser][v], audit[coarser][active])
    return ref, audit


def distinct(ids, labels, positive, anchor=None):
    """Remove copies of the anchor before counting distinct positive neighbours."""
    v = labels[ids]
    copy = 0
    if anchor is not None:
        other = v != labels[anchor]
        copy = int((~other).sum())
        ids, v = ids[other], v[other]
    assert (v >= 0).all()
    # The first representative can come from outside this batch or neighbourhood.
    assert np.array_equal(positive[v], positive[ids])
    unique = np.unique(v)
    return len(unique), int(positive[unique].sum()), copy


def summarize(ref, eq):
    positive = ref["hits"]-ref["expected"] > ref["n"]*1e-12
    base = pd.read_csv(HERE/"sample_reuse.csv", keep_default_na=False)
    neighbours = pd.read_csv(HERE/"neighbour_cells.csv")
    kinds = {"measured": (ref["n"] >= 2) & (ref["multi"] > 0), "rankable": ref["rankable"] == 1,
             "attempted": ref["n"] > 0}
    totals = []
    for row in base.itertuples(index=False):
        anchor = None
        if row.question:
            subset = neighbours[neighbours.id == row.question]
            anchor = subset[subset.anchor].cell.item()
            ids = subset[~subset.anchor & subset.measurable].cell.to_numpy()
        else:
            mask = kinds[row.scope].copy()
            if int(row.batch):
                mask &= ref["batch"] == int(row.batch)
            if row.mode != "both":
                mask &= ref["forward"] == int(row.mode == "forward")
            ids = np.flatnonzero(mask)
        result = dict(batch=row.batch, question=row.question, mode=row.mode,
                      scope="nonempty" if row.scope == "attempted" else row.scope,
                      cells=len(ids), positive=int(positive[ids].sum()))
        assert row.scope == "attempted" or len(ids) == row.cells
        assert result["positive"] == row.positive
        for name in GROUPS:
            total, good, copy = distinct(ids, eq[name], positive, anchor)
            result[name] = total
            result[name+"_positive"] = good
            result[name+"_anchor_copies"] = copy if row.question else ""
        assert result["counts"] == row.matched_unique and result["counts_positive"] == row.matched_positive
        if anchor is None:
            sizes = [result[k] for k in GROUPS]
            assert sizes == sorted(sizes) and sizes[-1] <= len(ids)
        else:
            assert result["counts_anchor_copies"] == int(row.matched_same_as_anchor)
        totals.append(result)
    return totals


def leaders(work, private, eq):
    with (work/"null"/"ties.csv").open() as f:
        scores = {(int(r["draw"]), int(r["cell"])): float(r["score"]) for r in csv.DictReader(f)}
    groups = defaultdict(dict)
    with (private/"leaders.csv").open() as f:
        for fields in csv.reader(f):
            draw, cell, target, design, counts, members, complete, n, hits = map(int, fields[:9])
            expected, score = map(float, fields[9:11])
            dates = set(map(int,fields[11:]))
            assert abs(scores.pop((draw, cell))-score) < 1e-12
            assert abs((hits-expected)/(n+10)-score) < 1e-12 and n == len(dates)
            assert eq["target"][cell] == target and eq["design"][cell] == design
            groups[draw][cell] = dict(target=target, design=design, counts=counts, members=members,
                                      complete=complete, dates=dates, score=score, hits=hits, expected=expected)
    assert not scores and len(groups) == 1001
    result = []
    with (HERE/"null_top3_b.csv").open() as f:
        for draw, row in enumerate(csv.DictReader(f)):
            full = groups[draw]
            cells = [int(row[f"cell_{k}"]) for k in (1, 2, 3)]
            top = [full[k] for k in cells]
            assert draw == int(row["draw"]) and len(set(cells)) == 3
            assert all(abs(r["score"]-float(row[f"rank_{k}"])) < 1e-12 for k, r in enumerate(top, 1))
            dates = [r["dates"] for r in top]
            item = dict(draw=draw, **{f"cell_{i}": k for i, k in enumerate(cells, 1)},
                        n1=len(dates[0]), n2=len(dates[1]), n3=len(dates[2]), union=len(set.union(*dates)),
                        intersection=len(set.intersection(*dates)), with_ties=len(full))
            for prefix, selected in (("", top), ("ties_", list(full.values()))):
                values = [len({r[k] for r in selected}) for k in ("target", *GROUPS)]
                assert values == sorted(values)
                item.update({prefix+k: n for k, n in zip(("target", *GROUPS), values)})
            result.append(item)
            if draw == 0:
                for k in full:
                    print("Observed discovery", k, full[k]["target"], len(full[k]["dates"]),
                          full[k]["hits"], full[k]["expected"], full[k]["design"])
    assert len(result) == 1001
    return result


def save(file, table, write):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(table[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    path = HERE/file
    if write:
        path.write_text(buf.getvalue())
    else:
        assert path.read_text() == buf.getvalue()


def report(work, private, write):
    ref, eq = entries(work, private)
    top = leaders(work, private, eq)
    totals = summarize(ref, eq)
    save("record_identity.csv", totals, write)
    save("leader_identity.csv", top, write)
    print(len(totals), "groups and", len(top), "fixed trios agree.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--private", type=Path, required=True)
    p.add_argument("--threads", type=int, default=2, choices=range(1, 5))
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    verify(args.work)
    run(args.work, args.private, args.threads)
    report(args.work, args.private, args.write)
