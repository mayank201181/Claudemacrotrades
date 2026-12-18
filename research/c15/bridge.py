"""Identify precisely what changes from C13/C14 when the window starts in 2005."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from research.c13.model import external
from . import analysis, controls, diagnostics, prepare, shuffle


def original(root):
    c13 = pd.read_csv(root / "c13/forward_table.csv", dtype={"band": str}, low_memory=False)
    c13 = c13[(c13.band != "<60") & (c13.direction != 0)]
    c13 = c13[c13.groupby("cell").n.transform("min") >= 20]
    c13 = c13.pivot(index="cell", columns="h", values=["n", "entry_dates", "read"])
    c14 = pd.read_csv(root / "c14/inclusive/directional.csv", dtype={"test": str})
    c14 = c14[(c14.band != "change") & c14.enough_without]
    for cell, data in c13.iterrows():
        reads = set(data["read"])
        yield cell, "all", reads.pop() if len(reads) == 1 else "mixed", data["n"][10], data["entry_dates"][10], 0
    for r in c14.itertuples():
        yield r.cell, "i" + r.test, r.with_read, r.with_n10, r.with_dates10, r.without_n10


def domains(events, test):
    if test == "all":
        return np.ones(len(events), bool), np.zeros(len(events), bool)
    bit = np.uint64(1 << prepare.TESTS.index(test))
    return (events["yes"] & bit) != 0, (events["no"] & bit) != 0


def legacy(root, data):
    """Supplemental 500 draws for C13's four-date cell. It remains thin in C15."""
    daily = np.memmap(root / "scratch/daily.bin", dtype=controls.DAILY, mode="r")
    shuffled = np.memmap(root / "scratch/draws.bin", dtype="<u4", mode="r").reshape(-1, shuffle.DRAWS)
    y = data["paths"][:, :, 0]
    if not np.isfinite(y).all() or not (data["series"] == 1265).all():
        raise ValueError("Expected complete C13 legacy paths")
    controls_y = daily["paths"][np.isin(daily["contract"], np.unique(data["contract"])), :, 0]
    ref = np.nanpercentile(controls_y, [25, 50, 75], axis=0)
    sim = daily["paths"][shuffled[data["ticket"]], :, 0]
    result = diagnostics.shuffled(sim, np.median(y, axis=0), ref)
    t = data["day"]
    earlier = t < t[len(t)//2]
    result.update(series=1265, cut=1, test="all", n5=len(t), dates5=len(np.unique(t)),
                  draws=shuffle.DRAWS, shuffle_pct=100*result["beats"]/shuffle.DRAWS,
                  read="thin", assessment="chance level")
    for j, h in enumerate((2, 5, 10)):
        x = y[:, j]
        result[f"median{h}"] = np.median(x)
        result[f"date_median{h}"] = pd.Series(x).groupby(t).median().median()
        result[f"first_median{h}"] = np.median(x[earlier])
        result[f"second_median{h}"] = np.median(x[~earlier])
    return result


def build(root):
    root = external(root)
    out = root / "results"
    cells = pd.read_csv(out / "cells.csv", index_col="series")
    populations = {}
    selected = pd.DataFrame(original(root), columns=["series", "test", "original_read", "old_n10",
                                                    "old_dates10", "old_without10"])
    for part in cells.loc[selected.series].part.unique():
        data = np.memmap(root / f"scratch/{part}.events", mode="r", dtype=prepare.EVENT)
        keys, first = np.unique(data["series"], return_index=True)
        for k, i, j in zip(keys, first, [*first[1:], len(data)]):
            populations[k] = data[i:j]
    records = []
    for r in selected.itertuples(index=False):
        full = populations[r.series]
        events = full[np.isfinite(full["paths"][:, 2, 0])]
        yes, no = domains(events, r.test)
        if (yes.sum(), len(np.unique(events["day"][yes])), no.sum()) != (r.old_n10, r.old_dates10, r.old_without10):
            raise ValueError(f"Baseline sample differs for {r.series} {r.test}")
        period = (events["cut"] == 1).any(axis=1)
        a, b = events[yes & period], events[no & period]
        item = dict(n10=len(a), dates10=len(np.unique(a["day"])), without_n10=len(b),
                    without_dates10=len(np.unique(b["day"])))
        item["eligible_n"] = len(a) >= 20 and (r.test == "all" or len(b) >= 20)
        item["eligible_dates"] = item["eligible_n"] and item["dates10"] >= 10 and (
            r.test == "all" or item["without_dates10"] >= 10)
        records.append(item)
    panel = pd.concat([selected, pd.DataFrame(records)], axis=1)
    panel["study"] = np.where(panel.test == "all", "C13", "C14")
    cols = ["series", "cut", "test", "cohort", "comparable", "consistent", "assessment"]
    comparisons = pd.read_csv(out / "comparisons.csv.gz", usecols=cols)
    check = comparisons[(comparisons.cut == 1) & (comparisons.cohort == "extreme") &
                        comparisons.comparable & ~comparisons.test.str.startswith("e")]
    panel = panel.merge(check[["series", "test", "consistent", "assessment"]], how="outer",
                        on=["series", "test"], validate="1:1")
    if not panel.eligible_dates.equals(panel.consistent.notna()):
        raise ValueError("Unexplained change in comparable population")
    analysis.save(panel, out / "bridge.csv.gz")
    data = populations[1265]
    case = legacy(root, data[(data["cut"] == 1).any(axis=1)])
    analysis.save(pd.DataFrame([case]), out / "legacy.csv")
    print(panel.groupby("study").agg(original=("series", "size"), n=("eligible_n", "sum"),
                                     dates=("eligible_dates", "sum")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    build(**vars(parser.parse_args()))
