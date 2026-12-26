"""Audit primary arms and saved placebo draws, using direct shifts instead of FFT."""
from __future__ import annotations

from collections import Counter
import csv
import gzip

import numpy as np
import pandas as pd
from scipy.stats import binomtest, false_discovery_control

from build import Study
from cases import key_pair
from panel import MARGIN, OUT, H, SIDES, write


def close(left, right, atol=2e-7):
    np.testing.assert_allclose(left, right, rtol=2.e-7, atol=atol, equal_nan=True)


def primary_dates(x):
    """Dated attribution for each arm, without duplicating a row per horizon."""
    ledger = []
    for test in ("B", "C", "E"):
        for s, side in SIDES.items():
            keys = key_pair(test, s)
            arms = [x.cases[k] for k in keys]
            if test == "C":
                np.testing.assert_array_equal(*[x[side+"_start"][q] for q in arms])
            for arm, key, q in zip(("a", "b"), keys, arms):
                markets = x["market"][q]
                starts = x[side+"_start"][q]
                assert np.unique(starts).size == len(q) and (starts >= 0).all()
                data = dict(test=test, side=side, arm=arm, signal=key[2], level=key[1], condition=key[3],
                            market=x.labels[markets], asset_class=x.classes[markets], source=x["segment"][q],
                            unit=x.units[markets], start=x.date(starts), entry=x.date(q),
                            age=q-starts+1, closes_outside=x[side+"_outside"][q], ny17=x["ny17"][q],
                            proxy_to_entry=x[side+"_proxy"][q], match_cell=x["bin"][q])
                for h in (2, 5, 10):
                    ok = np.isfinite(x["r"+str(h)][q])
                    if test == "C":
                        ok &= np.isfinite(x["r"+str(h)][arms[int(arm == "a")]])
                    data.update({f"used{h}": ok.astype(int), f"move{h}": x["native"+str(h)][q],
                                 f"s{h}": x["r"+str(h)][q], f"normal{h}": x.control(q, h, "all", "base", s),
                                 f"match{h}": x.control(q, h, "all", "match", s),
                                 f"match_days{h}": x["match_n"+str(h)][q]})
                ledger.append(pd.DataFrame(data))
    frame = pd.concat(ledger, ignore_index=True)
    assert not frame.duplicated(["test", "side", "arm", "market", "start"]).any()
    write(frame, "primary_dates.csv.gz")
    return frame


def direct_shifts(x, side, h, ids, draws):
    """Explicit timing placebo. Count all 2,000 rotations by modular lookup."""
    y = x["r"+str(h)]
    score = np.zeros(len(draws))
    for m in np.unique(x["market"][ids]):
        loc = ids[x["market"][ids] == m]
        item = x.meta.iloc[m]
        start, stop = int(item.offset), int(item.offset + item.n)
        grid = np.flatnonzero(np.isfinite(y[start:stop])) + start
        rank = np.searchsorted(grid, loc)
        assert np.array_equal(grid[rank], loc)
        wins = (side*y[grid] > 0).astype(float)
        baseline = wins.mean()
        same = x.control(loc, h, "all", "base", side)
        close(same, baseline)
        moved = (rank[None, :]+draws[:, None]) % len(grid)
        score += wins[moved].sum(axis=1) - len(loc)*baseline
    return score / len(ids)


def verify_family(x, ledger):
    primary = pd.read_csv(OUT/"primary.csv")
    scan = pd.read_csv(OUT/"tests.csv", low_memory=False)
    cells = scan.loc[scan.status != "scan"]
    assert len(primary) == 18 and len(cells) == 36
    assert not primary.duplicated(["test", "side", "h"]).any()
    draws = np.zeros(1, dtype=int)
    null = OUT/"placebo.csv.gz"
    if MARGIN == .5:
        placebos = pd.read_csv(null)
        draws = np.r_[draws, placebos["shift"].to_numpy()]
        assert len(draws) == 2001
    else:
        assert not null.exists() and "q" not in primary
    ps = []
    for r in primary.itertuples():
        s = 1 if r.side == "low" else -1
        h = r.h
        a, b = [x.cases[k] for k in key_pair(r.test, s)]
        good_a, good_b = [np.isfinite(x["r"+str(h)][q]) for q in (a, b)]
        if r.test == "C":
            good_a = good_b = good_a & good_b
        a, b = a[good_a], b[good_b]
        obs = ledger[(ledger.test == r.test) & (ledger.side == r.side) & (ledger["used"+str(h)] == 1)]
        for arm, q in [("a", a), ("b", b)]:
            part = obs[obs.arm == arm]
            assert len(part) == len(q) == getattr(r, "n_"+arm)
            vals = (part["s"+str(h)]*s > 0).astype(float)
            close(vals.mean(), getattr(r, "raw_"+arm))
            close((vals - part["normal"+str(h)]).mean(), getattr(r, "excess_"+arm))
            count = part.entry.str[:7].value_counts()
            close(len(part)**2 / (count**2).sum(), getattr(r, "eff_"+arm))
        arms = cells[(cells.section == r.test) & (cells.side == r.side) & (cells.h == h)]
        assert sorted(arms.n) == sorted([len(a), len(b)])
        close(sorted(arms.bounce), sorted([r.raw_a, r.raw_b]))
        brute = direct_shifts(x, s, h, a, draws) - direct_shifts(x, s, h, b, draws)
        close(brute[0], r.effect, 1.e-8)
        if MARGIN == .5:
            close(brute[1:], placebos[f"{r.test}_{r.side}_{r.h}"], 1.e-8)
            p = (1+(abs(brute[1:]) >= abs(brute[0])-1.e-12).sum()) / len(draws)
            close(p, r.p)
            ps.append(p)
    if MARGIN == .5:
        close(false_discovery_control(ps, method="bh"), primary.q)
    print(len(ledger), "candidate rows,", len(primary), "contrasts,", 18*(len(draws)-1), "timing shifts verified")


