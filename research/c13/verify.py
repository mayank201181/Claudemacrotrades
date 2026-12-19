"""Independently reconcile published aggregates to the exported event observations.

    python -m research.c13.verify [path/to/results]

No input downloads. Events carry nine significant digits, summaries seven
and the website four decimal places. Source prices stay in the replay tests.
"""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

from attention import forward
from .aggregate import IDENTITY


def require(value, description):
    if not value:
        raise ValueError(description)


def near(actual, expected, field, *, packed=False):
    # CSV values are rounded both before and after independent arithmetic.
    error = 5.01e-5 if packed else 1e-5
    equal = np.isclose(actual, expected, rtol=5e-6, atol=error, equal_nan=True)
    if not equal.all():
        i = int(np.flatnonzero(~equal)[0])
        raise ValueError(f"{field} differs at {i}: {np.asarray(actual)[i]} vs {np.asarray(expected)[i]}")


def verify(folder):
    table = folder / "forward_table.json"
    data = forward._decode((table if table.is_file() else forward.LOCAL).read_bytes())
    rows = pd.read_csv(folder / "forward_table.csv", low_memory=False)
    mapping = pd.read_csv(folder / "mapping.csv", keep_default_na=False).set_index("map", verify_integrity=True)
    cases = pd.read_csv(folder / "events.csv", low_memory=False)
    paths = pd.read_csv(folder / "excursions.csv")
    live = pd.read_csv(folder / "coverage.csv")
    require(cases.event.is_unique and cases.event.equals(paths.event), "Broken excursion join")
    require(cases.score.between(0, 100).all() and live.score.between(0, 100).all(),
            "Score out of range")
    require((cases.sd60 > 0).all() and np.isfinite(cases.sd60).all(), "Invalid volatility")
    require((rows.as_of == data["as_of"]).all() and (cases.entry_date <= data["as_of"]).all(),
            "Wrong edition or incomplete close")
    require((cases.bar_utc.notna() | (cases.obs_date <= cases.entry_date)).all(), "Entry before observation")
    require(not rows.duplicated([*IDENTITY, "h"]).any(), "Duplicate statistic")
    require(rows.groupby(list(IDENTITY[:-1])).size().eq(3 * len(forward.BANDS)).all(),
            "Missing band or horizon")
    labels = rows.drop_duplicates("cell").set_index("cell")[list(IDENTITY)]
    require(len(rows) == len(labels) * 3, "Missing horizons")
    for field in IDENTITY:
        require(live.cell.map(labels[field]).equals(live[field]), "Mixed current " + field)
    require(live.score.map(forward.band).equals(live.band), "Wrong current score band")
    for field in ("tab", "role", "unit"):
        require(cases["map"].map(mapping[field]).equals(cases.cell.map(labels[field])), "Wrong mapping " + field)
    terms = pd.read_csv(folder / "joint_events.csv").set_index("event", verify_integrity=True)
    pairs = cases[cases.cell.map(labels.role) == "joint"].set_index("event")
    require(terms.index.equals(pairs.index), "Missing joint terms")
    require(terms.tenor.isin([21, 63, 126]).all(), "Invalid Hybrid tenor")
    for leg in ("a", "b"):
        links = terms["map_" + leg]
        require((links.map(mapping.role) == "leg_" + leg).all() and
                (links.map(mapping.id) == pairs["map"].map(mapping.id)).all(), "Wrong Hybrid leg")
        require(terms["side_" + leg].isin([-1, 1]).all() and
                (terms["strike_" + leg] > 0).all(), "Invalid joint threshold")
    require((terms.map_a.map(mapping.outcome) != terms.map_b.map(mapping.outcome)).all(), "Duplicate legs")
    bands = pd.cut(cases.score, [-1, 60, 75, 90, 95, 99, 101], labels=forward.BANDS, right=False)
    require((cases.cell.map(labels.band) == bands).all(), "Misclassified score")
    direction = cases.cell.map(labels.direction).replace(0, 1)
    last = pd.Series(True, index=cases.index)
    keys = {i: forward.key(r) for i, r in zip(labels.index, labels.itertuples(index=False, name=None))}
    require(set(data["cells"]) == {keys[i] for i in cases.cell.unique()}, "Wrong live cell set")

    if "regimes" in data:
        classified = cases.vix_tercile.ne(0) | cases.rates_tercile.ne(0)
        require(cases[["vix_tercile", "rates_tercile"]].isin(range(4)).all().all(), "Bad regime labels")
        require((cases.public_day[classified] <= cases.entry_date[classified]).all(),
                "Regime clock later than entry")

    for slot, days in enumerate(forward.HORIZONS):
        stats = rows[rows.h == days].set_index("cell", verify_integrity=True).sort_index()
        for column in IDENTITY:
            require(stats[column].equals(labels[column].sort_index()), "Mixed cells")
        require((live.cell.map(stats.n) == live["n"+str(days)]).all(), "Wrong edition counts")
        ret, mfe, mae = cases[f"r{days}"], paths[f"mfe{days}"], paths[f"mae{days}"]
        valid = ret.notna()
        require(valid.equals(mfe.notna()) and valid.equals(mae.notna()) and (last | ~valid).all(),
                "Incomplete forward path")
        last = valid
        require(((ret * direction <= mfe) | ~valid).all() and ((ret * direction >= mae) | ~valid).all()
                and (mfe[valid] >= 0).all() and (mae[valid] <= 0).all(), "Invalid excursions")
        scale = cases.sd60 * np.sqrt(days)
        frame = pd.DataFrame(dict(cell=cases.cell, entry=cases.entry_date, ret=ret, sigma=ret/scale,
                                  mfe=mfe, mae=mae, best=mfe/scale, worst=mae/scale,
                                  up=ret>0, down=ret<0))[valid]
        if "regimes" in data:
            # Recreate each disjoint sample directly on the retained paths,
            # independently of the build's ordering and median calculation.
            for axis, offset in (("vix_tercile", 0), ("rates_tercile", 6)):
                summary = frame.groupby(["cell", cases[axis]])["sigma"].agg(["size", "median"])
                for level in (1, 2, 3):
                    group = summary.reindex(pd.MultiIndex.from_product([stats.index, [level]]))
                    j = offset + (level-1)*2
                    pairs = [data["regimes"]["cells"][keys[i]][slot][j:j+2]
                             if keys[i] in data["cells"] else [0, None] for i in stats.index]
                    n, med = np.array(pairs, dtype=float).T
                    require(np.array_equal(n, group["size"].fillna(0)), "Wrong regime sample")
                    require(np.isclose(med, group["median"], rtol=5e-6, atol=.000501,
                                       equal_nan=True).all(), "Wrong regime median")
        groups = frame.groupby("cell")
        require((groups.size().reindex(stats.index, fill_value=0) == stats.n).all(), "Wrong n")
        require((stats.thin == (stats.n < 20)).all(), "Wrong thin flag")
        sample = stats[stats.n > 0]
        require((stats.loc[stats.n == 0, "read"] == "thin").all(), "Empty cell with a read")
        for field in ("up", "down"):
            require(groups[field].sum().equals(sample[field]), "Wrong " + field)
        near(groups.up.mean() * 100, sample.share_up, "share_up")
        for kind, suffix in (("ret", "_raw"), ("sigma", "")):
            for name, estimates in (("mean", groups[kind].mean()), ("median", groups[kind].median()),
                                    ("q25", groups[kind].quantile(.25)), ("q75", groups[kind].quantile(.75))):
                near(estimates, sample[name + suffix], name + suffix)
            worst = groups[kind].min().where(sample.direction >= 0, groups[kind].max())
            near(worst, sample["worst" + suffix], "worst" + suffix)
        for kind, column in (("mfe", "mfe_raw"), ("mae", "mae_raw"), ("best", "mfe"), ("worst", "mae")):
            near(groups[kind].median(), sample[column], column)
        require((sample.base_n > 0).all(), "Missing unconditional sessions")
        require(((sample.base_up + sample.base_down) <= sample.base_n).all(), "Bad control counts")
        require(((sample.base_q25 <= sample.base_median) & (sample.base_median <= sample.base_q75)).all(),
                "Bad control quantiles")
        near(sample.base_up * 100 / sample.base_n, sample.base_share_up, "unconditional share")
        # Allow for seven-significant-digit quantile ties at a read boundary.
        med = sample["median"]
        expected = np.select([sample.n < 20, (sample.direction == 0) | (med == 0)
                              | med.between(sample.base_q25, sample.base_q75), med * sample.direction > 0],
                             ["thin", "nothing", "continuation"], "reversal")
        boundary = (sample.n >= 20) & (sample.direction != 0) & (
            (med == sample.base_q25) | (med == sample.base_q75))
        require(((sample.read == expected) | boundary).all(), "Wrong directional read")
        require((groups.entry.min() == sample.start).all() and (groups.entry.max() == sample.end).all(),
                "Wrong sample dates")
        require((groups.entry.nunique() == sample.entry_dates).all(), "Wrong distinct date count")
        second = frame.entry >= frame.cell.map(sample.second_start)
        require((frame[second].groupby("cell").entry.min() == sample.second_start).all(), "Missing split date")
        require((sample.first_n <= sample.n // 2).all(), "Split later than the middle")
        for half, select in (("first", ~second), ("second", second)):
            section = frame[select].groupby("cell")
            count = section.size().reindex(sample.index, fill_value=0)
            require((count == sample[half+"_n"]).all(), "Wrong split")
            for k in ("up", "down"):
                counts = section[k].sum().reindex(sample.index, fill_value=0)
                require((counts == sample[half+"_"+k]).all(), "Wrong split " + k)
            near(section.ret.median().reindex(sample.index), sample[half+"_med_raw"], "split raw")
            near(section.sigma.median().reindex(sample.index), sample[half+"_med"], "split median")
        packed = [forward._expand(data["cells"][keys[i]][slot], role == "joint")
                  for i, role in zip(sample.index, sample.role)]
        live_stats = pd.DataFrame(packed, index=sample.index)
        joint = sample.role == "joint"
        if joint.any():
            hits = frame.ret.ge(100).groupby(frame.cell).sum()
            require((hits[joint] == sample.hits[joint]).all(), "Wrong joint hits")
            require((sample.hits[joint] == live_stats.hits[joint]).all(), "Wrong live joint hits")
        for field in (*forward.COUNTS, "first_n", "read"):
            require(sample[field].equals(live_stats[field]), "Wrong live " + field)
        for field in (*forward.STATS, "first_med", "second_med"):
            near(live_stats[field].astype(float), sample[field], field, packed=True)
        print(f"{days}d · {len(frame):,} paths · {len(sample):,} populated cells", flush=True)
    print(f"Verified {len(cases):,} event outcomes and {len(live):,} current mappings.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent)
