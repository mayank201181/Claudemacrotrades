"""Offline, independent reconstruction of the C19 scorecard and event ledger."""
import argparse
import json
import re
from urllib.parse import unquote
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

from inputs import ASOF, ROOT, TABLES
from live import calculate, forecast_gate, load_state

KEY = ["target","month"]
ID = ["target","vintage","stage","model"]
FEATURES = ["level","news","change","components","lag","implied","chicago","flash","mfg_now"]
SECTORS = ("M","S")


def read(k):
    return pd.read_csv(TABLES/(k+".csv"))


def close(actual,expected,note="",tol=2e-8):
    np.testing.assert_allclose(np.asarray(actual,dtype=float),np.asarray(expected,dtype=float),
                               rtol=tol,atol=tol,equal_nan=True,err_msg=note)


def check_inputs(y,features):
    t = read("timing")
    assert not t.duplicated(KEY+["vintage","key"]).any()
    times = pd.to_datetime(t.utc,utc=True,format="mixed")
    dates = pd.to_datetime(t.release_utc,utc=True,format="mixed")
    eligible = t.raw_actual.notna() & times.lt(dates)
    assert eligible.equals(t.eligible)
    assert t.actual.notna().equals(eligible)
    early = (times.le(pd.to_datetime(t.month+"-26T03:45Z",utc=True)) & eligible &
             ~t.key.str.match(r"^(DAL(\.|$)|chicago$|mfg_now$)"))
    assert early.equals(t.early)
    assert not t.loc[(t.vintage=="first") & eligible,"source"].str.contains(
        r"xlsx|diffusion\.csv|mfg_history",case=False).any()
    # Check all independently timed calendar components individually.
    parts = read("regional_components")
    parts["key"] = parts.region+"."+parts.part
    pairs = parts.merge(t[t.vintage=="first"],on=KEY+["key"],validate="1:1")
    assert len(pairs)==len(parts)==608
    close(pairs.value,pairs.raw_actual)
    assert (pd.to_datetime(pairs.utc,utc=True)>=pd.to_datetime(pairs.component_utc,utc=True)).all()
    wires = read("regional_wires").query("action=='fill'").rename(columns={"region":"key"})
    filled = wires.merge(t[t.vintage=="first"],on=KEY+["key"],validate="1:1")
    assert len(filled)==len(wires)
    close(filled.estimate,filled.consensus)
    c = read("context_timing")
    assert (pd.to_datetime(c.utc[c.eligible],utc=True,format="mixed") <
            pd.to_datetime(c.release_utc[c.eligible],utc=True,format="mixed")).all()
    assert not c[(c.target=="M")&(c.key=="prices")].eligible.any()
    assert y.loc[("M","2014-05"),"actual"]==53.2
    assert y.loc["S"].index.min()=="2008-01"
    assert (t[(t.month=="2022-06")&(t.key=="RIC")&(t.target=="M")&
              (t.vintage=="first")].actual.iloc[0]==-19)
    assert (y.actual.isna()==(y.index.get_level_values("month")=="2026-12")).all()
    close(y.surprise,y.actual-y.consensus)
    # Rebuild moments with a backward window longer than the entire sample.
    def history(x):
        return x.shift().rolling(600,min_periods=12)

    for (v,sector),g in t.groupby(["vintage","target"]):
        b = y.loc[sector]
        assert list(b.index)==list(pd.period_range(b.index[0],b.index[-1],freq="M").astype(str))
        close(b.previous,b.actual.shift())
        close(b.lag,b.surprise.shift())
        close(b.sd,history(b.surprise).std())
        close(b.avg_abs,history(b.surprise.abs()).mean())
        close(b.level_mean,history(b.actual).mean())
        close(b.level_sd,history(b.actual).std())
        close(b.delta_mean,history(b.actual.diff()).mean())
        close(b.delta_sd,history(b.actual.diff()).std())
        assert g.release_utc.eq(g.month.map(b.release_utc)).all()
        def panel(col):
            return g.pivot(index="month",columns="key",values=col).reindex(b.index)
        levels = panel("actual")
        news = panel("news_actual")-panel("consensus")
        changes = levels.diff()
        districts = ["NY","PHL","RIC","DAL"]+(["KC"] if sector=="M" else [])
        parts = ["orders","production","employment","deliveries"]+(["inventories"] if sector=="M" else [])
        for stage in ("snapshot","final"):
            known = panel("early" if stage=="snapshot" else "eligible").eq(True)
            def z(x):
                return ((x.where(known)-history(x).mean())/history(x).std().replace(0,np.nan))
            def equivalent(x):
                return b.level_mean+b.level_sd*x-b.consensus
            def mean(x,codes):
                return x.reindex(columns=codes).mean(axis=1)
            a = z(levels)
            comps = pd.DataFrame({k:mean(a,[d+"."+k for d in districts]) for k in parts})
            implied = b.consensus-b.previous
            x = pd.DataFrame({"level":equivalent(mean(a,districts)),
                              "news":b.sd*mean(z(news),districts),
                              "change":b.delta_mean+b.delta_sd*mean(z(changes),districts)-implied,
                              "components":equivalent(comps.mean(axis=1).where(comps.count(axis=1)>1)),
                              "lag":b.lag,"implied":implied})
            x = x.join(news.where(known).reindex(columns=FEATURES[-3:]))
            sub = features[(features.vintage==v)&(features.stage==stage)].loc[sector]
            close(sub[FEATURES],x[FEATURES],f"signals {sector} {v} {stage}")
    print(f"Timing and transformations reproduced for {len(t):,} input rows and {len(c):,} context rows.")


