"""Pin public inputs and replay C01's original code. Run at the repository root."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache"
CACHE.mkdir(exist_ok=True)
REPO = ROOT.parents[1]
END = pd.Timestamp("2026-12-16")
SEED = 20261217
DRAWS = 1000
STUDY = "DESCRIPTIVE"
REFS = ROOT / "revisions.json"
C01 = CACHE / "pinned" / "research" / "c01"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def record():
    refs = git("for-each-ref", "--format=%(refname:short) %(objectname)", "refs/remotes/origin")
    d = {name.split("/", 1)[1]: rev for name, rev in (row.split() for row in refs.decode().splitlines())}
    assert d["main"] == "ed9ce0e3b785bc97c8fbfaba76cda49ada7b192d"
    with REFS.open("x") as f:
        f.write(json.dumps(d, indent=2, sort_keys=True) + "\n")


def blob(ref, path):
    rev = json.loads(REFS.read_text())[ref]
    return git("show", rev + ":" + path)


def stage():
    """Materialize exactly the C01 files used here, never in the public tree."""
    C01.mkdir(exist_ok=True, parents=True)
    for name in ("macro.py macro_calendar.py macro_cpi_events.csv macro_current_dates.csv "
                 "cot_timing.py cot.py cash.py features.py design.py assemble.py").split():
        target = C01 / name
        original = blob("astra/c01-regime-signals", "research/c01/" + name)
        if not target.exists():
            target.write_bytes(original)
        if target.read_bytes() != original:
            raise ValueError(f"Unexpected C01 bytes for {name}")
    sys.path[:0] = [str(C01), str(C01.parents[1]), str(REPO)]


def macro():
    stage()
    import macro as old
    root = CACHE / "c01_macro"
    raw = old.Raw(root, "fetch")
    try:
        old.fed(raw)
        old.growth(raw, old.inflation(raw))
    finally:
        raw.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("record", "stage", "macro"))
    args = parser.parse_args()
    globals()[args.action]()
