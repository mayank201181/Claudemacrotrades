"""Marginal tests only. No matching or model choice based on joint owner flags."""
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.integrate import quad
from scipy.special import ndtr, ndtri

from acquire import END, NY_FX, TABLES
from design import ASSETS, FLAGS, LINKS, PARTNERS, RULES, SEED, SHOW, NBOOT
from panel import drivers, gridfile, year_weights
from feeds import table

PERIODS = {"pre":(1990,2004),"main":(2005,2025),"early":(2005,2014),"late":(2015,2025)}
FAMILIES = ["all","M","Q","Y","M_ex_Q","Q_ex_Y","ordinary"]


def family(a,name):
    if name=="all":
        return a
    if name=="M_ex_Q":
        return a[(a.M==1)&(a.Q==0)]
    if name=="Q_ex_Y":
        return a[(a.Q==1)&(a.Y==0)]
    if name=="ordinary":
        return a[a.M==0]
    return a[a[name]==1]


@lru_cache(None)
def boot_counts(n):
    return np.random.default_rng(SEED+n).multinomial(n,np.ones(n)/n,NBOOT)


def interval(year,x):
    # Cluster the entire contribution by entry year. Never sample pairs as cases.
    years,inv = np.unique(year,return_inverse=True)
    if len(years)<2:
        return [np.nan,np.nan]
    w = boot_counts(len(years))
    return np.quantile((w@np.bincount(inv,weights=x))/(w@np.bincount(inv)),[.025,.975])


def describe(a,boot=False,detail=True):
    a = a[a.em.notna()]
    n = len(a)
    if not n:
        return {"n":0,"years":0}
    em,ret = a.em.values,a.pct.values
    hit = em<0
    years = a.entry.dt.year.values
    r = dict(n=n,years=len(np.unique(years)),down=int(hit.sum()),p=hit.mean(),
             mean_pct=ret.mean(),median_pct=np.median(ret),mean_em=em.mean(),median_em=np.median(em),
             lo_first=a.lo.mean(),hi_first=a.hi.mean(),against_short=a.against_short.median(),
             against_long=a.against_long.median())
    if detail:
        r.update(zero=int((ret==0).sum()),hit_lo=a.hit_lo.mean(),hit_hi=a.hit_hi.mean(),
                 range_n=int(a["range"].sum()),noon_n=int(a.noon.sum()),tie_n=int(a.tie.sum()),
                 incomplete_n=int((a.observed<a.h).sum()),neither_n=int(((a.hit_lo+a.hit_hi)==0).sum()),
                 close_lo=a.c_lo.mean(),close_hi=a.c_hi.mean(),close_short=a.c_against_short.median(),
                 close_long=a.c_against_long.median(),max_against_short=a.against_short.max(),
                 max_against_long=a.against_long.max(),
                 worst_short_date=a.loc[a.against_short.idxmax(),"entry"].date(),
                 worst_long_date=a.loc[a.against_long.idxmax(),"entry"].date())
    if boot:
        for name,v in [("p",hit.astype(float)),("mean_em",em),("lo_first",a.lo),("hi_first",a.hi)]:
            r[name+"_l"],r[name+"_u"] = interval(years,v)
    return r


def quadrant(ps,pdollar,rho):
    # Matched marginals under a Gaussian copula. Low-tail transformed equity
    # strength has correlation -rho with the dollar.
    if not np.isfinite(rho):
        return np.nan
    if min(ps,pdollar)==0 or max(ps,pdollar)==1:
        return ps*pdollar
    r = np.clip(-rho,-.999999,.999999)
    x,y = ndtri(ps),ndtri(pdollar)
    kernel = lambda z: np.exp(-.5*z*z)/np.sqrt(2*np.pi)*ndtr((y-r*z)/np.sqrt(1-r*r))
    return quad(kernel,-np.inf,x,epsabs=1e-10)[0]


def joint(a,rho):
    d = a.dropna(subset=["spxret","em"])
    n = len(d)
    if n==0:
        return dict(n=0)
    u = d.spxret>0
    l = d.em<0
    p = (u&l).mean()
    condition = (u&l).sum()/u.sum() if u.any() else np.nan
    return dict(n=n,years=d.entry.dt.year.nunique(),spx_up=u.mean(),lower=l.mean(),both=p,
                up_n=int(u.sum()),both_n=int((u&l).sum()),product=u.mean()*l.mean(),excess=p-u.mean()*l.mean(),
                rho63=rho,copula=quadrant(u.mean(),l.mean(),rho),
                driftless_joint=.25-np.arcsin(np.clip(rho,-1,1))/(2*np.pi),
                lower_if_up=condition,lift_if_up=condition-l.mean())


