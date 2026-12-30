"""Diagnostics only. No change to the freeze, grades, inputs or live rule."""
from functools import lru_cache
import json

import numpy as np
import pandas as pd

from engine import KEY, SIMPLE, calls, design, score, slices, target_state, yearly
from inputs import NOW, ROOT, TABLES, assemble, information, prepare, public, write
from live import calculate, load_state
from experiment import own_scale

BOOT = 10_000
ID = ["target","vintage","model"]
CORE = (*SIMPLE,"ridge")


@lru_cache(None)
def hit_pmf(above, below, flat, long, short):
    """Exact number of directional hits for one year under sampling without replacement."""
    if long+short==0:
        return np.array([1.])
    side = 1 if long else -1
    mass = np.zeros(1+long+short)
    n = above+below+flat
    for j, count in enumerate([above,below,flat]):
        if count:
            v = [above,below,flat]
            v[j] -= 1
            child = hit_pmf(*v,long-int(side==1),short-int(side==-1))
            hit = int(side == (1,-1,0)[j])
            mass[hit:hit+len(child)] += child * count/n
    return mass


def exact(g):
    distribution = [1.]
    for _,h in g.groupby("year"):
        y,s = h.surprise.to_numpy(), h.side.to_numpy()
        terms = [int(a.sum()) for a in (y>0,y<0,y==0,s==1,s==-1)]
        distribution = np.convolve(distribution,hit_pmf(*terms))
    assert abs(distribution.sum()-1)<1e-10
    observed = int((g.side*g.surprise>0).sum())
    return min(1., distribution[observed:].sum())


def uncertainty(p,own=False):
    """A year is the bootstrap unit. Report percentile bounds, not independent-call SEs."""
    rows = []
    for keys,g in p.groupby(ID):
        item = dict(zip(ID,keys))
        for period,mask in slices(g.year).items():
            h = g[mask]
            a = h.adjustment.to_numpy()
            y,side = h.surprise.to_numpy(),h.side.to_numpy()
            totals = np.column_stack([np.abs(y)-np.abs(y-a),np.abs(side),y*side>0,
                                      np.ones(len(h))]).reshape(-1,12,4).sum(axis=1)
            rng = np.random.default_rng(19301226)
            ix = rng.integers(len(totals),size=(BOOT,len(totals)))
            draws = totals[ix].sum(axis=1)
            stats = {}
            for name,j,k in (("gain",0,3),("hit",2,1),("gain_on",0,1)):
                valid = draws[:,k]>0
                q = draws[valid,j]/draws[valid,k]
                lo,hi = np.percentile(q,[5,95]) if len(q) else (np.nan,np.nan)
                stats.update({name+"_p05":lo,name+"_p95":hi,name+"_draws":len(q)})
            rows.append(dict(**item,period=period,exact_p_hit=exact(h),**stats))
    u = pd.DataFrame(rows)
    tab = pd.read_csv(TABLES/"placebo.csv")
    gate = "forecast" if own else "surprise"
    test = tab[(tab.stage=="final")&(tab.test=="hit")&(tab.gate==gate)]
    u = u.merge(test[ID+["period","p"]],on=ID+["period"],validate="1:1")
    u["difference_mc"] = u.p-u.exact_p_hit
    # Loose six-sigma bound with a finite-simulation floor for rare outcomes.
    assert (u.difference_mc.abs() < .001 + 6*np.sqrt(u.exact_p_hit*(1-u.exact_p_hit)/10_000)).all()
    write(u,("own_" if own else "")+"uncertainty")


def vendor_proxy(base, first):
    """Only a sensitivity. The proxy field mixes estimates and survey polls."""
    fields = ["actual","news_actual","utc","consensus","clock","source"]
    raw = first[fields].copy()
    p = pd.read_csv(TABLES/"regional_proxy_polls.csv").rename(columns={"region":"key"})
    p = p.set_index(KEY+["key"])
    a = raw.loc[p.index]
    assert p.proxy_poll.notna().all()
    assert (a.consensus.isna()==p.primary_missing).all()
    assert (a.utc==pd.to_datetime(p.release_utc,utc=True)).all()
    np.testing.assert_allclose(a.actual,p.headline,equal_nan=True)
    raw.loc[p.index,"consensus"] = a.consensus.fillna(p.proxy_poll)
    return prepare(base,raw)


