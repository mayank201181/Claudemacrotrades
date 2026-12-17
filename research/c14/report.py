"""Audit all denominators and summarize the descriptive splits in study.md."""
import argparse
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.aggregate import IDENTITY
from research.c13.verify import near
from . import conditions, matrix, sample

ORD = ["cell", "test", "h"]
DETAIL = ("n", "up", "down", "dates", "mean", "median", "mfe", "mae",
          "first_n", "second_n", "first_median", "second_median")
ARMS = ("with", "without", "all")
COLS = list(matrix.HEAD) + [a + "_" + x for a in matrix.ARMS for x in DETAIL]


def check(tab, path, catalog, events, tags, exact, original):
    """Recount every included, excluded and missing event from labels, independently of paths."""
    types = catalog[catalog.tab.eq(tab)].sort_index()
    sub = events[events.tab.eq(tab)]
    mask = conditions.tests(tags.loc[sub.index, conditions.FLAGS].to_numpy(), exact=exact)
    location = types.index.get_indexer(sub.cell)
    assert (location >= 0).all()
    data = pd.read_csv(path, usecols=COLS, dtype={"test": str, "metric": str}, low_memory=True)
    target = pd.MultiIndex.from_product([types.index, HORIZONS, conditions.TESTS], names=["cell", "h", "test"])
    assert target.equals(pd.MultiIndex.from_frame(data[["cell", "h", "test"]]))
    assert data.tab.eq(tab).all()
    for col in IDENTITY:
        assert data[col].eq(data.cell.map(types[col])).all()
    for h in HORIZONS:
        kept = sub[f"r{h}"].notna().to_numpy()
        by_h = data[data.h == h]
        all_n = np.bincount(location[kept], minlength=len(types))
        assert np.array_equal(by_h.all_n.to_numpy(), np.repeat(all_n, len(conditions.TESTS)))
        for name, state in (("with", 1), ("without", 0), ("unknown", -1)):
            counts = [np.bincount(location[kept & (col == state)], minlength=len(types)) for col in mask.T]
            assert np.array_equal(by_h[name + "_n"].to_numpy(), np.array(counts).T.ravel())
    # The unsplit extreme must still reproduce the C13 publication. Its
    # baseline has a separate attribution check in baseline.py.
    all_rows = data[(data.test == "1") & data.band.ne("change") & data.all_n.gt(0)]
    reference = original.loc[pd.MultiIndex.from_frame(all_rows[["cell", "h"]])]
    for field in DETAIL:
        col = {"dates": "entry_dates", "first_median": "first_med", "second_median": "second_med"}.get(field, field)
        near(all_rows["all_" + field].to_numpy(), reference[col].to_numpy(), field)
    assert (data.with_n + data.without_n + data.unknown_n == data.all_n).all()
    assert not data.loc[data.test.eq("4+5"), "with_n"].any()
    for arm in matrix.ARMS:
        s = data[[arm + "_" + k for k in DETAIL]].copy()
        s.columns = DETAIL
        assert (s.n == s.first_n + s.second_n).all()
        assert (s.n >= s.up + s.down).all()
        assert s.n.gt(0).equals(s["median"].notna())
        assert (s.mfe.dropna() >= 0).all() and (s.mae.dropna() <= 0).all()
        if arm in ARMS:
            assert data[arm + "_read"].eq("thin").equals(s.n.lt(20))
    return data