def annual_replay(y,x,p):
    saved = read("annual_fits")
    for v in ("first","revised"):
        train = x[(x.stage=="final")&(x.vintage==v)][FEATURES]
        assert train.index.equals(y.index)
        raw = train.to_numpy()
        for yr in range(2009,2028):
            left,right,stats = [],[],{}
            for t in SECTORS:
                mask = (y.index.get_level_values("target")==t) & (y.year<yr)
                a = raw[mask]
                b = y.surprise[mask].to_numpy()
                scaled = []
                for col in a.T:
                    hist = col[np.isfinite(col)]
                    center = hist.mean() if len(hist) else 0.
                    std = hist.std(ddof=1) if len(hist)>=12 else np.nan
                    scaled.append((center,std if std>1e-9 else np.nan))
                mu,sd = np.asarray(scaled).T
                left.append(np.nan_to_num((a-mu)/sd))
                right.append((b-b.mean())/b.std(ddof=1))
                stats[t] = (mu,sd,b.mean(),b.std(ddof=1),len(b))
            # Augment the design with a synthetic diagonal and solve via SVD.
            # The production fit instead solves the regularised normal equations.
            u = np.vstack([*left,np.sqrt(24)*np.eye(len(FEATURES))])
            w = np.concatenate([*right,np.zeros(len(FEATURES))])
            beta = np.linalg.lstsq(u,w,rcond=None)[0]
            for t,(mu,sd,center,sigma,n) in stats.items():
                z = saved[(saved.year==yr)&(saved.target==t)&(saved.vintage==v)].set_index("feature").loc[FEATURES]
                assert z.n.eq(n).all()
                close(z.beta,beta,f"ridge {yr} {t} {v}")
                close(z.mu,mu)
                close(z.scale,sd)
                if yr<2010:
                    continue
                for stage in ["final","snapshot"]:
                    h = p[(p.year==yr)&(p.target==t)&(p.vintage==v)&(p.stage==stage)&(p.model=="ridge")]
                    z = x[(x.stage==stage)&(x.vintage==v)].loc[t].loc[h.month,FEATURES]
                    pred = center+sigma*np.nan_to_num((z.to_numpy()-mu)/sd)@beta
                    close(h.forecast,pred)
    print("All 38 annual pooled fits and both application stages match the independent SVD replay.")


