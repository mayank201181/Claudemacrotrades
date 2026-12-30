"""Rebuild the dated first-release and survey panels, retaining conflicting prints."""
import calendar
import csv
import json
import re
from collections import defaultdict

import numpy as np
import pandas as pd

from design import ASOF, C, I, T, LABEL, MONTH, UNITS, ZONE, offset, save

FF = {
    ("EUR","Spanish Flash CPI y/y"):"es", ("EUR","German Prelim CPI m/m"):"dem",
    ("EUR","French Prelim CPI m/m"):"frm", ("EUR","Italian Prelim CPI m/m"):"itm",
    ("EUR","CPI Flash Estimate y/y"):"ea", ("EUR","Core CPI Flash Estimate y/y"):"ec",
    ("CHF","CPI m/m"):"ch", ("CNY","Manufacturing PMI"):"nbs",
    ("CNY","Caixin Flash Manufacturing PMI"):"cnflash",
    ("CNY","RatingDog Manufacturing PMI"):"cn", ("AUD","MI Inflation Gauge m/m"):"mi",
    ("NZD","FPI m/m"):"nz", ("AUD","CPI y/y"):"au",
    ("JPY","Average Cash Earnings y/y"):"jp", ("CAD","Employment Change"):"ca",
    ("USD","Non-Farm Employment Change"):"nfp"
}
STATES = ["Baden Wuerttemberg","Bavaria","Brandenburg","Hesse","Lower Saxony",
          "North Rhine Westphalia","Saxony"]
INV = {
    ("EUR","German CPI (YoY)"):"de", ("EUR","French CPI (YoY)"):"fr",
    ("EUR","Italian CPI (YoY)"):"it", ("EUR","Spanish CPI (YoY)"):"es",
    ("EUR","German CPI (MoM)"):"dem", ("EUR","French CPI (MoM)"):"frm",
    ("EUR","Italian CPI (MoM)"):"itm", ("EUR","Spanish CPI (MoM)"):"esm",
    ("EUR","Belgium CPI (YoY)"):"be", ("EUR","Selling Price Expectations"):"selling",
    ("EUR","CPI (YoY)"):"ea", ("EUR","Core CPI (YoY)"):"ec",
    ("CHF","CPI (MoM)"):"ch", ("AUD","Monthly CPI Indicator (YoY)"):"au",
    ("CNY","Manufacturing PMI"):"nbs", ("CNY","RatingDog Manufacturing PMI (MoM)"):"cn",
    ("CNY","Caixin Manufacturing PMI (MoM)"):"cn",
    ("CNY","Caixin Manufacturing PMI"):"cn", ("JPY","Average Cash Earnings (YoY)"):"jp",
    ("CAD","Employment Change"):"ca", ("KRW","CPI (YoY)"):"kr",
    ("PHP","CPI (YoY)"):"ph", ("IDR","Inflation (YoY)"):"id", ("THB","CPI (YoY)"):"th",
    **{("EUR",s+" CPI (YoY)"):"state_"+s for s in STATES}
}
TV = {
    ("EU","Inflation Rate YoY Flash"):"ea", ("EU","Core Inflation Rate YoY Flash"):"ec",
    ("DE","Inflation Rate YoY Prel"):"de", ("FR","Inflation Rate YoY Prel"):"fr",
    ("DE","Inflation Rate MoM Prel"):"dem", ("FR","Inflation Rate MoM Prel"):"frm",
    ("CN","NBS Manufacturing PMI"):"nbs", ("CN","RatingDog Manufacturing PMI"):"cn",
    ("TH","Inflation Rate YoY"):"th", ("AU","Inflation Rate YoY"):"au",
    ("KR","Inflation Rate YoY"):"kr", ("EU","Selling Price Expectations"):"selling",
    ("JP","Average Cash Earnings YoY"):"jp", ("CA","Employment Change"):"ca",
    **{("DE",s+" CPI YoY"):"state_"+s for s in STATES},
    ("DE","North Rhine Westphalia CPI Yoy"):"state_North Rhine Westphalia"
}
FXS = {
    ("ES","Consumer Price Index (YoY)"):"es", ("ID","Inflation (YoY)"):"id",
    ("TH","Consumer Price Index (YoY)"):"th", ("KR","Consumer Price Index Growth (YoY)"):"kr",
    ("JP","Labor Cash Earnings (YoY)"):"jp", ("BE","Consumer Price Index (YoY)"):"be",
    ("DE","Consumer Price Index (YoY)"):"de", ("CH","Consumer Price Index (MoM)"):"ch",
    ("AU","TD-MI Inflation Gauge (MoM)"):"mi", ("NZ","Food Price Index (MoM)"):"nz",
    ("AU","Consumer Price Index (YoY)"):"au", ("CN","RatingDog Manufacturing PMI"):"cn",
    ("CN","NBS Manufacturing PMI"):"nbs", ("CA","Net Change in Employment"):"ca",
    ("EMU","Core Harmonized Index of Consumer Prices (YoY)"):"ec",
    ("EMU","Harmonized Index of Consumer Prices (YoY)"):"ea",
    ("IT","Consumer Price Index (MoM)"):"itm", ("IT","Consumer Price Index (YoY)"):"it"
}
ND = dict(zip(("ES_CPI","KR_CPI","CN_CAIXIN","ID_CPI","PH_CPI","TH_CPI","CH_CPI",
               "FR_CPI","DE_CPI","AU_CPI","EZ_CPI","JP_WAGES","CN_PMI"),
              ("es","kr","cn","id","ph","th","ch","fr","de","au","ea","jp","nbs")))