def consistent(data):
    """Label, never infer significance. Do not compare direction-free observations."""
    sets = {}
    for h in HORIZONS:
        rows = data[data.h == h].set_index(["cell", "test"])
        sets[h] = rows
    out = sets[5][list(IDENTITY)].copy()
    for arm in ARMS:
        same = np.logical_and.reduce([sets[h][arm + "_read"].eq(sets[5][arm + "_read"]) for h in HORIZONS])
        out[arm + "_read"] = np.where(same, sets[5][arm + "_read"], "mixed")
    for h, s in sets.items():
        for arm in ("with", "without", "base", "all"):
            for metric in ("n", "median", "dates"):
                key = arm + "_" + metric
                out[key + str(h)] = s[key]
        for field in ("up", "down", "first_n", "second_n", "first_median", "second_median"):
            out[field + str(h)] = s["with_" + field]
    out["enough_without"] = out[["without_n" + str(h) for h in HORIZONS]].min(axis=1) >= 20
    out["both_halves"] = np.logical_and.reduce([
        np.sign(out[half + "_median" + str(h)]) == np.sign(out["with_median" + str(h)])
        for h in HORIZONS for half in ("first", "second")])
    out["same_shift"] = np.logical_and.reduce([
        np.sign(out["with_median" + str(h)] - out["without_median" + str(h)]) ==
        np.sign(out["with_median" + str(h)]) for h in HORIZONS])
    return out.reset_index()


def summarize(data):
    for change, g in data.groupby(data.band == "change"):
        for label in conditions.TESTS:
            t = g[g.test == label]
            z = t[t.enough_without]
            changed = z[z.all_read.eq("nothing") & z.without_read.eq("nothing")]
            d = changed[changed.with_read.isin(["continuation", "reversal"])]
            # Each eligible comparison has one vote. Do not pool Hybrid
            # legs with ordinary markets, or overweight repeated dates.
            def oriented(arm):
                return (z[arm + "_median5"] * z.direction).median()
            delta = (z.with_median5 - z.without_median5) * z.direction
            yield dict(with_signal_5=oriented("with"), without_signal_5=oriented("without"),
                       base_signal_5=oriented("base"), all_signal_5=oriented("all"),
                       shift_5=delta.median(), population="change" if change else "extreme", test=label,
                       with_20=len(t), both_20=len(z), nothing=(z.with_read == "nothing").sum(),
                       mixed=(z.with_read == "mixed").sum(),
                       continuation=(z.with_read == "continuation").sum(),
                       reversal=(z.with_read == "reversal").sum(), unchanged_comparators=len(changed),
                       new_continuation=(d.with_read == "continuation").sum(),
                       new_reversal=(d.with_read == "reversal").sum(), both_halves=d.both_halves.sum(),
                       dates20=(d.with_dates5 >= 20).sum())


def audit(c13, work, exact=False, tabs=None):
    df, catalog = sample.events(c13, work)
    tags = sample.read(work, "tags.csv", "event")
    original = sample.reference(c13)
    root = work / ("exact" if exact else "inclusive")
    qualified, coverage = [], []
    for tab in sorted(tabs or catalog.tab.unique()):
        print("Checking", tab, flush=True)
        data = check(tab, root / f"{tab}.csv.gz", catalog, df, tags, exact, original)
        coverage.append(data.groupby(["tab", "band", "test", "h"])[
            ["with_n", "without_n", "unknown_n", "all_n"]].sum().reset_index())
        q = data[(data.with_n >= 20) & (data.direction != 0)]
        keep = q.groupby(["cell", "test"]).h.transform("size") == len(HORIZONS)
        qualified.append(consistent(q[keep]))
        del data
    q = pd.concat(qualified, ignore_index=True)
    pd.concat(coverage, ignore_index=True).to_csv(root / "coverage.csv", index=False)
    summary = pd.DataFrame(summarize(q))
    summary.to_csv(root / "summary.csv", index=False)
    q.to_csv(root / "directional.csv", index=False)
    for mode, g in q.groupby(q.band == "change"):
        z = g[g.enough_without]
        print("change" if mode else "extreme", len(g), len(z), Counter(z.with_read))
        print(z[z.with_read.isin(["continuation", "reversal"])][
            ["cell", "tab", "test", "with_read", "without_read", "all_read",
             "with_n5", "with_dates5", "without_n5", "both_halves"]].head(25).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("c13", "work"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--exact", action="store_true")
    parser.add_argument("--tabs", nargs="+")
    audit(**vars(parser.parse_args()))
