"""Post-freeze delivery checks. This module never supplies a signal, price or study result."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from asiaflows import build
from .build_flows_stats import LIMIT
from .conversion import obtain
from .markets.instruments import FULL, SHARED
from .markets.quality import clock_fields
from .observations import dashboard_lines, WINDOWS, MONTHS
from .prices import LOCAL_RATES
from .verify_inputs import HERE, WORK, STATE


def load(path):
    def check(x):
        raise ValueError(f"Invalid JSON number {x}")
    return json.loads(path.read_bytes(),parse_constant=check)


def output(df, path, save):
    csv = df.to_csv(index=False,lineterminator="\n",float_format="%.10g").encode()
    if save:
        path.write_bytes(csv)
    if not path.is_file() or path.read_bytes() != csv:
        raise ValueError(f"Different {path.name}")


def price_checks(work, out, save):
    hashes = pd.read_csv(out/"price_hashes.csv").set_index("market")
    market = pd.read_csv(HERE/"markets"/"coverage.csv").set_index("market")
    local = pd.read_csv(HERE/"rates"/"coverage.csv")
    rows = local[local.role=="outcome"]
    assert set(hashes.index)==set([*FULL,*LOCAL_RATES])
    assert set(market[market.shared==1].index) == set(SHARED)
    assert market.loc[SHARED].study_complete_ohlc.gt(0).all()
    assert set(rows.ticker)==set(LOCAL_RATES)
    for key,r in hashes.iterrows():
        archive = work/"panel"/(key+".csv")
        assert hashlib.sha256(archive.read_bytes()).hexdigest() == r.sha256
        if key in market.index:
            assert market.loc[key,"sha256"] == r.sha256
        else:
            assert set(rows.loc[rows.ticker==key,"file_sha256"]) == {r.sha256}
    core = pd.read_csv(HERE/"markets"/"clocks.csv")
    rows = rows.groupby(["ticker","local_clock"]).close_n.sum().reset_index()
    more = pd.DataFrame([dict(market=v.ticker, clock=v.local_clock, n=v.close_n,
                              **clock_fields(v.local_clock)) for v in rows.itertuples()])
    clocks = pd.concat([core,more],ignore_index=True)
    assert np.array_equal(clocks.groupby("market").n.sum().sort_index(),hashes.rows.sort_index())
    clocks = clocks[clocks.clock!="LON00_proxy"].copy()
    assert set(clocks.market)==set(hashes.index)
    for month in ["jan","jul"]:
        clocks[month+"_order"] = clocks[month+"_minutes"].rank(method="dense").astype(int)
    clocks = clocks.sort_values(["jan_order","market","clock"])
    output(clocks,out/"close_order.csv",save)
    print(f"{len(hashes)} hashes verified. {len(SHARED)} required markets with some OHLC.")


def tab_checks(work,out,save):
    state = load(work/STATE)
    flow = dashboard_lines(state,obtain(state,work))
    file = out/"flows_stats.json"
    doc, today = load(file), load(out/"today.json")
    assert file.stat().st_size < LIMIT and doc["as_of"] == today["as_of"] == state["built_at"]
    assert set(flow)==set(doc["lines"])=={l["id"] for l in today["lines"]}
    now = {l["id"]: l for l in today["lines"]}
    cached = state["panels"]
    result = []
    for key,line in flow.items():
        x = doc["lines"][key]
        dates = [t.date().isoformat() for t in line.frame.index]
        assert dates[-1] == x["as_of"] == now[key]["as_of"]
        assert x["sentence"].endswith(".") and x["sentence"] == now[key]["sentence"]
        assert set(int(w) for w in x["windows"]) == set(WINDOWS[line.freq])
        if key in cached:
            z = cached[key]["stats"]
            assert z["as_of"] == x["as_of"]
            store = {1:(z["last"],z["pct_last"])}
            for p in ["short","mid","long"]:
                store[z["n_"+p]] = z["sum_"+p], z["pct_"+p]
        else:
            store = {}
        # Use production rolling and plain Python comparisons instead of expanding.rank.
        series = [float(t) if pd.notna(t) else None for t in line.frame.flow]
        for w,info in x["windows"].items():
            amount,rank,n = info["sum"], info["pct"], info["n"]
            assert [amount,rank,n] == now[key]["windows"][w]
            total = build.rolling(series,int(w))
            prior = [(t,v) for t,v in zip(dates[:-1],total[:-1]) if v is not None]
            assert amount == total[-1] and info["history_n"] == len(prior)
            if amount is not None:
                cases = [t for t,v in prior if (v>=amount if amount>0 else v<=amount if amount<0 else True)]
                assert len(cases)==n and cases[-30:][::-1]==info["dates"]
                if prior:
                    exact = 100*sum((v<amount)+0.5*(v==amount) for t,v in prior)/len(prior)
                    assert abs(rank-exact) <= .0050001
            else:
                assert n is None and rank is None
            vals = [v for v in total if v is not None]
            inclusive = build.pct_rank(vals,amount) if amount is not None else None
            if int(w) in store:
                stored, pct = store[int(w)]
                assert stored == amount, (key,w,stored,amount)
            else:
                stored, pct = None,None
            assert set(info["after"])=={"index","yield","fx"}
            for block in info["after"].values():
                assert set(block) == {"5","20"}
                for cell in block.values():
                    assert len(cell)==len(doc["columns"])==9
                    m,med,up,j,ctrl,up2,pair,up3,fresh=cell
                    assert 0 <= j <= m <= (n or 0) and 0 <= fresh <= m
                    assert (med is None)==(up is None)==(m==0)
                    assert (pair is None)==(up3 is None)==(ctrl is None)==(up2 is None)==(j==0)
                    assert all(a is None or 0<=a<=1 for a in (up,up2,up3))
            result.append(dict(line=key,as_of=dates[-1],window=int(w),period=line.freq,
                               usd_mn=amount,prior_only_pct=rank,prior_cases=n,past=len(prior),
                               with_today_pct=inclusive,cached_usd_mn=stored,cached_pct=pct))
    tab = pd.DataFrame(result)
    output(tab,out/"tab_checks.csv",save)
    dup = tab[tab.cached_pct.notna()]
    print(f"{len(flow)} lines, {len(result)} sums. {len(dup)} equal cached sums. "
          f"{(dup.with_today_pct!=dup.cached_pct).sum()} inclusive percentile differences.")


def probabilities(out, tests):
    spec = load(out/"inference.json")
    extra = [pd.read_csv(out/(f+".csv"), low_memory=False)
             for f in ("next_flows","currency","fixing_sensitivity","resolution")]
    strict = tests.loc[tests.asset_class=="FX",["strict_p","strict_q"]]
    q = np.r_[tests.q,strict.strict_q,*[x.q for x in extra]]
    p = np.r_[tests.p,strict.strict_p,*[x.p for x in extra]]
    assert spec["main"]==len(tests) and spec["strict_fx"]==len(strict)
    assert spec["additional"]==[len(t) for t in extra]
    assert spec["hypotheses"]==len(p) and spec["eligible"]==np.isfinite(p).sum()
    assert spec["accepted"]==(q<=.10).sum() and spec["draws"]==2000 and spec["seed"]==20261227
    # Recompute all BH q values from integer Monte Carlo counts in the exported files.
    k = np.rint(np.nan_to_num(p,nan=1.) * 2001)
    assert ((k>=1)&(k<=2001)).all()
    np.testing.assert_allclose(p[np.isfinite(p)],k[np.isfinite(p)]/2001,atol=6e-10,rtol=0)
    counts = np.bincount(k.astype(int),minlength=2002).cumsum()
    adj = (np.arange(2002)/2001)*len(p)/np.maximum(1,counts)
    lookup = np.minimum.accumulate(adj[::-1])[::-1]
    np.testing.assert_allclose(q,lookup[k.astype(int)],atol=6e-10,rtol=0)
    print(f"{len(p)} probabilities checked against all 2001 attainable values.")


def tests_checks(out):
    t = pd.read_csv(out/"tests.csv",low_memory=False)
    assert not t.test_id.duplicated().any()
    assert (t.n==t.pre_n+t.late_n).all() and (t.raw_n>=t.n).all() and (t.signals>=t.raw_n).all()
    assert (t.reports>=t.n).all() and (t.controls<=t.reports).all()
    assert (t.strict_n<=t.n).all() and (t.nonoverlap_n<=t.n).all()
    assert t.mae_z.dropna().between(0,.5).all()
    assert t.dual_mae.dropna().between(0,.5).all()
    a = t[t.asset_class!="basket"]
    cost = pd.read_csv(HERE/"markets"/"costs.csv").set_index("market")
    np.testing.assert_allclose(a.cost,cost.cost.reindex(a.market))
    assert np.array_equal(a.unit,cost.unit.reindex(a.market))
    np.testing.assert_allclose(t.excess,t["mean"]-t.normal,atol=3e-6,rtol=2e-7,equal_nan=True)
    assert (t.grade.isin(["A","B","C","D"])).all()
    assert t[t.grade.isin(["C","D"])].read.notna().all()
    split = (t.pre_n>=10)&(t.late_n>=10)
    rev = split & (t.pre_excess*t.late_excess<0)
    assert (rev==t.grade.eq("D")).all()
    assert ((t.cut==1)==((t.q<=.1)&(t.n>=10))).all()
    score = t.cut+t.both+t.beats
    assert np.array_equal(t.grade,np.select([rev,score.eq(3),score.eq(2)],["D","A","B"],default="C"))
    assert (t[t.n<10].grade=="C").all()
    for kind in ("tail","monthly"):
        for key, part in t[t.family==kind].groupby("line"):
            f = part.frequency.iat[0]
            assert set(part.window)==set(WINDOWS[f])
            assert set(part["h"])=={1,5,10,20}
            assert part.groupby(["window","market","h"]).size().eq(4).all()
    assert set(t.loc[t.family=="monthly","line"])==set(MONTHS)
    assert set(t.loc[t.family=="tail","line"])=={s["id"] for s in build.SERIES}
    assert set(t.loc[t.family=="joint","market"])>=set(SHARED)
    assert not (t.loc[t.pre_n.gt(0),"first"]>="2019").any()
    assert not (t.loc[t.late_n.gt(0),"last"]<"2019").any()
    probabilities(out,t)
    thin = pd.read_csv(out/"thin.csv",low_memory=False)
    assert thin.after.notna().all() and thin.p.between(1/2001-1e-12,1).all()
    assert (thin.date<=thin.gate).all() and (thin.gate<thin.entry).all()
    assert (thin.entry<thin.exit).all() and (thin.exit<="2026-12-25").all()
    for name,c in [("matched","n"),("unpaired","raw_n"),("pre","pre_n"),("late","late_n")]:
        mask = a[c].between(3,9)
        if c!="n":
            mask &= a[c].ne(a.n)
        expect = a[mask].set_index("test_id")[c].sort_index()
        actual = thin[thin["sample"]==name].groupby("test_id").gate.nunique().sort_index()
        assert expect.equals(actual),name
    for name,table,col,prob in [("strict",a[a.asset_class=="FX"],"strict_n","strict_p"),
                                ("fixing",pd.read_csv(out/"fixing_sensitivity.csv"),"n","p")]:
        ids=table[table[col].between(3,9)].set_index("test_id")
        got=thin[thin["sample"]==name].groupby("test_id")
        assert ids[col].sort_index().equals(got.gate.nunique().sort_index())
        np.testing.assert_allclose(ids[prob].sort_index(),got.p.first().sort_index())
    print(f"{len(t)} forward rows and {len(thin)} thin observations verified.")


def history_checks(out):
    h = pd.read_csv(out/"history.csv.gz",low_memory=False)
    assert not h.duplicated(["line","window","date"]).any()
    assert (h.date<=h.known).all()
    for leg in ("fx","eq","y","extra","extra2"):
        anchor = h[leg+"_entry"]
        assert (h.known[anchor.notna()] < anchor.dropna()).all()
        for z in (1,5,10,20):
            x = h[leg+"_"+str(z)].notna()
            end = h[leg+"_exit_"+str(z)]
            assert (anchor[x]<end[x]).all()
            assert (end[x] <= "2026-12-25").all()
    observed = h[h.match.notna()]
    assert (observed.match < observed.start).all()
    assert (abs(observed.ref_z-observed.matched_z) <= .5000001).all()
    print(f"{len(h)} line-window dates checked for entry, exit, caliper and match order.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work",type=Path,default=WORK)
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--publish",action="store_true",help="Write the two audit tables")
    p.add_argument("--inputs-only",action="store_true")
    a = p.parse_args()
    price_checks(a.work,a.out,a.publish)
    tab_checks(a.work,a.out,a.publish)
    if not a.inputs_only:
        tests_checks(a.out)
        history_checks(a.out)


if __name__ == "__main__":
    main()
