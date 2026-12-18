"""Build the grids from prepared inputs in a fresh external directory."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import time

import numpy as np
import pandas as pd

from research.c13.model import external
from . import prepare, shuffle
from .controls import DAILY

ORDER = ("joint", "technicals", "leg_a", "leg_b", "combined", "pooled_multi",
         "single", "countries", "trend", "cftc", "scanner", "moves", "analogs")


def compile_programs(folder):
    folder = external(folder)
    folder.mkdir(exist_ok=True, parents=True)
    for name in ("scan", "simulate"):
        cpp = Path(__file__).with_name(name + ".cpp")
        subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-pedantic", "-O3", str(cpp),
                        "-lz", "-o", str(folder / name)], check=True)


def run_part(root, part, *, program=None):
    start = time.monotonic()
    print(part, "started", flush=True)
    for name in (program,) if program else ("scan", "simulate"):
        subprocess.run([root / "scratch" / name, root, part], check=True)
        print(part, name, f"{time.monotonic()-start:.1f}s", flush=True)


def inputs(root):
    if (prepare.EVENT.itemsize != 152 or DAILY.itemsize != 80 or shuffle.DRAWS != 500
            or not np.little_endian):
        raise ValueError("Python/C++ schema or endianness mismatch")
    spec = pd.read_csv(root / "scratch" / "contracts.csv")
    if ((spec.n2 <= 0) | (spec.n5 > spec.n2) | (spec.n10 > spec.n5)).any():
        raise ValueError("Daily replay incomplete. Inspect coverage before running official grids.")
    if (root / "scratch" / "daily.bin").stat().st_size != spec.n2.sum()*DAILY.itemsize:
        raise ValueError("Truncated daily controls")
    prepare.build(root)
    shuffle.build(root)
    if len(pd.read_csv(root / "scratch" / "unshufflable.csv")):
        raise ValueError("Unshufflable contract-years. Inspect before running official grids.")


def build(root, workers=3, prepared=False, parts=None, program=None):
    root = external(root)
    if not prepared:
        inputs(root)
    compile_programs(root / "scratch")
    if not parts and set(pd.read_csv(root / "results" / "cells.csv").part) != set(ORDER):
        raise ValueError("Unexpected partition")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(run_part, root, name, program=program) for name in parts or ORDER]
        for task in jobs:
            task.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--prepared", action="store_true", help="Reuse this run's verified input binaries")
    parser.add_argument("--parts", choices=ORDER, nargs="+")
    parser.add_argument("--program", choices=["scan", "simulate"])
    build(**vars(parser.parse_args()))
