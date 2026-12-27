"""Describe range locations, input asymmetries, calendar splits and survey dependence.
No supplemental table changes a call, a p value, a q value or a grade.
"""
import numpy as np
import pandas as pd
from design import T,I,LABEL,MONTH,RULES,ZONE,save
from cascade import read,accuracy


def bsp(panel):
    ranges=read("asia_bsp",I).rename(columns={"time_utc":"issue_utc","source":"issue_source"})
    g=panel[(panel.release=="ph")&(panel.model=="bsp")]
    z=ranges.merge(g,on="period",how="left",validate="one_to_one")
    z["usable"]=z.issue_utc.lt(z.time_utc)&z.actual.notna()
    z["position"]=(z.actual-z.low)/(z.high-z.low)
    z["consensus_position"]=(z.consensus-z.low)/(z.high-z.low)
    z["actual_vs_midpoint"]=(z.actual-z.midpoint).round(8)
    z["midpoint_vs_consensus"]=(z.midpoint-z.consensus).round(8)
    z["location"]=np.select([~z.usable,z.actual.lt(z.low),z.actual.gt(z.high),
                             z.actual_vs_midpoint.lt(0),z.actual_vs_midpoint.gt(0)],
                            ["unknown","below","above","lower half","upper half"],default="middle")
    z["closer_to_midpoint"]=np.sign((z.surprise.abs()-z.actual_vs_midpoint.abs()).round(9))
    save(z[["period","issue_utc","issue_source","vintage","time_utc","usable","low","high","midpoint","actual",
            "consensus","position","consensus_position","location","actual_vs_midpoint","midpoint_vs_consensus",
            "surprise","closer_to_midpoint","ready","lean","hit","raw","correction"]],T/"bsp_ranges.csv")
    rows=[]
    z=z[z.usable]
    for name,q in [("all",z),("surveyed",z[z.surprise.notna()]),("2010-18",z[z.year<=2018]),
                   ("2019-26",z[z.year>2018]),("midpoint higher",z[z.midpoint_vs_consensus>0]),
                   ("midpoint lower",z[z.midpoint_vs_consensus<0]),("same",z[z.midpoint_vs_consensus==0]),
                   ("calls",z[z.lean!=0]),("calls above",z[z.lean==1]),("calls below",z[z.lean==-1])]:
        b=q[q.surprise.notna()]
        rows.append(dict(group=name,n=len(q),first=q.time_utc.min(),last=q.time_utc.max(),
                         below=(q.position<0).sum(),inside=q.position.between(0,1).sum(),above=(q.position>1).sum(),
                         lower_half=(q.location=="lower half").sum(),upper_half=(q.location=="upper half").sum(),
                         at_mid=(q.location=="middle").sum(),position_mean=q.position.mean(),position_median=q.position.median(),
                         surveyed=len(b),beat=(b.surprise>0).sum(),miss=(b.surprise<0).sum(),exact=b.surprise.eq(0).sum(),
                         avg_error=b.surprise.mean(),mae_survey=b.surprise.abs().mean(),
                         mae_midpoint=b.actual_vs_midpoint.abs().mean(),
                         mae_frozen=(b.surprise-b.correction).abs().mean(),midpoint_closer=(b.closer_to_midpoint>0).sum(),
                         equal_distance=b.closer_to_midpoint.eq(0).sum(),survey_closer=(b.closer_to_midpoint<0).sum()))
    save(pd.DataFrame(rows),T/"bsp_summary.csv")


