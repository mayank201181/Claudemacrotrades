"""Permute distinct entry dates onto daily calendars within instrument and year.

Each column is one joint draw. One recorded date has one new date even when
several alerts, roles, bands or different tabs refer to that market session.
No raw tape or draw matrix is published.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from research.c13.model import external
from .controls import DAILY
from .prepare import TICKET

DRAWS = 500
SEED = 20261218
MISSING = 2**32 - 1


def permutation(depths, calendar, rng, count=DRAWS):
    """Partial Fisher-Yates from nested eligible sets, longest paths first.

    Day indices have the same units as the input calendar. A late 2d-only
    observation can use a complete path or a short one. The reverse would
    discard ten-day outcomes. An empty/short replay is never padded by sampling
    with replacement.
    """
    depths = np.asarray(depths, dtype=int)
    calendar = np.asarray(calendar, dtype=int)
    if (np.any(np.diff(depths) > 0) or not np.isin(depths, [1, 2, 3]).all()
            or not np.isin(calendar, [1, 2, 3]).all()):
        raise ValueError("Expected nested, maturity-ordered tickets")
    first = np.arange(len(depths))
    limits = np.cumsum(np.bincount(calendar, minlength=4)[::-1])[3-depths]
    if (first >= limits).any():
        return None
    idx = rng.integers(first, limits, size=(count, len(first))).T
    if len(first) == 1:
        return np.argsort(-calendar, kind="stable")[idx]
    # All draw columns use the same fixed initial ordering.
    book = np.repeat(np.argsort(-calendar, kind="stable")[:, None], count, axis=1)
    draws = np.arange(count)
    for t, pick in enumerate(idx):
        target = book[pick, draws]
        book[pick, draws] = book[t]
        book[t] = target
    return book[:len(first)]


def build(root):
    scratch = external(root) / "scratch"
    tickets = np.fromfile(scratch / "tickets.bin", dtype=TICKET)
    daily = np.memmap(scratch / "daily.bin", mode="r", dtype=DAILY)
    if np.any(np.diff(tickets["contract"]) < 0) or np.any(np.diff(daily["contract"]) < 0):
        raise ValueError("Unsorted contracts")
    contracts, starts = np.unique(tickets["contract"], return_index=True)
    start = np.r_[starts, len(tickets)]
    bound = np.searchsorted(daily["contract"], contracts)
    end = np.searchsorted(daily["contract"], contracts, side="right")
    failures = []
    path = scratch / "draws.bin"
    with path.with_suffix(".partial").open("wb") as stream:
        for i, key in enumerate(contracts):
            t = tickets[start[i]:start[i+1]]
            depth = np.isfinite(daily["paths"][bound[i]:end[i], :, 0]).sum(axis=1)
            chosen = permutation(t["depth"], depth, np.random.default_rng([SEED, int(key)]))
            if chosen is None:
                failures.append((int(key), len(t), len(depth)))
                out = np.full((len(t), DRAWS), MISSING, dtype="<u4")
            else:
                out = (chosen + bound[i]).astype("<u4")
            stream.write(out.tobytes())
    path.with_suffix(".partial").replace(path)
    pd.DataFrame(failures, columns=["contract", "event_dates", "daily_dates"]).to_csv(
        scratch / "unshufflable.csv", index=False)
    print(f"{len(tickets):,} market-dates, {len(contracts):,} market-years, {len(failures)} missing.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    build(**vars(parser.parse_args()))
