"""Use C20's unmodified engine, setting fixed halves and a single joint testing family."""
from __future__ import annotations

import hashlib
from dataclasses import replace

import numpy as np
import pandas as pd

import lean_engine as engine
from design import ASOF, AUDIT, LABEL, RULES, T, ZONE, save
from features import available, packets, source_data

KEY=engine.KEY
DRAWS=10000
SEED=20261227
YEARS={"2010-18":(2010,2018),"2019-26":(2019,2026),"full":(2010,2026)}
SIDE={"both":0,"above":1,"below":-1}


def all_rules(key):
    base=RULES[key]
    audits=[replace(r,name=r.name+"_revised",inputs=tuple(AUDIT.get(s,s) for s in r.inputs))
            for r in base if set(r.inputs)&AUDIT.keys()]
    return base,audits


def walk_one(key,events,features,exclude=(),cut=ASOF):
    """A companion audit substitutes later vintages and cannot set the decision."""
    target=events.loc[events.release==key].copy()
    base,audits=all_rules(key)
    def call(rules):
        return engine.walk(target,features,rules,zone=ZONE[key],as_of=cut,exclude=exclude)
    panel,ledger=call(base)
    if audits:
        second,logs=call(audits)
        panel=pd.concat([panel,second[second.model.str.endswith("_revised")]],ignore_index=True)
        ledger=pd.concat([ledger,logs],ignore_index=True)
    # Use the last *contributing* timestamp. A lone unscaled component must not
    # supply an intraday start to another component that has enough history.
    frames=[]
    for r in base+audits:
        if not r.inputs: continue
        g=panel[panel.model==r.name].sort_values("time_utc")
        for s in r.inputs:
            h=ledger[(ledger.model==r.name)&(ledger.series==s)].copy()
            if h.empty:continue
            seq=h.set_index("period").actual.reindex(g.period)
            if r.kind=="value":
                component=engine.z(seq,60)
            else:
                component=seq
            h["component"]=h.period.map(component)
            frames.append(h)
    periods=panel[panel.model=="unbiased"].sort_values("time_utc")
    for model in ["repeat","season"]:
        if model=="season" and key!="ca":continue
        m=periods[["period","time_utc","surprise","season"]].copy()
        m["time_utc"]=(m.groupby("season").time_utc.shift() if model=="season" else m.time_utc.shift())
        m["actual"]=(m.groupby("season").surprise.shift() if model=="season" else m.surprise.shift())
        m["component"]=m.period.map(panel[panel.model==model].set_index("period").raw)
        m=m[["period","time_utc","actual","component"]].dropna()
        frames.append(m.assign(model=model,series="prior_same_month" if model=="season" else "prior_error",
                               vintage="first",source="prior first minus survey",benchmark="consensus",release=key))
    logs=pd.concat(frames,ignore_index=True)
    last=logs[logs.component.notna()].groupby(["model","period"]).time_utc.max()
    panel=panel.merge(last.rename("last_input_utc"),on=["model","period"],how="left",validate="one_to_one")
    assert (panel.last_input_utc.isna() | (panel.last_input_utc<panel.time_utc)).all()
    assert (panel.last_input_utc.isna() | (panel.last_input_utc<=cut)).all()
    panel["reference"]=panel.model.eq(base[0].name)
    return panel,logs


def walk_all(d):
    frames,logs=[],[]
    for run,exclude in [("all",()),("ex2020_21",(2020,2021))]:
        f,b=available(*d,exclude=exclude)
        if not exclude:
            pkt=packets(*d[:2],f,b)
            save(f,T/"features.csv")
            save(b,T/"state_packets.csv")
            save(pkt,T/"packets.csv")
        for k in LABEL:
            p,l=walk_one(k,d[0],f,exclude)
            frames.append(p.assign(run=run))
            if not exclude:logs.append(l)
    full=pd.concat(frames,ignore_index=True)
    ledger=pd.concat(logs,ignore_index=True)
    ledger=ledger.merge(d[0][["release","period","time_utc"]].rename(columns={"time_utc":"target_utc"}),
                        on=["release","period"],validate="many_to_one")
    assert (ledger.time_utc<ledger.target_utc).all() and ledger.time_utc.le(ASOF).all()
    save(ledger,T/"clocks.csv")
    save(full.drop(columns=["origin","label","base"]),T/"panel.csv")
    return full,pkt


