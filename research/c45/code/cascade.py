"""Survey updates around the three leaders, component coverage and state timing.
All rows are checks on frozen calls. No additional signal is selected here.
"""
from itertools import combinations
import numpy as np
import pandas as pd
from design import I,T,save,offset


def read(name,base=T):
    d=pd.read_csv(base/(name+".csv"))
    for c in d:
        if c.endswith("_utc"):
            d[c]=pd.to_datetime(d[c],utc=True,format="mixed")
    return d


def accuracy(g):
    a=g.lean*g.surprise
    u=g[g.lean.ne(0)]
    return dict(eligible=len(g),n=len(u),hits=(a>0).sum(),wrong=(a<0).sum(),
                ties=u.surprise.eq(0).sum(),mean_abs=g.surprise.abs().mean(),
                gain=(g.surprise.abs()-(g.surprise-g.correction).abs()).mean(),
                mean_residual=u.surprise.mean(),oriented_residual=(u.lean*u.surprise).mean())


def poll_windows(both):
    v=read("poll_vintages",I)
    if (I/"euro_poll_vintages.csv").exists():
        v=pd.concat([v,read("euro_poll_vintages",I)],ignore_index=True)
    v=v[v.actual.isna()&v.consensus.notna()&v.observed_utc.lt(v.time_utc)]
    v=v.sort_values("observed_utc").drop_duplicates(["release","time_utc","provider","observed_utc"])
    samples,updates=[],[]
    for (k,t,provider),g in v.groupby(["release","time_utc","provider"]):
        matching=both[(both.release==k)&(both.time_utc==t)]
        if len(matching)!=1:
            raise ValueError((k,t))
        r=matching.iloc[0]
        base=dict(release=k,time_utc=t,period=r.period,provider=provider,
                  actual=r.actual,consensus=r.consensus,surprise=r.surprise,lean=r.lean,
                  unanimous3=r.unanimous3,all_annual=r.all_annual)
        clocks={key:r[key+"_utc"] for key in ("es","fr","de") if pd.notna(r[key+"_utc"])}
        ordered=sorted(clocks,key=clocks.get)
        first,last=g.iloc[0],g.iloc[-1]
        samples.append({**base,"n_stamps":len(g),"first":first.consensus,"last":last.consensus,
                        "min":g.consensus.min(),"max":g.consensus.max(),
                        "first_seen":first.observed_utc,"last_seen":last.observed_utc,
                        "pre_first":bool(clocks and first.observed_utc<min(clocks.values())),
                        "post_all3":bool(len(clocks)==3 and last.observed_utc>max(clocks.values())),
                        "first_error":r.actual-first.consensus,"last_error":r.actual-last.consensus,
                        "net_move":last.consensus-first.consensus,
                        "changed":g.consensus.nunique()>1,"first_file":first.file,"last_file":last.file})
        tests=[(name,clocks[name],clocks[name]) for name in ordered]
        if len(clocks)==3:
            tests += [("full sequence",min(clocks.values()),max(clocks.values())),
                      ("last leader",max(clocks.values()),max(clocks.values()))]
        for name,start,end in tests:
            before,after=g[g.observed_utc<start],g[g.observed_utc>end]
            if before.empty or after.empty:continue
            x=before.iloc[-1]
            y=after.iloc[-1]
            relevant=[key for key in ordered if x.observed_utc<clocks[key]<y.observed_utc]
            delta=round(y.consensus-x.consensus,9)
            early_miss=round(r.actual-x.consensus,9)
            late_miss=round(r.actual-y.consensus,9)
            updates.append({**base,"window":name,"start":start,"end":end,
                            "crossed":" ".join(relevant),"before_utc":x.observed_utc,
                            "after_utc":y.observed_utc,"before":x.consensus,"after":y.consensus,
                            "first_after":after.consensus.iloc[0],"first_after_utc":after.observed_utc.iloc[0],
                            "moves":pd.concat([before.tail(1),after]).consensus.nunique()>1,
                            "move":delta,"error_before":early_miss,"error_after":late_miss,
                            "reduction_abs":abs(early_miss)-abs(late_miss),"aligned_move":delta*r.lean,
                            "before_hit":early_miss*r.lean>0,"after_hit":late_miss*r.lean>0,
                            "before_file":x.file,"after_file":y.file})
    a,b=pd.DataFrame(samples),pd.DataFrame(updates)
    save(a,T/"poll_snapshots.csv")
    save(b,T/"poll_windows.csv")
    s=[]
    for (k,window),g in b.groupby(["release","window"]):
        called=g[g.lean.ne(0)]
        s.append(dict(release=k,window=window,provider_pairs=len(g),unique_dates=g.time_utc.nunique(),
                      any_change=g.moves.sum(),net_change=g.move.ne(0).sum(),earlier_mae=g.error_before.abs().mean(),
                      later_mae=g.error_after.abs().mean(),calls=len(called),aligned=called.aligned_move.gt(0).sum(),
                      contrary=called.aligned_move.lt(0).sum(),hits_before=called.before_hit.sum(),
                      hits_after=called.after_hit.sum(),on_survey_after=called.error_after.eq(0).sum(),
                      wrong_after=(called.error_after*called.lean<0).sum(),
                      first=g.time_utc.min(),last=g.time_utc.max()))
    save(pd.DataFrame(s),T/"poll_window_summary.csv")


