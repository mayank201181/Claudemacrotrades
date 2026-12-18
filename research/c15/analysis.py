"""C13/C14 consistency, coverage and descriptive luck checks from the full grids."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.model import external
from .build import ORDER
from .shuffle import DRAWS

MODE = {"a": "unconditional", "i": "inclusive", "e": "exact"}
READS = ("continuation", "reversal")
ID = ["series", "cut", "test"]
ARM = ["series", "cut", "arm"]
# The scratch file has 500 doubles followed by one byte per draw. A draw
# succeeds if it produces the same *type* of directional read at all horizons.
DIST = np.dtype([("gap", "<f8", DRAWS), ("consistent", "u1", DRAWS)])
COMPRESS = dict(method="gzip", mtime=0, compresslevel=6)


def save(frame, path):
    frame.to_csv(path, index=False, float_format="%.10g", lineterminator="\n",
                 compression=COMPRESS if path.suffix == ".gz" else None)


def consistency(group, field):
    values = np.column_stack([group[h][field] for h in HORIZONS])
    same = (values == values[:, :1]).all(axis=1)
    return np.select([(values == "thin").any(axis=1), (values == "unavailable").any(axis=1), same],
                     ["thin", "unavailable", values[:, 0]], "mixed")


def classify(review, null, cells, cuts):
    """One comparison per positive sample label. Preserve repeated labels explicitly."""
    group = {h: review[review.h == h].reset_index(drop=True) for h in HORIZONS}
    target = group[5]
    if target.duplicated(ID).any() or not all(d[ID + ["arm", "other"]].equals(
            target[ID + ["arm", "other"]]) for d in group.values()):
        raise ValueError("Horizon or group order mismatch")
    if not (review.n + review.without_n + review.unknown_n == review.all_n).all():
        raise ValueError("Missing negative or unassessed observations")
    if not review["read"].eq("thin").equals((review.n < 20) | (review.dates < 10)):
        raise ValueError("Incorrect thin flag")
    frame = target[ID + ["arm", "other"]].copy()
    frame["mode"] = frame.test.str[0].map(MODE)
    frame["condition"] = frame.test.str[1:].mask(frame.test.eq("all"), "all")
    frame["consistent"] = consistency(group, "read")
    frame["date_read"] = consistency(group, "date_read")
    frame["without"] = consistency(group, "without_read")
    frame["parent"] = consistency(group, "all_read")
    frame["both_halves"] = np.logical_and.reduce([
        (g[half + "_median"] * g["median"]).gt(0) for g in group.values() for half in ("first", "second")])
    frame["dates20"] = np.logical_and.reduce([g.dates.ge(20) for g in group.values()])
    for h, g in group.items():
        for field in ("n", "dates", "median", "date_median", "first_n", "first_median", "second_n",
                      "second_median", "read", "without_n", "without_dates", "without_median",
                      "base_n", "base_q25", "base_median", "base_q75"):
            suffix = f"_h{h}" if field.startswith("base_q") else str(h)
            frame[field + suffix] = g[field]
    for field in ("mean", "up", "down", "hit_pct", "mfe", "mae", "unknown_n", "all_n", "all_median"):
        frame[field + "5"] = target[field]
    frame = frame.join(cells, on="series", validate="m:1").join(cuts, on="cut", validate="m:1")
    if frame[["mode", "cohort", "family"]].isna().any().any():
        raise ValueError("Missing comparison metadata")
    frame = frame.merge(null, on=ARM, how="left", validate="m:1")
    readable = ~frame.consistent.isin(["thin", "unavailable"])
    complete = np.logical_and.reduce([g.base_absent.eq(0) for g in group.values()])
    frame["directional"] = readable & frame.direction.ne(0) & complete
    frame["comparable"] = frame.directional & (frame.test.eq("all") |
                                              ~frame.without.isin(["thin", "unavailable"]))
    if not frame.directional.equals(frame.draws.notna()):
        raise ValueError("Missing or extra null tests")
    frame["shuffle_pct"] = 100 * frame.beats / frame.draws
    frame["shuffle5_pct"] = 100 * frame.beats5 / frame.draws
    frame["chance_pct"] = 100 * frame.null_as_strong / frame.draws
    # The strict boundary distinguishes 475 ties-or-better from 476 wins.
    good = (frame.directional & frame.consistent.isin(READS) & frame.dates20 & frame.both_halves
            & frame.draws.eq(DRAWS) & (frame.beats*100 > 95*DRAWS))
    frame["assessment"] = np.where(good, "worth a look", "chance level")
    frame["new_direction"] = (frame.comparable & frame.consistent.isin(READS)
                              & frame.without.eq("nothing") & frame.parent.eq("nothing"))
    return frame


def load_part(path, cells, cuts):
    review = pd.read_csv(path / "review.csv.gz", dtype={"test": str})
    null = pd.read_csv(path / "null.csv.gz")
    null["index"] = np.where(null.draws.eq(DRAWS), null.draws.eq(DRAWS).cumsum()-1, -1)
    return classify(review, null, cells, cuts), null


def compare_counts(frame):
    """Nominal counts, including identical labels across windows, methods and tests."""
    good = frame.assessment.eq("worth a look")
    return pd.DataFrame({
        "cells": 1, "nothing": frame.consistent.eq("nothing"), "mixed": frame.consistent.eq("mixed"),
        "continuation": frame.consistent.eq("continuation"), "reversal": frame.consistent.eq("reversal"),
        "new": frame.new_direction, "dates20": frame.dates20, "qualify": good,
        "date_robust": good & frame.date_read.eq(frame.consistent),
        "expected": frame.null_consistent / frame.draws,
    }, index=frame.index)


def tally(frame, by):
    return compare_counts(frame).groupby([frame[k] for k in by], observed=True).sum().reset_index()


def persistence(primary, cuts):
    """Each window family separately. A single eligible block cannot establish repetition."""
    frame = primary[primary.family.isin(["10y", "5y", "2y", "rolling"])].copy()
    group = ["series", "test", "family"]
    count = tally(frame, group)
    maximum = cuts[cuts.kind == "period"].groupby("family").size()
    count["possible"] = count.family.map(maximum)
    count["best"] = count[["continuation", "reversal"]].max(axis=1)
    count["repeat"] = count.best.gt(1)
    count["most_eligible"] = count.repeat & (2 * count.best > count.cells)
    count["most_all"] = count.repeat & (2 * count.best > count.possible)
    return count


def _family(frame):
    return np.select([frame.kind.eq("archive"), frame.kind.eq("regime"),
                      frame.family.isin(["pooled", "half"])],
                     ["archive", "regime", "reference"], "period")


def chance(groups, root, part, frame, null):
    """Keep the multiplicities. Identical positive arms share one randomization.

    This counts how many otherwise comparable cells move outside the daily
    IQR at all three horizons in each common shuffle. No independence claim.
    """
    path = root / "scratch" / (part + ".distribution")
    n = int(null.draws.eq(DRAWS).sum())
    if path.stat().st_size != n * DIST.itemsize:
        raise ValueError(f"{part} draw distribution length")
    if not n:
        return
    dist = np.memmap(path, dtype=DIST, mode="r")
    if not np.array_equal(dist["consistent"].sum(axis=1), null.loc[null.draws.eq(DRAWS), "null_consistent"]):
        raise ValueError(f"{part} inconsistent null counts")
    section = frame[frame.comparable & frame.draws.eq(DRAWS)]
    for key, rows in section.groupby(["sample", "cohort", "mode"], observed=True):
        if key not in groups:
            groups[key] = [0, 0, np.zeros(DRAWS, dtype=np.int64)]
        groups[key][0] += len(rows)
        groups[key][1] += int(rows.consistent.isin(READS).sum())
        indices, counts = np.unique(rows["index"].to_numpy(dtype=int), return_counts=True)
        for start in range(0, len(indices), 2000):
            sl = slice(start, start+2000)
            groups[key][2] += counts[sl] @ dist["consistent"][indices[sl]]


def chance_table(groups):
    for (sample, cohort, mode), (n, observed, sims) in sorted(groups.items()):
        yield dict(sample=sample, cohort=cohort, mode=mode, cells=n, observed=observed,
                   share_pct=100*observed/n, draws=len(sims), expected=sims.mean(),
                   expected_share_pct=100*sims.mean()/n, p05=np.quantile(sims, .05),
                   median=np.median(sims), p95=np.quantile(sims, .95),
                   draws_at_least_observed=int((sims >= observed).sum()))


def build(root, *, parts=None):
    root = external(root)
    results = root / "results"
    cells = pd.read_csv(results / "cells.csv", index_col="series", dtype={"band": str})
    cuts = pd.read_csv(results / "cuts.csv", index_col="cut")
    data, groups = [], {}
    for part in parts or ORDER:
        frame, null = load_part(results / "grid" / part, cells, cuts)
        frame["sample"] = _family(frame)
        chance(groups, root, part, frame, null)
        data.append(frame.drop(columns="index"))
        print(part, len(frame), int(frame.directional.sum()), int(frame.comparable.sum()),
              int(frame.assessment.eq("worth a look").sum()), flush=True)
    full = pd.concat(data, ignore_index=True)
    eligible = full[full.directional]
    primary = full[full.comparable & ~full["sample"].eq("archive")]
    # Keep the catalogue + all arms as the full grid. Short files are direct flat views.
    save(eligible, results / "comparisons.csv.gz")
    save(full[full.consistent.isin(READS)], results / "consistent.csv")
    save(full[full.assessment.eq("worth a look")], results / "nominal.csv")
    save(pd.DataFrame(chance_table(groups)), results / "chance.csv")
    save(tally(primary, ["cohort", "cut", "family", "label", "mode"]), results / "by_cut.csv")
    save(tally(primary, ["cohort", "sample", "mode", "condition"]), results / "by_test.csv")
    save(tally(primary[primary.kind == "regime"], ["cohort", "cut", "mode", "condition"]),
         results / "regime_catalysts.csv")
    save(persistence(primary, cuts), results / "persistence.csv.gz")
    print(pd.DataFrame(chance_table(groups)).query("cohort == 'extreme'").to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--parts", choices=ORDER, nargs="+")
    build(**vars(parser.parse_args()))
