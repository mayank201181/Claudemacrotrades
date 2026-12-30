"""Specification-held sensitivity to concentration, co-releases and ties."""
import math
import pandas as pd
import numpy as np
from design import T,LABEL,RULES,save
from cascade import read,accuracy


def concentration(panel):
    dates=[]
    for (k,m),h in panel.groupby(["release","model"]):
        if m=="unbiased" or not h.lean.ne(0).any():continue
        for side,x in [("both",h),("below",h[h.lean<0]),("above",h[h.lean>0])]:
            # Freeze decisions and calculations. This is attribution, not the
            # pandemic exclusion, which rebuilds each window from raw inputs.
            for name,d in [("all",x),("through 2019",x[x.year<=2019]),("2020-22",x[x.year.between(2020,2022)]),
                           ("2023-26",x[x.year>=2023]),("excluding 2021-22",x[~x.year.isin([2021,2022])]),
                           *[(f"leave out {year}",x[x.year!=year]) for year in sorted(x.year.unique())]]:
                if d.empty:continue
                dates.append(dict(release=k,model=m,side=side,sample=name,**accuracy(d)))
    save(pd.DataFrame(dates),T/"concentration.csv")


def residuals():
    p=read("euro_residuals")
    rows=[]
    for k,v in p.groupby("release"):
        for direction in [1,-1]:
            g=v[v.unanimous3==direction]
            for group,sub in [("all",g),("only annual",g[g.annual3]),("monthly proxy",g[~g.annual3]),
                              ("through 2019",g[g.time_utc.dt.year<=2019]),
                              ("2020-22",g[g.time_utc.dt.year.between(2020,2022)]),
                              ("2023-26",g[g.time_utc.dt.year>=2023]),
                              ("ex 2020-21",g[~g.time_utc.dt.year.between(2020,2021)]),
                              ("gated",g[g.lean==direction]),("ungated",g[g.lean!=direction])]:
                rows.append(dict(release=k,direction=direction,group=group,n=len(sub),
                                 right=(sub.aligned3>0).sum(),opposite=(sub.aligned3<0).sum(),
                                 exact=(sub.aligned3==0).sum(),mean=sub.surprise.mean(),median=sub.surprise.median(),
                                 avg_lead_hours=sub.lead_hours.mean(),min_lead_hours=sub.lead_hours.min(),
                                 dates=" ".join(sub.time_utc.dt.strftime("%Y-%m-%d"))))
    save(pd.DataFrame(rows),T/"euro_unanimity.csv")
    joint=p[p.release=="ea"].merge(p[p.release=="ec"],on="period",suffixes=("_h","_c"),validate="one_to_one")
    assert joint.time_utc_h.eq(joint.time_utc_c).all()
    q=[]
    for k,v in joint.groupby(["lean_h","lean_c"]):
        h,c=k
        q.append(dict(headline_call=h,core_call=c,n=len(v),
                      headline_hit=(v.surprise_h*h>0).sum(),core_hit=(v.surprise_c*c>0).sum(),
                      both_hit=((v.surprise_h*h>0)&(v.surprise_c*c>0)).sum(),
                      headline_exact=v.surprise_h.eq(0).sum(),core_exact=v.surprise_c.eq(0).sum(),
                      first=v.time_utc_h.min(),last=v.time_utc_h.max()))
    save(pd.DataFrame(q),T/"euro_joint.csv")


def small(panel):
    # Exact probability of the observed W/L/T mix on a *perfect* one-sign
    # sequence under the same year-stratified shuffle. Describes all-wrong
    # streaks without turning their inverse into tested hypotheses.
    cases=read("thin_cases")
    keys=["release","model","case"]
    rows=[]
    for (k,m,name),g in cases.groupby(keys):
        row=g.iloc[0]
        if not row.thin:continue
        d=panel[(panel.release==k)&(panel.model==m)].set_index("period")
        g=g.sort_values("time_utc")
        prob=np.nan
        if (row.hits==row.n or row.wrong==row.n) and g.direction.nunique()==1:
            sign=int(g.direction.iloc[0])*(1 if row.hits==row.n else -1)
            prob=1.
            for year,year_g in d.loc[g.period].groupby("year"):
                donors=d[d.year==year]
                available=int((donors.surprise*sign>0).sum())
                prob*=math.comb(available,len(year_g))/math.comb(len(donors),len(year_g))
        rows.append(dict(release=k,model=m,case=name,n=row.n,hits=row.hits,wrong=row.wrong,ties=row.ties,
                         p_shuffle=row.p_shuffle,q=row.q,perfect_sequence_mass=prob,
                         dates=" ".join(f"{x.time_utc:%Y-%m-%d}{x.outcome[0].upper()}" for x in g.itertuples())))
    save(pd.DataFrame(rows),T/"thin_summary.csv")


def active_sides():
    d=read("scores")
    g=read("grades").set_index(["release","model"])
    rows=[]
    for k in LABEL:
        name=RULES[k][0].name
        for side in ["above","below"]:
            q=d[(d.release==k)&(d.model==name)&(d.side==side)&(d.part=="full")]
            y=q[q.run=="all"].iloc[0]
            z=q[q.run=="ex2020_21"].iloc[0]
            a=g.loc[(k,name)]
            rows.append(dict(release=k,model=name,grade=a.grade,side=side,hits=y.hits,n=y.n,wrong=y.wrong,
                             ties=y.ties,smoothed_hit_rate=(y.hits+1)/(y.n+2) if y.n else None,raw_hit_rate=y.hit_rate,
                             brier=y.brier,prior_p_mean=y.p_mean,ex_hits=z.hits,ex_n=z.n,
                             big_right=y.big_right,big_wrong=y.big_wrong,conditional_gain=y.gain))
    save(pd.DataFrame(rows),T/"reference_sides.csv")


if __name__=="__main__":
    f=read("panel").query("run=='all' and surprise==surprise and year>=2010")
    small(f)
    active_sides()
    residuals()
    concentration(f[f.ready])