MONTHS = {v:i for i,v in enumerate(calendar.month_abbr) if v}
FLASH = ("fr","frm","de","dem","es","esm","it","itm","ea","ec")
SOURCES = pd.read_csv(I/"sources.csv").set_index("file")
ZONES = {**ZONE, "nbs":"Asia/Shanghai", "cnflash":"Asia/Shanghai", "mi":"Australia/Sydney","nz":"Pacific/Auckland",
         "nfp":"America/New_York"}


def number(value):
    if pd.isna(value) or str(value).strip() in ("", "-", "--", "N/A"):
        return np.nan
    s = str(value).strip().replace(",","").replace("−","-").replace("%","")
    return float(s.rstrip("K")) if not s.endswith("M") else float(s[:-1])*1e3


def period_of(k,t):
    local = t.tz_convert(ZONES.get(k, "Europe/Berlin"))
    m = pd.Period(local.strftime("%Y-%m"),"M")
    if k=="nfp" and str(local.date())=="2025-11-20":
        return "2025-09"  # shutdown-delayed release
    if k=="cnflash":
        return str(m)  # earlier private flash in 2011-15, diagnostic only
    if k=="jp":
        return str(m-1-int(local.day < 20))
    if k=="mi":
        return str(m-int(local.day < 24))
    if k=="au":
        return str(m-1-int(local.day < 18))
    if k in ("id","th","ph","ca","nfp","nz"):
        return str(m-1)
    if k in ("kr","ch","cn","nbs","mi","selling","be") or k in FLASH or k.startswith("state_"):
        return str(m-int(local.day < 17))
    raise ValueError(k)


