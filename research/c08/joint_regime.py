"""Repeat every C08 FX comparison at both terminal maturities and in all directions."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from functools import lru_cache
from pathlib import Path
import time

import numpy as np
import pandas as pd

import fx_scan
from joint_common import CELL, compare, volatility_bins, _stratum
from joint_freeze import verify_v2, OUT
from joint_market import contracts, symbol, SIDES, TENORS
from snapshots import ROOT, CACHE, STUDY, sha
from positioning import FX

KEY = ["rho_id","tenor","dir_a","dir_b"]
HEAD = ["status",*KEY,"strike_a","strike_b","unit_b","preferred_b","target_a",*CELL]


@lru_cache(2)
def twin():
    frame = pd.read_csv(ROOT/"fx_regime_corr.csv",usecols=["pair","driver","instrument","freq","regime","n","n_full"])
    frame.insert(0,"rho_id",frame.index)
    return frame


@lru_cache(2)
def states(pair, freq):
    return pd.read_csv(CACHE/"states"/f"{pair}_{freq}.csv",index_col="date",parse_dates=["date"],
                       dtype={k:float for k in twin().regime.unique()})


def leg_date_support(pair, freq, driver):
    m,_ = fx_scan.changes(freq)
    name = symbol(pair,driver)
    if driver=="spread":
        if name=="unavailable":
            return pd.DatetimeIndex([])
        y = m[name.split("-")[0]]-m.US2Y
    else:
        y = m[name]
    return m.index[m[pair].notna() & y.notna()]


def observations(group, marks):
    pair,freq,driver = (group[k].iat[0] for k in ["pair","freq","driver"])
    assert group.instrument.eq(symbol(pair,driver)).all()
    supported = leg_date_support(pair, freq, driver)
    masks = marks.reindex(supported)
    for row in group.itertuples():
        indicator = masks[row.regime]
        assert indicator.notna().sum()==row.n_full and indicator.eq(1).sum()==row.n
    return masks


def candidate_rows(pair,driver,groups,tenor):
    frames = contracts(pair,driver,tenor)
    sample = frames[1,1]
    hits = {k:(q.a.to_numpy(bool),q.b.to_numpy(bool)) for k,q in frames.items()}
    for freq, group, masks in groups:
        states_at_entry = masks.reindex(sample.index)
        width = tenor if freq=="D" else (tenor+4)//5
        bins_by_mask = {}
        for r in group.itertuples():
            flag = states_at_entry[r.regime].to_numpy(float)
            take = np.isfinite(flag)
            use = flag[take]==1
            key = np.packbits(take).tobytes()
            if key not in bins_by_mask:
                bins_by_mask[key] = volatility_bins(sample.v_a.to_numpy()[take],sample.v_b.to_numpy()[take])
            bins = bins_by_mask[key]
            for da,db in SIDES:
                a,b = hits[(da,db)]
                cell = compare(a[take],b[take],use,tenor,mode="full",bins=bins,width=width)
                if r.instrument=="unavailable":
                    cell["reason"]="no_curve"
                elif not len(sample):
                    cell["reason"]="no_contract"
                yield dict(status=STUDY,rho_id=r.rho_id,tenor=tenor,dir_a=da,dir_b=db,
                           **frames[da,db].attrs,**cell)


def rows(pair):
    src = twin().loc[twin().pair==pair]
    for driver, family in src.groupby("driver",sort=False):
        groups=[(freq,group,observations(group,states(pair,freq)))
                for freq,group in family.groupby("freq",sort=False)]
        for tenor in TENORS:
            yield from candidate_rows(pair,driver,groups,tenor)


def write_part(job):
    pair,dest = job
    path = Path(dest)/(pair+".csv")
    t0 = time.monotonic()
    expected = int(twin().pair.eq(pair).sum())*len(TENORS)*len(SIDES)
    if path.exists():
        with path.open() as f:
            assert sum(1 for line in f)==expected+1, path
        return path
    pending = path.with_suffix(".partial")
    with pending.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEAD, lineterminator="\n")
        w.writeheader()
        for i,r in enumerate(rows(pair),1):
            w.writerow(r)
            if i%2000==0:
                print(pair,i,round(time.monotonic()-t0,1),"s",_stratum.cache_info(),flush=True)
    assert i==expected
    pending.rename(path)
    print(pair,expected,"complete",round(time.monotonic()-t0,1),"s",flush=True)
    return path


def combine(folder,path):
    parts=[]
    for pair in FX:
        q=pd.read_csv(folder/(pair+".csv"),float_precision="round_trip")
        assert set(q.rho_id.unique())==set(twin().index[twin().pair.eq(pair)])
        parts.append(q)
    frame = pd.concat(parts,ignore_index=True).sort_values(KEY,kind="stable")
    assert len(frame)==len(twin())*8 and not frame.duplicated(KEY).any()
    assert frame.groupby(["rho_id","tenor"]).size().eq(4).all()
    valid=frame.dropna(subset=["dJ"])
    np.testing.assert_allclose(100*valid.dJ,valid.legs_pp+valid.correl_pp,atol=2e-12,rtol=0)
    if path.exists():
        raise FileExistsError(path)
    frame.to_csv(path,index=False,lineterminator="\n")
    print("DESCRIPTIVE",len(frame),"rows",len(valid),"with paired support",frame.p.count(),"X tests",sha(path))
    return frame


def run(repeat=False,workers=2):
    verify_v2()
    folder = OUT/("regime_repeat" if repeat else "regime")
    folder.mkdir(exist_ok=True,parents=True)
    jobs = [(p,folder) for p in FX]
    if workers==1:
        parts=list(map(write_part,jobs))
    else:
        with ProcessPoolExecutor(workers) as pool:
            parts=list(pool.map(write_part,jobs))
    assert len(parts)==len(FX)
    path=OUT/("regime_repeat.csv" if repeat else "regime.csv")
    combine(folder,path)
    if repeat:
        assert sha(path)==sha(OUT/"regime.csv")
        print("PASS · deterministic regime replay")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--workers",type=int,default=2)
    p.add_argument("--repeat",action="store_true")
    args=p.parse_args()
    run(args.repeat,args.workers)