def cascade(panel,pkt):
    g=panel[panel.release.isin(["ea","ec"])&panel.year.ge(2010)&panel.surprise.notna()]
    a=g.merge(pkt.drop(columns=["time_utc"]),on=["release","period"],validate="many_to_one")
    three=a[a.model=="three"].copy()
    available=a[a.model=="available"].set_index(["release","period"])
    three=three.join(available[["lean","raw","ready","correction"]].add_prefix("wider_"),on=["release","period"])
    poll_windows(three)
    for name in ("es","fr","de","it"):
        three[name+"_minutes"]=(three.time_utc-three[name+"_utc"]).dt.total_seconds()/60
    three["lead_hours"]=(three.time_utc-three.leaders_utc).dt.total_seconds()/3600
    three["aligned3"]=three.unanimous3*three.surprise
    three["has3"]=three.unanimous3.notna()
    three["annual3"]=three.all_annual.eq(True)
    save(three[["release","period","time_utc","source","actual","consensus","surprise",
                "es_news","fr_news","de_news","it_news","es_source","fr_source","de_source","it_source",
                "es_minutes","fr_minutes","de_minutes","it_minutes","lead_hours","unanimous3","aligned3",
                "has3","annual3","ready","raw","lean","correction","hit","wider_ready","wider_raw",
                "wider_lean","wider_correction"]],T/"euro_residuals.csv")
    rows=[]
    for k,sub in three.groupby("release"):
        for group,m in [("three timely",sub.has3),("all annual",sub.annual3),
                        ("monthly proxy",sub.has3&~sub.annual3),("last within day",sub.lead_hours.lt(24)),
                        ("last >=24 hours",sub.lead_hours.ge(24)),
                        ("wider only",~sub.has3),("matched",sub.ready&sub.wider_ready)]:
            for model in ["three","available"]:
                x=sub.loc[m].copy()
                if model=="available":
                    x[["lean","ready","correction"]]=x[["wider_lean","wider_ready","wider_correction"]].to_numpy()
                x=x[x.ready==True].copy()
                for side in (0,1,-1):
                    use=x[x.lean==side] if side else x
                    rows.append(dict(release=k,group=group,model=model,side=side,**accuracy(use)))
    save(pd.DataFrame(rows),T/"euro_matched.csv")
    led=read("clocks")
    mask=led.release.isin(["ea","ec"])&led.model.isin(["three","available","prices","prices_revised"])
    m=led[mask&led.component.notna()].copy()
    combos=[]
    for (k,model),v in m.groupby(["release","model"]):
        inp=v.pivot(index="period",columns="series",values="component")
        q=g[g.release.eq(k)&g.model.eq(model)&g.ready].copy().set_index("period")
        joined=q.join(inp)
        joined["members"]=inp.apply(lambda x:" ".join(x.dropna().index),axis=1)
        for name,h in joined.groupby("members"):
            combos.append(dict(release=k,model=model,members=name,first=h.time_utc.min(),last=h.time_utc.max(),
                               **accuracy(h)))
        # Subtract one contribution at the original weights. No new gate, ranking or trade.
        for s in inp.columns:
            h=joined[joined[s].notna()&joined.lean.ne(0)].copy()
            value=.25*h.sd*h[s]/h.components
            residual=h.surprise-h.raw
            loss=(residual+value).abs()-residual.abs()
            combos.append(dict(release=k,model=model,members="contribution "+s,
                               first=h.time_utc.min(),last=h.time_utc.max(),**accuracy(h),
                               mean_abs_contribution=value.abs().mean(),mae_cost_if_removed=loss.mean(),
                               aligns_with_call=(value*h.lean>0).sum(),mae_cost_positive=(loss>0).sum()))
    save(pd.DataFrame(combos),T/"euro_components.csv")