def load():
    raw, bad, stamps = [], [], []
    def issue(k,src,t,why,details):
        bad.append([k,src,t,why,details])

    def add(k,src,t,a,c,label,p=None,origin="",previous=None):
        if not k or t>ASOF or pd.isna(number(a)):
            return
        local=t.tz_convert(ZONES.get(k,"Europe/Berlin"))
        # Calendar archives can give the day of the final or a synthetic first-of-month.
        if src in ["XAU","INV","FXS"]:
            if k in FLASH and 10<=local.day<=23:
                return
            if k in ["de","dem"] and local.hour!=14 and str(local.date()) not in ("2023-02-09","2017-07-28"):
                return
            if k in ["fr","frm"] and local.strftime("%H:%M")!="08:45":
                return
            if src=="XAU" and t.tz_convert("Asia/Singapore").day==1 and t.tz_convert("Asia/Singapore").hour==17 and not str(c).strip():
                issue(k,src,t,"ambiguous 17:00 month-start placeholder",label)
                return
            if local.dayofweek>=5 and k not in ("cn","nbs"):
                issue(k,src,t,"non-business date",label)
                return
            if k in ["ea","ec","es","fr","frm","esm","itm","it","dem","de"]:
                anchor={"fr":"frm","de":"dem","esm":"es","it":"itm"}.get(k,k)
                # Do not treat a final release as a flash even where its month field agrees.
                if anchor in ff_dates and str(local.date()) not in ff_dates[anchor]:
                    if k=="de" or k=="fr" or k=="ea" or k=="ec" or k=="es" or k=="it":
                        issue(k,src,t,"not the dated FF flash",label)
                    return
        reference=period_of(k,t)
        if p is not None and p!=reference and p!=reference[-2:]:
            issue(k,src,t,"period conflicts with release date",str(p)+" vs "+reference+" "+label)
            return
        ok=1
        if t.second==59:
            ok=0
        if src=="FF" and k=="dem":
            # FF uses a date-only sentinel. Keep it as an end-of-day bound until matched.
            assert t.second==59
        raw.append(dict(series=k,period=reference,time_utc=t,actual=number(a),consensus=number(c),
                        source=src,market_ok=ok,origin=origin,label=label,previous=number(previous)))

    ff_dates=defaultdict(set)
    for stamp,ccy,_,name,a,c,prev in csv.reader((C/"ff.csv").open()):
        k=FF.get((ccy,name))
        if k is None: continue
        t=pd.Timestamp(stamp)
        ff_dates[k].add(str(t.tz_convert(ZONES.get(k,"Europe/Berlin")).date()))
        add(k,"FF",t,a,c,name,origin="ff.csv",previous=prev)
    for file in list(sorted(SOURCES.index[SOURCES.index.str.startswith("xau/")]))+["invest.csv"]:
        src="INV" if file=="invest.csv" else "XAU"
        with (C/file).open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                label=" ".join(r["Event"].split())
                title=re.sub(r" \((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\)$","",label)
                k=INV.get((r.get("Currency",r.get("Cur.")),title))
                if k is None or not r["Actual"]: continue
                if not re.fullmatch(r"\d\d:\d\d",r["Time"]):
                    issue(k,src,r.get("Date"),"missing clock",label)
                    continue
                t=(pd.Timestamp(r["Date"]+" "+r["Time"],tz="Asia/Singapore").tz_convert("UTC")
                   if src=="XAU" else pd.Timestamp(r["DateTime"],tz="UTC")+pd.Timedelta(hours=4))
                month=label[-4:-1]
                p=f"{MONTHS[month]:02d}" if month in MONTHS else None
                add(k,src,t,r["Actual"],r["Forecast"],label,p,file,r["Previous"])
    for r in csv.DictReader((C/"tv.csv").open()):
        k=TV.get((r["country"],r["title"]))
        if not k:continue
        t=pd.Timestamp(r["date"])
        p=f"{r['period'][-4:]}-{MONTHS[r['period'][:3]]:02d}"
        add(k,"TV",t,r["actual"],r["forecast"],r["title"],p,"tv.csv",r["previous"])
    # First snapshot containing an actual is the release-week source.
    used=set()
    for file,row in SOURCES[SOURCES.provider=="fxs"].sort_values("snapshot_utc_or_bound").iterrows():
        stamp=pd.Timestamp(row.snapshot_utc_or_bound)
        for r in json.loads((C/file).read_text()):
            k=FXS.get((r["country"],r["name"]))
            if not k:continue
            t=pd.Timestamp(r["date_utc"])
            if k in ("ea","ec") and not 9<=t.day<=23:
                stamps.append([k,"FXS",t,stamp,number(r["actual"]),number(r["consensus"]),file])
            if (k,t) in used or t>=stamp or pd.isna(number(r["actual"])):continue
            used.add((k,t))
            add(k,"FXS",t,r["actual"],r["consensus"],r["name"],origin=file,previous=r["previous"])
    for file,row in SOURCES[SOURCES.provider=="ob"].iterrows():
        for e in re.sub(r"\n[ \t]", "",(C/file).read_text()).split("BEGIN:VEVENT"):
            if "调和CPI同比初值" not in e:continue
            x=dict(l.split(":",1) for l in e.splitlines() if ":" in l)
            k="ec" if "核心" in x["SUMMARY"] else "ea"
            t=pd.Timestamp(x["DTSTART"],tz="Asia/Shanghai").tz_convert("UTC")
            stamp=max(pd.Timestamp(x["DTSTAMP"]),pd.Timestamp(row.snapshot_utc_or_bound))
            v=re.search(r"今值: ([-.0-9]+)%?.*预期: ([-.0-9]+)%?",e)
            if v: stamps.append([k,"Obeya",t,stamp,number(v[1]),number(v[2]),file])
    save(pd.DataFrame(stamps,columns=["release","provider","time_utc","observed_utc",
         "actual","consensus","file"]).drop_duplicates().sort_values(["time_utc","observed_utc"]),I/"poll_vintages.csv")
    return pd.DataFrame(raw),bad


