"""Post-scan check on the nominal cells, preserving spacing within contract-years.

Each year draws one common fraction U for all markets. On a calendar of m
eligible two-session starts, shift every observed start by floor(m*U) places
modulo m. Draw 500 uniform phases from the intervals that preserve every
required endpoint across all markets in this cell and year.
Identical calendars stay synchronised. Different holidays and short years
can still move the selected dates apart. Forward windows follow the actual
subsequent sessions. The original labels, censoring, entries, reference and C13
displacement stay fixed. This sensitivity does not change C15 assessments.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.model import external

from . import analysis, controls, diagnostics, prepare, shuffle


def years(days):
    return days.astype("datetime64[D]").astype("datetime64[Y]").astype(int) + 1970


def shifts(calendar, dates, needed, year):
    """Require an exact start on the same market-year tape, with its full path."""
    n = len(calendar)
    if (not n or np.any(np.diff(calendar["day"]) <= 0)
            or not (years(calendar["day"]) == year).all()):
        raise ValueError("Empty, unsorted or cross-year calendar")
    index = np.searchsorted(calendar["day"], dates)
    if (index >= n).any() or not np.array_equal(calendar["day"][index], dates):
        raise ValueError("Missing exact entry date")
    known = np.isfinite(calendar["paths"][:, :, 0])
    if (not known[:, 0].all() or not needed[:, 0].all()
            or np.any(known[:, 2] & ~known[:, 1]) or np.any(needed[:, 2] & ~needed[:, 1])):
        raise ValueError("Invalid horizon availability")
    # Compute feasibility for every circular offset, never looking at a
    # return level or stitching a December start to the preceding January.
    rotated = (index[:, None] + np.arange(n)) % n
    allowed = (~needed[:, None, :] | known[rotated]).all(axis=(0, 2))
    if not allowed[0]:
        raise ValueError("Missing original endpoint on daily calendar")
    return index, allowed


def phases(year, masks, count=shuffle.DRAWS):
    """Shared annual proposals. Identical feasibility constraints reuse draws."""
    rng = np.random.default_rng([shuffle.SEED, 15, int(year)])
    # A valid phase always includes the unshifted interval of length >= 1/366.
    # Partition the unit interval only at offset boundaries. The midpoint
    # of a selected interval implies exactly the same rotations as any
    # continuous uniform draw inside it.
    lengths = sorted({len(mask) for mask in masks})
    edges = np.unique(np.concatenate([np.arange(n+1)/n for n in lengths]))
    u = (edges[:-1]+edges[1:]) * .5
    feasible = np.ones(len(u), dtype=bool)
    for mask in masks:
        feasible &= mask[(u * len(mask)).astype(int)]
    weight = np.diff(edges)[feasible]
    if not len(weight):
        raise ValueError("No synchronous shift can support all endpoints")
    return rng.choice(u[feasible], size=count, p=weight/weight.sum()), float(weight.sum())


def simulate(selected, daily, loc):
    """One annual phase applies to all observations regardless of their signs."""
    yr = years(selected["day"])
    required = np.isfinite(selected["paths"][:, :, 0])
    simulated = np.full((len(selected), shuffle.DRAWS, len(HORIZONS)), np.nan)
    fractions = []
    for year in np.unique(yr):
        groups = []
        for key in np.unique(selected["contract"][yr == year]):
            idx = np.flatnonzero(selected["contract"] == key)
            cal = daily[loc[key]:loc[key+1]]
            if (cal["contract"] != key).any():
                raise ValueError("Wrong market calendar")
            pos, valid = shifts(cal, selected["day"][idx], required[idx], year)
            groups.append((idx, cal, pos, valid))
        shared, fraction = phases(year, [g[-1] for g in groups])
        fractions.append(fraction)
        for idx, cal, pos, _ in groups:
            offset = (shared * len(cal)).astype(int)
            picked = (pos[:, None] + offset) % len(cal)
            simulated[idx] = cal["paths"][picked, :, 0]
    if np.any(required[:, None, :] & ~np.isfinite(simulated)):
        raise ValueError("Lost endpoint after calendar rotation")
    return np.where(required[:, None, :], simulated, np.nan), min(fractions)


def evaluate(row, parent, daily, loc):
    if row.test == "all":
        selected = parent
    else:
        bit = prepare.TESTS.index(row.test)
        selected = parent[((parent["yes"] >> bit) & 1) == 1]
    obs = selected["paths"][:, :, 0]
    medians = np.nanmedian(obs, axis=0)
    reference = []
    for j, h in enumerate(HORIZONS):
        valid = np.isfinite(obs[:, j])
        if (valid.sum() != getattr(row, f"n{h}") or
                len(np.unique(selected["day"][valid])) != getattr(row, f"dates{h}")):
            raise ValueError("Different positive sample")
        keep = np.isfinite(parent["paths"][:, j, 0])
        base = np.concatenate([daily["paths"][loc[k]:loc[k+1], j, 0]
                               for k in np.unique(parent["contract"][keep])])
        if np.isfinite(base).sum() != getattr(row, f"base_n{h}"):
            raise ValueError("Different daily control")
        q = np.nanpercentile(base, [25, 50, 75])
        np.testing.assert_allclose([medians[j], *q], [getattr(row, field + str(h)) for field in
            ("median", "base_q25_h", "base_median", "base_q75_h")], atol=1e-9, rtol=1e-8)
        reference.append(q)
    trials, fraction = simulate(selected, daily, loc)
    result = diagnostics.shuffled(trials, medians, np.array(reference).T)
    np.testing.assert_allclose(result["gap"], row.gap, atol=1e-9, rtol=1e-8)
    return dict(phase_draws=shuffle.DRAWS, min_feasible_pct=100*fraction,
                phase_beats=result["beats"], phase_beats5=result["beats5"],
                phase_pct=100*result["beats"]/shuffle.DRAWS, phase5_pct=100*result["beats5"]/shuffle.DRAWS,
                phase_consistent=result["null_consistent"], phase_as_strong=result["null_as_strong"])


def build(root):
    root = external(root)
    results, scratch = root / "results", root / "scratch"
    rows = pd.read_csv(results / "nominal.csv", dtype={"band": str})
    if rows.duplicated(analysis.ID).any() or not rows.assessment.eq("worth a look").all():
        raise ValueError("Unexpected nominal sample")
    daily = np.memmap(scratch / "daily.bin", dtype=controls.DAILY, mode="r")
    loc = np.cumsum(np.r_[0, np.bincount(daily["contract"])])
    tests = {}
    for part, subset in rows.groupby("part"):
        events = np.memmap(scratch / (part + ".events"), dtype=prepare.EVENT, mode="r")
        for row in subset.itertuples():
            parent = events[(events["series"] == row.series) & (events["cut"] == row.cut).any(axis=1)]
            tests[row.Index] = evaluate(row, parent, daily, loc)
    fields = analysis.ID + ["sample", "cohort", "part", "family", "label", "n5", "dates5", "gap",
                            "shuffle_pct", "shuffle5_pct"]
    frame = rows[fields].join(pd.DataFrame.from_dict(tests, orient="index"), validate="1:1")
    analysis.save(frame, results / "phase.csv")
    return frame


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    summary = build(**vars(parser.parse_args()))
    print(len(summary), "nominal comparisons,", int((summary.phase_pct > 95).sum()),
          "above 95% after synchronized calendar shifts")
