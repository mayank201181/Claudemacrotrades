"""Apply the entire descriptive test to each shuffled panel, including simulated dates.

Uses the already generated common calendar draws. The result is a descriptive
count, preserving labels on overlapping cuts, never a multiple-testing rule.
"""
import argparse
from pathlib import Path
from struct import Struct

import numpy as np
import pandas as pd

from research.c13.model import external
from . import analysis, controls, prepare, shuffle

HEADER = Struct("<4i12d")  # Case in scan.hpp, then n int32 event offsets


def stable(days, values, valid):
    """Split on the middle permuted observation. Ties belong to the later half."""
    for j in range(3):
        use = valid[:, j]
        t, x = days[use], values[use, j]
        if len(np.unique(t)) < 20:
            return False
        if not np.isfinite(x).all():
            raise ValueError("Invalid shuffled path")
        middle = np.partition(t, len(t)//2)[len(t)//2]
        earlier = t < middle
        if not earlier.any():
            return False
        overall = np.median(x)
        if np.median(x[earlier])*overall <= 0 or np.median(x[~earlier])*overall <= 0:
            return False
    return True


def shortlist(results):
    """Each draw in turn stands in for the observations against the other 499."""
    scores = results["gap"]
    for index in np.flatnonzero(results["consistent"]):
        # Denominator 499. 475 wins clear 95%, 474 do not. Never break ties.
        if np.count_nonzero(scores < scores[index]) * 100 > 95 * (len(scores)-1):
            yield index


def flags(scratch, part, daily, draws):
    null = pd.read_csv(scratch.parent / "results" / "grid" / part / "null.csv.gz")
    if not null.draws.eq(shuffle.DRAWS).all():
        raise ValueError("Partial permutation matrix")
    if not len(null):
        return {}
    entries = np.memmap(scratch / f"{part}.events", dtype=prepare.EVENT, mode="r")
    results = np.memmap(scratch / f"{part}.distribution", dtype=analysis.DIST, mode="r")
    expected = null[analysis.ARM].to_numpy()
    if len(results) != len(null):
        raise ValueError("Missing draw rows")
    candidates = results["consistent"].any(axis=1)
    found = {}
    with (scratch / f"{part}.cases").open("rb") as inp:
        for i, key in enumerate(expected):
            series, cut, arm, n, *_ = HEADER.unpack(inp.read(HEADER.size))
            if (series, cut, arm) != tuple(key) or n < 20:
                raise ValueError("Scrambled case offsets")
            if not candidates[i]:
                inp.seek(4*n, 1)
                continue
            events = entries[np.frombuffer(inp.read(4*n), dtype="<i4")]
            valid = np.isfinite(events["paths"][:, :, 0])
            hit = []
            for j in shortlist(results[i]):
                assigned = daily[draws[events["ticket"], j]]
                if stable(assigned["day"], assigned["paths"][:, :, 0], valid):
                    hit.append(j)
            if hit:
                found[(series, cut, arm)] = hit
        if inp.tell() != (scratch / f"{part}.cases").stat().st_size:
            raise ValueError("Extra case records")
    return found


def groups(frame):
    """All-mode totals use the same draw columns, keeping repeat labels together."""
    for (cohort, sample), part in frame.groupby(["cohort", "sample"]):
        panels = [("positive", part), ("comparable", part[part.comparable])]
        for name, panel in panels:
            if len(panel):
                yield (cohort, sample, name, "all_modes"), panel
                for mode, sub in panel.groupby("mode"):
                    yield (cohort, sample, name, mode), sub


def build(root):
    root = external(root)
    scratch, output = root / "scratch", root / "results"
    daily = np.memmap(scratch / "daily.bin", dtype=controls.DAILY, mode="r")
    draws = np.memmap(scratch / "draws.bin", dtype="<u4", mode="r").reshape(-1, shuffle.DRAWS)
    cols = [*analysis.ARM, "test", "sample", "cohort", "mode", "assessment", "comparable", "part"]
    frame = pd.read_csv(output / "comparisons.csv.gz", usecols=cols)
    matches = {}
    for part in analysis.ORDER:
        hits = flags(scratch, part, daily, draws)
        if matches.keys() & hits.keys():
            raise ValueError("Duplicate comparison across partitions")
        matches.update(hits)
    records = []
    for (series, cut, arm), indices in sorted(matches.items()):
        for j in indices:
            records.append((series, cut, arm, j+1))
    hits = pd.DataFrame(records, columns=[*analysis.ARM, "draw"])
    analysis.save(hits, output / "null_flags.csv.gz")
    counts = {}
    for key, panel in groups(frame):
        frequencies = panel.groupby(analysis.ARM).size().rename("count")
        hit = hits.join(frequencies, on=analysis.ARM, how="inner")
        sims = hit.groupby("draw")["count"].sum().reindex(range(1, shuffle.DRAWS+1), fill_value=0)
        counts[key] = (len(panel), int(panel.assessment.eq("worth a look").sum()), sims.to_numpy())
    rows = []
    for (cohort, sample, scope, mode), values in sorted(counts.items()):
        record = next(analysis.chance_table({(sample, cohort, mode): values}))
        rows.append(dict(scope=scope, **record))
    table = pd.DataFrame(rows)
    analysis.save(table, output / "nominal_chance.csv")
    return table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    build(**vars(parser.parse_args()))