def attach(w):
    a = gridfile(w)
    d = drivers()
    # Earlier closes receive only previous NY market controls.
    early = (~a.asset.isin(NY_FX+["D"]))|(a.entry.dt.year<2005)
    fields = FLAGS+LINKS+[c for c in d if c.startswith(("ma40_","ma100_","q40_","q60_"))]
    a = a.join(d[fields],on="entry")
    a.loc[early,fields] = d[fields].shift().reindex(a.loc[early,"entry"]).values
    for p,g in a.groupby("asset"):
        a.loc[g.index,"gap"] = d["gap_"+p].reindex(g.entry).values
    a["spxret"] = d.SPX.reindex(a.end).values/d.SPX.reindex(a.entry).values-1
    return a


def summaries():
    cases,partners,regimes,joints,counters,remove,gaps,days = [],[],[],[],[],[],[],[]
    d = drivers()
    for w in RULES:
        a = attach(w)
        a["window"] = w
        days.append(a[a.Y==1][["window","asset","entry","end","h","observed","noon","range",
                                  "pct","em","scale","lo","hi","tie","hit_lo","hit_hi","against_short",
                                  "against_long","c_lo","c_hi","c_against_short","c_against_long","gap",
                                  "spxret"]+FLAGS+LINKS])
        for p,full in a.groupby("asset"):
            main = full[full.entry.dt.year.between(2005,2025)&full.em.notna()].copy()
            for period,(beg,fin) in PERIODS.items():
                z = full[full.entry.dt.year.between(beg,fin)]
                base = describe(z)
                for fam in FAMILIES:
                    g = family(z,fam)
                    r = describe(g,boot=True)
                    label = dict(asset=p,window=w,sample=period,family=fam)
                    cases.append(label|dict(planned=len(g),base=base.get("p",np.nan),
                                            delta=r.get("p",np.nan)-base.get("p",np.nan))|r)
                    if fam in ["all","M","Q","Y"]:
                        joints.append(label|joint(g,d.at[END,"rho_"+p]))
            for fam in ["all","M","Q","Y"]:
                sub = family(main,fam)
                label = dict(asset=p,window=w,family=fam)
                base = (sub.em<0).mean()
                for name in LINKS+FLAGS+[c for c in sub if c.startswith(("ma40_","ma100_","q40_","q60_"))]:
                    if name not in LINKS+FLAGS and fam!="all":
                        continue
                    if name in LINKS and fam not in ("all","Y"):
                        continue
                    dest = partners if name in LINKS else regimes
                    for value in [False,True]:
                        keep = (sub[name]>0)==value
                        part = sub[sub[name].notna()&keep]
                        if name in LINKS and not value:
                            part = part[part[name]<0]
                        r = describe(part,detail=False)
                        dest.append(label|dict(feature=name,positive=int(value),base_n=len(sub),base=base,
                                               delta=r.get("p",np.nan)-base,current=d.at[END,name])|r)
                for sig in ["cheap","none","rich"]:
                    valid = sub[sub.gap.notna()]
                    select = {"cheap":valid.gap<=-1.5,"none":valid.gap.abs()<1.5,"rich":valid.gap>=1.5}
                    g = valid[select[sig]]
                    r = describe(g,detail=False)
                    gaps.append(label|dict(bucket=sig,base_n=len(sub),base=base,
                                           delta=r.get("p",np.nan)-base)|r)
            for fam in ["M","Q","Y"]:
                g = family(main,fam)
                ann = g.groupby(g.entry.dt.year).em.mean().sort_values(ascending=w!="W2")
                excluded = ann.index[:2]
                cut = g[~g.entry.dt.year.isin(excluded)]
                ctl = main[~main.entry.dt.year.isin(excluded)]
                remove.append(dict(asset=p,window=w,family=fam,removed=" ".join(map(str,excluded)),
                                   full_p=(g.em<0).mean(),base=(ctl.em<0).mean())|describe(cut,boot=True))
        # The primary analysis reports only a COUNT for this multi-flag request.
        g = a[(a.asset=="D")&(a.Y==1)&(a.entry.dt.year>=2005)]
        cols = ["SPXabove","DXYabove","flat","US10above"]
        k = (g[cols]>0).all(axis=1)
        counters.append(dict(window=w,n=len(g),observed=g[cols].notna().all(axis=1).sum(),
                             matches=k.sum(),dates=" ".join(g.loc[k,"entry"].dt.strftime("%Y-%m-%d"))))
    for key,values in [("calendar",cases),("directions",partners),("flags",regimes),("joint",joints),
                       ("owner_count",counters),("drop_two",remove),("gap_calendar",gaps)]:
        table(key,values)
    table("turns",pd.concat(days))


