"""Replay the frozen study from the companion archive in a new directory."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


def run(raw, destination, package, jobs):
    receipt = json.loads((package / "manifest.json").read_text())
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Choose an empty output directory for a clean rebuild")
    destination.mkdir(parents=True, exist_ok=True)
    working = destination / "private"
    working.mkdir()
    (working / "raw").symlink_to(raw.resolve(), target_is_directory=True)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    env["PYTHONPATH"] = str(package) + os.pathsep + env.get("PYTHONPATH", "")
    subprocess.run([sys.executable, "-m", "technicals.data", "--root", str(working),
                    "--mode", "replay", "--as-of", receipt["study_cutoff_utc"]], check=True, cwd=package, env=env)
    subprocess.run([sys.executable, "-m", "technicals.study", "--root", str(package),
                    "--out", str(destination), "--work", str(destination / "shards"),
                    "--bars", str(working / "bars"), "--coverage", str(working / "coverage.csv"),
                    "--jobs", str(jobs)], check=True, cwd=package, env=env)
    for path in (destination / "technicals" / "base_rates.csv", destination / "cells.csv"):
        with path.open("rb") as src:
            digest = hashlib.file_digest(src, "sha256").hexdigest()
        print(digest, path)
    return destination


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--jobs", type=int, default=3)
    args = p.parse_args()
    run(args.raw, args.out.resolve(), Path(__file__).resolve().parents[1], args.jobs)