def periods(g):
    yr = g.year
    return dict(all=yr>=2010,early=yr<=2018,late=yr>=2019,ex_20_21=~yr.isin([2020,2021]),
                late_ex_20_21=(yr>=2019)&~yr.isin([2020,2021]),**{"2020_21":yr.isin([2020,2021])})


def scores(y,p):
    warm = read("warmup")
    assert not p.duplicated(ID+["month"]).any() and len(p)==48*205
    for prefix,table in [("","scores"),("own_","own_sd")]:
        results = read(table).set_index(ID+["period"])
        for keys,g in p.groupby(ID):
            if keys+("all",) not in results.index:
                assert prefix and keys[-1] in ("consensus","above","below","repeat")
                continue
            t,v,stage,m = keys
            g = g.sort_values("month")
            b = y.loc[t].loc[g.month]
            close(g.surprise,b.surprise)
            assert list(g.year)==list(np.repeat(range(2010,2027),12))+[2027]
            side,adj = g[prefix+"side"], g[prefix+"adjustment"]
            f,gate = g.forecast,g[prefix+"threshold"]
            if not prefix:
                close(gate,b.sd/2)
            else:
                prior = warm[(warm.target==t)&(warm.vintage==v)&(warm.stage==stage)&(warm.model==m)]
                stitched = pd.concat([prior.sort_values("month").forecast,f],ignore_index=True)
                sd = stitched.shift().rolling(600,min_periods=12).std().replace(0,np.nan)
                close(gate,sd.tail(len(g))/2)
                assert gate.dropna().gt(0).all()
            if m in ("above","below"):
                assert side.eq(1 if m=="above" else -1).all()
            else:
                close(side,np.where(f.abs()>gate,np.sign(f),0))
            close(adj,f.where(side!=0,0))
            # Every probability is reconstructed from a prior count and
            # the unconditional rate up to, but excluding, the current date.
            n = g[prefix+"n_prior"]
            for word,direction in [("up",1),("flat",0),("down",-1)]:
                freq = (np.sign(y.loc[t].surprise)==direction).shift().expanding(1).mean().loc[g.month]
                count = g[prefix+"prior_"+word]
                expected = (count.to_numpy()+10*freq.to_numpy())/(n.to_numpy()+10)
                close(g[prefix+"p_"+word],expected)
                band = g[prefix+"band"]
                for _,r in g[band.notna()].groupby(band):
                    if len(r)>1:
                        close(r[prefix+"n_prior"].diff().iloc[1:],np.ones(len(r)-1))
                        observed = np.sign(r.surprise.iloc[:-1])==direction
                        close(r[prefix+"prior_"+word].diff().iloc[1:],observed)
            g = g[g.year<2027]
            for period,mask in periods(g).items():
                ref = results.loc[keys+(period,)]
                h = g[mask]
                s,a = side.loc[h.index],adj.loc[h.index]
                on = s!=0
                q = h.surprise*s
                big = h.surprise.abs()>=h.sd
                hits = q>0
                pred = h.loc[on,prefix+"p_side"]
                checks = {"calls":on.sum(),"releases":len(h),"available":h.forecast.notna().sum(),
                          "right":hits.sum(),"wrong":(q<0).sum(),"flat":(on&(q==0)).sum(),
                          "tail_right":(big&hits).sum(),"tail_wrong":(big&(q<0)).sum(),
                          "mae_cons":h.surprise.abs().mean(),"mae_rule":(h.surprise-a).abs().mean(),
                          "mae_cons_on":h.surprise[on].abs().mean(),"mae_rule_on":(h.surprise-a)[on].abs().mean(),
                          "stated":pred.mean(),"brier":((hits[on].astype(int)-pred)**2).mean()}
                close(ref[list(checks)],list(checks.values()),str(keys+(period,)))
    print("Errors, signs, tails, calibration and Brier scores match for each gate, vintage, period and stage.")


