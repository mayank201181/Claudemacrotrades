"""Public first prints, previous-period clocks and survey sources. UTC throughout."""
import calendar
import csv
import re
from pathlib import Path

import numpy as np
import pandas as pd

from design import ROOT, T, CUTOFF, NY, RULES

C = ROOT / ".cache"
U = C / "us_surveys"
STAGE = '7347b50e9ea982b251341c058608c93cbc1b2d0a'
BASE = 'c662d83d9041e178af0f8ae5adc6648f755cfc6a'
FF = {"headline_m":"CPI m/m","headline_y":"CPI y/y","core_m":"Core CPI m/m","core_y":"Core CPI y/y",
      "pce_m":"Core PCE Price Index m/m","gdp":"Advance GDP q/q","ppi":"Core PPI m/m",
      "ism_m":"ISM Manufacturing Prices","import":"Import Prices m/m","phl":"Philly Fed Manufacturing Index",
      "ny":"Empire State Manufacturing Index","nfib":"NFIB Small Business Index","ism_s_clock":"ISM Services PMI"}
TV = {"headline_m":"Inflation Rate MoM","headline_y":"Inflation Rate YoY","core_m":"Core Inflation Rate MoM",
      "core_y":"Core Inflation Rate YoY","pce_m":"Core PCE Price Index MoM","pce_y":"Core PCE Price Index YoY",
      "gdp":"GDP Growth Rate QoQ Adv","ppi":"Core PPI MoM","ism_m":"ISM Manufacturing Prices",
      "import":"Import Prices MoM","phl":"Philadelphia Fed Manufacturing Index","ny":"NY Empire State Manufacturing Index",
      "phl_paid":"Philly Fed Prices Paid","ism_s":"ISM Services Prices","nfib":"NFIB Business Optimism Index"}
INV = {"headline_m":"CPI (MoM)","headline_y":"CPI (YoY)","core_m":"Core CPI (MoM)","core_y":"Core CPI (YoY)",
       "pce_m":"Core PCE Price Index (MoM)","pce_y":"Core PCE Price Index (YoY)","gdp":"GDP (QoQ)",
       "ppi":"Core PPI (MoM)","ism_m":"ISM Manufacturing Prices","import":"Import Price Index (MoM)",
       "phl_paid":"Philly Fed Prices Paid","ism_s":"ISM Non-Manufacturing Prices"}
DATES = {"headline_m":"2027-01-13","headline_y":"2027-01-13","core_m":"2027-01-13","core_y":"2027-01-13",
         "pce_m":"2027-01-28","pce_y":"2027-01-28","gdp":"2027-01-28"}
CLOCKS = {"headline_m":"cpi_mom","headline_y":"cpi_yoy","core_m":"core_cpi_mom","core_y":"core_cpi_yoy",
          "gdp":"real_gdp_qoq","pce_m":"household_consumption","pce_y":"household_consumption"}
PCE_DELAY = {"2019-03-01":"2018-12","2019-03-29":"2019-01","2019-04-29":"2019-03",
             "2025-12-05":"2025-09","2026-01-22":"2025-11","2026-02-20":"2025-12",
             "2026-03-13":"2026-01","2026-04-09":"2026-02"}
DELAY = {"ppi":{"2025-11-25":"2025-09","2026-01-14":"2025-11"},
         "import":{"2025-12-03":"2025-09","2026-01-15":"2025-11","2026-02-10":"2025-12","2026-03-05":"2026-01"}}
MONTH = {n:i for i,n in enumerate(calendar.month_abbr) if n}
ASOF = pd.Timestamp(CUTOFF)


def save(df, name):
    df.to_csv(T/(name+".csv"),index=False,float_format="%.12g",lineterminator="\n")


def num(x):
    return float(x.rstrip("%").replace(",","")) if x and x.strip() not in ("-","N/A") else np.nan


def period(k,t):
    day = str(t.date())
    m = pd.Period(day,freq="M")
    if k=="gdp":
        return str((m.asfreq("Q")-1).asfreq("M","end"))
    if k.startswith("pce"):
        return PCE_DELAY.get(day,str(m-1-int(t.day<16)))
    return DELAY.get(k,{}).get(day,str(m-int(k not in ("phl","ny","phl_paid"))))