def states(panel):
    d=read("states",I)
    batches=read("state_packets")
    p=panel[(panel.release=="de")&(panel.model=="states")].copy()
    y=p.set_index("period").actual
    g=p[p.surprise.notna()].merge(batches,on="period")
    g=g[g.states_utc<g.time_utc]
    data=d.set_index(["period","state"]).actual
    rows,possibilities=[],[]
    for a in g.itertuples():
        v=d[(d.period==a.period)&(d.time_utc<=a.states_utc)].sort_values(["time_utc","state"])
        fixed=v[v.time_utc<a.states_utc].state.tolist()
        shared=v[v.time_utc==a.states_utc].state.tolist()
        old=offset(a.period,-1)
        values=[]
        for c in combinations(shared,3-len(fixed)):
            names=fixed+list(c)
            if old not in y or any((old,n) not in data for n in names):continue
            est=y[old]+np.mean([data[a.period,n]-data[old,n] for n in names])
            miss=round(est-a.consensus,9)
            values.append(miss)
            possibilities.append(dict(period=a.period,states_utc=a.states_utc,time_utc=a.time_utc,
                                       selected=" | ".join(names),estimate=est,implied_surprise=miss,
                                       national=a.actual,survey=a.consensus,surprise=a.surprise,
                                       frozen=" | ".join(names)==a.first_three))
        if pd.notna(a.national_equivalent):
            primary=round(a.national_equivalent-a.consensus,9)
            assert primary in values
            raw_sign=int(np.sign(primary))
            in_bounds=min(values)<=a.surprise<=max(values)
            same=bool(len(set(np.sign(values)))==1)
            all_sign=bool(min(np.array(values)*a.surprise)>0)
        else:primary=raw_sign=in_bounds=same=all_sign=np.nan
        rows.append(dict(period=a.period,time_utc=a.time_utc,batch_utc=a.states_utc,
                         first_utc=a.first_utc,states=a.first_three,packet_n=a.packet_n,
                         distinct_minutes=a.distinct_minutes,tied=a.boundary_tied,
                         eligible_sets=len(values),possible_sets=len(list(combinations(shared,3-len(fixed)))),
                         primary=a.national_equivalent,consensus=a.consensus,actual=a.actual,
                         implied_surprise=primary,surprise=a.surprise,raw_sign=raw_sign,
                         cutoff_if_ready=2*a.rule_sd,ready=a.ready,lean=a.lean,correction=a.correction,
                         lower_bound=min(values) if values else None,upper_bound=max(values) if values else None,
                         all_same_sign=same,all_strictly_right=all_sign,actual_in_range=in_bounds,
                         same_call_all_sets=(bool(min(np.array(values)*a.lean)>2*a.rule_sd)
                                             if a.lean and values else np.nan),
                         possible_opposite_call=(bool(min(np.array(values)*a.lean)<-2*a.rule_sd)
                                                 if a.lean and values else np.nan),
                         residual=a.surprise-primary))
    f=pd.DataFrame(rows)
    save(f,T/"state_estimates.csv")
    save(pd.DataFrame(possibilities),T/"state_ties.csv")
    valid=f[f.implied_surprise.notna()]
    summary=[]
    for name,x in [("all paired",valid),("ready",valid[valid.ready]),("calls",valid[valid.lean!=0]),
                   ("three different minutes",valid[valid.distinct_minutes==3]),
                   ("tied third",valid[valid.tied]),("2023-24",valid[valid.period<"2025"]),
                   ("2025-26",valid[valid.period>="2025"])]:
        z=x.implied_surprise*x.surprise
        corr=x.implied_surprise.corr(x.surprise) if len(x)>1 else np.nan
        summary.append(dict(group=name,n=len(x),first=x.time_utc.min(),last=x.time_utc.max(),
                            tied_third=x.tied.sum(),all_three_simultaneous=x.distinct_minutes.eq(1).sum(),
                            all_same_sign=int(x.all_same_sign.sum()),all_strictly_right=int(x.all_strictly_right.sum()),
                            consensus_mae=x.surprise.abs().mean(),unshrunk_mae=x.residual.abs().mean(),
                            unshrunk_error_removed=1-x.residual.abs().sum()/x.surprise.abs().sum() if x.surprise.abs().sum() else None,
                            frozen_mae=(x.surprise-x.correction).abs().mean(),corr=corr,corr_squared=corr*corr,
                            unshrunk_right=z.gt(0).sum(),unshrunk_wrong=z.lt(0).sum(),
                            actual_exact=x.surprise.eq(0).sum(),estimate_exact=x.implied_surprise.eq(0).sum(),
                            within_tenth=x.residual.abs().le(.10000001).sum()))
    save(pd.DataFrame(summary),T/"state_summary.csv")


if __name__=="__main__":
    p=read("panel").query("run=='all'")
    cascade(p,read("packets"))
    states(p)