def measures(g):
    a=engine.metrics(g)
    c=g[g.lean.ne(0)]
    aligned=c.lean*c.surprise
    return {**a,"first":c.time_utc.min(),"last":c.time_utc.max(),
            "always_above":int((c.surprise>0).sum()),"always_below":int((c.surprise<0).sum()),
            "repeat_n":int(c.last_side.ne(0).sum()),
            "repeat_hits":int((c.last_side*c.surprise>0).sum()),
            "repeat_mae_on_calls":(c.surprise-c.last_correction).abs().mean(),
            "raw_repeat_n":int(c.lag_error.fillna(0).ne(0).sum()),
            "raw_repeat_hits":int((c.lag_error*c.surprise>0).sum()),
            "raw_repeat_mae_paired":(c.surprise-c.lag_error).abs().mean(),
            "mean_surprise_on_calls":c.surprise.mean(),
            "big_ties":int(((aligned==0)&c.surprise.abs().ge(c.sd)).sum()),
            "tie_rate":(aligned==0).mean()}


def slices(g,model,key):
    """Select on inputs and calendar only. Never pick a group by its outcome."""
    active=g.lean.where(g.ready,0)
    if model=="unbiased":
        if key in ("ea","ec"):
            for side,word in [(1,"above"),(-1,"below")]:
                for cond,flag in [("three",g.unanimous3==side),
                                  ("annual3",(g.unanimous3==side)&(g.all_annual==True))]:
                    yield f"{cond}_{word}",pd.Series(np.where(flag,side,0),index=g.index)
        if key in ("ca","jp","cn","es","fr","de","au","kr","ph","th","id","ch"):
            for side,word in [(1,"above"),(-1,"below")]:
                yield "december_"+word,pd.Series(np.where(g.season.eq(12),side,0),index=g.index)
        return
    yield "full",active
    masks={"side":g.ready,"large":g.raw.abs().ge(1.5*g.rule_sd),"holiday":g.holiday,
           "unanimous":g.unanimous,"december":g.season.eq(12)}
    for name,mask in masks.items():
        for side,word in [(1,"above"),(-1,"below")]:
            x=active.where(mask&active.eq(side),0)
            if name=="side" or 3<=x.ne(0).sum()<=10:
                yield name+"_"+word,x


def placebo(panel):
    tests,dates=[],[]
    for key,g in panel[panel.run=="all"].groupby(KEY):
        k,benchmark,model=key
        labels=dict(zip(KEY,key))
        g=g[g.year.between(2010,2026)&g.surprise.notna()].sort_values("time_utc")
        choices={name:v for name,v in slices(g,model,k) if v.ne(0).any()}
        if not choices:continue
        salt=int(hashlib.sha256("|".join(key[:2]).encode()).hexdigest()[:8],16)
        pvals=engine._permutation(g,choices,DRAWS,SEED+salt)
        for (case,v),pval in zip(choices.items(),pvals):
            aligned=v*g.surprise
            called=v.ne(0)
            thin=int(called.sum())<=10
            tests.append({**labels,"case":case,"n":int(called.sum()),"hits":int((aligned>0).sum()),
                          "wrong":int((aligned<0).sum()),"ties":int((called&g.surprise.eq(0)).sum()),
                          "p_shuffle":pval,"draws":DRAWS,"thin":thin})
            if thin or model=="unbiased":
                for i,x in g[called].iterrows():
                    dates.append({**labels,"case":case,"period":x.period,"time_utc":x.time_utc,
                                  "direction":int(v.loc[i]),"actual":x.actual,"consensus":x.consensus,
                                  "surprise":x.surprise,"outcome":"right" if aligned.loc[i]>0
                                  else "wrong" if aligned.loc[i]<0 else "exact"})
    family=pd.DataFrame(tests)
    family["q"]=engine.benjamini_hochberg(family.p_shuffle)
    family["pass_10pct"]=family.q<=.10
    cases=pd.DataFrame(dates).merge(family,on=KEY+["case"],validate="many_to_one")
    save(family,T/"placebo.csv")
    save(cases,T/"thin_cases.csv")
    return family