def substituted(base, first, polls):
    """Preserve first actuals, clocks and coverage. Recompute surprise histories."""
    new = []
    for t,b in base.groupby(level="target"):
        q = b.reset_index()
        if t in polls.index.get_level_values(0):
            q.consensus = q.month.map(polls.loc[t]).fillna(q.consensus)
        new.append(target_state(q))
    new = pd.concat(new).set_index(KEY)
    alt = first.copy()
    rows = (alt.index.get_level_values("target")=="S") & (alt.index.get_level_values("key")=="mfg_now")
    mo = alt[rows].index.get_level_values("month")
    alt.loc[rows,"consensus"] = new.loc["M"].consensus.reindex(mo).to_numpy()
    # The ridge takes unscaled M errors. It does not read a secondary z-score here.
    return new, alt


def alternatives(base, data, region):
    """Refit with different polls and with constant geographic coverage."""
    first, revised = data["first"],data["revised"]
    levels = revised.loc[:,["actual","news_actual","utc","consensus","clock","source"]].copy()
    levels.loc[~first.eligible,["actual","news_actual"]] = np.nan
    levels["utc"] = first.utc
    levels["news_actual"] = first.news_actual
    paired = prepare(base,levels)
    assert paired.eligible.equals(first.eligible)
    check = pd.read_csv(TABLES/"crosscheck.csv")
    check = check[check.key.isin(["M","S"]) & check.source.str.startswith("Investing")].copy()
    assert len(check)==198 and check.actual_difference.abs().max()<1.e-8
    check["month"] = (pd.to_datetime(check.day).dt.to_period("M")-1).astype(str)
    pools = {"investing_poll":check.set_index(["key","month"]).consensus_other}
    sources = pd.read_csv(TABLES/"evidence_polls.csv")
    sources["month"] = (pd.to_datetime(sources.ff_utc.str[:10]).dt.to_period("M")-1).astype(str)
    assert (sources.ff_actual==sources.provider_actual).all()
    for provider,g in sources.groupby("provider"):
        pools[provider+"_poll"] = g.set_index(KEY).provider_poll
    # Substituting the 2022 Richmond value is an isolated sensitivity, as is
    # the June 2014 target correction in as_archived.csv.
    _, restored, _ = assemble(region=region,audit_files=False,restore_richmond=True)
    # Exclude supplementary district forecasts while retaining first
    # actuals. Two Philadelphia squawk ESTs were in the earlier reader.
    calendar = first[["actual","news_actual","utc","consensus","clock","source"]].copy()
    extra = calendar.source.str.contains(r"regional_wires\.csv|-posts\.md",na=False)
    calendar.loc[extra,"consensus"] = np.nan
    panels = {"first":(base,first),"calendar_only":(base,prepare(base,calendar)),"matched_revised":(base,paired),"revised":(base,revised),
              "vendor_proxy":(base,vendor_proxy(base,first)), "richmond_ff":(base,restored["first"])}
    for label,polls in pools.items():
        panels[label] = substituted(base,first,polls)
    for gate,own in (("surprise",False),("forecast",True)):
        reports, records = [], []
        for label,(cal,norm) in panels.items():
            x,_ = design(cal,information(norm,"final"))
            x["ridge"], _ = yearly(cal,x,x)
            for t,g in cal.groupby(level="target"):
                for m in CORE:
                    z = calls(g,x[m].reindex(g.index),m,own=own).join(
                        g[["year","actual","consensus","surprise","sd"]])
                    h = z[z.year.between(2010,2026)]
                    masks = slices(h.year)
                    for name,polls in pools.items():
                        if t in polls.index.get_level_values(0) and label in ("first",name):
                            masks[name+"_dates"] = h.index.get_level_values("month").isin(polls.loc[t].index)
                    for period,mask in masks.items():
                        reports.append(dict(target=t,sample=label,model=m,period=period,**score(h[mask])))
                    records.append(z[z.year>=2010][["year","surprise","consensus","forecast","side","adjustment",
                                     "threshold","p_up","p_down"]].reset_index().assign(model=m,sample=label))
        prefix = "own_" if own else ""
        write(pd.DataFrame(reports),prefix+"matched_scores")
        saved = pd.concat(records)
        # Only save date-level information for the new panels. First and
        # full revised outputs are already in predictions.csv. Keep ridge
        # for all sensitivities, and simple rules where the forecasts change.
        keep = (~saved["sample"].isin(["first","revised"]) &
                ((saved.model=="ridge") | (saved["sample"]=="matched_revised") |
                 (saved["sample"].isin(["calendar_only","vendor_proxy"])&(saved.model=="news"))))
        write(saved[keep],prefix+"matched_predictions")
        a = saved[(saved["sample"]=="first")&(saved.year<2027)]
        cases = []
        for label in list(panels)[1:]:
            b = saved[saved["sample"]==label]
            aligned = a.merge(b,on=KEY+["model","year"],suffixes=("_f","_b"),validate="1:1")
            for (t,m),z in aligned.groupby(["target","model"]):
                if label in pools:
                    if t not in pools[label].index.get_level_values(0):
                        continue
                    z = z[z.month.isin(pools[label].loc[t].index)]
                for dates,q in [("all",z),("common",z[z.forecast_f.notna() & z.forecast_b.notna()])]:
                    f,b = q.side_f,q.side_b
                    y,w = q.surprise_f,q.surprise_b
                    cases.append(dict(target=t,model=m,comparison=label,scope=dates,n=len(q),
                                 dif_poll=(q.consensus_f!=q.consensus_b).sum(),
                                 mean_poll_gap=(q.consensus_f-q.consensus_b).abs().mean(),
                                 side_changed=(np.sign(y)!=np.sign(w)).sum(),strict_flip=(y*w<0).sum(),
                                 first_calls=f.abs().sum(),alternative_calls=b.abs().sum(),
                                 call_changed=(f!=b).sum(),same_nonzero=(f*b>0).sum(),
                                 first_hits=(f*y>0).sum(),alternative_hits=(b*w>0).sum(),
                                 gain_first=(y.abs()-(y-q.adjustment_f).abs()).mean(),
                                 gain_alt=(w.abs()-(w-q.adjustment_b).abs()).mean()))
        write(pd.DataFrame(cases),prefix+"matched_changes")