def inference():
    # Reproduce BH using the rank definition and a backward running minimum.
    def check(q):
        order = q.p.sort_values()
        values = order*len(order)/np.arange(1,len(order)+1)
        return values.iloc[::-1].cummin().clip(upper=1).reindex(q.index)
    z = read("placebo")
    assert len(z)==1056 and z.draws.eq(10000).all()
    close(z.q_all,check(z))
    primary = z[z.q_primary.notna()]
    assert len(primary)==56
    close(primary.q_primary,check(primary))
    for _,g in z.groupby("period"):
        close(g.q_period,check(g))
    for k in ("uncertainty","own_uncertainty"):
        a = read(k)
        assert (a.difference_mc.abs()<.001+6*np.sqrt(a.exact_p_hit*(1-a.exact_p_hit)/10000)).all()
    for prefix in ("","snapshot_"):
        combos = read(prefix+"combinations")
        close(combos.q_exploratory,check(combos))
        dates = read(prefix+"combination_dates")
        assert dates.hit.eq(dates.surprise*dates.side>0).all()
        for k in combos.itertuples():
            h = dates[(dates.target==k.target)&(dates.side==k.side)&(dates.rule==k.rule)]
            assert not h.month.duplicated().any()
            assert len(h)==k.n and h.hit.sum()==k.hits
    print(f"Verified 10,000 draws, {len(primary)} primary and {len(z)} broad tests, and two sets of {len(combos)} combination ledgers.")


def releases():
    table = pd.read_csv(ROOT/"inputs.csv")
    q = table.set_index(["target","key"])
    for target,key,actual,poll in [("M","KC",14,14),("M","KC.production",20,np.nan),
            ("M","RIC.production",7,np.nan),("S","NY",-8.3,-5.6),("S","PHL",-12.7,-8.9),
            ("M","flash",52.2,54.),("S","flash",51.7,54.4),("S","RIC",-8,np.nan)]:
        item = q.loc[(target,key)]
        assert item.vintage=="first"
        close([item.actual,item.consensus],[actual,poll])
    for t,stamp,poll in [("M","2027-01-05 15:00:00+00:00",55.),("S","2027-01-07 15:00:00+00:00",55.3)]:
        assert q.at[(t,"ISM"),"release_utc"]==stamp
        assert q.at[(t,"ISM"),"consensus"]==poll
        assert pd.isna(q.at[(t,"DAL"),"consensus"])
    state = load_state()
    bands = read("own_live_bands")
    current = calculate(table,state)
    for frame,key in [(current,"today"),(forecast_gate(current,bands),"own_today")]:
        ref = read(key)
        cols = ["forecast","threshold","side","p_up","p_down","p_flat","oos_n","adjusted"]
        close(frame[cols],ref[cols])
    def reject(bad):
        try:
            calculate(bad,state)
        except ValueError:
            return
        raise AssertionError("Invalid or future update accepted")
    reject(pd.concat([table,table.iloc[:1]]))
    reject(table.iloc[1:])
    bad = table.copy()
    bad.loc[bad.key=="ISM","consensus"] = np.nan
    reject(bad)
    bad = table.copy()
    bad.loc[bad.key=="chicago","release_utc"] = "2026-12-29T09:00Z"
    reject(bad)
    bad = table.copy()
    bad.loc[bad.key=="chicago","actual"] = 60.
    reject(bad)
    entered = table.set_index(["target","key"])
    entered.at[("M","ISM"),"actual"] = 56.
    now = calculate(entered.reset_index(),state,cutoff=pd.Timestamp("2027-01-05T15:01Z"))
    assert now.printed.eq(now.target=="M").all()
    assert (now.loc[now.target=="S","stage"]=="final").all()
    # Hit both sides of every primary and alternate single-print boundary.
    frame = table.set_index(["target","key"])
    ref = frame.consensus.fillna(frame.vendor_reference)
    n = 0
    for own,key in [(False,"flip"),(True,"own_flip")]:
        for r in read(key).query("vintage=='first' & model=='ridge'").itertuples():
            x = frame.copy()
            if r.basket=="others_at_reference":
                addresses = [(r.target,"DAL"),("both","chicago")]
                if r.target=="S":
                    addresses.append(("M","ISM"))
                for item in addresses:
                    x.at[item,"actual"] = ref.at[item]
            sector,index,field = r.input.split(".")
            for direction,value in [(-1,r.below_boundary),(1,r.above_boundary)]:
                x.at[(sector,index),field] = value+direction*np.sign(r.slope)*.001
                out = calculate(x.reset_index(),state,scenario=True)
                if own:
                    out = forecast_gate(out,bands)
                row = out[(out.vintage=="first")&(out.model=="ridge")&(out.target==r.target)].iloc[0]
                assert row.side==direction, (r.input,direction,value,row)
                close(row.forecast,direction*(row.threshold+.001*abs(r.slope)))
                n+=1
    print(f"Offline update matches the walk-forward. Rejected bad clocks and future prints. Passed {n} boundary checks.")


