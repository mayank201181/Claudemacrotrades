"""Part 1. Same-reference-period tail and event-window correlations."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from association import conditional
from extremes import tail_test
from panel import DAY,EXPOSED,LOCAL,lead_frame,macro,read_all,wide
from snapshots import CACHE,END

FAMILIES = ("policy","equity15","equity10","fx","macro")
SLOTS = ("fx","equity","yield")
# Additional named markets touched in A69. Other commodities and longer
# maturities are outside the requested currency, index and 2Y comparisons.
EXTRA = {"CHN":("AUDUSD","HSI"),"JPN":("TOPIX",),"VNM":("USDCNH",)}


@lru_cache(None)
def official():
    result={}
    for batch in [pd.read_csv(CACHE/"official.csv",parse_dates=["date","available"]),macro(),
                  pd.read_csv(CACHE/"china_orders.csv",parse_dates=["date","available"])]:
        for symbol,g in batch.groupby("series"):
            q = g[(g.available<=END)&(g.date.dt.to_period("M")<END.to_period("M"))]
            value = q.set_index(q.date.dt.to_period("M")).value.sort_index()
            assert value.index.is_unique and g.freq.nunique()==1
            if symbol.endswith(("_UNE","_UNRATE")):
                value = -value
            result[symbol]=(g.freq.iloc[0],value)
    return result


@lru_cache(None)
def sources():
    return pd.read_csv(CACHE/"lead_registry.csv",keep_default_na=False)


def lead_path(x):
    """A contemporaneous comparison, with launch bounds and delayed backfills removed."""
    q = x[(x.live.eq(True)) & (x.clock<=x.index+pd.offsets.MonthEnd(0)+125*DAY)]
    return pd.Series(q.value.to_numpy(),index=q.index.to_period("M")).sort_index()


@lru_cache(None)
def market(symbol):
    for src in ("markets","fx","fx_other"):
        if symbol in wide(src):
            price = wide(src)[symbol].dropna()
            break
    else:
        return pd.Series(dtype=float,index=pd.PeriodIndex([],freq="M"))
    x = price.loc[price.index.to_period("M")<END.to_period("M")].copy()
    ix = x.index.to_period("M")
    age = ((ix.to_timestamp()+pd.offsets.MonthEnd(0))-x.index).days
    z = x.groupby(ix).last().where(pd.Series(age,index=ix).groupby(level=0).last()<=7)
    if z.empty:
        return z
    z = z.reindex(pd.period_range(z.index.min(),z.index.max(),freq="M"))
    if symbol.endswith("2Y"):
        return z.diff()*100
    return np.log(z.where(z>0)).diff()


def targets(series,eco):
    spec = sources()[sources().series==series]
    if eco==spec.economy.iloc[0]:
        for target in sorted(set(spec.official)):
            if target and target!=series:
                freq,y = official().get(target,("M",pd.Series(dtype=float,index=pd.PeriodIndex([],freq="M"))))
                yield "official",target,freq,y
    local = LOCAL[eco]
    if eco!="WLD":
        for slot,symbol in zip(SLOTS,local):
            yield slot,symbol or "unavailable","M",market(symbol)
    if spec.origin.iloc[0]=="alt":
        for symbol in EXTRA.get(eco,()):
            if symbol not in local:
                yield "touch",symbol,"M",market(symbol)


@lru_cache(512)
def windows(eco,exclude):
    z = read_all()
    z = z[(z.economy==eco)&(z.instrument!=exclude)]
    a = {}
    for name in FAMILIES:
        ix = z.date[z.family==name].dt.to_period("M")
        m = np.unique(ix.astype("int64").to_numpy())
        for h in (3,6):
            months = np.unique((m[:,None]+np.arange(-h,h+1)).ravel())
            a[f"{name}_{h}"] = months
    return a


def align(lead,freq,target):
    if freq=="Q":
        period = lead.index.asfreq("Q")
        group = lead.groupby(period)
        lead = group.mean().where(group.count()==3)
        lead.index = lead.index.asfreq("M",how="end")
    return pd.concat([lead.rename("x"),target.rename("y")],axis=1,join="inner").sort_index().dropna()


def cells(series,eco,x):
    path = lead_path(x)
    for kind,sym,freq,y in targets(series,eco):
        row = dict(series=series,economy=eco,kind=kind,target=sym,freq=freq)
        panel = align(path,freq,y)
        block = 2 if freq=="Q" else 6
        q = panel.index.asi8
        a,b = panel.x.to_numpy(),panel.y.to_numpy()
        for tail,mass,sign in [("lo10",.1,-1),("lo20",.2,-1),("hi80",.2,1),("hi90",.1,1)]:
            s,t = sign*a,sign*b
            mask = ((s>np.quantile(s,1-mass)) & (t>np.quantile(t,1-mass))) if len(s) else np.zeros(0,bool)
            d = conditional(s,t,mask,block)
            d = tail_test(s,t,mask,block,mass,d)
            yield dict(**row,window=tail,**d)
        for window,months in windows(eco,series).items():
            d = conditional(a,b,np.isin(q,months),block)
            if not d["reason"]:
                d["p"] = d["p_boot"]
            yield dict(**row,window=window,method="block",**d)


def run():
    from freeze import verify
    verify()
    rows=[]
    for key,z in lead_frame().groupby("series"):
        x=z.set_index("month").sort_index()
        for country in (x.economy.iloc[0],*EXPOSED.get(key,())):
            rows.extend(cells(key,country,x))
    result = pd.DataFrame(rows)
    assert not result.duplicated(["series","economy","kind","target","window"]).any()
    result.to_csv(CACHE/"tail_corr.csv",index=False)
    print("Tail rows",len(result))


if __name__=="__main__":
    run()