def directions(p,own=False):
    """Disaggregate the score. Never fit a new correction to a selected subset."""
    rows = []
    for keys,g in p.groupby(ID):
        for period,ok in slices(g.year).items():
            for view,filter_ in [("pooled",g.side!=0),("up",g.side==1),("down",g.side==-1)]:
                h = g[ok & filter_]
                if not len(h):
                    continue
                aligned = h.surprise*h.side
                size = h.adjustment.abs()
                true = aligned>0
                gain = h.surprise.abs() - (h.surprise-h.adjustment).abs()
                rows.append(dict(**dict(zip(ID,keys)),period=period,side=view,n=len(h),
                         hit=int(true.sum()),flat=int((aligned==0).sum()),
                         always_up=int((h.surprise>0).sum()),always_down=int((h.surprise<0).sum()),
                         called_mean=size.mean(),called_median=size.median(),abs_error=h.surprise.abs().mean(),
                         aligned_mean=aligned.mean(),aligned_median=aligned.median(),strict_improvement=(gain>0).sum(),
                         right_but_worse=int((true&(gain < -1e-9)).sum()),gain_right=gain[true].mean(),
                         gain_wrong=gain[aligned<0].mean(),mae_gain=gain.mean(),expected=h.p_side.mean()))
    write(pd.DataFrame(rows),("own_" if own else "")+"directions")


