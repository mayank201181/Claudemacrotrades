"""Align inputs strictly before each release. Build history without backfilling gaps."""
from __future__ import annotations

import numpy as np
import pandas as pd

from design import ASOF, AUDIT, I, LABEL, MONTH, RULES, T, ZONE, offset, save
from lean_engine import clock

FIELDS = ["series","period","time_utc","actual","consensus","vintage","source"]
KEYS = ("es","fr","de","it")


def read(name):
    df=pd.read_csv(I/name)
    df["time_utc"]=clock(df.time_utc)
    return df


def source_data():
    events, ind, states=read("events.csv"),read("indicators.csv"),read("states.csv")
    extras=[]
    for name in ["oil.csv","asia_features.csv","euro_features.csv"]:
        if not (I/name).exists():continue
        d=read(name)
        if "consensus" not in d: d["consensus"]=np.nan
        extras.append(d[FIELDS].copy())
    extra=pd.concat(extras,ignore_index=True)
    # Supplying a distinct first issue never upgrades a backfilled observation.
    for series in set(AUDIT.values()):
        m=extra.series.eq(series)&extra.vintage.isin(["first","bound","official"])
        if m.any() and not extra.series.eq(series+"_first").any():
            extra=pd.concat([extra,extra.loc[m].assign(series=series+"_first")],ignore_index=True)
    extra["actual"]=pd.to_numeric(extra.actual)
    extra["consensus"]=pd.to_numeric(extra.consensus)
    return events,ind,states,extra


def available(events,ind,states,extra,cut=ASOF,exclude=()):
    """Target period on every feature is the reference month, not publication month."""
    t=events.copy()
    t.loc[t.time_utc>cut,"actual"]=np.nan
    r=pd.concat([t.rename(columns={"release":"series"}),ind],ignore_index=True)
    r=r[(r.time_utc<=cut)&r.actual.notna()].copy()
    states=states[(states.time_utc<=cut)&states.actual.notna()].copy()
    extra=extra[(extra.time_utc<=cut)&extra.actual.notna()].copy()
    if exclude:
        # Prevent a lag or a base effect from silently re-importing excluded releases.
        def kept(key,utc):
            return utc.tz_convert(ZONE.get(key, "Europe/Berlin")).year not in exclude
        r=r[[kept(q.series if q.series!="nbs" else "cn",q.time_utc) for q in r.itertuples()]]
        states=states[~states.time_utc.dt.tz_convert("Europe/Berlin").dt.year.isin(exclude)]
        extra=extra[~extra.time_utc.dt.year.isin(exclude)]
    lookup={(x.series,x.period):x for x in r.itertuples()}
    if len(lookup)!=len(r):
        raise ValueError("duplicate target or auxiliary release")
    out=[]
    def add(series,p,when,value,src,cons=np.nan,vt="first"):
        if pd.notna(value) and pd.notna(when) and when<=cut:
            out.append((series,p,when,float(value),cons,vt,src))
    for (k,p),row in lookup.items():
        if k in ("mi","nz"):
            add(k,p,row.time_utc,row.actual,row.source)
        if k in ("be","selling"):
            old=lookup.get((k,offset(p,-1)))
            if old:
                name="be_change" if k=="be" else "sell_change"
                add(name,p,row.time_utc,row.actual-old.actual,row.source+" vs "+old.source)
                if k=="selling":
                    # The last published change remains usable when the current survey is late.
                    add(name,offset(p,1),row.time_utc,row.actual-old.actual,row.source+" prior month change")
        if k=="nbs":
            add("nbs_news",p,row.time_utc,row.actual-row.consensus,row.source)
        if k in ("es","kr","id","th","fr","de","ph","au","ea"):
            dest=offset(p,1)
            one=lookup.get((k,offset(p,-11)))
            two=lookup.get((k,offset(p,-12)))
            if one and two:
                # m/m at t equals m/m at t-24. Algebra on three first y/y prints.
                rolled=(100+row.actual)*(100+two.actual)/(100+one.actual)-100
                add(k+"_roll",dest,row.time_utc,rolled,f"{k} first annual t-1, t-12, t-13")
        if k=="au":
            prev=lookup.get((k,offset(p,-1)))
            if prev:add("au_prior",offset(p,1),row.time_utc,(row.actual+prev.actual)/2,"last two monthly annual firsts")
    # A national annual miss is preferable. If unavailable, the separately surveyed
    # monthly miss serves as a proxy ONLY for the country-to-country transfer rule.
    for p in sorted(set(r.period)):
        for k in KEYS:
            for name in ([k,k+"m"] if k!="es" else [k]):
                rec=lookup.get((name,p))
                if rec and pd.notna(rec.consensus):
                    add(k+"_news",p,rec.time_utc,round(rec.actual-rec.consensus,9),
                        rec.source+" "+name,vt="monthly proxy" if name!=k else "first")
                    break
    for q in t[t.release=="ca"].itertuples():
        us=lookup.get(("nfp",q.period))
        if us and us.time_utc<q.time_utc and us.time_utc.date()==q.time_utc.date():
            add("nfp_earlier",q.period,us.time_utc,us.actual-us.consensus,"strictly earlier same-date NFP")
    by_state={(x.period,x.state):x for x in states.itertuples()}
    batches=[]
    for p,g in states.sort_values(["time_utc","state"]).groupby("period"):
        if len(g)<3:continue
        three=g.iloc[:3]
        when=three.time_utc.iloc[-1]
        packet=g[g.time_utc<=when]
        prior=offset(p,-1)
        prev=lookup.get(("de",prior))
        old=[by_state.get((prior,x)) for x in three.state]
        delta,estimate=np.nan,np.nan
        if all(old) and prev and max([x.time_utc for x in old]+[prev.time_utc])<when:
            delta=round(three.actual.mean()-np.mean([x.actual for x in old]),10)
            estimate=round(prev.actual+delta,10)
            src=" + ".join(three.state)
            add("state_change",p,when,delta,src)
            add("de_states",p,when,estimate,src+" vs prior states plus prior DE")
        batches.append(dict(period=p,states_utc=when,first_utc=g.time_utc.iloc[0],
                            first_three=" | ".join(three.state),packet_n=len(packet),
                            boundary_tied=len(packet)>3,distinct_minutes=three.time_utc.nunique(),
                            first_three_mean=three.actual.mean(),packet_mean=packet.actual.mean(),
                            change=delta,national_equivalent=estimate))
    base=pd.DataFrame(out,columns=FIELDS)
    features=pd.concat([base,extra],ignore_index=True).sort_values(["series","period","time_utc"])
    if features.duplicated(["series","period","time_utc"]).any():
        raise ValueError("conflicting feature clocks")
    return features,pd.DataFrame(batches)


