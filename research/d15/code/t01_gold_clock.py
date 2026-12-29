"""Diagnose gold timestamps from unrelated EURUSD minutes and GC daily changes.
No payroll-day return or event sign is used to evaluate a clock.
"""
from io import BytesIO
from zipfile import ZipFile

import numpy as np
import pandas as pd
from t01_inputs import D, WORK
from t01_marks import GOLD_CLOCK, ny, yahoo, extract, at

def spot():
    pieces=[]
    for path in sorted(WORK.glob("20*.zip")):
        with ZipFile(path) as z:
            keys=[k for k in z.namelist() if k.endswith(".csv") and k[-14:-4]>="2007-01-01"]
            for i in range(0,len(keys),200):
                stream=b"\n".join(z.read(k).partition(b"\n")[2] for k in keys[i:i+200])
                x=pd.read_csv(BytesIO(stream),header=None,usecols=[0,3,4,5,6],names=["t","hi","lo","c","v"])
                x=x[x.v.gt(0)&x.c.between(x.lo,x.hi)]
                raw=pd.DatetimeIndex(pd.to_datetime(x.t,unit="ms"))
                for start,end,tz in GOLD_CLOCK:
                    keep=(raw>=start)&(raw<end)
                    if not keep.any():
                        continue
                    ts=ny(raw[keep].tz_localize(tz,ambiguous="NaT",nonexistent="NaT"))+pd.Timedelta(minutes=1)
                    pieces.append(pd.Series(x.c.values[keep],index=ts).between_time("05:00","16:40"))
    x=pd.concat(pieces).sort_index()
    return x[~x.index.duplicated(keep=False)]


def euro():
    pieces=[]
    with ZipFile(WORK/"EURUSD.zip") as z:
        for name in z.namelist():
            if "/1/" not in name or not name.endswith(".parquet"):
                continue
            x=pd.read_parquet(BytesIO(z.read(name)))
            x=x[x.volume.gt(0)&x.low.gt(0)&x.close.between(x.low,x.high)]
            ts=ny(pd.to_datetime(x.time,unit="s",utc=True))+pd.Timedelta(minutes=1)
            pieces.append(pd.Series(x.close.values,index=ts).between_time("08:20","13:30"))
    return pd.concat(pieces).sort_index().loc["2007":"2026-12-28"]


def sensitivity(xau,dates):
    """All available XAU minutes on the frozen roster. Keep outside the primary clock."""
    events=pd.read_csv(D/"t01_events.csv",parse_dates=["date"]).set_index("date")
    x=extract(xau,1).reindex(dates)
    x["c"]=at(xau,"13:30").reindex(dates)
    p=x.p.where(x.whole.eq(True) & x.h.notna())
    h=x.h.where(p.notna())
    legs=pd.DataFrame({"h1":h/p-1,"to_c":x.c/h-1,
                       "c1":x.c.shift(-1)/x.c-1,
                       "c2":(x.c.shift(-2)/x.c-1).where(x.c.shift(-1).notna())})*10000
    a=events[["group"]].join(legs)
    assert len(a)==239
    a["ambiguous"]=a.index.year.isin([2012,2013])
    a.to_csv(D/"t01_gold_sensitivity.csv",float_format="%.6f")
    checks=[]
    for sample,g in [("full",a),("2012-13",a[a.ambiguous]),("outside",a[~a.ambiguous])]:
        for key,v in [*g.groupby("group"),("all",g)]:
            for w in legs.columns:
                ref=g.loc[g.group.eq("ordinary"),w]
                stat=lambda q:[q.count(),int(q.gt(0).sum()),q.median()]
                checks.append([sample,key,w,*stat(v[w]),*stat(ref),*stat(g[w])])
    frame=pd.DataFrame(checks,columns=["sample","surprise","leg"]+
                       [prefix+m for prefix in ["","ordinary_","all_"] for m in ["n","up","median_bp"]])
    frame.to_csv(D/"t01_gold_alternate.csv",index=False,float_format="%.6f")


def stamp_check():
    payrolls=pd.DatetimeIndex(pd.read_csv(D/"t01_events.csv",parse_dates=["date"]).date)
    dates=pd.read_csv(WORK/"Gold_panel.csv",parse_dates=["date"]).set_index("date").loc["2007":].index
    eligible=dates[~dates.isin(payrolls)]
    fx=euro()
    xau=spot()
    sensitivity(xau,dates)
    # Compare exactly matched five-minute moves and absolute changes from one
    # dated GC mark to the next. No deleting intermediate missing closes.
    anchors=fx.index[(fx.index.minute%5==0)&(fx.index.normalize().isin(eligible))]
    anchors=anchors[anchors.indexer_between_time("08:35","13:30")]
    def ret(prices,ends):
        return np.log(prices.reindex(ends).to_numpy()/prices.reindex(ends-pd.Timedelta(minutes=5)).to_numpy())
    base=pd.DataFrame({"eur":ret(fx,anchors)},index=anchors)
    gold=pd.DataFrame({"gc":yahoo("GC","1d").reindex(dates)},index=dates)
    offsets=[-180,-120,-60,-1,0,1,60,120,180]
    for offset in offsets:
        delta=pd.Timedelta(minutes=offset)
        base[offset]=ret(xau,anchors+delta)
        gold[offset]=xau.reindex(dates+pd.Timedelta("13h30m")+delta).to_numpy()
    gold=10000*np.log(gold/gold.shift())
    gold=gold.loc[~gold.index.isin(payrolls)&~gold.index.to_series().shift().isin(payrolls)&
                  gold.index.to_series().dt.year.eq(gold.index.to_series().shift().dt.year)]
    base=base.dropna()
    gold=gold.dropna()
    rows=[]
    for date,g in base.groupby(base.index.to_period("M")):
        c=gold[gold.index.to_period("M")==date]
        for offset in offsets:
            rows.append(dict(month=str(date),offset_min=offset,intervals=len(g),
                            eur_corr=g.eur.corr(g[offset]),n_gc=len(c),
                            gc_abs_bp=(c.gc-c[offset]).abs().median() if len(c) else np.nan))
    check=pd.DataFrame(rows)
    check.to_csv(D/"t01_gold_clock.csv",index=False,float_format="%.6f")
    return check

if __name__=="__main__":
    x=stamp_check()
    print(x.groupby("offset_min").agg(dict(n_gc="sum",intervals="sum",
                                               eur_corr="median",gc_abs_bp="median")).round(3))