def china(panel,ind):
    official=ind[ind.series.eq("nbs")][["period","time_utc","actual","consensus"]].copy()
    official["surprise"]=(official.actual-official.consensus).round(9)
    official=official.rename(columns=lambda x:"nbs_"+x if x!="period" else x)
    private=panel[panel.release.eq("cn")&panel.model.eq("official")&panel.year.ge(2010)&panel.actual.notna()]
    early=ind[ind.series.eq("cnflash")].copy()
    early["surprise"]=(early.actual-early.consensus).round(9)
    data=[]
    for tag,x in [("monthly",private),("discontinued flash",early)]:
        a=x[["period","time_utc","actual","consensus","surprise"]].merge(official,on="period",validate="one_to_one")
        a["edition"]=tag
        data.append(a)
    g=pd.concat(data,ignore_index=True)
    g["gap_min"]=(g.time_utc-g.nbs_time_utc).dt.total_seconds()/60
    g["earlier"]=np.select([g.gap_min>0,g.gap_min<0],["official","private"],default="simultaneous")
    g["early_miss"]=g.nbs_surprise.where(g.gap_min>0,g.surprise)
    g["later_miss"]=g.surprise.where(g.gap_min>0,g.nbs_surprise)
    g.loc[g.gap_min.eq(0),["early_miss","later_miss"]]=np.nan
    g["paired"]=g.surprise.notna()&g.nbs_surprise.notna()
    g["era"]=np.select([g.period<"2011-02",g.period<="2015-09",g.period<"2025-08"],
                       ["before flash","flash years","post flash"],default="RatingDog era")
    save(g,T/"pmi_pairs.csv")
    results=[]
    for (tag,order),h in g.groupby(["edition","earlier"]):
        for cut,q in [("all",h),*list(h.groupby("era"))]:
            for side in ["any","beat","miss","match"]:
                u=q[q.paired]
                if side!="any":
                    u=u[np.sign(u.early_miss)=={"beat":1,"miss":-1,"match":0}[side]]
                s=u.early_miss*u.later_miss
                results.append(dict(edition=tag,earlier=order,period_group=cut,side=side,dates=len(q),paired=len(u),
                                    first=u.time_utc.min(),last=u.time_utc.max(),
                                    later_beat=(u.later_miss>0).sum(),later_miss=(u.later_miss<0).sum(),
                                    later_match=u.later_miss.eq(0).sum(),same_sign=(s>0).sum(),opposite=(s<0).sum(),
                                    mean_later_error=u.later_miss.mean(),median_later_error=u.later_miss.median(),
                                    mean_minutes=u.gap_min.abs().mean()))
    save(pd.DataFrame(results),T/"pmi_summary.csv")


def time_groups(panel,ind):
    summary,dated=[],[]
    for k in ["ca","jp","au"]:
        r=RULES[k][0].name
        x=panel[panel.release.eq(k)&panel.model.eq(r)&panel.year.ge(2010)&panel.surprise.notna()].copy()
        x["month"]=x.period.str[-2:].astype(int)
        if k=="ca":
            us=ind[ind.series.eq("nfp")][["time_utc","actual","consensus","period"]].add_prefix("us_")
            us["us_surprise"]=(us.us_actual-us.us_consensus).round(7)
            us["date"]=us.us_time_utc.dt.date
            x=x.assign(date=x.time_utc.dt.date).merge(us,on="date",how="left",validate="one_to_one")
            x["gap"]=(x.us_time_utc-x.time_utc).dt.total_seconds()/60
            x["same_minute"]=x.gap.eq(0)
            both=x.same_minute&x.us_surprise.notna()
            breaks=[("December",x.month==12),("other months",x.month!=12),("joint",both),
                    ("Canada before US",x.gap>0),("US before Canada",x.gap<0),
                    ("US beat simultaneously",both&(x.us_surprise>0)),("US miss simultaneously",both&(x.us_surprise<0)),
                    ("different day",x.gap.isna()),("December joint",both&x.month.eq(12))]
        if k=="jp":
            x=x.merge(read("asia_workdays"),on="period",validate="one_to_one")
            breaks=[("rotation Jan 2018 onwards",x.regular_rotation_calendar_from_2018==1),
                    ("other 2018 onwards",x.regular_rotation_calendar_from_2018==0),
                    ("November",x.month==11),("positive days",x.delta>0),("negative days",x.delta<0),
                    ("bonus season",x.month.isin([6,7,12])),("zero days",x.delta==0)]
        if k=="au":
            breaks=[("indicator",x.period<"2025-10"),("complete CPI",x.period>="2025-10"),
                    ("November",x.month==11)]
        for name,condition in breaks:
            h=x[condition]
            summary.append(dict(release=k,group=name,observations=len(h),first=h.time_utc.min(),last=h.time_utc.max(),
                                above=h.surprise.gt(0).sum(),below=h.surprise.lt(0).sum(),exact=h.surprise.eq(0).sum(),
                                mean=h.surprise.mean(),median=h.surprise.median(),survey_mae=h.surprise.abs().mean(),
                                **accuracy(h[h.ready])))
            dated.append(h.assign(group=name))
    save(pd.DataFrame(summary),T/"calendar_groups.csv")
    save(pd.concat(dated,ignore_index=True)[["release","period","time_utc","group","actual","consensus","surprise",
         "us_period","us_time_utc","us_surprise","gap","delta","regular_rotation_calendar_from_2018","model",
         "raw","rule_sd","ready","lean","hit"]],T/"calendar_group_dates.csv")


