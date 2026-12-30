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


def post_country():
    """Hold the frozen decision fixed. Replace only the target benchmark.

    Observing a survey after all leaders requires no pre-leader snapshot.
    Measuring movement *does* require two snapshots from the same provider.
    One vote per release date in either case, no averaging different forecasts.
    """
    key=["release","period","time_utc"]
    snapshots=read("poll_snapshots").query("post_all3").copy()
    snapshots["last_seen"]=pd.to_datetime(snapshots.last_seen,utc=True)
    panel=read("panel").query("run=='all' and model=='three' and ready")
    quotes=snapshots.merge(panel[key+["last_input_utc","correction"]],on=key,validate="m:1")
    assert len(quotes)==len(snapshots)
    assert (quotes.last_seen.gt(quotes.last_input_utc)&quotes.last_seen.lt(quotes.time_utc)).all()
    paired=read("survey_days")
    rows=[]
    for keys,g in quotes.groupby(key):
        # On shared dates all providers' final eligible observations agree.
        # Stop for review if a refresh produces conflicting end quotes.
        assert g.provider.is_unique and g["last"].nunique()==1,keys
        v=g.sort_values("last_seen").iloc[-1]
        obs=paired[(paired.release==v.release)&(paired.time_utc==v.time_utc)]
        both=obs[obs.window=="last leader"]
        if len(both):
            assert len(both)==1 and both.iloc[0].after_min==v["last"]==both.iloc[0].after_max
        last_error=round(v.actual-v["last"],9)
        saving=abs(last_error)-abs(last_error-v.correction)
        rows.append(dict(zip(key,keys),last_input_utc=v.last_input_utc,
                         latest_observed_utc=v.last_seen,minutes_left=(v.time_utc-v.last_seen).total_seconds()/60,
                         providers=" | ".join(sorted(g.provider)),provider_n=len(g),
                         paired_last=not both.empty,paired_sequence=bool(obs.window.eq("full sequence").any()),
                         any_net=bool(both.any_net.any()) if len(both) else None,
                         actual=v.actual,primary_poll=v.consensus,observed_poll=v["last"],
                         primary_error=v.surprise,observed_error=last_error,
                         unanimous3=v.unanimous3,lean=v.lean,correction=v.correction,
                         adjusted_abs=abs(last_error-v.correction),saving=saving))
    daily=pd.DataFrame(rows)
    save(daily,T/"post_country_dates.csv")
    summaries=[]
    for k,g in daily.groupby("release"):
        for label,x in [("after all three",g),("paired last leader",g[g.paired_last]),
                        ("paired full sequence",g[g.paired_sequence])]:
            # The primary and observed benchmarks use identical dates, not
            # separate samples. Eligible MAE includes zero adjustments.
            for tag,z in [("eligible",x),("called",x[x.lean!=0]),
                          ("above",x[x.lean==1]),("below",x[x.lean==-1])]:
                for basis in ("primary","observed"):
                    err=z[basis+"_error"]
                    signed=err*z.lean
                    after=(err-z.correction).abs()
                    gain=err.abs()-after
                    loo=(gain.sum()-gain)/(len(gain)-1) if len(gain)>1 else pd.Series(dtype=float)
                    summaries.append(dict(release=k,sample=label,subset=tag,benchmark=basis,
                        first_utc=z.time_utc.min(),last_utc=z.time_utc.max(),n=len(z),
                        calls=z.lean.ne(0).sum(),hits=signed.gt(0).sum(),wrong=signed.lt(0).sum(),
                        exact=(err.eq(0)&z.lean.ne(0)).sum(),poll_diff=z.primary_poll.ne(z.observed_poll).sum(),
                        mae_poll=err.abs().mean(),mae_adjusted=after.mean(),saving=gain.mean(),
                        min_saving_leave_one_out=loo.min(),max_saving_leave_one_out=loo.max()))
    save(pd.DataFrame(summaries),T/"post_country_summary.csv")


if __name__=="__main__":
    residual_sizes()
    survey_days()
    post_country()
