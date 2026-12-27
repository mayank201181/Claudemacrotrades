"""One-year-old monthly changes for descriptive denominator attribution only."""
import csv
import re

import pandas as pd

from design import C,I,save,ASOF
from calendars import MONTHS,SOURCES,number
from cascade import read


def build():
    e=read("events",I)
    rows=[]
    india=[]
    for v in read("indicators",I).itertuples():
        if v.series in ("esm","dem","frm"):
            rows.append((v.series[:2],v.period,v.time_utc,v.actual,"flash m/m",v.origin,"first archive"))
    keys={("KRW","CPI (MoM)"):"kr",("IDR","Inflation (MoM)"):"id",("PHP","CPI (MoM)"):"ph"}
    for file in sorted(SOURCES.index[SOURCES.index.str.startswith("xau/")]):
        with (C/file).open(encoding="utf-8-sig") as f:
            for v in csv.DictReader(f):
                title=" ".join(v["Event"].split())
                label=re.sub(r" \([A-Z][a-z][a-z]\)$","",title)
                key=keys.get((v["Cur."],label))
                india_cpi=v["Cur."]=="INR" and label=="CPI (YoY)"
                if (key is None and not india_cpi) or not v["Actual"] or not re.fullmatch(r"\d\d:\d\d",v["Time"]):continue
                t=pd.Timestamp(v["Date"]+" "+v["Time"],tz="Asia/Singapore").tz_convert("UTC")
                if india_cpi:
                    if v["Forecast"] and t<=ASOF and t.day!=1:
                        period=str(pd.Period(t.strftime("%Y-%m"),"M")-1)
                        india.append((period,t,number(v["Forecast"]),file,title))
                    continue
                paired=e[(e.release==key)&(e.time_utc==t)]
                if len(paired)!=1 or t>ASOF:continue
                period=paired.period.iloc[0]
                tag=title[-4:-1]
                if tag in MONTHS and MONTHS[tag]!=int(period[-2:]):continue
                rows.append((key,period,t,number(v["Actual"]),label,file,"first archive"))
    for v in csv.DictReader((C/"tv.csv").open()):
        if v["country"]!="IN" or v["title"]!="Inflation Rate YoY" or not v["forecast"]:continue
        t=pd.Timestamp(v["date"])
        if t<=ASOF:
            india.append((str(pd.Period(t.strftime("%Y-%m"),"M")-1),t,number(v["forecast"]),"tv.csv",v["title"]))
    # India is specified only in the source-search instruction, not as a C45 release.
    india=pd.DataFrame(india,columns=["period","time_utc","consensus","file","label"])
    save(india.sort_values("time_utc"),I/"india_surveys.csv")
    th=pd.read_csv(C/"tpso_cpi.csv",dtype={"code":str})
    th=th[th.code.eq("00000")&th.type.eq("TG")&th.name_en.eq("ALL COMMODITIES")]
    for r in th[th.month>="2007-01"].itertuples():
        match=e[(e.release=="th")&(e.period==r.month)]
        if len(match)!=1:continue
        rows.append(("th",r.month,match.time_utc.iloc[0],r.mom_pct,"TPSO all items m/m",
                     "tpso_cpi.csv","revised, annual release time proxy"))
    g=pd.DataFrame(rows,columns=["release","period","time_utc","mom","label","file","vintage"])
    if g.duplicated(["release","period"]).any():raise ValueError("duplicate monthly print")
    save(g.sort_values(["release","period"]),I/"monthly_bases.csv")


if __name__=="__main__":
    build()
