"""Independent replay of frozen discovery rotations and regime permutations.

Example: python research/c09/replay_null.py --work "$C09_WORK" --private "$DRAWS"
Use --sample for a quick comparison of just the 195 prespecified IDs.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import resource
import subprocess

import numpy as np

from replay_full import HERE, check, digest, timestamp

CPP = HERE / "replay_null.cpp"
SOURCE = HERE / "replay_full.cpp"
RECORD = np.dtype([("score", "<f8")] +
                  [(k, "<u2") for k in ("rot_n", "rot_ex", "perm_n", "perm_ex")])
N = 1000
FAMILIES = {
    "spx": ["bull", "bear", "dd10", "dd15", "dd20"],
    "fed": ["hiking", "cutting", "pause"],
    "vix": ["high_vix", "low_vix"],
    "ip": ["ip_pos", "ip_nonpos"],
    "slope": ["slope_pos", "slope_nonpos"],
    "ma": ["above_ma", "below_ma"],
    "rv": ["high_rv", "low_rv"],
}


def generator(*args):
    preimage = "|".join(["20261217", "C09", *args]).encode()
    return np.random.Generator(np.random.PCG64(int.from_bytes(sha256(preimage).digest()[:8], "little")))


def prepare(private):
    import gzip
    from collections import Counter
    # Repeated transforms reuse one uniform series. A later sample boundary
    # changes the length and therefore the displacement, never the stream.
    by_name = {}
    with (HERE / "signals.csv").open() as source, (private / "rolls.f64").open("xb") as out:
        for j, row in enumerate(csv.DictReader(source)):
            assert int(row["signal"]) == j
            key = row["series"]
            if key not in by_name:
                by_name[key] = generator("Bshift", key).random(N)
            by_name[key].tofile(out)
    sizes = Counter()
    with gzip.open(HERE / "state_clocks.csv.gz", "rt") as file:
        for row in csv.DictReader(file):
            sizes[row["state"], row["symbol"], row["start"]] += row["value"] != "-1"
    family = {code: group for group, names in FAMILIES.items() for code in names}
    with (private / "permutations.u8").open("xb") as out, (private / "regimes.csv").open("x") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["state", "symbol", "year", "chunks"])
        for (code, symbol, year), length in sorted(sizes.items()):
            chunks = (length+11)//12
            assert chunks < 256
            writer.writerow([code, symbol, year, chunks])
            source = generator("Bstate", family[code], year, symbol)
            np.array([source.permutation(chunks) for _ in range(N)], dtype=np.uint8).tofile(out)


def run(work, private, sample):
    phase = work / "research" / "c08" / "phase_changes.csv.gz"
    ledger = check(phase)
    assert digest(SOURCE) == "2cecd1177aad32b394cf4cad134f8bab550176a023a2233ee0bd63e18eb7ac45"
    assert not private.resolve().is_relative_to(HERE.parents[1])
    private.mkdir(parents=True, exist_ok=False)
    receipt = dict(start=timestamp(), sample=sample, grid=digest(HERE / "grid.json"),
                   code={p.name: digest(p) for p in (SOURCE, CPP, Path(__file__))})
    stamp = private / "receipt.json"
    stamp.write_text(json.dumps(receipt, indent=2) + "\n")
    # Include the replicator's own sealed parser and fixed eligibility clock
    # only. No production implementation is imported.
    prefix, mark, _ = SOURCE.read_text().partition("void exposures(")
    assert mark
    (private / "calendar_reader.hpp").write_text(prefix + "}\n")
    prepare(private)
    binary = private / "null_check"
    subprocess.run(["g++", "-std=c++17", "-O3", "-march=native", "-Wall", "-Wextra",
                    "-I", str(private), str(CPP), "-lz", "-o", str(binary)], check=True)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    subprocess.run([binary, HERE, phase, private, "sample" if sample else "full"], check=True)
    count = 195 if sample else ledger["cells"]
    assert (private / "per_cell.bin").stat().st_size == count * RECORD.itemsize
    assert (private / "detail.f64").stat().st_size == 195 * 2 * N * 8
    files = ("per_cell.bin", "detail.f64", "leaders.csv", "ties.csv")
    receipt.update(end=timestamp(), records=count,
                   peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                   sha256={k: digest(private / k) for k in files})
    stamp.write_text(json.dumps(receipt, indent=2) + "\n")
    print(stamp.read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--private", required=True, type=Path)
    parser.add_argument("--sample", action="store_true")
    flags = parser.parse_args()
    run(flags.work, flags.private, flags.sample)