def grades_own():
    """Broad family correction for the separately specified forecast-scale check."""
    tab = pd.read_csv(TABLES/"placebo.csv")
    g = tab[(tab.gate=="forecast") & (tab.test=="gain") & (tab.stage=="final")]
    wide = g.pivot(index=ID,columns="period",values="observed").join(
        g[g.period=="all"].set_index(ID)[["q_all","calls"]])
    wide["both_halves"] = (wide.early>0) & (wide.late>0)
    wide["placebo_pass"] = wide.q_all<=.1
    wide["grade"] = np.select([wide.calls==0,wide["all"]<0,wide.both_halves & wide.placebo_pass,
                               wide.both_halves | wide.placebo_pass],
                              ["C","D","A","B"],default="C")
    write(wide.reset_index(),"own_grades")


def joint():
    """Full pending basket. Solve one at a time at the remaining reference values."""
    s = load_state()
    now = pd.read_csv(ROOT/"inputs.csv")
    norms = s[1]
    a = now.set_index(["target","key"])
    rows = []
    for t in ("M","S"):
        tmp = a.copy()
        fields = [i for i in a.index if i[0]==t and (i[1]=="DAL" or i[1].startswith("DAL."))]
        fields += [("both","chicago")] + ([("M","ISM")] if t=="S" else [])
        for idx in fields:
            if idx[1].startswith("DAL."):
                g = norms[(norms.target==t)&(norms.key==idx[1])]
                value = g.previous.dropna().iat[0]
            else:
                value = tmp.consensus.fillna(tmp.vendor_reference).at[idx]
            tmp.at[idx,"actual"] = value
        ref = calculate(tmp.reset_index(),s,scenario=True)
        for idx in fields+[(t,"ISM")]:
            field = "consensus" if idx==(t,"ISM") else "actual"
            refval = tmp.at[idx,field]
            change = tmp.copy()
            change.at[idx,field] += 1
            out = calculate(change.reset_index(),s,scenario=True)
            for j,r in ref[(ref.target==t)&(ref.model=="ridge")].iterrows():
                slope = out.at[j,"forecast"]-r.forecast
                rows.append(dict(target=t,vintage=r.vintage,input=idx[0]+"."+idx[1]+"."+field,
                            reference=refval,baseline=r.forecast,gate=r.threshold,slope=slope,
                            below=refval+(-r.threshold-r.forecast)/slope if abs(slope)>1e-9 else np.nan,
                            above=refval+(r.threshold-r.forecast)/slope if abs(slope)>1e-9 else np.nan))
    write(pd.DataFrame(rows),"flip_joint")
    # Check December vendor substitutions without changing the historical fit.
    ff = {e["title"]:e for e in json.loads(public("ff_dec.json"))["events"] if e["country"]=="USD"}
    ffcase = a.copy()
    for k,title in [(("M","NY"),"Empire State Manufacturing Index"),
                    (("M","PHL"),"Philly Fed Manufacturing Index"),(("S","flash"),"Flash Services PMI")]:
        ffcase.loc[k,"consensus"] = float(ff[title]["forecast"])
    vendor = a.copy()
    vendor["consensus"] = vendor.consensus.fillna(vendor.vendor_reference)
    checks = []
    for label,panel in [("original",a),("FF where available",ffcase),("accept vendor fallback as poll",vendor)]:
        z = calculate(panel.reset_index(),s,scenario=True)
        checks.append(z.assign(poll_set=label))
    write(pd.concat(checks),"today_poll_checks")


def main():
    p = pd.read_csv(TABLES/"predictions.csv")
    p = p[(p.stage=="final") & (p.year<=2026)].sort_values("month")
    for panel,own in [(p,False),(own_scale(p),True)]:
        uncertainty(panel,own=own)
        directions(panel,own=own)
    grades_own()
    base,data,region = assemble(audit_files=False)
    alternatives(base,data,region)
    joint()


if __name__=="__main__":
    main()