def describe(panel,pkt):
    keys=["release","period","run"]
    lag=panel[panel.model=="repeat"][keys+["lean","correction","raw"]].rename(
        columns={"lean":"last_side","correction":"last_correction","raw":"lag_error"})
    w=panel.merge(lag,on=keys,validate="many_to_one").merge(
        pkt[["release","period","unanimous3","all_annual"]],on=["release","period"],validate="many_to_one")
    family=placebo(w)
    metrics,calibration,annual=[],[],[]
    groups=w[w.ready&w.surprise.notna()&w.year.between(2010,2026)]
    for key,g in w.groupby(KEY+["run"]):
        labels=dict(zip(KEY+["run"],key))
        g=g[g.ready&g.surprise.notna()&g.year.between(2010,2026)]
        for part,(lo,hi) in YEARS.items():
            x=g[g.year.between(lo,hi)]
            for side,direction in SIDE.items():
                h=x[x.lean.eq(direction)] if direction else x
                metrics.append({**labels,"part":part,"side":side,**measures(h)})
        if key[-1]!="all": continue
        for y,h in g.groupby("year"):
            annual.append({**labels,"year":y,**engine.metrics(h)})
        for side in [-1,1]:
            x=g[g.lean==side]
            for name,h in [("all",x),("low",x[x.p<.45]),("mid",x[x.p.between(.45,.55)]),("high",x[x.p>.55])]:
                if len(h):calibration.append({**labels,"bin":name,"side":side,**engine.metrics(h)})
    scores=pd.DataFrame(metrics)
    save(scores,T/"scores.csv")
    save(pd.DataFrame(calibration),T/"calibration.csv")
    save(pd.DataFrame(annual),T/"annual.csv")
    grades,breaks=[],[]
    for key,g in scores[scores.run=="all"].groupby(KEY+["side"]):
        labels=dict(zip(KEY+["side"],key))
        early,late,full=(g[g.part==p].iloc[0] for p in YEARS)
        if early.n and late.n:
            lost_sign=(early.hits>early.wrong and late.hits<=late.wrong)
            lost_mae=(early.gain>0 and late.gain<=0)
            lost_rate=(early.hit_rate>.5 and late.hit_rate<=.5)
            breaks.append({**labels,"early_start":early["first"],"early_end":early["last"],
                           "late_start":late["first"],"late_end":late["last"],
                           "early_hits":early.hits,"early_n":early.n,"early_wrong":early.wrong,
                           "late_hits":late.hits,"late_n":late.n,"late_wrong":late.wrong,
                           "early_gain":early.gain,"late_gain":late.gain,
                           "loss_sign":lost_sign,"loss_majority":lost_rate,"loss_mae":lost_mae,
                           "broke":lost_sign or lost_mae or lost_rate})
        if key[-1]!="both":continue
        test=family[(family[KEY]==list(key[:3])).all(axis=1)&family.case.eq("full")]
        p,q=(float(test.p_shuffle.iloc[0]),float(test.q.iloc[0])) if len(test) else (np.nan,np.nan)
        both=bool(early.gain>0 and late.gain>0)
        reason=[]
        if key[2]=="unbiased": grade="C"; reason.append("zero correction")
        elif not full.n: grade="C"; reason.append("no eligible calls")
        elif full.hits<full.wrong:grade="D"; reason.append("wrong more often than right")
        elif full.n<20 or min(early.n,late.n)<5:grade="C";reason.append("thin or one era")
        else:grade="CBA"[int(both)+int(q<=.10)]
        if full.n:
            if not early.gain>0:reason.append("no early MAE saving")
            if not late.gain>0:reason.append("no late MAE saving")
            if not q<=.10:reason.append("pooled q")
        if key[2].endswith("_revised"):reason.append("vintage audit only")
        grades.append({**labels,"grade":grade,"why":", ".join(reason),"q":q,"p_shuffle":p,
                       "both":both,"n":full.n,"hits":full.hits,"wrong":full.wrong,"ties":full.ties,
                       "big_right":full.big_right,"big_wrong":full.big_wrong,
                       "early_n":early.n,"early_hits":early.hits,"early_gain":early.gain,
                       "late_n":late.n,"late_hits":late.hits,"late_gain":late.gain,
                       "mae_base":full.mae_base,"mae_adjusted":full.mae_adjusted})
    br=pd.DataFrame(breaks)
    save(br,T/"breaks.csv")
    dated=groups[(groups.run=="all")&groups.lean.ne(0)].copy()
    dated["side"]=np.where(dated.lean>0,"above","below")
    dated=pd.concat([dated,dated.assign(side="both")])
    save(dated.merge(br[br.broke][KEY+["side"]],on=KEY+["side"])[
         KEY+["side","period","time_utc","lean","surprise","hit"]],T/"break_dates.csv")
    save(pd.DataFrame(grades).drop(columns="side"),T/"grades.csv")


if __name__=="__main__":
    describe(*walk_all(source_data()))