def calendars():
    rec,issues,other=[],[],[]
    def log(k,source,t,reason):
        issues.append(dict(series=k,source=source,time_utc=t,reason=reason))

    def add(k,src,t,act,poll,label,declared=None):
        if t>ASOF or pd.isna(act):
            return
        if src in ("XAU","Investing") and k.startswith("pce") and t==pd.Timestamp("2021-03-26T13:30:00Z"):
            log(k,src,t,"DST error, use common Personal Income and Outlays m/m FF clock 08:30 ET")
            t-=pd.Timedelta(hours=1)
        local=t.tz_convert(NY)
        if src in ("XAU","Investing") and (local.strftime("%H:%M") not in
            (("08:30","10:00") if k!="ism_s" else ("10:00",))):
            log(k,src,t,"excluded non-release clock or placeholder")
            return
        if k=="gdp" and src in ("Investing","XAU") and str(t.date()) not in gdp_dates:
            return  # later estimates
        p=period(k,t)
        if declared and not (declared==p or declared==p[5:]):
            log(k,src,t,f"excluded {label} whose period {declared} differs from {p}, check simultaneous releases")
            return
        raw=t
        if k in ("headline_m","headline_y","core_m","core_y") and local.strftime("%H:%M")!="08:30":
            t=(local.normalize()+pd.Timedelta(hours=8,minutes=30)).tz_convert("UTC")
            log(k,src,raw,"same release as CPI m/m, use 08:30 ET")
        if k=="ny" and str(t.date())=="2019-10-14":
            t=pd.Timestamp("2019-10-15T12:30:00Z")
            log(k,src,raw,"Empire October holiday, C19 issue-day check 15 Oct")
        if k=="gdp" and str(t.date())=="2020-04-29" and t.minute==32:
            log(k,src,t,"08:30 ET per both dated calendar mirrors, FF stamped 08:32")
            t=t.floor("5min")
        if k=="pce_m" and t.minute==32:
            log(k,src,t,"irregular FF clock retained, do not force five-minute event window")
        if k in ("ppi","import") and str(t.date()) in DELAY[k] or k.startswith("pce") and str(t.date()) in PCE_DELAY:
            log(k,src,t,"explicit reference month "+p+" from shutdown calendar")
        rec.append(dict(release=k,time_utc=t,period=p,actual=act,consensus=poll,source=src,label=label))

    def overlaps(t,event,impact):
        if impact in ("High Impact Expected","Medium Impact Expected","High","Medium") and t<=ASOF:
            other.append((t,event,impact))
    code={v:k for k,v in FF.items()}
    gdp_dates=set()
    with (C/"ff.csv").open() as f:
        for t,ccy,impact,title,a,s,_ in csv.reader(f):
            if ccy!="USD":
                continue
            t=pd.Timestamp(t)
            overlaps(t,title,impact)
            k=code.get(title)
            if title=="Prelim GDP q/q" and str(t.date())=="2025-12-23":
                k="gdp"
                log(k,"FF",t,"first Q3 release after shutdown, not a second estimate")
            if not k:
                continue
            if k=="gdp":
                gdp_dates.add(str(t.date()))
            add(k,"FF",t,num(a),num(s),title)
    tv=pd.read_csv(U/"us_calendar_tradingview_20261226.csv")
    code={v:k for k,v in TV.items()}
    for r in tv[tv.title.isin(code)].itertuples():
        k=code[r.title]
        t=pd.Timestamp(r.date)
        if k=="gdp":
            if r.period is None or not str(r.period).startswith("Q"):
                continue
            decl=f"{r.period[-4:]}-{int(r.period[1])*3:02}"
        else:
            decl=f"{r.period[-4:]}-{MONTH[r.period[:3]]:02}"
        add(k,"TV",t,r.actual,r.forecast,r.title,decl)
    code={v:k for k,v in INV.items()}
    for src,paths in [("XAU",sorted((C/"xau").glob("*.csv"))),("Investing",[C/"invest.csv"])]:
        for path in paths:
            with path.open(encoding="utf-8-sig") as f:
                for r in csv.DictReader(f):
                    if r.get("Currency",r.get("Cur."))!="USD" or not r["Actual"]:
                        continue
                    title=r["Event"].strip()
                    name=re.sub(r"\s+\((?:[A-Z][a-z]{2}|Q[1-4])\)$","",title)
                    k=code.get(name)
                    if not k or not re.fullmatch(r"\d{2}:\d{2}",r["Time"]):
                        continue
                    if src=="XAU":
                        t=pd.Timestamp(r["Date"]+" "+r["Time"],tz="Asia/Singapore").tz_convert("UTC")
                    else:
                        t=pd.Timestamp(r["DateTime"],tz="UTC")+pd.Timedelta(hours=4)
                    m=re.search(r"\(([A-Z][a-z]{2})\)$",title)
                    decl=f"{MONTH[m[1]]:02}" if m and m[1] in MONTH else None
                    add(k,src,t,num(r["Actual"]),num(r["Forecast"]),title,decl)
    x=pd.DataFrame(rec)
    x["priority"]=x.source.map({"FF":0,"TV":1,"XAU":2,"Investing":3})
    x=x.sort_values(["release","period","priority","time_utc"]).drop_duplicates()
    if x.duplicated(["release","period","source"]).any():
        for r in x[x.duplicated(["release","period","source"],keep=False)].itertuples():
            log(r.release,r.source,r.time_utc,"duplicate calendar item, retain first valid record for period")
        x=x.drop_duplicates(["release","period","source"])
    chosen=[]
    for (k,p),g in x.groupby(["release","period"]):
        a=g.iloc[0].copy()
        if pd.isna(a.consensus):
            viable=g[g.consensus.notna() & g.actual.eq(a.actual) & g.time_utc.eq(a.time_utc)]
            if not viable.empty:
                a["consensus"]=viable.iloc[0].consensus
                a["source"]=a.source+" + poll "+viable.iloc[0].source
        chosen.append(a)
    sel=pd.DataFrame(chosen).drop(columns="priority")
    checks=x.merge(sel,on=["period","release"],suffixes=("_alt",""),validate="many_to_one")
    checks=checks[~checks.source.str.startswith("FF") | (checks.source_alt!="FF")]
    checks=checks[checks.source_alt!=checks.source.str.split(" ").str[0]].copy()
    checks["minute_gap"]=(checks.time_utc_alt-checks.time_utc).dt.total_seconds()/60
    checks["actual_gap"]=(checks.actual_alt-checks.actual).round(8)
    checks["survey_gap"]=(checks.consensus_alt-checks.consensus).round(8)
    for r in checks[checks.actual_gap.ne(0)|checks.minute_gap.ne(0)].itertuples():
        log(r.release,r.source_alt,r.time_utc_alt,
            f"{r.period} minus {r.source} actual {r.actual_gap:+g}, time {r.minute_gap:+g} min. Keep source order")
    save(checks.drop(columns=["priority"]),"calendar_checks")
    save(pd.DataFrame(issues),"calendar_exceptions")
    pd.DataFrame(other,columns=["time_utc","event","impact"]).to_csv(C/"other_releases.csv",index=False)
    save(sel,"calendar_selected")
    return sel,tv


