"""Compare the frozen implementations for every discovery cell and draw.

Build the four input folders observed, null, blocks and binary as in README.md.
The only persistent outputs are checksums and one line of diagnostics per batch.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import resource
import subprocess

import numpy as np

from audit_archive import read_replay
from replay_binary import INPUT, WEIGHTS
from replay_full import HERE, FORMAT, check, digest, timestamp
from replay_null import prepare

FIELDS = ("batch", "cells", "rankable", "episode_records",
          *(f"{name}_{suffix}" for name in ("rotation", "state", "bootstrap")
            for suffix in ("defined", "missing", "max_gap")))


def inputs(work, private):
    ledger = check(work/"research"/"c08"/"phase_changes.csv.gz")
    orig = json.loads((HERE/"discovery_receipt.json").read_text())["sha256"]
    for name in ("run_grid.cpp", "c09_core.hpp", "sweep_log.csv"):
        assert digest(HERE/name) == orig[name]
    observed = read_replay(work, "observed", ["rows.bin"])
    null = read_replay(work, "null", ["per_cell.bin"])
    blocks = read_replay(work, "blocks", ["episodes.bin", "innovations.bin"])
    assert not null["sample"] and not observed["sample"]
    assert null["records"] == ledger["cells"] and blocks["observed"] == observed["rows_sha256"]
    for name in ("replay_full.cpp", "replay_null.cpp"):
        assert digest(HERE/name) == null["code"][name]
    assert digest(work/"binary"/"inputs.bin") == INPUT
    assert digest(work/"binary"/"weights.bin") == WEIGHTS
    prepare(private)
    for name in ("rolls.f64", "regimes.csv", "permutations.u8"):
        assert digest(private/name) == digest(work/"null"/name)
    rows = np.memmap(work/"observed"/"rows.bin", dtype=FORMAT, mode="r")
    offsets = np.r_[0, np.cumsum(rows["n"], dtype=np.int64)]
    assert len(rows) == ledger["cells"] and offsets[-1] == blocks["episode_records"]
    return offsets, blocks["bootstrap_statistics"]


def build(private):
    # Extract the two kernels without their outer loops, main routines or writers.
    # Keep the original menu, resampling and score code unchanged.
    prod = (HERE/"run_grid.cpp").read_text().split("void execute(")[0]
    prod = prod.replace("using namespace c09;", "namespace original {\nusing namespace c09;") + "\n}\n"
    full = (HERE/"replay_full.cpp").read_text()
    parser = full[:full.index("void exposures(")]
    parser += full[full.index("struct Output {"):full.index("struct Study {")] + "\n}\n"
    independent = (HERE/"replay_null.cpp").read_text().split("void save(")[0]
    independent = independent.replace('#include "calendar_reader.hpp"', parser) + "\n}\n"
    (private/"vector_kernels.hpp").write_text(prod + independent)
    exe = private/"vectors"
    subprocess.run(["g++", "-O3", "-std=c++17", "-march=native", "-ffp-contract=off", "-fopenmp",
                    "-Wall", "-Wextra", "-I", private, "-I", HERE, HERE/"replay_vectors.cpp", "-lz",
                    "-o", exe], check=True)
    return exe


def process(exe, work, offsets, batch, first, stop):
    run = subprocess.run([exe, HERE, work, str(batch), str(first), str(stop),
                          str(offsets[first]), str(offsets[stop])],
                         check=True, text=True, stdout=subprocess.PIPE)
    row = dict(zip(FIELDS, run.stdout.strip().split(","), strict=True))
    assert int(row["batch"]) == batch and int(row["cells"]) == stop-first
    assert int(row["episode_records"]) == offsets[stop]-offsets[first]
    for name, n in (("rotation", 1000), ("state", 1000), ("bootstrap", 2000)):
        assert int(row[name+"_defined"]) + int(row[name+"_missing"]) == n*(stop-first)
        assert 0 <= float(row[name+"_max_gap"]) < 1.e-12
    return row


def run(work, private, threads):
    assert threads > 0 and not private.resolve().is_relative_to(HERE.parents[1])
    private.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    receipt = {"start": timestamp(), "code": {f: digest(HERE/f) for f in
               ("replay_vectors.py", "replay_vectors.cpp", "replay_binary.py")}}
    offsets, scores = inputs(work, private)
    exe = build(private)
    with (HERE/"sweep_log.csv").open() as f:
        batches = sorted(csv.DictReader(f), key=lambda r: -float(r["seconds"]))
    with (HERE/"replay_null_counts.csv").open() as f:
        counts = {r["batch"]: r for r in csv.DictReader(f)}

    def compare(entry):
        batch = int(entry["batch"])
        start, end = int(entry["first_cell"]), int(entry["cumulative_cells"])
        totals = counts[str(batch)]
        row = process(exe, work, offsets, batch, start, end)
        assert row["cells"] == totals["cells"] == entry["cells"]
        assert row["rankable"] == totals["eligible"] == entry["rankable"]
        assert row["rotation_defined"] == totals["rotations"]
        assert row["state_defined"] == totals["states"]
        (private/f"b{batch:02}.csv").write_text(",".join(row.values()) + "\n")
        print(timestamp(), row, flush=True)
        return row

    with ThreadPoolExecutor(max_workers=threads) as pool:
        results = sorted(pool.map(compare, batches), key=lambda x: int(x["batch"]))
    assert [int(r["batch"]) for r in results] == list(range(1, 17))
    assert sum(int(r["bootstrap_defined"]) for r in results) == scores
    path = private/"vector_check.csv"
    with path.open("x") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    receipt.update(end=timestamp(), sha256=digest(path))
    (private/"receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--private", required=True, type=Path)
    parser.add_argument("--threads", type=int, default=1)
    args = parser.parse_args()
    run(args.work, args.private, args.threads)
