"""From the repository root, replay entirely from a verified external cache.

    python -m research.c44.run --work /absolute/work --out /absolute/report
    # Add --fetch on a new machine after obtaining the pinned git objects.
"""
from __future__ import annotations

import argparse
import gc
from pathlib import Path

from . import curves, external, inputs, markets, physical
from .export import deliver
from .study import Study


def run(work, out, fetch=False):
    if work.resolve().is_relative_to(inputs.ROOT):
        raise ValueError("Use an external download directory")
    print("Reading physical histories and positions", flush=True)
    raw = physical.load(work, not fetch)
    raw.update(external.load(work, not fetch))
    cot = inputs.positions(work, not fetch)
    print("Validating dated deliveries and daily bars", flush=True)
    contracts = inputs.contracts(work, not fetch)
    marks = markets.load(work, not fetch)
    markets.export_z(marks, work)
    panel = {k: curves.Market.other(k, f) for k, f in marks.items()
             if f.attrs["role"] != "range audit only"}
    panel.update(curves.build(contracts, work, panel["EURUSD"]))
    panel.update(curves.hours(contracts, panel))
    del contracts
    gc.collect()
    print("Beginning registered replay", flush=True)
    study = Study(panel, raw, cot, *inputs.events())
    results = study.run()
    deliver(study, results, marks, work, out)
    print("Wrote", len(results[0]), "registered comparisons to", out, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    run(args.work, args.out, args.fetch)
