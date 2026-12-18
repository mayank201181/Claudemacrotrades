"""Rebuild daily C13 controls once per outcome-year, including signed joint strikes.

The replay is a private scratch intermediate. Never include its price or return
arrays in the data branch. Only the event-to-contract keys and coverage counts
are needed to audit which calendar is used.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.model import external
from research.c13.outcomes import Outcomes
from research.c14 import baseline, prices, sample


def contracts(c13, c14):
    """Use the exact C13 tape, not a cross-tab ticker or the unordered pair name."""
    events = pd.concat([sample.read(c13, "events.csv", "event")[["map", "entry_date"]],
                        sample.read(c14, "changes.csv", "event")[["map", "entry_date"]]],
                       verify_integrity=True)
    maps = sample.read(c13, "mapping.csv", "map")
    legs = sample.read(c13, "joint_events.csv", "event")
    if set(events.index[events["map"].map(maps.role).eq("joint")]) != set(legs.index):
        raise ValueError("Missing or unpaired joint terms")
    spec = events["map"].map(maps.outcome).rename("a").to_frame()
    spec["year"] = events.entry_date.str[:4].astype(int)
    for side in ("a", "b"):
        spec.loc[legs.index, side] = legs["map_" + side].map(maps.outcome)
        for k in ("side_", "strike_"):
            spec.loc[legs.index, k + side] = legs[k + side]
    if spec.a.isna().any() or (spec.b.notna() != spec.side_a.notna()).any():
        raise ValueError("Unmapped contract")
    # Factorize deterministically in archived event order. Added combined
    # signals reuse a source event and cannot alter the permutation universe.
    ids, _ = pd.factorize(pd.MultiIndex.from_frame(spec), sort=False)
    ids = pd.Series(ids + 1, index=events.index, name="contract")
    unique = spec.assign(contract=ids).drop_duplicates("contract").set_index("contract")
    if not unique.index.equals(pd.RangeIndex(1, len(unique)+1)):
        raise ValueError("Unexpected contract order")
    return ids, unique


def asset(row):
    if pd.isna(row.b):
        return row.a
    return ((row.a, int(row.side_a), row.strike_a),
            (row.b, int(row.side_b), row.strike_b))


# Native little-endian C++ record. Include the session itself for diagnostics.
DAILY = np.dtype([("contract", "<i4"), ("day", "<i4"), ("paths", "<f8", (3, 3))])


def daily(contract, tape, year):
    """Same paired σ paths as C14. A truncated end only drops its missing horizons."""
    paths = baseline.paths(tape, year)
    days = paths[2][:, 0].astype(np.int32)
    records = np.empty(len(days), dtype=DAILY)
    records["contract"] = contract
    records["day"] = days
    records["paths"] = np.nan
    for j, h in enumerate(HORIZONS):
        ix = days.searchsorted(paths[h][:, 0])
        if not np.array_equal(days[ix], paths[h][:, 0]):
            raise ValueError("A longer daily path lacks a short endpoint")
        records["paths"][ix, j] = paths[h][:, 1:]
    return records


def build(root, tapes=None):
    root = external(root)
    scratch = root / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    ids, spec = contracts(root / "c13", root / "c14")
    ctx = prices.load(tapes or root / "tapes")
    outcomes = Outcomes(ctx)
    counts = []
    path = scratch / "daily.bin"
    with path.with_suffix(".partial").open("wb") as stream:
        for row in spec.itertuples():
            key = asset(row)
            if row.a not in ctx.prices or (isinstance(key, tuple) and row.b not in ctx.prices):
                counts.append((0, 0, 0))
                continue
            tape = outcomes.single(key) if isinstance(key, str) else outcomes.joint(key, row.year)[0]
            result = daily(row.Index, tape, row.year)
            stream.write(result.tobytes())
            counts.append(np.isfinite(result["paths"][:, :, 0]).sum(axis=0))
            if row.Index % 10000 == 0:
                print(row.Index, "of", len(spec), flush=True)
    path.with_suffix(".partial").replace(path)
    spec[["n2", "n5", "n10"]] = np.array(counts)
    for name, data in (("contracts.csv", spec), ("contract_index.csv", ids)):
        temp = scratch / (name + ".partial")
        data.to_csv(temp)
        temp.replace(scratch / name)
    print(len(spec), "market-years including fixed signed pairs",
          spec[["n2", "n5", "n10"]].sum().to_dict(), "missing 2d", (spec.n2 == 0).sum())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--tapes", type=Path)
    build(**vars(parser.parse_args()))