def packets(events,ind,features,batches,cut=ASOF):
    """Diagnostic conditions and market clocks. Never joined back as predictors."""
    news={(x.series,x.period):x for x in features.itertuples() if x.series.endswith("_news")}
    payrolls={x.time_utc:x for x in ind[ind.series=="nfp"].itertuples()}
    states={x.period:x for x in batches.itertuples()}
    rows=[]
    for q in events.itertuples():
        p,k,t=q.period,q.release,q.time_utc
        rec=dict(release=k,period=p,time_utc=t)
        if k in ("ea","ec","de","fr"):
            values=[]
            for country in KEYS:
                x=news.get((country+"_news",p))
                v=x.actual if x and x.time_utc<t and x.time_utc<=cut else np.nan
                rec[country+"_news"]=v
                rec[country+"_source"]=x.source if pd.notna(v) else ""
                rec[country+"_utc"]=x.time_utc if pd.notna(v) else pd.NaT
                if country!="it":values.append(v)
            if k in ("ea","ec") and np.isfinite(values).all():
                rec["unanimous3"]=1 if min(values)>0 else -1 if max(values)<0 else 0
                rec["all_annual"]=all(news[(c+"_news",p)].vintage=="first" for c in KEYS[:3])
                rec["leaders_utc"]=max(rec[c+"_utc"] for c in KEYS[:3])
        if k=="ca" and t in payrolls:
            us=payrolls[t]
            rec["nfp"]=round(us.actual-us.consensus,8)
        if k=="de" and p in states and states[p].states_utc<t:
            rec["states_utc"]=states[p].states_utc
            rec["state_estimate"]=states[p].national_equivalent
            rec["first_state_utc"]=states[p].first_utc
            rec["tie"]=states[p].boundary_tied
        rows.append(rec)
    return pd.DataFrame(rows)


if __name__=="__main__":
    d=source_data()
    feats,batch=available(*d)
    save(feats,T/"features.csv")
    save(batch,T/"state_packets.csv")
    save(packets(*d[:2],feats,batch),T/"packets.csv")
