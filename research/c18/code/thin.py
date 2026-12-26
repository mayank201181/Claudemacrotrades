"""Owner's separate case book. Downstream only. Never imported by the modelling code."""
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import binom

from design import FLAGS, SHOW, SEED, NDRAW
from panel import gridfile, drivers
from feeds import table

OWN = ["SPXabove","DXYabove","flat","US10above","lowVIX"]
TEXT = {"SPXabove":"S&P above its 50-day mean","DXYabove":"DXY above its 50-day mean",
        "flat":"2s10s below 50 bp","US10above":"10y above its 50-day mean","lowVIX":"VIX below its one-year median"}
FAMILIES = {"M":"month-ends","Q":"quarter-ends","Y":"year-ends"}


def fair(k,n):
    return np.minimum(1.,2*binom.cdf(np.minimum(k,n-k),n,.5))


def pack(rule):
    f = gridfile(rule)
    z = f[(f.M==1)&(f.entry.dt.year>=2005)&f.asset.isin(SHOW)]
    pivot = z.pivot(index="period",columns="asset",values="pct").sort_index()
    c = z[z.asset=="D"].set_index("period").sort_index()
    assert len(c)==252 and c.index.is_unique
    state = drivers()[OWN].reindex(c.entry).set_axis(c.index)
    return c,pivot[SHOW],state


def book():
    # Each year block keeps month, both legs and all four targets together.
    rng = np.random.default_rng(SEED)
    perms = np.array([rng.permutation(21) for _ in range(NDRAW)])
    packets = {w:pack(w) for w in ["W1b","W2"]}
    f1,p1,_ = packets["W1b"]
    f2,p2,_ = packets["W2"]
    assert f1.index.equals(f2.index) and (f1.end==f2.entry).all()
    rows = []
    for anchor,(f,price,state) in packets.items():
        for family,label in FAMILIES.items():
            fam = f[family].values==1
            y = price.values[fam]
            pool = y.reshape(21,-1,len(SHOW))[perms].reshape(NDRAW,len(y),len(SHOW))
            for k in [2,3,5]:
                for fields in combinations(OWN,k):
                    for mode in (["required","only"] if k<5 else ["required"]):
                        # 'required' leaves unlisted flags free. 'only' demands they are off.
                        cond = (state[list(fields)]>0).all(axis=1)
                        if mode=="only":
                            others = [v for v in OWN if v not in fields]
                            cond &= (state[others]<=0).all(axis=1)
                        mask = cond.values & fam
                        n = int(mask.sum())
                        title = " + ".join(fields)
                        r = dict(anchor=anchor,family=family,mode=mode,flags=title,
                                 flags_n=k,n=n,available=fam.sum(),
                                 meaning=", ".join(TEXT[v] for v in fields))
                        for j,p in enumerate(SHOW):
                            obs = price.values[mask,j]
                            nn = int(np.isfinite(obs).sum())
                            down = int((obs<0).sum())
                            r[p+"_n"] = nn
                            r[p+"_down"] = down
                            r[p+"_coin"] = fair(down,nn) if nn else np.nan
                            if nn:
                                a = pool[:,cond.values[fam],j]
                                valid = np.isfinite(a).sum(axis=1)
                                pos = (a<0).sum(axis=1)
                                ok = valid==nn
                                large = abs(2*pos-nn)>=abs(2*down-nn)
                                r[p+"_year_shuffle"] = (1+(ok&large).sum())/(1+ok.sum())
                                r[p+"_draws"] = int(ok.sum())
                        qualifier = " and the other requested flags off" if mode=="only" else ""
                        start = f"With {r['meaning']}{qualifier}"
                        span = "into the boundary" if anchor=="W1b" else "after the boundary"
                        if n:
                            r["takeaway"] = (f"{start}, the dollar fell {span} at {r['D_down']} of {n} {label}. "
                                             f"A fair coin is this one-sided either way {r['D_coin']:.1%} of the time.")
                        else:
                            r["takeaway"] = f"{start}, no {label} matched at the {anchor} entry."
                        for per in f.index[mask].tolist() or [None]:
                            row = dict(r,period=per)
                            if per is not None:
                                row.update(entry=f.at[per,"entry"].date(),
                                           W1b_entry=f1.at[per,"entry"].date(),
                                           boundary=f1.at[per,"end"].date(),
                                           W2_exit=f2.at[per,"end"].date(),
                                           active=" + ".join(v for v in OWN if state.at[per,v]>0))
                                for w,(a,b,u) in packets.items():
                                    for p in SHOW:
                                        val = b.at[per,p]
                                        row[w+"_"+p+"_pct"] = val
                                        row[w+"_"+p+"_direction"] = ("missing" if not np.isfinite(val) else
                                             ("lower" if val<0 else "higher" if val>0 else "flat"))
                            rows.append(row)
    # No case from this file enters a validation, ranking or grade.
    z = pd.DataFrame(rows)
    first = "anchor family flags_n flags mode n D_down D_coin D_year_shuffle entry period W1b_entry boundary W2_exit".split()
    table("thin_cases",z[first+[k for k in z if k not in first]])


if __name__=="__main__":
    book()