def comparison(panel):
    out=[]
    alt=read("crosschecks")
    # Hold call and primary actual fixed. Same source under two labels is no cross-check.
    a=alt[(alt.minutes==0)&alt.actual.eq(alt.other_actual)&alt.consensus.notna()&alt.other_consensus.notna()&
          alt.series.isin(LABEL)&(alt.source!=alt.other)&~alt.source.str.contains("poll",na=False)].copy()
    a=a.rename(columns={"series":"release"}).drop_duplicates(["release","period","other"])
    for tag in ["by feed","one per month"]:
        if tag=="one per month":
            b=a.assign(rank=a.other.map({"XAU":0,"INV":1,"FXS":2,"TV":3})).sort_values("rank")
            b=b.drop_duplicates(["release","period"]).assign(other="one per month")
        else:b=a
        g=panel[panel.year.ge(2010)&panel.ready&panel.surprise.notna()].merge(
            b[["release","period","other","other_consensus"]],on=["release","period"])
        g["alt"]=(g.actual-g.other_consensus).round(9)
        for (k,model,src),u in g.groupby(["release","model","other"]):
            v=u[u.lean.ne(0)]
            out.append(dict(release=k,model=model,other=src,eligible=len(u),calls=len(v),
                            different_poll=u.consensus.ne(u.other_consensus).sum(),
                            changed_direction=(np.sign(u.alt)!=np.sign(u.surprise)).sum(),
                            hit=(v.lean*v.surprise>0).sum(),alternate_hit=(v.lean*v.alt>0).sum(),
                            wrong=(v.lean*v.surprise<0).sum(),alternate_wrong=(v.lean*v.alt<0).sum(),
                            gain=(u.surprise.abs()-(u.surprise-u.correction).abs()).mean(),
                            alternate_gain=(u.alt.abs()-(u.alt-u.correction).abs()).mean(),
                            first=u.time_utc.min(),last=u.time_utc.max()))
    save(pd.DataFrame(out),T/"alternate_polls.csv")
    paired=[]
    for (k,name),a in panel[panel.model.str.endswith("_revised")].groupby(["release","model"]):
        m=name.removesuffix("_revised")
        b=panel[(panel.release==k)&(panel.model==m)]
        for comparison in ["first","retrospective","common","joint calls"]:
            good=a[a.ready&a.surprise.notna()]
            fresh=b[b.ready&b.surprise.notna()]
            if comparison=="joint calls":
                good=good[good.lean.ne(0)]
                fresh=fresh[fresh.lean.ne(0)]
            common=set(good.period)&set(fresh.period)
            for label,s in [("first",fresh),("retrospective",good)]:
                if comparison in ("first","retrospective") and label!=comparison:continue
                if comparison in ("common","joint calls"):
                    s=s[s.period.isin(common)]
                paired.append(dict(release=k,model=m,sample=comparison,variant=label,
                                   first=s.time_utc.min(),last=s.time_utc.max(),**accuracy(s)))
    save(pd.DataFrame(paired),T/"paired_vintages.csv")