def markets(p):
    e = read("market_events")
    assert len(e)==408*6 and not e.duplicated(KEY+["asset"]).any()
    for col in ("regional","mfg"):
        used = e[col].notna()|e[col+"_5"].notna()
        assert e.loc[used,col+"_sessions"].between(1,2).all()
    flagged = e.release_ny.str[:10].isin(["2014-06-02","2015-08-03","2014-03-05"])
    assert e.loc[flagged,["m30","m60","close"]].isna().all().all()
    assert not (e.m30.notna()&(e.bar_minutes>30)).any()
    q = read("market_reconciliation")
    assert (q.max_abs_error<=q.tolerance).all()
    h = p[(p.stage=="final")&(p.year<=2026)&(p.model=="ridge")&(p.vintage=="first")].merge(e,on=KEY)
    assert pd.to_datetime(h.release_utc,utc=True).eq(pd.to_datetime(h.release_ny,utc=True)).all()
    for prefix,suffix in [("",""),("own_","_forecast")]:
        pay = read("market_payoff"+suffix).query("vintage=='first' & model=='ridge'")
        for (target,asset),g in h.groupby(["target","asset"]):
            s = g[prefix+"side"]
            side = s*(-1 if asset in ["TY","TU"] else 1)
            aligned = s*g.surprise
            for r in pay[(pay.target==target)&(pay.asset==asset)].itertuples():
                mask = {"lean":s!=0,"right":aligned>0,"wrong":aligned<0,
                        "tie":(s!=0)&(aligned==0),"ordinary":g.surprise.abs()<g.sd}
                if r.group not in mask:
                    continue
                raw = g.loc[mask[r.group],r.horizon].dropna()
                assert len(raw)==r.n
                close([r.abs_mean_bp,r.abs_median_bp],[raw.abs().mean(),raw.abs().median()])
                if r.group!="ordinary":
                    z = raw*side.loc[raw.index]
                    close([r.aligned_mean_bp,r.aligned_median_bp],[z.mean(),z.median()])
    print(f"Verified {len(e):,} asset dates, two-session cap, D12 overlap and signed ridge means and medians.")


