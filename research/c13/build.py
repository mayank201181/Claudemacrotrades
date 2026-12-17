"""Monthly public-only C13 rebuild on Linux.

    python -m research.c13.build --work "$RUNNER_TEMP/c13"

Inputs, replays, research tables and the only publishable file
(results/forward_table.json) live in separate directories outside git.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from datetime import datetime, timezone
from importlib import import_module
import json
from multiprocessing import get_context
import os
from pathlib import Path
import re
import subprocess
import tarfile
from time import monotonic

from attention.feeds import last_close
from .aggregate import EDITION, SOURCES, build
from .model import Replay, external

PUBLIC = "https://github.com/mayank201181/Claudemacrotrades.git"
EXTRA = {
    "cftc": ["hist.json"],
    "trend": ["labels.json"],
    "analogs": ["index.json", "assets"],
    "countries": ["countries.json", "snapshot.json", "hist"],
    "hybrid": ["hybrid.json"],
}
BOOKS = ("analogs", "countries", "cftc")
CANDLES = ("hybrid", "technicals", "trend", "feeds")


def fetch(inputs, pins=None):
    """Freeze each data branch once. No working tree or executable code from it."""
    inputs.mkdir(parents=True, exist_ok=False)
    git = ["git", "-C", str(inputs.parent / "editions.git")]
    subprocess.run(["git", "init", "--bare", "--quiet", git[-1]], check=True)
    refs = {}
    for tab in SOURCES:
        branch = tab + "-data"
        ref = "refs/heads/" + branch
        if pins is not None:
            ref = pins[branch]
            if not re.fullmatch("[0-9a-f]{40}", ref):
                raise ValueError("Expected a pinned public commit")
        subprocess.run([*git, "fetch", "--no-tags", "--depth=1", "--quiet", PUBLIC, ref], check=True)
        rev = subprocess.check_output([*git, "rev-parse", "--verify", "FETCH_HEAD^{commit}"], text=True).strip()
        refs[branch] = rev
        wanted = [EDITION.get(tab, "attention.json"), *EXTRA.get(tab, [])]
        dest = inputs / branch
        dest.mkdir()
        with subprocess.Popen([*git, "archive", rev, "--", *wanted], stdout=subprocess.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout, mode="r|") as archive:
                for f in archive:
                    if f.isdir():
                        continue
                    if not f.isfile() or not f.name.endswith(".json") or f.size > 50_000_000:
                        raise ValueError("Unexpected file in public edition")
                    archive.extract(f, dest, filter="data")
            proc.stdout.read()
            if proc.wait():
                raise ValueError("Public edition incomplete")
        print(branch, rev, flush=True)
    (inputs / "editions.json").write_text(json.dumps(refs, indent=2, sort_keys=True) + "\n")


def _setup(ctx):
    global _shared
    _shared = ctx


def _run(name):
    # Fork shares the read-only price buffers. Isolate the symbol registry
    # and emitted rows even when the same worker runs two different tabs.
    start = monotonic()
    ctx = Replay(_shared.inputs, _shared.cache, _shared.as_of)
    for field in ("prices", "units", "sources", "bars", "hourly", "missing"):
        setattr(ctx, field, copy(getattr(_shared, field)))
    module = import_module("." + name, package=__package__)
    module.replay(ctx)
    if not ctx.count:
        raise ValueError(f"{name} emitted no observations")
    ctx.save(name)
    print(f"{name}: {ctx.count} candidates in {monotonic()-start:.1f}s", flush=True)


def replay(ctx, workers):
    from . import prices, technical_prices

    os.environ["ATTENTION_REPLAY"] = "1"
    prices.analogs(ctx)
    technical_prices.rates(ctx)
    prices.supplement(ctx)
    for jobs in (BOOKS, CANDLES):
        with ProcessPoolExecutor(max_workers=min(workers, len(jobs)), mp_context=get_context("fork"),
                                 initializer=_setup, initargs=(ctx,)) as pool:
            tasks = [pool.submit(_run, name) for name in jobs]
            if jobs == BOOKS:
                # Use the network wait to score the independent daily books.
                technical_prices.exchanges(ctx)
                technical_prices.spots(ctx)
            for task in tasks:
                task.result()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True, help="new scratch directory outside git")
    parser.add_argument("--pins", type=Path, help="replay the public commits listed in editions.json")
    parser.add_argument("--as-of", help="last completed NY-close weekday, YYYY-MM-DD or earlier")
    parser.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=4)
    parser.add_argument("--measure-only", action="store_true", help="reuse completed same-cutoff scratch replays")
    args = parser.parse_args()
    today = str(last_close(datetime.now(timezone.utc)))
    work = external(args.work)
    ctx = Replay(work / "inputs", work / "cache", args.as_of or today)
    if ctx.as_of > today:
        parser.error("An incomplete market session cannot enter the table")
    if not args.measure_only:
        fetch(ctx.inputs, json.loads(args.pins.read_bytes()) if args.pins else None)
        replay(ctx, args.workers)
    elif args.pins:
        parser.error("A cached measurement cannot change public editions")
    # Load only the outcome tapes actually used by each saved replay.
    ctx = Replay(ctx.inputs, ctx.cache, ctx.as_of)
    build(ctx, (*BOOKS, *CANDLES), work / "results")


if __name__ == "__main__":
    main()
