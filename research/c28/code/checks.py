"""Validate the frozen inputs and independently check released table invariants."""
from __future__ import annotations
import argparse
import csv
from hashlib import sha256
import json
import os

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

from inputs import (ADDED, BASE, CL, FOCUS, FX, MANAGED, OUT, PANEL, RATES, WORK)


def assert_hash(path, expected):
    if not path.is_file() or sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Missing or changed input {path.name}")


def inputs(symbols):
    a = pd.read_csv(OUT/"fx_sources.csv")
    b = pd.read_csv(OUT/"other_markets.csv")
    for s in symbols:
        path = WORK / f"bars/{s}.csv"
        if s in set(a.symbol):
            row = a[a.symbol == s]
            digest, = row.symbol_file_sha256.unique()
            hour_digest, = row.symbol_grid_sha256.unique()
            assert_hash(WORK/f"hours/{s}.csv", hour_digest)
        else:
            digest, = b[b.market == s].tape_sha256.unique()
        assert_hash(path, digest)
    index = pd.read_csv(OUT/"factor_coverage.csv")
    for name in ("iv","carry"):
        expected = index[index.factor.eq(name)]
        assert set(expected.symbol) == {p.stem for p in (WORK/"extra"/name).glob("*.csv")}
        for r in expected.itertuples():
            assert_hash(WORK / "extra"/name/f"{r.symbol}.csv", r.sha256)
    if "SPX" in symbols:
        for r in pd.read_csv(OUT/"equity_carry_sources.csv").itertuples():
            assert_hash(WORK / f"raw/distributions/{r.market}.json", r.sha256)
    print(f"Verified normalized files for {len(symbols)} markets and {len(index)} factors")


def released():
    coverage = pd.read_csv(OUT/"coverage.csv")
    assert set(coverage.market) == set(PANEL)
    assert (coverage.true_range > 0).sum() >= 55
    t = pd.read_csv(OUT/"tests.csv", low_memory=False)
    assert t.id.is_unique and t.market.nunique() == len(FOCUS)
    assert (t.n == t.early_n + t.late_n).all()
    assert (t.n >= t.ny17_n).all()
    assert t[t.grade.isin(["C","D"])].why.notna().all()
    assert (t["cut"] == (t.q <= .10)).all()
    for key, g in t.groupby("asset_class"):
        for p, q in [("p_joint", "q"), ("p_shift", "q_shift")]:
            np.testing.assert_allclose(false_discovery_control(g[p]),g[q],atol=1.e-7)
        assert g.market.map(CL).eq(key).all()
        print(key,len(g),g.grade.value_counts().to_dict())
    assert ((t.p_joint >= t.p_shift-1.e-8) & (t.p_joint >= t.p_calibration-1.e-8)).all()
    for col in ("real","model","q","p_joint"):
        rate = t.loc[~t.family.str.contains("side"), col].dropna()
        assert rate.between(-1.e-8,1.+1.e-8).all(), col
    nonempty = t[t.n.gt(0)]
    np.testing.assert_allclose(nonempty.real-nonempty.model,nonempty.effect,atol=2.e-8)
    assert (t.loc[t.grade.eq("A"),["cut","holds","beats"]]).all().all()
    assert (t.loc[t.grade.eq("B"),["cut","holds","beats"]].sum(axis=1)==2).all()
    assert (t.loc[t.grade.eq("D"),"early_effect"]*t.loc[t.grade.eq("D"),"late_effect"]<0).all()
    assert (t[(t.n > 0) & (t.family == "finish")].touches ==
            t[(t.n > 0) & (t.family == "finish")].n).all()
    z=t[t.family=="touch"]
    assert (z.touches==z.events).all()
    assert (z.finishes<=z.touches).all()
    for s in FOCUS:
        x=z[z.market==s]
        for mode in (["overlap", "close_overlap"] if s in RATES else ["overlap"]):
            scales = set(x.vol)
            for v in scales:
                for kind in (mode, mode.replace("overlap", "nonoverlap")):
                    rows = x[(x["sample"] == kind) & (x.vol == v)]
                    assert len(rows) == 40, (s, kind, v, len(rows))
            col=x[(x["sample"]==mode)&(x.vol==BASE[s])]
            assert len(col)==40, (s,mode,len(col))
            for _, g in col.groupby(["h","side"]):
                assert g.sort_values("k").touches.is_monotonic_decreasing
        assert set(t[t.market==s].family) >= {"touch","finish","side","residual_side"}
    for s in FX + ["BRENT", "XAUUSD"]:
        f=t[t.market==s]
        assert set(f.family)>={"levels","dnt","dnt_state","state"}
        assert f.loc[f.feature.eq("month"),"state"].nunique()==12
        assert set(f[f.family=="state"].feature) >= {"meeting","edge","yearend","trend","vol"}
    assert set(t[t.family=="calm"].market)==set(MANAGED)
    thin = pd.read_csv(OUT/"thin.csv",low_memory=False)
    assert thin.case_count.between(3,9).all()
    count=thin.groupby(["id","period"]).size()
    assert (thin.groupby(["id","period"]).case_count.first()==count).all()
    must=t[t.n.between(3,9)]
    assert set(must.id) <= set(thin.loc[thin.period.eq("all"),"id"])
    top=pd.read_csv(OUT/"map.csv")
    assert top.groupby("market").size().reindex(FX,fill_value=0).eq(3).all()
    assert not top.duplicated(["market","k","h","side"]).any()
    assert (top.early_n >= np.maximum(252,12*top.h)).all()
    assert (top.groupby("market").early_effect.transform(lambda s:s.abs().diff())<=1.e-9).fillna(True).sum() >= len(top)-top.market.nunique()
    live=json.loads((OUT/"today.json").read_text(),parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    assert set(live["markets"])==set(FOCUS)
    for s in FX:
        card=live["markets"][s]
        assert card["as_of"]=="2026-12-24"
        assert set(card["windows"])=={"10","21"}
        for h,w in card["windows"].items():
            assert w["expected_moves"]["rv21"]["sd"]>0
            assert len(w["touch"])==4
            for v in w["touch"].values():
                if v["current"] is not None:
                    current = v["current"]
                    sub=t[(t.market==s)&(t.family=="state")&(t.feature=="vol")&
                          (t.state==w["state"]["vol"])&(t.k==v["k"])&
                          (t.h==int(h))&(t.side==v["side"])]
                    assert len(sub)==1
                    assert current["events"]==int(sub.events.iloc[0]) and current["n"]==int(sub.n.iloc[0])
    months=pd.read_csv(OUT/"one_month.csv")
    np.testing.assert_allclose(months.margin_kills_points,months.premium_points.abs(),atol=1.e-7)
    y=pd.read_csv(OUT/"panel.csv")
    assert set("ex_"+name for name in ("FX","equity","rates","commodity","volatility"))<=set(y.group)
    for f in OUT.glob("*.csv*"):
        assert f.stat().st_size<95*1024**2
        header=pd.read_csv(f,nrows=0)
        assert not {"open","high","close","low","price"}.intersection(header.columns)
    print(f"Validated {len(t):,} test rows, {len(thin):,} thin observations and {len(FX)} FX cards.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only-inputs",action="store_true")
    args=parser.parse_args()
    inputs(PANEL)
    if not args.only_inputs:
        released()
