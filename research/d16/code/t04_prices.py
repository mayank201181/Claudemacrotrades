"""Release clocks. Keep the yield, note future, dollar index and DX future distinct."""
from zipfile import ZipFile
from io import BytesIO
import json
import numpy as np
import pandas as pd
import pandas_market_calendars as mc

import common as c
from t04_roster import D, D15, C58, NY, OUT, RAW, pin, roster

CUT = c.END
CODES = {"US2":"042601", "USDJPY":"097741", "DXY":"098662", "ES":"13874A", "Gold":None,
         "TU":"042601", "DX":"098662", "SPCFD":"13874A"}
UNITS = {"US2":"yield bp","USDJPY":"price bp","Gold":"price bp","DXY":"points",
         "ES":"points","TU":"1/128","DX":"points","SPCFD":"points"}
CLOSE = {"US2":"Treasury par mark","USDJPY":"17:00","Gold":"13:30","DXY":"17:00",
         "ES":"16:00","TU":"15:00","DX":"15:00","SPCFD":"16:00"}
SYMS = {"Gold":"GC","TU":"ZT","DXY":"DX-Y.NYB","ES":"ES"}
FIELDS = ["m30","m60","close","next","daily0","daily1","overnight"]
NYC = pd.Timedelta(hours=8,minutes=30)


def yahoo(sym,interval):
    q = json.loads((RAW/f"{sym}{interval}.json").read_text())["chart"]["result"][0]
    ts = pd.to_datetime(q["timestamp"],unit="s",utc=True).tz_convert(NY).tz_localize(None)
    df = pd.DataFrame(q["indicators"]["quote"][0],index=ts)
    if interval=="1d":
        x = df.close[(ts.hour<17) & (ts.weekday<5)]
        x.index = x.index.normalize()
    else:
        ok = (ts.minute%5==0) & (ts.second==0) & df.close.between(df.low,df.high)
        x = df.close[ok]
        x.index += pd.Timedelta(minutes=5)
    assert x.index.is_unique
    return x.sort_index().loc[:CUT+pd.Timedelta(hours=17)]


def minute_fx(event_days):
    values=[]
    months=set(event_days.strftime("%Y-%m"))
    with ZipFile(RAW/"USDJPY.zip") as arc:
        for name in arc.namelist():
            if "/1/" not in name or not name.endswith(".parquet") or name.split("_")[-3][:7] not in months:
                continue
            d=pd.read_parquet(BytesIO(arc.read(name)))
            ok=(d.volume>0)&d.close.between(d.low,d.high)
            i=pd.to_datetime(d.time[ok],unit="s",utc=True).dt.tz_convert(NY).dt.tz_localize(None)
            x=pd.Series(d.close[ok].values,index=i+pd.Timedelta(minutes=1))
            values.append(x.between_time("08:30","09:30"))
    return pd.concat(values).sort_index()


def metal():
    d=pd.read_parquet(RAW/"gold.parquet")
    x=d.close[(d.tick_volume>0)&d.close.between(d.low,d.high)]
    t=x.index.tz_convert(NY).tz_localize(None)
    # Three terminal Fridays finish one local hour too late. The 2017 weekday
    # maintenance gap also ends 19:00 instead of 18:00. 2 Feb restarts at 07:59.
    friday=t[t.dayofweek==4]
    ends=friday.to_series().groupby(friday.normalize()).last()
    assert ends[ends.dt.hour==17].index.strftime("%F").tolist()==["2017-04-28","2017-05-05","2018-02-02"]
    shift=(t<"2017-05-06") | (t.normalize()==pd.Timestamp("2018-02-02"))
    x.index=t-pd.to_timedelta(shift.astype(int),unit="h")+pd.Timedelta(minutes=1)
    return x.between_time("08:30","13:30")


def five(asset):
    file=RAW/(asset+".csv")
    d=pd.read_csv(file)
    d=d[d.Date.str[-4:]>="2007"]
    ok=(d.Volume.gt(0)|d.High.gt(d.Low))&d.Close.between(d.Low,d.High)
    t=pd.to_datetime(d.Date+" "+d.Time,format="%m/%d/%Y %H:%M")
    if asset=="TU":
        t=t+pd.Timedelta(hours=1)
    return pd.Series(d.Close[ok].values,index=t[ok]).sort_index()


