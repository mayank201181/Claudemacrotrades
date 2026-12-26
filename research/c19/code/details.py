"""Reporting only. Current tape, one row per historical call and descriptive uncertainty."""
import numpy as np
import pandas as pd

from engine import slices
from inputs import ROOT, TABLES, write

KEY = ["target","month"]
SIGNS = {"TY":-1,"TU":-1,"US10Y":1,"DX":1,"DXY":1,"SPX":1}


def read(k):
    return pd.read_csv(TABLES/(k+".csv"))


def latest():
    d = read("today_inputs")
    d["use"] = np.select([d.key=="mfg_now",d.key.isin(["flash","chicago"]),
                          d.key.str.contains(".",regex=False)],["M for S","PMI news","component"],"regional")
    d.loc[(d.target=="S") & d.key.str.endswith(".inventories"),"use"] = "unused in S"
    d["poll_change"] = d.consensus-d.previous
    d["period"] = "2026-12"
    # Every lag refers to the prior *first* release. The forecast of the current
    # ISM and the implied change are both available before its actual arrives.
    base = read("target_history")
    prev = base[base.month=="2026-11"].copy()
    prev["key"],prev["vintage"] = "ISM lag","first"
    prev["use"],prev["status"] = "prior surprise","out"
    prev["ism_equivalent"] = prev.actual
    prev["delta"] = prev.actual-prev.previous
    prev = prev.rename(columns={"release_utc":"utc","surprise":"news","month":"period"})
    pending = read("live_targets").rename(columns={"release_utc":"utc","month":"period"})
    pending["key"],pending["vintage"] = "ISM","target"
    pending["use"],pending["status"] = "implied change","due"
    pending["poll_change"] = pending.consensus-pending.previous
    today = read("context_today").rename(columns={"last":"previous","error":"news","vs_previous":"delta"})
    today["use"] = np.where(today.eligible,"context only","old context")
    today["vintage"],today["status"] = "first","out"
    today["period"] = "latest release"
    later = read("context_due").query("disposition=='scheduled'").copy()
    later = later.rename(columns={"prior":"previous"})
    rows = []
    for t in ("M","S"):
        add = later.copy()
        add["target"],add["vintage"] = t,"first"
        add["status"] = "due"
        add["use"] = np.where(add["before_"+t],"context only","not before target")
        add["source"] = "TV "+add.id.astype(str)
        rows.append(add)
    fields = ["target","vintage","key","use","period","status","utc","source","actual","consensus",
              "vendor_reference","news","previous","delta","poll_change","ism_equivalent"]
    all_inputs = pd.concat([df.reindex(columns=fields) for df in [d,prev,pending,today,*rows]],ignore_index=True)
    all_inputs["sgt"] = pd.to_datetime(all_inputs.utc,utc=True).dt.tz_convert("Asia/Singapore")
    write(all_inputs.sort_values(["sgt","target","key","vintage"]),"current")


def calls_and_outcomes():
    p = read("predictions")
    p = p[(p.year<=2026)&(p.stage=="final")&(p.model=="ridge")&(p.vintage=="first")].copy()
    assert len(p)==408
    e = read("market_events")
    # Orientation is fixed before the target is known. Outcome flags are separate.
    p = p.set_index(KEY)
    ledger = []
    for gate,j in [("surprise",""),("forecast","own_")]:
        s = p[j+"side"]
        h = p[s.ne(0)][["year","release_utc","anchor_utc","actual","consensus","surprise","sd",
                         "forecast","n_out","poll_n"]].copy()
        h["gate"] = gate
        h["threshold"],h["side"],h["probability"] = p[j+"threshold"],s,p[j+"p_side"]
        h["gain"] = h.surprise.abs()-(h.surprise-h.forecast).abs()
        h["result"] = np.select([h.surprise*s.loc[h.index]>0,h.surprise==0],["right","exact"],"wrong")
        h["tail"] = h.surprise.abs()>=h.sd
        for asset,direction in SIGNS.items():
            raw = e[e.asset==asset].set_index(KEY).reindex(h.index)
            for col in ("regional","m30","m60","close"):
                h[asset+"_"+col] = direction*h.side*raw[col]
        ledger.append(h.reset_index())
    out = pd.concat(ledger,ignore_index=True)
    write(out,"ridge_dates")
    return out