def schedule(events):
    """Latest fixed-calendar snapshot, recording empty poll fields and clock conflicts."""
    candidates=[]
    def candidate(k,file,t,c,prev,code):
        if k not in LABEL and k!="nbs":return
        if not (ASOF<t<pd.Timestamp("2027-01-09",tz="UTC")):return
        candidates.append(dict(release=k,file=file,time_utc=t,consensus=number(c),
                               previous=number(prev),snapshot_utc=SOURCES.loc[file,"snapshot_utc_or_bound"],
                               event_id=code))
    for r in csv.DictReader((C/"tv.csv").open()):
        candidate(TV.get((r["country"],r["title"])),"tv.csv",pd.Timestamp(r["date"]),r["forecast"],r["previous"],r["id"])
    for r in json.loads((C/"tvall.json").read_text())["events"]:
        candidate(TV.get((r["country"],r["title"])),"tvall.json",pd.Timestamp(r["date"]),
                  r.get("forecast"),r.get("previous"),r["id"])
    for r in json.loads((C/"next.json").read_text())["events"]:
        candidate(ND.get(r["id"]),"next.json",pd.Timestamp(r["utc"]),r.get("cons"),r.get("prev"),r["id"])
        for alt in r.get("also",[]):
            candidate(ND.get(r["id"]),"next.json",pd.Timestamp(alt),None,None,r["id"]+" alternate day")
    for r in json.loads((C/"fxs.json").read_text()):
        candidate(FXS.get((r["country"],r["name"])),"fxs.json",pd.Timestamp(r["date_utc"]),
                  r["consensus"],r["previous"],r["id"])
    for r in json.loads((C/"fflive.json").read_text())["events"]:
        candidate(FF.get((r["country"],r["title"])),"fflive.json",pd.Timestamp(r["datetime"]),
                  r["consensus"],r["previous"],r["id"])
    for r in json.loads((C/"mfb.json").read_text())["events"]:
        # Country in this file is a currency. Pair to Spain on the independent
        # local release minute, matching national CPI, prior and adjacent HICP.
        if r["id"]=="mfb_319724":
            assert r["title"]=="Inflation Rate YoY (Dec)" and r["previous"]=="4%"
            candidate("es","mfb.json",pd.Timestamp(r["datetime"]),r["consensus"],r["previous"],r["id"])
        if r["title"]=="NBS Manufacturing PMI (Dec)":
            candidate("nbs","mfb.json",pd.Timestamp(r["datetime"]),r["consensus"],r["previous"],r["id"])
    checks=pd.DataFrame(candidates)
    save(checks.sort_values(["release","snapshot_utc"]),T/"calendar_checks.csv")
    out=[]
    for k in list(LABEL)+["nbs"]:
        rows=checks[checks.release==k]
        base=rows[rows.file.isin(["tv.csv","next.json"])].iloc[0]
        valid=rows[rows.time_utc.eq(base.time_utc)&rows.consensus.notna()]
        sel=valid.iloc[0] if len(valid) else base
        past=events[events.series.eq(k)].sort_values("time_utc")
        prior=past.iloc[-1]
        ref=MONTH.get(k,"2026-12")
        out.append(dict(release=k,name=LABEL.get(k,"NBS manufacturing"),period=ref,
                        time_utc=base.time_utc,sgt=base.time_utc.tz_convert("Asia/Singapore"),
                        units=UNITS.get(k,"index"),consensus=sel.consensus,clock_source=base.file,
                        poll_source=sel.file if len(valid) else "none",snapshot_utc=sel.snapshot_utc,
                        previous=prior.actual,previous_period=prior.period,previous_source=prior.source,
                        previous_calendar=base.previous,checked_through=rows.snapshot_utc.max(),
                        clock_conflict=bool((rows.time_utc!=base.time_utc).any())))
    live=pd.DataFrame(out)
    save(live,T/"calendar.csv")
    return live


