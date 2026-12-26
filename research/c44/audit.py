"""Reconcile the distributed outputs. No raw prices or access to the download store."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .curves import SPREADS
from .inference import OFFSETS, bh
from .inputs import END

COUNT = 6065


def audit(directory):
    t = pd.read_csv(directory/"tests.csv").set_index("id")
    assert len(t) == COUNT and t.index.is_unique
    assert set(t.grade) <= set("ABCD")
    assert (t.n == t.pre_n+t.post_n).all()
    assert (t.anchors >= t.n).all() and (t.n >= t.matched_n).all()
    assert (t.loc[t.grade.isin(["C", "D"]), ["looked_good", "broke", "support"]].notna().all().all())
    assert t.loc[t.grade.eq("A"), ["fdr", "split", "beat_match"]].all().all()
    assert t.loc[t.n.lt(10), "grade"].eq("C").all()
    assert np.allclose(t.q, bh(t.p), atol=2e-8)
    assert (t.p_max >= t.p-1e-8).all()
    assert (t.p >= .99/2001).all() and (t.p <= 1).all()
    shifts = pd.read_csv(directory/"shifts.csv")
    assert np.array_equal(shifts.weekday_shift, OFFSETS)
    assert shifts.tests.eq(COUNT).all()
    cols = ["id", "date", "entry", "exit", "known", "fact", "y", "cost", "net", "excess",
            "side", "control", "donors", "a", "b", "fx"]
    cases = pd.read_csv(directory/"cases.csv.gz", usecols=cols, low_memory=False)
    assert not cases.duplicated(["id", "date"]).any()
    assert (cases.entry <= cases.exit).all() and (cases.exit <= cases.known).all()
    assert (cases.known <= "2026-12-26").all()
    assert (cases.date >= "2000-01-03").all() and (cases.date <= str(END.date())).all()
    assert ((cases.date >= "2019") == (cases.exit >= "2019")).all()
    assert (cases.fact.isna() | (cases.fact <= cases.date)).all()
    wait = cases.id.map(t.start) == "next"
    assert (cases.loc[wait, "entry"] > cases.loc[wait, "date"]).all()
    assert (cases.loc[cases.control.notna(), "donors"] >= 5).all()
    assert (cases.cost >= 0).all()
    assert np.allclose(cases.net, cases.y*cases.side-cases.cost, atol=1e-6)
    paired = cases.a.notna()
    legs = cases.loc[paired, ["a", "b", "fx"]]
    assert legs[["a", "b"]].notna().all().all()
    assert np.allclose(legs.sum(axis=1), cases.loc[paired, "y"], atol=1e-6)
    thin = pd.read_csv(directory/"thin.csv", usecols=["id", "date", "sample", "p_sign", "n"])
    assert thin.n.between(3, 9).all() and thin.p_sign.between(0, 1).all()
    for prefix, sample, mask in [("", "all", cases.id > 0), ("pre_", "through 2018", cases.date < "2019"),
                                 ("post_", "2019–26", cases.date >= "2019")]:
        frame = cases[mask]
        g = frame.groupby("id")
        sizes = g.size().reindex(t.index, fill_value=0)
        assert np.array_equal(sizes, t[prefix+"n"])
        for a, b in [("y", "median"), ("cost", "cost"), ("net", "net"), ("excess", "edge")]:
            assert np.allclose(g[a].median().reindex(t.index), t[prefix+b],
                               equal_nan=True, atol=1e-6), (prefix, a)
        wanted = sizes.between(3, 9) & t.family.ne("panel")
        want = frame[frame.id.isin(wanted.index[wanted])].set_index(["id", "date"]).index.sort_values()
        got = thin[thin["sample"] == sample].set_index(["id", "date"]).index.sort_values()
        assert want.equals(got)
    jan = pd.read_csv(directory/"january.csv")
    assert len(jan) == 27*18 and not jan.duplicated(["year", "target"]).any()
    assert jan.groupby("target").year.nunique().eq(27).all()
    assert jan.loc[jan.ten.notna(), "valid"].eq(10).all()
    markets = pd.read_csv(directory/"markets.csv")
    assert markets.market.is_unique and markets.requested.sum() == 56
    assert markets.loc[markets.role.isin(["panel", "official close"]) & markets.ohlc.ge(100)].shape[0] >= 55
    assert markets[["cost", "floor", "clock"]].notna().all().all()
    rolls = pd.read_csv(directory/"roll_days.csv")
    assert not rolls.duplicated(["market", "date"]).any()
    assert markets.rolls.sum() == len(rolls)
    source = pd.read_csv(directory/"receipts.csv.gz")
    assert source.url.notna().all() and source.sha256.str.fullmatch("[0-9a-f]{64}").all()
    assert source.fetched_utc.notna().all()
    states = json.loads((directory/"energy_state.json").read_text())
    assert set(item["spread"] for item in states["spreads"]) == set(SPREADS)
    assert len(states["spreads"]) == len(SPREADS)
    for line in states["spreads"]:
        assert line["sentence"].endswith(".")
        if line["current"] is not None:
            assert line["mark_date"] == states["last_expected"]
        for k, h in [("s5", 5), ("s20", 20)]:
            if line.get(k):
                event = line[k]
                r = t.loc[event["test"]]
                assert r.family == "analog" and r.horizon == h and r.signal == line["state"]
                assert r.target == line["spread"] and r.n == event["n"]
                assert r.grade == event["grade"]
    today = json.loads((directory/"today.json").read_text())
    assert today["primary_tests"] == len(t)
    assert today["current_count"] == sum(item["current"] is not None for item in states["spreads"])
    assert today["grade_counts"] == t.grade.value_counts().to_dict()
    print(f"Reconciled {len(t):,} tests, {len(cases):,} event rows, {len(thin):,} thin rows, "
          f"{len(rolls):,} switches, {len(source):,} receipts and {len(SPREADS)} states.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    audit(parser.parse_args().directory)