def verify_controls():
    df = pd.read_csv(OUT/"bounce.csv.gz")
    fx = pd.read_csv(OUT/"fx_clock.csv.gz")
    keys = ["population", "period", "side", "k", "h"]
    assert not df.duplicated(keys+["sample"]).any()
    filled = df[df.n > 0]
    close(filled.bounce+filled.continuation+filled.flat, 1.)
    close(filled.bounce_first+filled.continue_first+filled.neither, 1.)
    close(filled.bounce*filled.bounce_mean_s.fillna(0) +
          filled.continuation*filled.continue_mean_s.fillna(0), filled.mean_s)
    usd = fx[(fx.clock == "all") & (fx.weighting == "one_per_month")].set_index(keys)
    eq = df[df["sample"] == "one_per_month"].set_index(keys).loc[usd.index]
    close(usd.bounce, eq.bounce)
    close(usd.weight, usd.months)
    a = pd.read_csv(OUT/"market_bounce.csv.gz")
    b = pd.read_csv(OUT/"market_controls.csv.gz")
    common = ["market", "period", "side", "k", "h"]
    for sample in ["base", "match"]:
        z = a.merge(b.loc[b["sample"] == sample], on=common, how="left", validate="1:1",
                    suffixes=["", "_ctrl"])
        close(z[sample+"_n"], z.covered)
        use = z.covered > 0
        close(z.loc[use, sample], z.loc[use, "bounce_ctrl"])
    print(len(df), "pooled distributions and", len(a), "market comparators verified")


def verify_thin(x):
    """Independently count expected combinations. Check every date vector."""
    expected = Counter()
    for (section, age, signal, arm, s), indices in x.cases.items():
        if section == "B_days" or arm == "observable":
            continue
        for era in ["all", "since_2000", "through_2015", "2016_2026"]:
            q = indices[x.period(indices, era)]
            counts = np.bincount(x["market"][q])
            for n in counts[(counts >= 2) & (counts <= 9)]:
                expected[section, era, n] += 1
    counts = Counter()
    checked_p = 0
    with gzip.open(OUT/"thin.csv.gz", "rt", newline="") as stream:
        for i, row in enumerate(csv.DictReader(stream)):
            n = int(row["n"])
            days = row["dates"].split()
            assert n == len(days) and 2 <= n <= 9 and days == sorted(set(days))
            assert row["start_year"] <= days[0][:4] and row["source"]
            counts[row["section"], row["period"], n] += 1
            sign = 1 if row["side"] == "low" else -1
            for h in map(str, H):
                native = row["move"+h].split()
                z = row["s"+h].split()
                assert len(native) == len(z) == n
                actual = [float(v) for v in z if v != "NA"]
                wins = sum(sign*v > 0 for v in actual)
                assert wins == int(row["bounce_n"+h]) and len(actual) == int(row["observed"+h])
                if i % 977 == 0 and actual:
                    p = binomtest(wins, len(actual), float(row["base"+h])).pvalue
                    close(p, float(row["p"+h]), 1.e-5)
                    checked_p += 1
    assert counts == expected
    print(sum(counts.values()), "thin cells,", checked_p, "sampled exact probabilities verified")


if __name__ == "__main__":
    study = Study()
    dated = primary_dates(study)
    verify_family(study, dated)
    verify_controls()
    verify_thin(study)
