"""Reconstruct every individual matched date in the public discovery replay.

Read the inputs from replay_binary.py, replay_full.py and replay_blocks.py.
Reuse the identical random variates. No holdout inputs, new tests or trials.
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
from replay_binary import INPUT
from replay_full import HERE, FORMAT, DRAWS, check, digest, ranks, timestamp

FIELDS = ("batch", "cell", "cells", "nonempty", "episodes", "whole_pool", "same_sign",
          "variable", "release_uses", "sets", "date_assignments", "simulated_hits",
          "tail_count", "expected_case_overlap", "observed_case_overlap_sum")


def prepare(work, private):
    ledger = check(work/"research"/"c08"/"phase_changes.csv.gz")
    shortlist = json.loads((HERE/"shortlist_receipt.json").read_text())["sha256"]
    for name in ("shortlist.csv", "sweep_log.csv"):
        assert digest(HERE/name) == shortlist[name]
    original = json.loads((HERE/"discovery_receipt.json").read_text())["sha256"]
    assert digest(HERE/"c09_core.hpp") == original["c09_core.hpp"]
    observed = read_replay(work, "observed", ["rows.bin"])
    blocks = read_replay(work, "blocks", ["episodes.bin"])
    assert not observed["sample"] and observed["cells"] == ledger["cells"]
    assert blocks["observed"] == observed["rows_sha256"]
    assert digest(work/"binary"/"inputs.bin") == INPUT
    ranks(private/"raw.u32")
    assert digest(private/"raw.u32") == digest(work/"observed"/"raw.u32")
    rows = np.memmap(work/"observed"/"rows.bin", dtype=FORMAT, mode="r")
    offsets = np.r_[0, np.cumsum(rows["n"], dtype=np.int64)]
    assert offsets[-1] == blocks["episode_records"]
    with (HERE/"shortlist.csv").open() as f:
        names = {int(r["cell"]): r["id"] for r in csv.DictReader(f)}
    assert len(names) == 20
    (private/"selected.txt").write_text("".join(f"{k}\n" for k in names))
    return rows, offsets, names


def build(private):
    source = HERE/"replay_full.cpp"
    assert digest(source) == "2cecd1177aad32b394cf4cad134f8bab550176a023a2233ee0bd63e18eb7ac45"
    code = source.read_text()
    # Reference count method and original memory layout. The date sampler has
    # its own release cursor, grouping and without-replacement implementation.
    header = "namespace replica {\nusing namespace std;\n"
    header += code[code.index("constexpr int ND"):code.index("using Flags")]
    header += code[code.index("struct alignas(64) Uniform"):code.index("long double choose(")]
    header += code[code.index("struct Output {"):code.index("struct Study {")] + "\n}\n"
    (private/"replica_draws.hpp").write_text(header)
    exe = private/"dates"
    subprocess.run(["g++", "-O3", "-std=c++17", "-march=native", "-Wall", "-Wextra",
                    "-I", private, HERE/"replay_dates.cpp", "-o", exe], check=True)
    return exe


def process(exe, work, rows, offsets, names, batch, first, stop):
    run = subprocess.run([exe, work, str(batch), str(first), str(stop),
                          str(offsets[first]), str(offsets[stop]),
                          exe.parent/"raw.u32", exe.parent/"selected.txt"],
                         check=True, text=True, stdout=subprocess.PIPE)
    output = []
    for line in run.stdout.splitlines():
        row = dict(zip(FIELDS, line.split(","), strict=True))
        idx = int(row["cell"])
        row["id"] = "batch" if idx == -1 else names[idx]
        group = rows[first:stop] if idx == -1 else rows[idx:idx+1]
        assert int(row["cells"]) == len(group)
        assert int(row["batch"]) == batch and np.all(group["batch"] == batch)
        assert int(row["episodes"]) == group["n"].sum()
        assert int(row["nonempty"]) == np.count_nonzero(group["n"])
        assert int(row["sets"]) == DRAWS*int(row["nonempty"])
        assert int(row["date_assignments"]) == DRAWS*int(row["episodes"])
        assert int(row["simulated_hits"]) == group["draw_total"].sum()
        assert int(row["tail_count"]) == group["exceed"].sum()
        assert int(row["whole_pool"]) == int(row["episodes"])-group["free"].sum()
        assert int(row["variable"]) + int(row["same_sign"]) == group["free"].sum()
        assert 0 <= int(row["observed_case_overlap_sum"]) <= int(row["date_assignments"])
        output.append(row)
    return output


def run(work, private, threads):
    assert threads > 0 and not private.resolve().is_relative_to(HERE.parents[1])
    private.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    receipt = {"start": timestamp(), "code": {f: digest(HERE/f) for f in
               ("replay_dates.cpp", "replay_dates.py")}}
    rows, offsets, names = prepare(work, private)
    exe = build(private)
    with (HERE/"sweep_log.csv").open() as f:
        batches = list(csv.DictReader(f))

    def compare(entry):
        batch = int(entry["batch"])
        start, end = int(entry["first_cell"]), int(entry["cumulative_cells"])
        result = process(exe, work, rows, offsets, names, batch, start, end)
        assert result[-1]["cells"] == entry["cells"]
        (private/f"b{batch:02}.json").write_text(json.dumps(result) + "\n")
        print(timestamp(), result[-1], flush=True)
        return result

    with ThreadPoolExecutor(max_workers=threads) as pool:
        all_rows = [row for batch in pool.map(compare, batches) for row in batch]
    summary = [r for r in all_rows if r["id"] == "batch"]
    selected = sorted((r for r in all_rows if r["id"] != "batch"), key=lambda r: r["id"])
    assert [int(r["batch"]) for r in summary] == list(range(1, 17))
    assert [r["id"] for r in selected] == sorted(names.values())
    path = private/"matching.csv"
    with path.open("x") as f:
        writer = csv.DictWriter(f, fieldnames=("id", *FIELDS), lineterminator="\n")
        writer.writeheader()
        writer.writerows(summary + selected)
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
