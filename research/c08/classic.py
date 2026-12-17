"""Public classic leads. Rates use percentage-point spreads, never price levels."""
from __future__ import annotations

import argparse
import json
import pandas as pd
import numpy as np
import requests

from snapshots import ROOT, CACHE, END
from vintages import FRED, REL, RAW, VINT

BALTIC = ("https://raw.githubusercontent.com/okankoken/Copper_Prediction_with_Machine_Learning/"
          "6c85e7313e274e3940759e5c66e7f188ed0aba4f/data/raw/shipping/baltic_dry_index_daily.csv")
ISM = ("https://raw.githubusercontent.com/RealMaxPower/bellwether/"
       "e7401282468e66e7e3ba9c5198cc5abcd0c31cf8/data/pmi-subindices-wayback.json")
EIA = "https://www.eia.gov/dnav/pet/hist_xls/WRPUPUS2w.xls"
D = pd.Timedelta(days=1)
CODES = ("PAYEMS PERMIT CCSA SAHMREALTIME BAA10YM BAMLH0A0HYM2 BAMLC0A0CM T10Y2YM "
         "T10Y3MM XTEXVA01KRM667S FRGSHPUSM649NCIS TSIFRGHT AWHMAN NEWORDER").split()


def sources():
    return ({k+".csv": FRED+k for k in CODES} |
            {"BDI.csv": BALTIC, "pmi-subindices-wayback.json": ISM, "WRPUPUS2w.xls": EIA} |
            {str(k)+".txt": REL+str(k) for k in (27, 50, 280)})


def download():
    """Accept the same CSV/TXT export staged via the public indexed text reader."""
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in sources().items():
        p = RAW / name
        if p.is_file():
            continue
        r = requests.get(url, timeout=45)
        r.raise_for_status()
        if url.startswith(FRED) and b"observation_date" not in r.content[:80]:
            raise ValueError(f"Not a FRED CSV: {name}")
        p.write_bytes(r.content)


def fred(code):
    a = pd.read_csv(RAW / f"{code}.csv", parse_dates=["observation_date"])
    a.columns = ["date", "value"]
    assert a.date.is_monotonic_increasing and a.date.is_unique
    return a.dropna().set_index("date").value


