"""Descriptive decomposition only. No new predictions and no alternative grading."""
import pandas as pd
import numpy as np
from design import T,I,MONTH,save,offset
from cascade import read


def describe():
    monthly=read("monthly_bases",I)
    e=read("panel")
    e=e[(e.run=="all")&e.model.eq("unbiased")&e.release.isin(monthly.release)]
    forecasts=e.set_index(["release","period"])
    month=monthly.set_index(["release","period"])
    rows=[]
    for v in e[e.year>=2010].itertuples():
        k,p=v.release,v.period
        previous=k,offset(p,-1)
        old=k,offset(p,-12)
        if previous not in forecasts.index or old not in month.index:continue
        prior=forecasts.loc[previous]
        base=month.loc[old]
        assert max(prior.time_utc,base.time_utc)<v.time_utc
        if pd.isna(prior.actual) or pd.isna(base.mom):continue
        # Contribution to the change in y/y when the current monthly rate is zero.
        d=-(100+prior.actual)*base.mom/(100+base.mom)
        neutral=prior.actual+d
        implied=(100+v.consensus)*(100+base.mom)/(100+prior.actual)-100
        m=month.at[(k,p),"mom"] if (k,p) in month.index else np.nan
        reconstructed=(100+prior.actual)*(100+m)/(100+base.mom)-100
        rows.append(dict(release=k,period=p,year=v.year,time_utc=v.time_utc,vintage=base.vintage,
                         prior_utc=prior.time_utc,base_utc=base.time_utc,prior=prior.actual,
                         old_mom=base.mom,denominator_pp=d,zero_current_mom_yoy=neutral,
                         implied_mom=implied,actual=v.actual,consensus=v.consensus,actual_change=v.actual-prior.actual,
                         expected_change=v.consensus-prior.actual,surprise=v.surprise,
                         contemporaneous_mom_for_audit=m,identity_error=v.actual-reconstructed))
    d=pd.DataFrame(rows)
    save(d,T/"denominators.csv")
    stats=[]
    for k,m in d.groupby("release"):
        for part,mask in [("all",m.year.ge(2010)),("2010-18",m.year.le(2018)),("2019-26",m.year.ge(2019)),
                          ("ex2020_21",~m.year.isin([2020,2021]))]:
            z=m[mask&m.surprise.notna()]
            for sign,use in [("all",z),("adds",z[z.denominator_pp>0]),("subtracts",z[z.denominator_pp<0]),
                             ("flat",z[z.denominator_pp==0])]:
                if use.empty:continue
                v=use.denominator_pp
                def rho(y):return v.corr(y) if len(v)>=3 and min(y.std(),v.std())>1e-10 else np.nan
                stats.append(dict(release=k,part=part,base=sign,n=len(use),vintage=use.vintage.iloc[0],
                                  first=use.time_utc.min(),last=use.time_utc.max(),mean_effect=v.mean(),
                                  mean_poll_change=use.expected_change.mean(),mean_actual_change=use.actual_change.mean(),
                                  avg_surprise=use.surprise.mean(),median_surprise=use.surprise.median(),
                                  beats=(use.surprise>0).sum(),misses=(use.surprise<0).sum(),exact=(use.surprise==0).sum(),
                                  corr_poll_change=rho(use.expected_change),corr_actual_change=rho(use.actual_change),
                                  corr_residual=rho(use.surprise),paired_mom=use.identity_error.count(),
                                  identity_within_02=use.identity_error.abs().le(.2).sum(),
                                  identity_mae=use.identity_error.abs().mean()))
    save(pd.DataFrame(stats),T/"denominator_summary.csv")


if __name__=="__main__":
    describe()