def blocks(ledger):
    """Resample all release years including zero-call years. Descriptive, no screening."""
    result = []
    for (gate,t),group in ledger.groupby(["gate","target"]):
        ref = read("market_payoff"+("_forecast" if gate=="forecast" else ""))
        ref = ref.query("model=='ridge' & vintage=='first' & group=='lean' & target==@t")
        years = pd.Series(range(2010,2027))
        for period,mask in slices(years).items():
            yrs = years[mask].to_numpy()
            g = group[group.year.isin(yrs)]
            rng = np.random.default_rng(2461226)
            ix = rng.integers(len(yrs),size=(10000,len(yrs)))
            for asset in SIGNS:
                for horizon in ("regional","m30","m60","close"):
                    raw = g[asset+"_"+horizon]
                    val = raw.dropna()
                    if period=="all":
                        r = ref[(ref.asset==asset)&(ref.horizon==horizon)].iloc[0]
                        assert len(val)==r.n
                        np.testing.assert_allclose([val.mean(),val.median()],
                            [r.aligned_mean_bp,r.aligned_median_bp],atol=1e-7,equal_nan=True)
                    a = raw.groupby(g.year).agg(["sum","count"]).reindex(yrs,fill_value=0)
                    draws = a.to_numpy()[ix].sum(axis=1)
                    ok = draws[:,1]>0
                    distinct = int((a["count"]>0).sum())
                    # Avoid manufacturing precision from only one or two observed years.
                    lo,hi = (np.percentile(draws[ok,0]/draws[ok,1],[5,95])
                             if distinct>=3 else (np.nan,np.nan))
                    result.append(dict(gate=gate,target=t,period=period,asset=asset,horizon=horizon,
                         n=len(val),positive=(val>0).sum(),zero=(val==0).sum(),years_seen=distinct,
                         aligned_mean_bp=val.mean(),aligned_median_bp=val.median(),
                         p05_mean_bp=lo,p95_mean_bp=hi,nonempty_draws=int(ok.sum())))
    write(pd.DataFrame(result),"market_uncertainty")


def by_size():
    """Post-freeze breadth breakdown of the existing unanimity screens only."""
    from chance import shuffle, tail, bh, N
    pred = read("predictions")
    rows = []
    for (t,stage),g in pred.query("vintage=='first' & model=='ridge' & year<=2026").groupby(["target","stage"]):
        g = g.sort_values("month")
        year = g.year.to_numpy()
        y = g.surprise.to_numpy()
        yy = shuffle(year,y)
        for k in ("equiv","poll","move"):
            n = g[k+"_n"].to_numpy()
            for label,direction in (("up",1),("down",-1)):
                v = g[k+"_"+label].to_numpy()
                for size in range(2,6 if t=="M" else 5):
                    hit = (n==size)&(v==size)
                    for period,mask in slices(g.year).items():
                        ok = hit & mask.to_numpy()
                        actual = y[ok]
                        hits = int((direction*actual>0).sum())
                        count = len(actual)
                        dist = (direction*yy[:,ok]>0).sum(axis=1)
                        rows.append(dict(target=t,stage=stage,vintage="first",test=k,side=direction,
                                         size=size,period=period,n=count,hits=hits,draws=N,
                                         average=actual.mean() if count else np.nan,
                                         median=np.median(actual) if count else np.nan,
                                         null_hits=dist.mean(),p=tail(dist,hits)))
    summary = pd.DataFrame(rows)
    summary["q_diagnostic"] = bh(summary.p)
    write(summary,"combination_breadth")


def examples():
    """Algebraic illustrations of joint moves. No example is a fitted estimate."""
    from live import calculate, forecast_gate, load_state
    raw = pd.read_csv(ROOT/"inputs.csv").set_index(["target","key"])
    state = load_state()
    bands = read("own_live_bands")
    cases = [("reference",6.5,5.,55.9,55.),("softer",0.,0.,53.,54.),
             ("broad downside",-10.,-5.,49.,53.),("broad upside",20.,15.,64.,59.)]
    rows = []
    for case,dal,s_dal,chi,m in cases:
        x = raw.copy()
        for key,val in [(("M","DAL"),dal),(("S","DAL"),s_dal),(("both","chicago"),chi)]:
            x.at[key,"actual"] = val
        for t in ("M","S"):
            if t=="S":
                x.at[("M","ISM"),"actual"] = m
            a = calculate(x.reset_index(),state,scenario=True)
            for gate,g in [("surprise",a),("forecast",forecast_gate(a,bands))]:
                r = g[(g.vintage=="first")&(g.target==t)&(g.model=="ridge")].iloc[0]
                rows.append(dict(scenario=case,target=t,gate=gate,dallas=dal if t=="M" else s_dal,
                                 chicago=chi,mfg_actual=m if t=="S" else np.nan,poll=r.consensus,
                                 forecast=r.forecast,threshold=r.threshold,side=r.side,
                                 adjusted=r.adjusted,p_up=r.p_up,p_down=r.p_down,p_flat=r.p_flat))
    write(pd.DataFrame(rows),"scenarios")


if __name__=="__main__":
    by_size()
    examples()
    latest()
    blocks(calls_and_outcomes())
