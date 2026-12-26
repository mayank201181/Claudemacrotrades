"""Dated quote lineage and an independent remeasurement of the 63 main D turns."""
from pathlib import Path
from hashlib import sha256

import numpy as np
import pandas as pd

from acquire import CACHE, TABLES, END, G10, NY_FX, INV, ASIA, NY, TASK, DIGEST, ROOT
from feeds import DAY, calendar, rates, table, yahoo, daily, latest, brent, h10
from design import FLAGS, RULES
from panel import drivers


def source_audit():
    assert sha256((ROOT.parents[1]/TASK).read_bytes()).hexdigest()==DIGEST
    receipts = pd.read_csv(TABLES/"sources.csv")
    for row in receipts.itertuples():
        if row.status==200:
            b = (CACHE/row.file).read_bytes()
            assert len(b)==row.bytes and sha256(b).hexdigest()==row.sha256,row.file
    cov = pd.read_csv(TABLES/"coverage.csv").set_index("series")
    d = drivers()
    current = pd.read_csv(TABLES/"snapshot.csv").iloc[0]
    c = rates()
    rows = []
    def add(k,date,price,filenames,clock,detail):
        age = (END-date).days
        urls = receipts.set_index("file").url
        level = float(price)
        if k in current and k not in ("SPXabove","DXYabove"):
            assert np.isclose(current[k],level,rtol=1e-7), (k,level,current[k])
        else:
            assert np.isclose(cov.at[k,"latest"],level,rtol=1e-7),k
        rows.append(dict(input=k,as_of=END.date(),used_date=date.date(),age_days=age,level=level,
                         status=("stale by 1 day" if age==1 else f"stale by {age} days") if age else "dated 24 Dec",
                         clock=clock,role=detail,receipts=" + ".join(filenames),
                         source=urls[filenames[-1]]))
    for p in NY_FX+["USDTWD","DXY"]:
        a,stamp = latest(p)
        assert a.index[-1]==END
        intraday = yahoo(p+"_minute").close.dropna()
        assert intraday.index[-1]<END+pd.Timedelta(hours=17)
        assert a.iat[-1]==intraday.iat[-1]
        add(p,END,a.iat[-1],[p+"_hour.json",p+"_minute.json"],stamp,
            "index early close" if p=="DXY" else "last available minute ending by 17:00 NY")
    ref = pd.read_csv(CACHE/"t06_ECB.csv",usecols=["CURRENCY","TIME_PERIOD","OBS_VALUE"])
    fx = ref[ref.TIME_PERIOD=="2026-12-24"].set_index("CURRENCY").OBS_VALUE
    for k in ["USDINR","USDKRW","USDMYR","USDIDR"]:
        add(k,END,fx[k[3:]]/fx.USD,["t06_ECB.csv"],"ECB daily reference","same-time cross")
    for k,file in [("SPX","SPX.json"),("Gold","Gold.json"),("VIX","VIX.json"),("MOVE","MOVE.json")]:
        s = daily(k).close.dropna()
        assert s.index[-1]==END
        add(k,END,s.iat[-1],[file],"reported exchange date","index" if k!="Gold" else "nearby COMEX")
    add("Brent",END,brent().at[END],["Brent.json","Feb_hour.json"],"13:00 NY hour","Feb 2027")
    for k,files in [("US2",["h15.zip","tsy2026.csv"]),("US10",["h15.zip","tsy2026.csv"]),
                    ("UK2",["ukglc.zip","uknew.zip"]),("EU2",["eu2.csv"]),("JP2",["jgb.csv","jgbcur.csv"])]:
        lag = int(k[:2]!="US")
        s = c[k].dropna().loc[:END-lag*DAY]
        assert len(s) and (END-s.index[-1]).days<=6+lag
        add(k,s.index[-1],s.iat[-1],files,"local daily, one day lag" if lag else "US CMT",
            "proxy for German 2y" if k=="EU2" else "yield in percent")
    audit = table("state_inputs",rows).set_index("input")
    assert np.isclose((audit.loc["US2","level"]-audit.loc[["UK2","JP2","EU2"],"level"].mean())*100,
                      current.front)
    for k in ["SPX","DXY","US10"]:
        if k=="US10":
            s = c[k]
        elif k=="SPX":
            s = daily(k).close
        else:
            s = latest(k)[0].loc["2026-12-16":].combine_first(daily(k).close)
        avg = s.dropna().loc[:END].tail(50).mean()
        actual = pd.read_csv(TABLES/"state.csv").set_index("feature").at[k+"above","cut"]
        assert np.isclose(avg,actual),k
    assert (d[["flat","flatter"]].dropna().values%1==0).all()
    print("Checked dated receipts, tail clocks and rates",flush=True)


def raw_turns():
    # Reconstruct close dates directly in UTC, independent of the saved join.
    prices = {}
    for p in G10:
        rows = [pd.read_parquet(fn,columns=["time","close"]) for fn in sorted(CACHE.glob("OANDA_"+p+"_*.parquet"))]
        a = pd.concat(rows)
        local = pd.to_datetime(a.time,unit="s",utc=True).dt.tz_convert("America/New_York")
        dates = pd.DatetimeIndex([t.date() for t in local])+pd.Timedelta(days=1)
        prices[p] = pd.Series(a.close.values,index=dates)
    px = pd.DataFrame(prices).reindex(calendar())
    mult = np.array([-1 if p in INV else 1 for p in G10])
    t = pd.read_csv(TABLES/"turns.csv",parse_dates=["entry","end"])
    t = t[(t.asset=="D")&(t.entry.dt.year>=2005)]
    assert len(t)==63
    rows = []
    for r in t.itertuples():
        y = r.entry.year
        # Independently determine the expected weekend rolls.
        dec = px.loc[f"{y}-12"]
        jan = px.loc[f"{y+1}-01"]
        if r.window=="W1":
            expected = dec.loc[:f"{y}-12-24"].index[-1],dec.index[-1]
        if r.window=="W1b":
            expected = dec.loc[f"{y}-12-26":].index[0],dec.index[-1]
        if r.window=="W2":
            expected = dec.index[-1],jan.loc[:f"{y+1}-01-08"].index[-1]
        assert expected==(r.entry,r.end)
        levels = px.loc[:r.entry].tail(21).values
        returns = 100*np.log(levels[1:]/levels[:-1])*mult
        weights = 1/np.std(returns,axis=0,ddof=1)
        weights /= weights.sum()
        cov = np.cov(returns.T)
        risk = np.sqrt(weights@cov@weights*r.h)
        path = (px.loc[r.entry:r.end].values[1:]/levels[-1]-1)@(weights*mult)*100
        assert len(path)==r.h
        hits = [np.sign(x) for x in path if abs(x)>=risk]
        first = hits[0] if hits else 0
        original = [r.pct,r.em,r.scale,r.against_short,r.against_long,r.lo,r.hi]
        check = [path[-1],path[-1]/risk,risk,max(0,*path),-min(0,*path),int(first<0),int(first>0)]
        assert np.allclose(original,check,atol=1e-7,rtol=1e-7),(r,check)
        rows.append(dict(window=r.window,entry=r.entry,end=r.end,max_abs_error=max(abs(np.subtract(original,check))),
                         lower=int(path[-1]<0),first=int(first)))
    table("turn_audit",rows)
    print("Independently reproduced 63 D turns, risk and first side",flush=True)


if __name__=="__main__":
    source_audit()
    raw_turns()
