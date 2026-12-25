"""One pooled BH adjustment across descriptive comparisons. No train/test selection."""
from __future__ import annotations

import argparse
import csv

import numpy as np
import pandas as pd

from freeze import verify,GRIDS
from panel import KEY,LOCAL
from snapshots import ROOT,CACHE,STUDY

TKEY = ["series",*KEY]


def bh(values):
    p = np.asarray(values,dtype=float)
    p = np.where(np.isnan(p),1.,p)
    assert ((p>=0)&(p<=1)).all()
    ix = np.argsort(p,kind="stable")
    z = p[ix]*len(ix)/np.arange(1,len(ix)+1)
    q = np.empty_like(z)
    q[ix] = np.minimum.accumulate(z[::-1])[::-1].clip(max=1.)
    return q


def grids():
    a = {name:pd.read_csv(CACHE/f"{name}.csv",low_memory=False,float_precision="round_trip")
         for name in GRIDS}
    q = bh(np.concatenate([v.p.to_numpy() for v in a.values()]))
    j=0
    for name,df in a.items():
        df["q"] = q[j:j+len(df)]
        j += len(df)
        df["bh10"] = (df.q<=.10).astype(int)
        if "status" not in df:
            df.insert(0,"status",STUDY)
        assert df.status.eq(STUDY).all()
        assert not df.loc[df.p.isna(),"bh10"].any()
    assert j==len(q)
    return a


def ranked(x):
    data=x[(x.period=="all")&(x.n_events>=5)&(x.n_free>=5)&(x.n_years>=5)].copy()
    data["edge"] = data.hit_rate-data.null_hit
    data["score"] = data.edge*data.n_events/(data.n_events+10)
    return data.sort_values(["score","n_events","series","instrument","event","economy","family"],
                            ascending=[False,False,True,True,True,True,True])


def best(x):
    out=[]
    z = ranked(x).drop_duplicates(["economy","family","series"])
    for iso in sorted(LOCAL):
        for fam in ["policy","equity15","equity10","fx","macro"]:
            base=x[(x.economy==iso)&(x.family==fam)&(x.period=="all")]
            rows=z[(z.economy==iso)&(z.family==fam)]
            d=dict(status=STUDY,economy=iso,family=fam,n_series=base.series.nunique(),
                   n_ranked=len(rows),max_n=0 if base.empty else int(base.n_events.max()))
            for i,r in enumerate(rows.head(3).itertuples(),1):
                for k in ("series","instrument","event","n_events","hit_rate","null_hit","lead_median",
                          "false_alarm","null_false","score","bh10"):
                    d[f"{k}_{i}"]=getattr(r,k)
            out.append(d)
    return pd.DataFrame(out)


def shortlist(x):
    ranked_all = ranked(x)
    cols = ["n_events","n_hit","hit_rate","null_hit","lead_median","n_turns","false_alarm","null_false"]
    for period,suffix in [("2000-17","dev"),("2018+","later"),("strict","strict")]:
        z = x[x.period==period][TKEY+cols].rename(columns={k:k+"_"+suffix for k in cols})
        ranked_all = ranked_all.merge(z,on=TKEY,how="left",validate="1:1")
    r = ranked_all
    ok = ((r.edge>=.1-1e-12)&(r.n_events>=10)&(r.false_alarm<=r.null_false+1e-12)
          &(r.n_events_dev>=3)&(r.n_events_later>=3)
          &(r.hit_rate_dev>r.null_hit_dev+1e-12)&(r.hit_rate_later>r.null_hit_later+1e-12)
          &((r.n_events_strict<5)|(r.hit_rate_strict>=r.null_hit_strict-1e-12)))
    q = r[ok].drop_duplicates(["economy","series"])
    return q.head(15).reset_index(drop=True)


def printable(name,df):
    # Omit auxiliary quantities recoverable by subtraction. Keep both the
    # same-coverage and entire-history comparisons in the FX table.
    if name=="fx_regime_corr":
        df = df.drop(columns=["p_boot","diff_all"])
    if name=="tail_corr":
        # Tiny negative estimates from subtraction in the Gaussian probability
        # when the true joint mass is effectively zero. Display-only correction.
        df = df.assign(gauss_n=df.gauss_n.clip(lower=0))
    keys = {"turning_point_table":["status",*TKEY,"period","direction","n_events","n_hit","hit_rate",
                                  "null_hit","null_pct","lead_median","lead_min","lead_max","n_turns",
                                  "n_false","false_alarm","null_false","p","q","bh10"],
            "fx_regime_corr":["status","pair","freq","driver","instrument","regime","basis"],
            "tail_corr":["status","series","economy","kind","target","freq","window","method"]}
    first = keys.get(name,[])
    if name in ("fx_regime_corr","tail_corr"):
        first += ["n","n_full","r_full","r","lo","hi","diff","fr","fr_lo","fr_hi","fr_diff",
                  "fr_diff_lo","fr_diff_hi","null_r","null_fr","null_pct","p","q","bh10"]
    return df[first+[k for k in df if k not in first]]


def public_csv(df,path,digits):
    """Compact decimal text. Precision selection affects display only."""
    d = df.copy()
    for name in d.select_dtypes(include="float").columns:
        if name in ("p","q","p_shift","p_boot","p_gauss","ls_p"):
            fmt = ".7g"
        elif name.startswith("n_") or name in ("n","lead_min","lead_max","min_controls","exact_sets"):
            fmt = ".12g"
        else:
            fmt = f".{digits}g"
        d[name] = d[name].map(lambda v: format(v,fmt) if pd.notna(v) else "")
    d.to_csv(path,index=False,lineterminator="\n",quoting=csv.QUOTE_MINIMAL)


def publish(digits=4):
    verify()
    tables=grids()
    summary=[]
    for name,z in tables.items():
        target = ROOT/f"{name}.csv"
        public_csv(printable(name,z),target,digits)
        summary.append(dict(status=STUDY,grid=name,cells=len(z),tested=z.p.count(),
                            p_below_05=int(z.p.lt(.05).sum()),bh10=int(z.bh10.sum()),bytes=target.stat().st_size))
    turns=tables["turning_point_table"]
    public_csv(best(turns),ROOT/"best_by_economy.csv",digits)
    picks=shortlist(turns)
    picks.to_csv(CACHE/"picks.csv",index=False)
    public_csv(picks[["status",*TKEY,"n_events","hit_rate","null_hit","bh10"]],ROOT/"shortlist.csv",digits)
    s=pd.DataFrame(summary)
    print(s.to_string(index=False))
    s.to_csv(ROOT/"grid_counts.csv",index=False)
    print("Totals",s.select_dtypes("number").sum().to_dict(),"shortlist",len(picks))


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--digits",type=int,choices=[4,5,6],default=4)
    publish(p.parse_args().digits)
