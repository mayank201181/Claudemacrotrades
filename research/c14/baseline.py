"""Augment C13's all-start control with mean, excursion and half statistics.

An instrument-year (or signed pair contract-year) contributes once per cell,
regardless of how often the extreme fired. This is the unconditional daily
comparison, distinct from both the unfiltered signals and the negative arm.
"""
import argparse
import csv
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.outcomes import Outcomes, day_num
from . import sample, stats
from .prices import load


def paths(tape, year):
    """Same validity checks and risk units as Tape.baseline, all three horizons."""
    lo, hi = tape.days.searchsorted([day_num(f"{year}-01-01"), day_num(f"{year+1}-01-01")])
    i = np.arange(lo, hi)
    i = i[np.isfinite(tape.sd[i])]
    high = np.zeros(len(i))
    low = np.zeros(len(i))
    result = {}
    for j in range(1, max(HORIZONS) + 1):
        n = i.searchsorted(len(tape.days) - j)
        i = i[:n]
        move = tape.moves(i, i+j)
        high = np.maximum(high[:n], move)
        low = np.minimum(low[:n], move)
        if j in HORIZONS:
            keep = np.isfinite(move) & (tape.segment[i] == tape.segment[i+j])
            if not np.isfinite(high[keep]).all() or not np.isfinite(low[keep]).all():
                raise ValueError("Invalid intermediate daily close")
            scale = tape.sd[i] * np.sqrt(j)
            result[j] = np.column_stack((tape.days[i], move/scale, high/scale, low/scale))[keep]
    return result


def control(blocks, direction):
    if not blocks:
        return stats.summarize(np.empty(0), np.empty((0, 3)))
    mat = np.concatenate(blocks)
    mat = mat[np.argsort(mat[:, 0], kind="stable")]
    if direction == -1:
        mat[:, 2:] = -mat[:, [3, 2]]
    return stats.summarize(mat[:, 0], mat[:, 1:])


def contracts(frame, mapping, joint):
    """C13 joint strikes are event-specific, including their anchor ordering."""
    years = frame.entry_date.str[:4].astype(int).to_numpy()
    markets = frame["map"].map(mapping.outcome).to_numpy(dtype=object)
    if frame.role.eq("joint").any():
        for i, event in enumerate(frame.index):
            markets[i] = joint[event]
    available = np.column_stack([frame[f"r{h}"].notna() for h in HORIZONS])
    # A contract with several alerts may have a full path on only the first.
    last = {}
    for a, y, count in zip(markets, years, available.sum(axis=1)):
        last[a, y] = max(last.get((a, y), 0), count)
    return last


def build(c13, work, tapes, *, exclude_changes=False, tabs=None):
    df, _ = sample.events(c13, None if exclude_changes else work)
    mapping = sample.read(c13, "mapping.csv", "map")
    ref = sample.reference(c13)
    joint = {r.Index: ((mapping.at[r.map_a, "outcome"], r.side_a, r.strike_a),
                       (mapping.at[r.map_b, "outcome"], r.side_b, r.strike_b))
             for r in sample.read(c13, "joint_events.csv", "event").itertuples()}
    prices = Outcomes(load(tapes))

    @lru_cache(maxsize=15000)
    def single(symbol, y):
        return paths(prices.single(symbol), y)

    def series(asset, y):
        if isinstance(asset, tuple):
            return paths(prices.joint(asset, y)[0], y)
        return single(asset, y)

    anchor = ("n", "up", "down", "median", "q25", "q75")
    keys = ["cell", "h", *stats.COLUMNS, "missing_contract_years", "matches_c13",
            *["c13_" + k for k in anchor]]
    with (work / "baseline.csv").open("w", newline="") as f:
        out = csv.DictWriter(f, keys)
        out.writeheader()
        for tab, group in df.groupby("tab"):
            if tabs and tab not in tabs:
                continue
            print(tab, len(group), flush=True)
            for cell, frame in group.groupby("cell"):
                blocks = {h: [] for h in HORIZONS}
                missing = {h: 0 for h in HORIZONS}
                for (a, year), count in contracts(frame, mapping, joint).items():
                    try:
                        book = series(a, year)
                    except KeyError:
                        for h in HORIZONS[:count]:
                            missing[h] += 1
                        continue
                    for h in HORIZONS[:count]:
                        blocks[h].append(book[h])
                for h in HORIZONS:
                    result = control(blocks[h], frame.direction.iat[0])
                    row = dict(cell=cell, h=h, **result, missing_contract_years=missing[h])
                    if frame.band.iat[0] != "change" and frame[f"r{h}"].notna().any():
                        old = ref.loc[(cell, h)]
                        row.update({"c13_" + k: old["base_" + k] for k in anchor})
                        row["matches_c13"] = int(all(
                            result[k] is not None and np.isclose(result[k], row["c13_" + k],
                                                                 rtol=1e-6, atol=1e-9)
                            for k in anchor))
                    out.writerow(row)
            f.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("c13", "work", "tapes"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--exclude-changes", action="store_true")
    parser.add_argument("--tabs", nargs="+")
    build(**vars(parser.parse_args()))