def build():
    d,bad=load()
    if (I/"asia_ph.csv").is_file():
        ph=pd.read_csv(I/"asia_ph.csv").rename(columns={"release":"series"})
        ph["time_utc"]=pd.to_datetime(ph.time_utc,utc=True)
        for q in ph[ph.time_utc.duplicated(keep="last")].itertuples():
            bad.append(["ph",q.source,q.time_utc,"subsequent confirmation only",q.period])
        ph=ph[~ph.time_utc.duplicated(keep="last")].copy()
        ph["origin"]="asia_ph.csv"
        ph["label"]="CPI (YoY)"
        d=pd.concat([d,ph],ignore_index=True)
    # For the releases revised on later calendars, use the release-week reading.
    # A different survey remains a different survey. Preserve TV polls in later months.
    d["rank"]=d.source.map({"FF":0,"FXS":1,"TV":2,"XAU":3,"INV":4}).fillna(5)
    d=d.sort_values(["series","period","rank","time_utc"])
    selected,checks=[],[]
    for (k,p),g in d.groupby(["series","period"],sort=False):
        a=g.iloc[0].copy()
        if (k,p)==("ca","2014-07"):
            first=g.loc[(g.source=="XAU")&g.time_utc.eq(a.time_utc)].iloc[0]
            assert first.actual==0.2 and a.actual==41.7
            bad.append([k,"FF",a.time_utc,"FF backfills 15 August correction", "use 8 August first +0.2k, keep original FF poll"])
            a.actual=first.actual
            a.source="XAU+FF poll"
            a.origin=first.origin+" + ff.csv"
        if k=="dem" and not a.market_ok:
            near=g[(g.market_ok==1)&(g.time_utc.dt.date==a.time_utc.date())]
            if len(near):
                a.time_utc=near.iloc[0].time_utc
                a.market_ok=1
                a.origin+=" + clock "+near.iloc[0].origin
        if k in ["th","kr","jp","id","de","fr"] and a.source!="FF":
            paired=g[(g.source=="TV")&(g.time_utc.dt.date==a.time_utc.date())&g.consensus.notna()]
            if len(paired):
                a.consensus=paired.iloc[0].consensus
                if a.source!="TV":a.source+="+TV poll"
        if pd.isna(a.consensus):
            paired=g[g.time_utc.eq(a.time_utc)&g.consensus.notna()&g.actual.eq(a.actual)]
            if len(paired):
                a.consensus=paired.iloc[0].consensus
                a.source+="+"+paired.iloc[0].source+" poll"
        for r in g.iloc[1:].itertuples():
            clock_gap=(r.time_utc-a.time_utc).total_seconds()/60
            if abs(clock_gap)>15 and r.source!=g.iloc[0].source and (k,p)!=("ca","2014-07"):
                a.market_ok=0
            if r.source==g.iloc[0].source:
                bad.append([k,r.source,r.time_utc,"duplicate, retained earliest",r.label])
            if abs(clock_gap)>15 or abs(r.actual-a.actual)>1e-7:
                bad.append([k,r.source,r.time_utc,"different clock or print",
                            f"{r.actual} vs {a.actual} {a.source} at {a.time_utc}"])
            checks.append([k,p,a.source,r.source,a.time_utc,r.time_utc,clock_gap,a.actual,r.actual,
                           a.consensus,r.consensus,a.origin,r.origin])
        selected.append(a)
    final=pd.DataFrame(selected).sort_values(["series","time_utc"])
    cols=["series","period","time_utc","actual","consensus","source","market_ok","origin","label"]
    final=final[cols].copy()
    live=schedule(final)
    for r in live.itertuples():
        final.loc[max(final.index)+1]=[r.release,r.period,r.time_utc,np.nan,r.consensus,
                                                r.poll_source,1,r.clock_source,r.name]
    a=final[final.series.isin(LABEL)].rename(columns={"series":"release"})
    assert not a.duplicated(["release","period"]).any()
    save(a.sort_values(["release","time_utc"]),I/"events.csv")
    save(final[~final.series.isin(LABEL)&~final.series.str.startswith("state_")],I/"indicators.csv")
    states=final[final.series.str.startswith("state_")].copy()
    states["state"]=states.series.str[6:]
    save(states.sort_values(["period","time_utc","state"]),I/"states.csv")
    save(pd.DataFrame(checks,columns=["series","period","source","other","time_utc","other_utc",
         "minutes","actual","other_actual","consensus","other_consensus","origin","other_origin"]),T/"crosschecks.csv")
    save(pd.DataFrame(bad,columns=["series","source","stamp","issue","detail"]),T/"exceptions.csv")
    print(live[["release","time_utc","consensus","previous","previous_period"]].to_string(index=False))


if __name__=="__main__":
    build()