def make_series(with_metals=True):
    early = pd.read_csv(RAW / "first.csv", parse_dates=["date", "available"])
    data, links = [], []
    def add(key, label, observations, transform, orientation, target, url, note,
            lag, vintage="lagged", economy="USA", freq="M", dates=None, labels=None):
        x = observations.rename("value").rename_axis("date").reset_index()
        if not x.date.is_unique or not x.date.is_monotonic_increasing:
            raise ValueError(key)
        if dates is None:
            period = x.date + pd.offsets.MonthEnd(0) if freq == "M" else x.date
            x["available"] = period + lag*D
        else:
            x["available"] = x.date.map(dates)
        x["vintage"] = x.date.map(labels) if labels is not None else vintage
        x["eligible"] = x.vintage.isin(["first","observed"]).astype(int)
        x = x.dropna()
        x = x[x.available <= END].copy()
        assert (x.date <= x.available).all() and np.isfinite(x.value).all()
        x["series"], x["economy"], x["freq"] = key, economy, freq
        data.append(x)
        links.append(dict(series=key,economy=economy,name=label,official=target,
                          transform=transform,orientation=orientation,freq=freq,lag=lag,source=url,
                          notes=note,first=x.date.min().date(),last=x.date.max().date(),
                          n=len(x),point_in_time_rows=int(x.eligible.sum())))
    for symbol, key, name, offset in (("PAYEMS","payrolls","Nonfarm payrolls",30),
                                      ("PERMIT","permits","Building permits",60)):
        y = early[early.series == symbol].set_index("date")
        prefix = fred(symbol)
        prefix = prefix[prefix.index < y.index.min()]
        prefix = (prefix.pct_change(12, fill_method=None) * 100).dropna()
        a = pd.concat([prefix,100*(y.value/y.base-1)])
        clock = pd.Series(prefix.index + pd.offsets.MonthEnd(0) + offset*D,index=prefix.index)
        labels = pd.Series(np.where(a.index < y.index.min(),"revised","first"),index=a.index)
        add(key,name+" YoY",a,"level",1,"IP_USA",VINT+symbol,
            "Latest-history prefix. Thereafter first ALFRED release versus the same vintage one year earlier. "
            "Simultaneous releases keep a common clock.",offset,
            dates=pd.concat([clock,y.available]),labels=labels)
    claims = pd.read_csv(CACHE/"alt/weekly_vintage.csv",parse_dates=["date","available"])
    claims = claims[claims.series=="CCSA"].set_index("date")
    c = fred("CCSA")
    c = c[c.index < claims.index.min()]
    levels = pd.concat([c,claims.value])
    labels = pd.Series(np.where(levels.index<claims.index.min(),"revised","first"),index=levels.index)
    add("continuing","Continuing claims",levels,"yoy",-1,"USA_UNRATE",FRED+"CCSA",
        "DOL and ALFRED first prints after revised prefix. No gap repair.",19,freq="W",
        dates=pd.concat([pd.Series(c.index+19*D,index=c.index),claims.available]),labels=labels)
    # Clock matched to the monthly payroll vintage where known. A gap remains missing.
    sahm = fred("SAHMREALTIME")
    clock = early[early.series=="PAYEMS"].set_index("date").available
    old = sahm.index[sahm.index < clock.index.min()]
    add("sahm","Real-time Sahm measure",sahm,"level",-1,"USA_UNRATE",FRED+"SAHMREALTIME",
        "Retrospective real-time reconstruction. No unobserved unemployment report created.",30,
        dates=pd.concat([pd.Series(old+pd.offsets.MonthEnd(0)+30*D,index=old),clock]))
    add("hours","Manufacturing hours",fred("AWHMAN"),"delta",1,"IP_USA",FRED+"AWHMAN",
        "Production and nonsupervisory employees. Revised.",35,"revised")
    add("cap_goods","Core capital goods orders",fred("NEWORDER"),"yoy",1,"IP_USA",FRED+"NEWORDER",
        "Nondefense capital goods excluding aircraft. Revised nominal orders.",60,"revised")
    e = pd.read_excel(RAW/"WRPUPUS2w.xls", sheet_name="Data 1",skiprows=2).iloc[:,:2].dropna()
    fuel = pd.read_csv(CACHE/"alt/eia_weekly.csv",parse_dates=["date","available"]).set_index("date")
    e = e.set_index(e.columns[0]).iloc[:,0]
    e = e[e.index < fuel.index.min()]
    path = pd.concat([e,fuel.petroleum])
    clock = pd.concat([pd.Series(e.index+14*D,index=e.index),fuel.available])
    source = pd.Series(np.where(path.index<fuel.index.min(),"revised","first"),index=path.index)
    add("petroleum","Total petroleum products supplied",path,"yoy",1,
        "IP_USA",EIA,"First weekly EIA readings via WPSR archive. Two-week revised prefix. No gap repair.",
        14,freq="W",dates=clock,labels=source)
    add("kr_exports","Korean monthly exports",fred("XTEXVA01KRM667S"),"yoy",1,"IP_KOR",
        FRED+"XTEXVA01KRM667S","OECD via FRED. SA full month, distinct from the first twenty days.",
        90,"revised","KOR")
    for code, key, label, sign in [("BAA10YM","baa","Baa less Treasury 10Y",-1),
                                   ("T10Y2YM","curve2","Treasury 10Y less 2Y",1),
                                   ("T10Y3MM","curve3m","Treasury 10Y less 3M",1)]:
        add(key,label,fred(code),"level",sign,"IP_USA",FRED+code,
            "Published monthly spread, percentage points. Month-end plus seven days.",7,"observed")
    for code, key, label in [("BAMLH0A0HYM2","hy_oas","US high yield OAS"),
                             ("BAMLC0A0CM","ig_oas","US investment grade OAS")]:
        add(key,label,fred(code),"level",-1,"IP_USA",FRED+code,
            "ICE BofA via FRED. Limited distribution window, lagged daily observations.",7,"observed",freq="D")
    add("freight_tsi","US freight services",fred("TSIFRGHT"),"yoy",1,"IP_USA",FRED+"TSIFRGHT",
        "BTS freight TSI. Revised history.",90,"revised")
    add("cass","Cass freight shipments",fred("FRGSHPUSM649NCIS"),"yoy",1,"IP_USA",FRED+"FRGSHPUSM649NCIS",
        "Nominal shipment counts. Allow two months for index availability.",60,"lagged")
    bdi = pd.read_csv(RAW/"BDI.csv",parse_dates=["date"]).set_index("date").baltic_dry_index
    add("baltic","Baltic Dry",bdi,"yoy",1,"IP_WLD",BALTIC,
        "Public secondary archive of daily closes. No route-mix adjustment.",2,"observed","WLD","D")
    pmi = json.loads((RAW/"pmi-subindices-wayback.json").read_text())
    assert pmi["provenance"] == "wayback-archive"
    q = pd.DataFrame(pmi["observations"])
    q.index = pd.to_datetime(q.date)
    snap = pd.to_datetime(q.sourceUrl.str.extract(r"/web/(\d{8})",expand=False),format="%Y%m%d")
    if snap.isna().any():
        raise ValueError("Unverified archive date")
    avail = pd.concat([snap+1*D,pd.Series(q.index+pd.offsets.MonthEnd(0)+8*D,index=q.index)],axis=1).max(axis=1)
    add("ism_gap","ISM new orders less inventories",q.newOrders-q.inventories,
        "level",1,"IP_USA",ISM,"Primary report extracts only. Later of capture +1 and month-end +8 days. "
        "Sparse dates stay sparse. Synthetic FRED stubs excluded.",8,"first",dates=avail)
    if with_metals:
        panel = pd.read_csv(CACHE/"markets.csv",index_col="date",parse_dates=True)
        both = panel[["COPPER","GOLD"]].dropna()
        ratio = both.COPPER/both.GOLD
        add("copper_gold","Copper / gold",ratio,"yoy",1,"IP_WLD",
            "https://github.com/mayank201181/Claudemacrotrades/tree/analogs-data/assets",
            "Co-observed closes. Relative change cancels independent rebasing. See market sources.",2,"observed","WLD","D")
    return pd.concat(data,ignore_index=True),pd.DataFrame(links)


def build(partial=False):
    x, m = make_series(not partial)
    print(m[["series","first","last","n","point_in_time_rows"]].to_string(index=False))
    if not partial:
        m.to_csv(ROOT/"classic_map.csv",index=False)
        x.to_csv(CACHE/"classic.csv",index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step",choices=["fetch","partial","build"])
    a = parser.parse_args()
    if a.step=="fetch":
        download()
    else:
        build(a.step=="partial")