def mark(x, day, step, asset, grid):
    """Endpoints on ending clocks, with no missing intermediate five-minute bars."""
    row=pd.DataFrame(index=day)
    x=x[~x.index.duplicated(keep=False)]
    t=day+NYC
    start=x.reindex(t).to_numpy()
    end_stamp=day+pd.Timedelta(CLOSE[asset]+":00")
    k=grid.searchsorted(day,side="right")
    nd=grid[k]
    assert (nd.year==day.year).all()
    for key,end in [("m30",t+pd.Timedelta(minutes=30)),("m60",t+pd.Timedelta(minutes=60)),
                    ("close",end_stamp),("next",nd+pd.Timedelta(CLOSE[asset]+":00"))]:
        last=x.reindex(end).to_numpy()
        if asset in ["USDJPY","Gold"]:
            delta=(last/start-1)*1e4
        else:
            delta=(last-start)*(128 if asset=="TU" else 1)
        if key.startswith("m"):
            n=int(key[1:])//step
            counts=x.index.searchsorted(end,side="right")-x.index.searchsorted(t,side="right")
            delta[counts < (n if step==5 else np.ceil(n*.75))]=np.nan
        if key=="next":
            delta[row.close.isna()]=np.nan
        row[key]=delta
    return row


def daily_series():
    nyse=mc.get_calendar("NYSE").valid_days("2006-01-01",CUT).tz_localize(None)
    s={"US2":c.y2().loc["2005":], "USDJPY":c.usdjpy()}
    for a,ticker in SYMS.items():
        quotes=yahoo(ticker,"1d")
        series=quotes.reindex(nyse)
        # Keep the full US session grid. Early futures holiday marks stay outside this daily proxy.
        s[a]=series
    s["DX"]=s["DXY"]
    s["SPCFD"]=s["ES"]
    return s


def year_legs(series, ev, name):
    out=[]
    for date,j in zip(ev,series.index.searchsorted(ev)-1):
        for n in (5,21):
            if j<n or series.index[j-n].year==series.index[j].year:
                continue
            b=series.index.searchsorted(pd.Timestamp(series.index[j].year,1,1))-1
            def move(i,k):
                q=series.iloc[i:k+1]
                if q.isna().any():
                    return np.nan
                return 100*(q.iloc[-1]-q.iloc[0] if name=="US2" else q.iloc[-1]/q.iloc[0]-1)
            out.append([name,date,n,series.index[j-n],series.index[b],series.index[j],b-j+n,j-b,
                        move(j-n,b),move(b,j),"bp" if name=="US2" else "%"])
    return out


