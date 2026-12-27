"""Quantify rounding, overlapping survey dates and conditional error size.

Descriptive accounting only. All calls and probabilities remain as drawn.
A one-tenth hurdle asks how much of an observed error exceeded one quoted tick.
It does not assume the poll moved or assign an extra direction to a later print.
"""
import numpy as np
import pandas as pd
from cascade import read
from design import T,save


def residual_sizes():
    f=read("euro_residuals")
    rows=[]
    for k,g in f.groupby("release"):
        for d in (-1,1):
            for case,m in [("reference",g.lean==d),("unanimous",g.unanimous3==d),
                           ("reference + unanimous",(g.lean==d)&(g.unanimous3==d))]:
                for cut,v in [("all",g[m]),("annual",g[m&g.annual3]),
                              ("2023-26",g[m&g.time_utc.dt.year.ge(2023)])]:
                    x=(v.surprise*d).round(6)
                    rows.append(dict(release=k,direction=d,condition=case,sample=cut,n=len(v),
                                     first=v.time_utc.min(),last=v.time_utc.max(),
                                     wrong=x.lt(0).sum(),exact=x.eq(0).sum(),one_tick=x.eq(.1).sum(),
                                     two_ticks=x.eq(.2).sum(),more_than_two=x.gt(.2).sum(),
                                     right=x.gt(0).sum(),over_one_tick=x.gt(.1).sum(),
                                     mean_error=v.surprise.mean(),median_error=v.surprise.median(),
                                     median_frozen_correction=v.correction.median() if case!="unanimous" else np.nan,
                                     dates_over_one_tick=" ".join(v.loc[x>.1,"time_utc"].dt.strftime("%Y-%m-%d"))))
    save(pd.DataFrame(rows),T/"euro_ticks.csv")


def survey_days():
    # Preserve disagreement. Count a date as a hit only if all observed providers
    # agree. Never combine a first poll from one provider with a last poll from another.
    f=read("poll_windows")
    days=[]
    for (k,t,window),w in f.groupby(["release","time_utc","window"]):
        assert w.provider.is_unique
        r=w.iloc[0]
        days.append(dict(release=k,time_utc=t,period=r.period,window=window,
                         actual=r.actual,consensus=r.consensus,lean=int(r.lean),unanimous3=r.unanimous3,
                         providers=" | ".join(w.provider),
                         pairs=len(w),any_change=w.moves.any(),any_net=w.move.ne(0).any(),
                         before_min=w.before.min(),before_max=w.before.max(),
                         after_min=w.after.min(),after_max=w.after.max(),
                         earliest_before_utc=w.before_utc.min(),latest_after_utc=w.after_utc.max(),
                         after_agreement=w.after.nunique()==1,
                         hit_all=(w.error_after*r.lean>0).all() if r.lean else None,
                         exact_all=w.error_after.eq(0).all(),opposite_any=(w.error_after*r.lean<0).any() if r.lean else None))
    save(pd.DataFrame(days),T/"survey_days.csv")


if __name__=="__main__":
    residual_sizes()
    survey_days()
