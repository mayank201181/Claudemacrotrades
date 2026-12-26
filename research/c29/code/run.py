"""Rebuild C29 from the committed event sources and the public market archives.

Use a writable C29_WORK outside the checkout. See ../README.md for input
vintages, market-specific gaps and the independent source collectors.
"""

from __future__ import annotations
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STAGES = ["ledger", "markets", "panel", "study", "reporting", "pairs", "charts", "verify"]


def execute(module, *args):
    t = time.monotonic()
    print("Starting", module, *args, flush=True)
    env = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join([str(ROOT), str(HERE), os.getenv("PYTHONPATH", "")]),
        PYTHONDONTWRITEBYTECODE="1",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
    )
    subprocess.run(
        [sys.executable, "-u", str(HERE / (module + ".py")), *args], env=env, cwd=ROOT, check=True
    )
    print(f"Finished {module} {' '.join(args)} ({time.monotonic() - t:.1f}s)", flush=True)


def job(block):
    execute("market_data", block)
    if block == "equity":
        execute("market_data", "shares")


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument(
        "--rebuild-schedules",
        action="store_true",
        help="Regenerate the event CSVs produced in code/. See sources/ for separate data collectors.",
    )
    p.add_argument("--from-stage", choices=STAGES, default=STAGES[0])
    p.add_argument("--to-stage", choices=STAGES, default=STAGES[-1])
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    if args.rebuild_schedules:
        for source in [
            "anchors",
            "bond_events",
            "rbnz",
            "commodity_events",
            "equity_events",
            "more_equities",
            "expiry",
            "notices",
        ]:
            execute(source)
    if STAGES.index(args.from_stage) > STAGES.index(args.to_stage):
        p.error("Invalid stage order")
    for k in STAGES[STAGES.index(args.from_stage) : STAGES.index(args.to_stage) + 1]:
        if k == "markets":
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                list(pool.map(job, ["equity", "rates", "fx", "commodity"]))
        else:
            execute(k)


if __name__ == "__main__":
    main()