def paired():
    dates = read("paired_dates")
    by = read("paired")
    prices = read("market_events").query("asset=='TY'").set_index(KEY).m60
    group = ["target", "stage", "gate"]
    assert len(dates) == 2*2*2*204 and not dates.duplicated(group + ["month"]).any()
    assert len(by) == 2*2*2*6*7
    for (target, stage, gate), g in dates.groupby(group):
        main = by[(by.target==target)&(by.gate==gate)&(by.stage==stage)]
        full = read("scores" if gate=="surprise" else "own_sd")
        scores = full[(full.target==target)&(full.vintage=="first")&(full.stage==stage)&
                      (full.model=="ridge")].set_index("period")
        dropped = read("ablation" if gate=="surprise" else "own_ablation")
        omit = dropped[(dropped.target==target)&(dropped.vintage=="first")&
                       (dropped.removed=="all_regionals")].set_index("period")
        for prefix in ["","without_"]:
            s, raw, threshold = (g[prefix+k] for k in ["side","forecast","threshold"])
            close(s,np.where(raw.abs()>threshold,np.sign(raw),0))
            close(g[prefix+"gain"],g.surprise.abs()-(g.surprise-raw.where(s!=0,0)).abs())
            close(g[prefix+"right"],s*g.surprise>0)
            px = prices.reindex(g.set_index(KEY).index).to_numpy()
            expected = -s.where(s!=0)*px if stage=="final" else np.full(len(s),np.nan)
            close(g[prefix+"ty60"],expected)
        close(g.increment,g.gain-g.without_gain)
        for period, mask in periods(g).items():
            h = g[mask]
            a,b = h.side,h.without_side
            labels = {"all":a.notna(),"changed":a!=b,"same_call":(a==b)&(a!=0),
                      "reversed":a*b<0,"neither":(a==0)&(b==0),
                      "added":(a!=0)&(b==0),"removed":(a==0)&(b!=0)}
            tab = main[main.period==period].set_index("decision")
            for label, select in labels.items():
                v,k = h[select], tab.loc[label]
                if label not in ("all","changed"):
                    assert v.decision.eq(label).all()
                assert len(v)==k.n and k.releases==len(h)
                close(k.contribution, v.increment.sum()/len(h))
                for prefix in ["","without_"]:
                    close(k[prefix+"calls"],v[prefix+"side"].ne(0).sum())
                    close(k[prefix+"right"],v[prefix+"right"].sum())
                    close(k[prefix+"gain"],v[prefix+"gain"].mean())
                    moves = v[prefix+"ty60"].dropna()
                    close(k[prefix+"ty_n"],len(moves))
                    close(k[prefix+"ty_mean"],moves.mean())
                    close(k[prefix+"ty_median"],moves.median())
            for metric in ["calls","right","gain"]:
                close(tab.loc["all",metric], scores.loc[period,metric])
                if stage=="final":
                    close(tab.loc["all","without_"+metric], omit.loc[period,metric])
            if stage=="final":
                close(tab.loc["all","increment"], omit.loc[period,"cost_of_removal"])
                close(tab.loc["changed","n"], omit.loc[period,"changes"])
    print(f"Verified {len(dates):,} paired decisions, both sector omissions, incremental losses and TY moves.")



def overlap():
    events = read("market_overlap_events")
    table = read("market_overlap")
    dates = read("ridge_dates")
    clocks = pd.to_datetime(events.utc,utc=True)-pd.to_datetime(events.release_utc,utc=True)
    close(clocks.dt.total_seconds()/60,events.minutes)
    assert events.minutes.between(0,60,inclusive="left").all()
    assert not events.event.str.startswith("ISM ").any()
    assert events.high_or_medium.eq(events.impact.str.startswith(("High ","Medium "))).all()
    assert len(table)==480 and not table.duplicated(
        ["target","gate","period","asset","minutes","filter"]).any()
    for (target,gate,period,minutes),tab in table.groupby(["target","gate","period","minutes"]):
        g = dates[(dates.gate==gate)&(dates.target==target)]
        if period=="late":
            g = g[g.year>=2019]
        d = events[(events.target==target)&(events.minutes<minutes)]
        co = set(d.month)
        same = set(d.loc[d.minutes==0,"month"])
        significant = set(d.loc[d.high_or_medium,"month"])
        for row in tab.itertuples():
            allowed = {"all":set(g.month), "no_other_USD":set(g.month)-co,
                       "another_USD":co,"no_same_time":set(g.month)-same,
                       "no_medium_or_high":set(g.month)-significant}[row.filter]
            z = g[g.month.isin(allowed)]
            moves = z[row.asset+"_m"+str(minutes)].dropna()
            assert len(z)==row.calls and len(moves)==row.n and (moves>0).sum()==row.positive
            assert row.right==z.loc[moves.index,"result"].eq("right").sum()
            close([row.mean,row.median],[moves.mean(),moves.median()])
    print(f"Reconciled {len(events)} other USD calendar events and {len(table)} response splits.")