def pressure(panel):
    """Describe economic sign and coverage, avoiding fitted rules for individual inputs."""
    d=read("clocks")
    f=panel[panel.surprise.notna()&panel.year.ge(2010)].copy()
    h=d.merge(f[["release","period","model","surprise","actual","consensus","sd","lean","raw"]],
              on=["release","period","model"],suffixes=("_input","_target"),validate="many_to_one")
    rows=[]
    for (k,m,s),g in h.groupby(["release","model","series"]):
        if m in ("repeat","season"):continue
        # A direct estimate has the sign of its gap to the poll. A scaled
        # component has the sign of its historical z-score. Neither split
        # creates a new call or mandates activation of the full rule.
        direct=s.endswith("_roll") or s in ["de_states","ph_mid","au_prior"]
        part=(g.actual_input-g.consensus_target).round(9) if direct else g.component
        if m.startswith("scheduled"):
            part=g.raw
        for group,x in [("all",g),("positive component",g[part>0]),("negative component",g[part<0])]:
            if x.empty:continue
            v=x.actual_input
            if s.endswith("_roll") or s in ["de_states","ph_mid","au_prior"]:
                v=(v-x.consensus_target).round(9)
            def corr(u):
                return v.corr(u) if len(v)>2 and v.std()>1e-10 and u.std()>1e-10 else np.nan
            rows.append(dict(release=k,model=m,series=s,group=group,n=len(x),scaled=x.component.notna().sum(),
                             first=x.target_utc.min(),last=x.target_utc.max(),positive=(x.surprise>0).sum(),
                             negative=(x.surprise<0).sum(),on_survey=(x.surprise==0).sum(),
                             mean_miss=x.surprise.mean(),median_miss=x.surprise.median(),
                             corr_with_surprise=corr(x.surprise),corr_with_print=corr(x.actual_target),
                             corr_with_poll=corr(x.consensus_target),input_mean=v.mean()))
    save(pd.DataFrame(rows),T/"input_associations.csv")
    records=[]
    chosen=f[f.model.isin(["pump","pump_revised","fuel","base","energy","electricity","electricity_revised",
                           "local","local_revised","prices","prices_revised"])]
    for (k,m),a in chosen.groupby(["release","model"]):
        for period,lo,hi in [("all",2010,2026),("2010-18",2010,2018),("2019-26",2019,2026)]:
            x=a[a.ready&a.year.between(lo,hi)]
            for label,side in [("above",1),("below",-1),("none",0)]:
                q=x[x.lean==side]
                records.append(dict(release=k,model=m,part=period,side=label,eligible=len(x),
                                    unconditional_above=x.surprise.gt(0).mean(),unconditional_below=x.surprise.lt(0).mean(),
                                    n=len(q),beat=q.surprise.gt(0).sum(),miss=q.surprise.lt(0).sum(),
                                    match=q.surprise.eq(0).sum(),avg_surprise=q.surprise.mean(),
                                    median_surprise=q.surprise.median(),gain=(q.surprise.abs()-(q.surprise-q.correction).abs()).mean(),
                                    first=q.time_utc.min(),last=q.time_utc.max()))
    save(pd.DataFrame(records),T/"fuel_and_base.csv")


def coverage(panel):
    rows=[]
    events=read("events",I)
    for k in LABEL:
        y=events[(events.release==k)&events.actual.notna()].copy()
        y["local_year"]=y.time_utc.dt.tz_convert(ZONE[k]).dt.year
        for name,lo,hi in [("training",2007,2009),("2010-18",2010,2018),("2019-26",2019,2026),("all scored years",2010,2026)]:
            x=y[y.local_year.between(lo,hi)]
            miss=(x.actual-x.consensus).round(9)
            rows.append(dict(release=k,part=name,first=x.time_utc.min(),last=x.time_utc.max(),actuals=len(x),
                             surveys=x.consensus.notna().sum(),missing_survey=x.consensus.isna().sum(),
                             first_paired=x.loc[x.consensus.notna(),"time_utc"].min(),
                             last_paired=x.loc[x.consensus.notna(),"time_utc"].max(),
                             time_reliable=x.market_ok.sum(),above=(miss>0).sum(),below=(miss<0).sum(),
                             on_survey=miss.eq(0).sum(),mean_error=miss.mean(),median_error=miss.dropna().median(),
                             survey_mae=miss.abs().mean(),sources=" | ".join(f"{n} {v}" for n,v in x.source.value_counts().items())))
    save(pd.DataFrame(rows),T/"coverage.csv")


def main():
    panel=read("panel").query("run=='all'")
    ind=read("indicators",I)
    coverage(panel)
    bsp(panel)
    china(panel,ind)
    time_groups(panel,ind)
    comparison(panel)
    pressure(panel)


if __name__=="__main__":
    main()