def gap_stats(z):
    a = z[z.never21.notna()]
    r = dict(signals=len(z),n=len(a))
    if not len(a):
        return r
    r.update(years=a.entry.dt.year.nunique(),never21=a.never21.mean(),half_n=a.half_days.count(),
             full_n=a.full_days.count(),half_days=a.half_days.median() if a.half_days.notna().any() else np.nan,
             full_days=a.full_days.median() if a.full_days.notna().any() else np.nan)
    for name in ["target","hedge","weak","strong"]:
        r[name+"_share"] = a["full_"+name+"_share"].mean()
    r["target_majority"] = (a.full_target_share.dropna()>.5).mean()
    r["weak_majority"] = (a.full_weak_share.dropna()>.5).mean()
    for h in [5,21]:
        for k in ["catch_"+str(h),"positive_"+str(h),"target_"+str(h)+"_em","hedge_"+str(h)+"_em"]:
            r[k] = a[k].mean()
    if "in_window" in a:
        r["mean_to_boundary"] = a.in_window.mean()
        r["share_to_boundary"] = (a.in_window>0).mean()
    r["catch5_l"],r["catch5_u"] = interval(a.entry.dt.year,a.catch_5)
    return r


def gap_study():
    g = pd.read_csv(TABLES/"gap_events.csv.gz",parse_dates=["entry","end21"])
    main = g[g.entry.dt.year.between(2005,2025)].sort_values("entry")
    rows = []
    for p,d in main.groupby("asset"):
        # Repeated hits belong to one episode in this additional non-overlap check.
        pick = []
        last = pd.Timestamp.min
        for r in d.itertuples():
            if r.entry>=last and pd.notna(r.end21):
                pick.append(r.Index)
                last = r.end21
        for side in ["all","rich","cheap"]:
            a = d if side=="all" else d[d.sign==side]
            for label,q in [("daily",a),("episodes",a[a.index.isin(pick)])]:
                rows.append(dict(asset=p,sign=side,window="21d",family=label,flag="all")|gap_stats(q))
            for flag in FLAGS:
                for v in [0,1]:
                    q = a[a[flag].notna()&((a[flag]>0)==v)]
                    rows.append(dict(asset=p,sign=side,window="21d",family="daily",flag=flag,
                                     positive=v)|gap_stats(q))
    for w in RULES:
        grid = gridfile(w)
        z = main.merge(grid[["asset","entry","h","M","Q","Y"]],on=["asset","entry"],validate="1:1")
        z["in_window"] = np.nan
        for h,q in z.groupby("h"):
            z.loc[q.index,"in_window"] = q["catch_"+str(h)]
        for p,sub in z.groupby("asset"):
            for fam in ["all","M","Q","Y"]:
                d = family(sub,fam)
                for side in ["all","cheap","rich"]:
                    a = d if side=="all" else d[d.sign==side]
                    rows.append(dict(asset=p,sign=side,window=w,family=fam,flag="all")|gap_stats(a))
    table("gap_closure",rows)


def state():
    d = drivers()
    out = []
    snap = pd.read_csv(TABLES/"snapshot.csv").iloc[0]
    for k in FLAGS:
        value = d.at[END,k]
        level = snap[{"SPXabove":"SPX","DXYabove":"DXY","US10above":"US10","flat":"slope",
                      "flatter":"slope","lowVIX":"VIX","lowBond":"MOVE","lowFX":"FX"}[k]]
        if k in FLAGS[:2]:
            level0 = level/(1+value/100)
        elif k=="US10above":
            level0 = level-value/100
        elif k in FLAGS[3:5]:
            level0 = level+value
        else:
            level0 = level*np.exp(value)
        out.append(dict(feature=k,as_of=END.date(),value=level,cut=level0,continuous=value,
                        flag=int(value>0) if np.isfinite(value) else np.nan))
    table("state",out)
    table("partners_today",[dict(partner=k,as_of=END.date(),level=snap[k],
                                 unit="bp" if k in ("front","US10") else "log_pct",
                                 move5=d.at[END,k+"5"],move21=d.at[END,k+"21"]) for k in PARTNERS])


if __name__=="__main__":
    state()
    summaries()
    gap_study()