def produce():
    e=roster()
    s=daily_series()
    prev=pin(D15,"research/d15/t01_paths.csv",parse_dates=["date","d1"])
    win=pin(C58,"research/c58/tables/windows.csv.gz",compression="gzip")
    win.index=pd.to_datetime(win.time_utc,utc=True).dt.tz_localize(None).dt.normalize()
    win=win[pd.to_datetime(win.time_utc,utc=True).dt.strftime("%FT%H:%MZ").isin(e.release_utc)]
    nav,panels,year,audit=[],[],[],[]
    for a,price in s.items():
        print("measuring",a,flush=True)
        st=c.state(price,CODES[a],yield_asset=(a=="US2"),early=a in ["Gold","DX","TU"])
        pos=st.index.searchsorted(e.index)-1
        q=e.join(st.iloc[pos].set_axis(e.index))
        q["pre"]=st.index[pos]
        assert (q.pre<e.index).all()
        q["asset"]=a
        q["unit"]=UNITS[a]
        nav.append(dict(asset=a,date=CUT,**st.loc[CUT].to_dict()))
        year.extend(year_legs(price,e.index,a))
        for d in c.AUDIT:
            status="closed" if d.weekday()>4 or d.day==25 else "observed" if pd.notna(price.get(d)) else "unknown"
            audit.append([a,d,price.get(d),status,price.last_valid_index(),CODES[a]])
        # Daily windows are always independent columns, never mixed into tick results.
        # DXY, ES, GC and ZT use a US full-session grid, matching the trend inputs.
        daily=price
        diff=lambda x,y: (x/y-1)*1e4 if a in ["USDJPY","Gold"] else (x-y)*{"US2":100,"TU":128}.get(a,1)
        q["daily0"]=diff(daily,daily.shift()).round(7)
        q["daily1"]=diff(daily.shift(-1),daily.shift()).where(daily.notna()).round(7)
        q["overnight"]=diff(daily.shift(-1),daily).round(7)
        q["daily_next_date"]=daily.index.to_series().shift(-1)
        q["clock_source"]=""
        q["m30_source"]=""
        q["intraday_next_date"]=pd.NaT
        for k in FIELDS[:4]:
            q[k]=np.nan
        if a in ["USDJPY","Gold","TU"]:
            z=prev[prev.asset==a].set_index("date").reindex(q.index)
            assert (z.release_utc==q.release_utc).all()
            if a=="USDJPY":
                tape=minute_fx(q.index)
            elif a=="Gold":
                tape=metal()
            else:
                tape=five(a)
            m=mark(tape,q.index,5 if a=="TU" else 1,a,daily.index)
            q["m30"]=m.m30
            q.loc[m.m30.notna(),"m30_source"]={"USDJPY":"OANDA M1","TU":"TU M5","Gold":"XAU sherwynjoel M1"}[a]
            if a!="USDJPY":
                tail=mark(yahoo(SYMS[a],"5m"),q.index,5,a,daily.index)
                q.loc[q.m30.isna()&tail.m30.notna(),"m30_source"]="Yahoo M5"
                q["m30"]=q.m30.combine_first(tail.m30)
            if a in ["USDJPY","Gold"]:
                q[["m60","close","next"]]=z[["h1","total0","total1"]].values
                q["clock_source"]=z.tape
                q["intraday_next_date"]=z.d1
                both=(m.m60.notna() & q.m60.notna())
                error=(m.m60-q.m60).abs()[both]
                print(a,"hour check",len(error),error.describe().to_dict(),flush=True)
                if a=="USDJPY":
                    assert len(error)>230 and error.max()<.00001
                else:
                    assert len(error)>90 and error.median()<1.5 and error.max()<10
                    pd.DataFrame({"gold_old_m60_bp":q.m60,"gold_new_m60_bp":m.m60,
                                  "difference_abs_bp":error}).to_csv(OUT/"t04_gold_clock.csv",float_format="%.7g")
                    # Use one spot feed for the overlapping windows where available.
                    use=m.m60.notna() & m.close.notna() & m.next.notna()
                    q.loc[use,["m60","close","next"]]=m.loc[use,["m60","close","next"]]
                    q.loc[use,"clock_source"]="XAU sherwynjoel M1"
                    q.loc[use,"intraday_next_date"]=q.loc[use,"daily_next_date"]
            else:
                q[["m60","close","next"]]=m[["m60","close","next"]].combine_first(tail[["m60","close","next"]])
                # Five-minute recording precision rounds to half a 1/128 tick.
                for field in FIELDS[:4]:
                    assert ((q[field]*2).round()-q[field]*2).abs().max()<.001
                    q[field]=(q[field]*2).round()/2
                q["clock_source"]=np.where(m.m60.notna(),"TU M5","Yahoo M5")
                q["intraday_next_date"]=q.daily_next_date
        if a in ["DX","DXY","ES","SPCFD"]:
            if a=="DX":
                m=mark(five("DX"),q.index,5,"DX",daily.index)
                q[FIELDS[:4]]=m
                q["m30_source"]=q["clock_source"]="DX M5"
                q["intraday_next_date"]=q.daily_next_date
                # DX has no daily substitution from the cash index.
                q[["daily0","daily1","overnight"]]=np.nan
            else:
                z=win[win.asset==a].reindex(q.index)
                q[FIELDS[:4]]=z[FIELDS[:4]]
                q["m30_source"]=z.m30_src
                q["clock_source"]=z.m60_src
                q["intraday_next_date"]=q.index+pd.offsets.BDay()
                q["next"]=q.next.where(q.close.notna())
                if a=="SPCFD":
                    q[["daily0","daily1","overnight"]]=np.nan
        q.loc[q.next.isna(),"intraday_next_date"]=pd.NaT
        if a in ["DX","SPCFD"]:
            q["daily_next_date"]=pd.NaT
        q.loc[q[FIELDS[1:4]].isna().all(axis=1),"clock_source"]=""
        q.loc[q.m30.isna(),"m30_source"]=""
        assert (q.intraday_next_date.dropna().dt.year==q.intraday_next_date.dropna().index.year).all()
        assert (q.daily_next_date.dropna().dt.year==q.daily_next_date.dropna().index.year).all()
        panels.append(q)
    pd.DataFrame(audit,columns=["asset_state","date","mark","status","last","tff_code"]).to_csv(OUT/"t04_audit.csv",index=False)
    pd.DataFrame(nav).to_csv(OUT/"t04_targets.csv",index=False,float_format="%.7g")
    pd.DataFrame(year,columns=["asset","release","pre_sessions","start","dec31_or_final","pre","first_sessions",
                               "second_sessions","first","second","unit"]).to_csv(OUT/"t04_year_turn.csv",index=False,float_format="%.7g")
    full=pd.concat(panels).reset_index()
    assert not full.duplicated(["asset","date"]).any()
    full.to_csv(OUT/"t04_paths.csv",index=False,float_format="%.8g")
    print(full.groupby("asset")[FIELDS].count().to_string())
    return full


if __name__=="__main__":
    produce()