def upcoming(tv):
    import io, subprocess
    raw=subprocess.check_output(["git","show",BASE+":countries/calendar.csv"],cwd=ROOT)
    cal=pd.read_csv(io.BytesIO(raw))
    rows=[]
    for k,d in DATES.items():
        s=cal[(cal.country=="United States") & (cal.indicator==CLOCKS[k]) & (cal.release_date==d)]
        assert len(s)==1
        r=s.iloc[0]
        t=pd.Timestamp(d+" "+r.release_time_local,tz=r.tz).tz_convert("UTC")
        z=tv[(tv.title==TV[k]) & (pd.to_datetime(tv.date,utc=True)==t)]
        assert len(z)<=1
        rows.append(dict(release=k,period="2026-12",time_utc=t,sgt=t.tz_convert("Asia/Singapore"),
                         actual=np.nan,consensus=z.forecast.iloc[0] if len(z) else np.nan,
                         source="TV blank" if len(z) else "no matching TV row",evidence=r.evidence,
                         source_url=r.source_url,calendar_snapshot="2026-12-26 ~03:45 UTC"))
    today=pd.DataFrame(rows)
    save(today,"calendar")
    return today


def targets():
    sel,tv=calendars()
    t=sel[sel.release.isin(RULES)].copy()
    live=upcoming(tv)
    target=pd.concat([t,live[t.columns.intersection(live.columns)]],ignore_index=True)
    target=target.sort_values(["release","time_utc"]).reset_index(drop=True)
    assert not target.duplicated(["release","period"]).any()
    assert not target.duplicated(["release","time_utc"]).any()
    save(target,"targets")
    return target,sel


if __name__=="__main__":
    t,s=targets()
    print(s.groupby("release").agg({"actual":"count","consensus":"count","time_utc":["min","max"]}))
