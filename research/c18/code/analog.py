"""Continuous regime neighbours and single-flag nested calendar contrasts."""
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.special import expit

from acquire import TABLES, END
from design import FLAGS, RULES, SHOW, ASSETS, SEED, NBOOT
from feeds import table
from panel import drivers, gridfile, year_weights
from analysis import attach


def standardized(d):
    p = d[FLAGS].shift().expanding(min_periods=252)
    return (d[FLAGS]-p.mean())/p.std().replace(0,np.nan)


def neighbours(d,candidates,date,n=100,standard=None):
    """Greedy nearest first, latest date breaks exact ties. No outcome filter."""
    z = standardized(d) if standard is None else standard
    dates = pd.DatetimeIndex(candidates)
    dates = dates[(dates<date)&(dates.year>=max(1990,date.year-21))]
    if z.loc[date].isna().any():
        return pd.DataFrame(columns=["entry","distance","weight","rank"])
    v = z.reindex(dates).values-z.loc[date].values
    delta = np.sqrt(np.mean(v**2,axis=1))
    index = d.index.get_indexer(dates)
    blocked = np.zeros(len(d),dtype=bool)
    keep = []
    for i in np.lexsort((-index,delta)):
        j = index[i]
        if np.isfinite(delta[i]) and not blocked[j]:
            keep.append(i)
            blocked[max(j-9,0):j+10] = True
            if len(keep)==n:
                break
    r = delta[keep]
    return pd.DataFrame(dict(entry=dates[keep],distance=r,weight=np.exp(-.5*r**2),
                             rank=np.arange(1,len(r)+1)))


def weighted(a):
    a = a.dropna(subset=["em"])
    if a.empty:
        return dict(n=0)
    w = a.weight.values/a.weight.sum()
    years = a.entry.dt.year.values
    wp = year_weights(years,NBOOT)*w
    ws = wp.sum(axis=1)
    lower = (a.em<0).astype(float)
    low,hi = np.quantile((wp@lower)/ws,[.025,.975])
    ix = np.argsort(a.pct.values)
    median = a.pct.values[ix][np.searchsorted(w[ix].cumsum(),.5)]
    return dict(n=len(a),years=len(np.unique(years)),effective=1/(w@w),p=w@lower,p_l=low,p_u=hi,
                mean_em=w@a.em,mean_pct=w@a.pct,median_pct=median,lo_first=w@a.lo,hi_first=w@a.hi,
                mean_against_short=w@a.against_short,mean_against_long=w@a.against_long,
                max_distance=a.distance.max())


def analogue_study():
    d = drivers()
    z = standardized(d)
    rows,case,walk = [],[],[]
    for w in RULES:
        f = pd.read_csv(TABLES/("daily_"+w+".csv.gz"),parse_dates=["entry","end"])
        day = f[f.asset=="D"].sort_values("entry")
        near = neighbours(d,day.entry,END,200,z)
        choices = near.merge(f,on="entry",validate="1:m")
        case.append(choices.assign(window=w))
        grid = gridfile(w)
        base = grid[(grid.entry.dt.year>=2005)&grid.em.notna()]
        for k in [50,100,200]:
            for p in ASSETS:
                m = choices[(choices.asset==p)&(choices["rank"]<=k)]
                b = base.loc[base.asset==p,"em"]
                q = weighted(m)
                rows.append(dict(window=w,asset=p,requested=k,base=(b<0).mean(),
                                 delta=q.get("p",np.nan)-(b<0).mean())|q)
        # Nested past-only evaluation at each actual turn with its own length.
        annual = grid[(grid.asset=="D")&(grid.Y==1)&(grid.entry.dt.year>=2005)]
        library = pd.read_csv(TABLES/"daily_D.csv.gz",parse_dates=["entry","end"])
        for r in annual.itertuples():
            past = library[(library.h==r.h)&(library.end<r.entry)&(library.entry.dt.year<r.entry.year)]
            near = neighbours(d,past.entry,r.entry,100,z)
            valid = near.merge(past,on="entry").dropna(subset=["em"])
            history = grid[(grid.asset=="D") & (grid.end<r.entry) &
                           (grid.entry.dt.year<r.entry.year)&(grid.entry.dt.year>=r.entry.year-21)].em.dropna()
            pp = (history<0).mean()
            p = np.average(valid.em<0,weights=valid.weight) if len(valid)==100 else np.nan
            truth = int(r.em<0)
            walk.append(dict(window=w,year=r.entry.year,entry=r.entry,h=r.h,n=len(valid),p=p,base=pp,
                             em=r.em,brier_gain=(truth-pp)**2-(truth-p)**2,
                             log_gain=np.log((p if truth else 1-p)/(pp if truth else 1-pp)),
                             payoff_gain=2*(pp-p)*r.em))
    table("neighbours",rows)
    table("nearest_cases",pd.concat(case))
    table("neighbour_walk",walk)


def interaction_design(a,flag):
    # One flag at a time. Incremental quarter and year effects shrink to
    # the immediately broader family. Use every month end exactly once.
    u = np.where(a[flag].values>0,.5,-.5)
    q,y = a.Q.values,a.Y.values
    return np.stack([np.ones(len(a)),q,y,u,q*u,y*u],axis=1)


def nested(x,truth,weights):
    # Batched penalized logit for year-block resampling.
    lam = np.array([.25,8,5,12,12,12])
    b = np.zeros((len(weights),6))
    xx = (x[:,:,None]*x[:,None,:]).reshape(len(x),36)
    for _ in range(9):
        p = expit(b@x.T)
        g = ((truth-p)*weights)@x-lam*b
        H = ((weights*p*(1-p))@xx).reshape(-1,6,6)+np.diag(lam)
        step = np.linalg.solve(H,g[...,None]).squeeze(-1)
        b += step
        if np.max(abs(step))<1e-8:
            break
    return b


def interactions():
    out = []
    for w in RULES:
        a = attach(w)
        a = a[(a.M==1)&a.em.notna()&(a.entry.dt.year>=2005)]
        for p,g in a.groupby("asset"):
            for flag in FLAGS:
                z = g.dropna(subset=[flag])
                x = interaction_design(z,flag)
                if not len(z):
                    continue
                wts = np.vstack([np.ones(len(z)),year_weights(z.entry.dt.year.values,NBOOT)])
                b = nested(x,(z.em<0).values,wts)
                effect = []
                for step in [1,2,3]:
                    level = b[:,:step].sum(axis=1)
                    slope = b[:,3:3+step].sum(axis=1)
                    off,on = expit(level-.5*slope),expit(level+.5*slope)
                    effect.append(on-off)
                    delta = effect[-1]-effect[-2] if step>1 else effect[-1]
                    low,high = np.quantile(delta[1:],[.025,.975])
                    fam = ["M","Q","Y"][step-1]
                    f = z[z[fam]==1]
                    out.append(dict(window=w,asset=p,flag=flag,level=fam,month_dates=len(z),
                                    dates=len(f),on_n=(f[flag]>0).sum(),off_n=(f[flag]<=0).sum(),
                                    p_off=off[0],p_on=on[0],lift=effect[-1][0],increment=delta[0],
                                    inc_l=low,inc_u=high,increment_logit=b[0,step+2]))
    table("interactions",out)


if __name__=="__main__":
    analogue_study()
    interactions()