def poll_risk():
    dates = read("poll_sensitivity_dates")
    summary = read("poll_sensitivity")
    assert len(dates)==1640 and len(summary)==48
    assert not dates.duplicated(KEY+["gate","max_poll_difference"]).any()
    x = read("features").query("stage=='snapshot' and vintage=='first'").set_index(KEY)
    fits = read("annual_fits").query("vintage=='first'")
    for (t,yr),q in dates.groupby(["target","year"]):
        b = fits[(fits.target==t)&(fits.year==yr)].set_index("feature")
        elastic = b.beta*b.sigma/b.scale
        sign = pd.Series({"implied":1.,"level":-1.,"change":-1.,"components":-1.})
        z = x.loc[q.set_index(KEY).index,sign.index].notna()
        close(q.slope,(z*sign*elastic[sign.index]).sum(axis=1))
    assert dates.side_can_change.eq(dates.low_side.ne(dates.high_side)).all()
    for r in summary.itertuples():
        h = dates[(dates.gate==r.gate)&(dates.target==r.target)&
                  (dates.max_poll_difference==r.max_poll_difference)&dates.surprise.notna()]
        g = h[periods(h)[r.period]]
        lo = g.forecast-g.slope.abs()*r.max_poll_difference
        hi = g.forecast+g.slope.abs()*r.max_poll_difference
        def sign(v):
            return (v>g.threshold).astype(int)-(v< -g.threshold).astype(int)
        close(g.low_side,sign(lo))
        close(g.high_side,sign(hi))
        near = g.surprise.abs().le(r.max_poll_difference)
        assert r.changed==g.side_can_change.sum()==r.calls_at_risk+r.neutral_at_risk
        assert r.outcomes_at_risk==near.sum()
        assert r.neutral_outcomes_at_risk==(near&g.side.eq(0)&g.available).sum()
    for gate, key in [("surprise","flip"), ("forecast","own_flip")]:
        z = read(key).query("model=='ridge' & basket=='only' & vintage=='first'")
        for t in SECTORS:
            q = dates[(dates.target==t)&(dates.gate==gate)&(dates.year==2027)]
            r = z[(z.target==t)&(z.input==t+".ISM.consensus")].iloc[0]
            close(q.slope,r.slope)
            close(q.to_gate,r.below_boundary-r.reference)
    print("Checked day-26 poll perturbations against feature slopes and the live gate boundaries.")



def docs():
    required = {"topic","headline","n","base_rate","caveat","assets","as_of","grade","why_rejected"}
    data = json.loads((ROOT/"codex_research.json").read_text())
    assert data and all(set(d)==required and d["grade"] in "ABCD" and
                        isinstance(d["n"],int) and isinstance(d["assets"],list) for d in data)
    svgs = list((ROOT/"charts").glob("*.svg"))
    assert len(svgs)==3
    for path in svgs:
        ET.parse(path)
    for path in [*ROOT.glob("*.md"),ROOT/"code"/"README.md"]:
        for link in re.findall(r"\]\(([^)]+)\)",path.read_text()):
            if link.startswith(("https:","http:","#")):
                continue
            resolved = path.parent / unquote(link.split("#")[0])
            assert resolved.exists(),(path,link)
    assert all("(charts/"+x.name+")" in (ROOT/"verdict.md").read_text() for x in svgs)
    print(f"Checked {len(data)} JSON records, local document links and three SVGs.")


if __name__=="__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--numbers-only",action="store_true",help="skip prose and SVG checks")
    opt = arg.parse_args()
    y = read("target_history").set_index(KEY)
    features = read("features").set_index(KEY)
    predictions = read("predictions")
    check_inputs(y,features)
    annual_replay(y,features,predictions)
    scores(y,predictions)
    inference()
    releases()
    markets(predictions)
    paired()
    overlap()
    poll_risk()
    if not opt.numbers_only:
        docs()
