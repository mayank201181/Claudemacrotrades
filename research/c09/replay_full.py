"""Audit C09's frozen discovery calculations, with no rank or transfer inputs.

python research/c09/replay_full.py --work /path/to/work --private /path/to/new/folder

The default audit checks the complete roster. --sample checks just the 195 IDs
frozen with the roster. The binary per-question stream stays in private space.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
PROGRAM = HERE / "replay_full.cpp"
FORMAT = np.dtype([(n, "<f8") for n in "expected p se t sr skew kurt exact_var".split()]
                  + [(n, "<u4") for n in "cell draw_total".split()]
                  + [(n, "<u2") for n in "active pool pool_hits n hits multi free exceed".split()]
                  + [(n, "u1") for n in "era_ok era_pos batch forward rankable".split()]
                  + [("pad", "u1", 3)])
PANEL = {
    "event_masks.csv.gz": "85b59c029a898f40f7bc58d7ff40eb182b34cae6bbbbea715850a3098a85222c",
    "market_signs.csv.gz": "75e278d9a80d542b5a526635dc615e48986f1c07964cd442509f9924f42da612",
    "state_clocks.csv.gz": "b45304b4947cb0ea366333f73e9ca784a2d06a975c6fb81fc59843d3666c6529",
}
DRAWS = 1000
STREAM = b"20261217|C09|Bmatch"
PHASE = "bb29d287c18d47e629e635e6e3fcfc7d96fa6b8c13b3da67eaec86867e634bb4"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def check(phase):
    assert FORMAT.itemsize == 96 and sys.byteorder == "little"
    receipt = json.loads((HERE / "grid_receipt.json").read_text())
    assert receipt["commit"] == "8a0b5f4bd4e482542ac1605c17759f73d12b8a85"
    for name in ("targets.csv", "signals.csv", "common_signals.csv", "discovery_clocks.csv.gz",
                 "common_clocks.csv.gz", "grid.csv.gz", "menus.csv", "audit_cells.csv", "grid.json"):
        assert digest(HERE / name) == receipt["sha256"][name], name
    for name, expected in PANEL.items():
        assert digest(HERE / name) == expected, name
    assert digest(phase) == PHASE
    ledger = json.loads((HERE / "grid.json").read_text())
    assert ledger["cells"] == 11_350_976 and ledger["exposures"] == 525_424
    allowed = set(ledger["discovery"])
    for name in ("signals.csv", "common_signals.csv", "targets.csv"):
        with (HERE / name).open() as f:
            for row in csv.DictReader(f):
                code = row["economy"]
                assert code in allowed
                first = hashlib.sha256(f"C09|{code}".encode()).digest()[0]
                assert code == "USA" or first % 2 == 0
    return ledger


def ranks(path):
    entropy = int.from_bytes(hashlib.sha256(STREAM).digest()[:8], "little")
    stream = np.random.Generator(np.random.PCG64(entropy))
    numbers = stream.integers(2**32, size=(3, 256, DRAWS), dtype=np.uint32)
    numbers.tofile(path)


def replay(work, private, sample=False):
    phase = work / "research" / "c08" / "phase_changes.csv.gz"
    ledger = check(phase)
    assert not private.resolve().is_relative_to(HERE.parents[1])
    private.mkdir(parents=True, exist_ok=False)
    binary = private / "replay"
    output = private / "rows.bin"
    noise = private / "raw.u32"
    stamp = private / "receipt.json"
    compiler = ["g++", "-std=c++17", "-O3", "-march=native", "-Wall", "-Wextra",
                str(PROGRAM), "-o", str(binary), "-lz"]
    seal = {
        "start_utc": timestamp(), "sample": sample, "stream": STREAM.decode(),
        "code": {p.name: digest(p) for p in (PROGRAM, Path(__file__))}, "panel": PANEL,
        "phase": PHASE, "grid": digest(HERE / "grid.json"),
        "compiler": subprocess.check_output(["g++", "--version"], text=True).splitlines()[0],
        "numpy": np.__version__,
    }
    stamp.write_text(json.dumps(seal, indent=2) + "\n")
    subprocess.run(compiler, check=True)
    ranks(noise)
    invocation = [binary, HERE, phase, noise]
    if sample:
        invocation.append(HERE / "audit_cells.csv")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with output.open("xb") as out:
        subprocess.run(invocation, stdout=out, check=True)
    seal["end_utc"] = timestamp()
    seal["peak_kib"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    expected = 195 if sample else ledger["cells"]
    assert output.stat().st_size == FORMAT.itemsize * expected
    seal["cells"] = expected
    seal["rows_sha256"] = digest(output)
    stamp.write_text(json.dumps(seal, indent=2) + "\n")
    print(stamp.read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--private", required=True, type=Path)
    parser.add_argument("--sample", action="store_true")
    params = parser.parse_args()
    replay(params.work, params.private, params.sample)
