"""Check (b), separate from the production aggregator.

First freeze 20 FX + 10 cash-index asset-days from dates with complete
canonical daily bars, without reading validation quotes. Sample only the last
729 calendar days before the service date (Yahoo's hourly lookback limit).
All native FX pairs with valid production bars are eligible; DXY is excluded.
Index sampling covers the 13 requested cash indices. No replacement draws.
The first CSV is immutable. --run optionally captures the source responses;
running without --fetch replays the selected dates and saved data offline.

PYTHONPATH=. python tests/hourly_crosscheck.py --root private --freeze --asof YYYY-MM-DD
PYTHONPATH=. python tests/hourly_crosscheck.py --root private --run --fetch --out tests/check_b_evidence.csv
"""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
import gzip
import hashlib
import json
import math
import lzma
import struct
from threading import Lock
from pathlib import Path
import random
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

from hybrid import market_sources, transport, duka_guard
from vol.source_bars import HEADERS

CALENDAR_LOCK = Lock()
SEED = 20261204
CASH = set("SPX NDX RTY SX5E DAX N225 HSI HSCEI KOSPI TAIEX ASX200 NIFTY STI".split())
FIELDS = ("open", "high", "low", "close")
NEW_YORK = ZoneInfo("America/New_York")
UTC = timezone.utc

def write_csv(file, rows):
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("w", newline="") as stream:
        writer=csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def load_csv(file):
    with file.open(newline="") as stream:
        return list(csv.DictReader(stream))

def revision(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()

def freeze(root, asof):
    sample=root/"raw"/"qa_b"/"sample.csv"; meta=sample.with_suffix(".json")
    if sample.exists() or meta.exists():
        raise RuntimeError("The sample has already been locked; use --run.")
    pools={"FX":[], "Index":[]}
    cutoff=date.fromisoformat(asof)
    lower,upper=(cutoff-timedelta(days=729)).isoformat(),(cutoff-timedelta(days=1)).isoformat()
    for row in load_csv(root/"coverage.csv"):
        sym,group=row["asset"],row["asset_class"]
        if row["status"]=="unavailable": continue
        if group.startswith("FX ") and len(sym)==6:
            bucket="FX"
        elif sym in CASH:
            bucket="Index"
        else:
            continue
        # Read only the native session labels. Secondary quotes never enter sampling.
        with (root/"bars"/(sym+".csv")).open() as f:
            reader=csv.DictReader(f)
            pools[bucket].extend((sym,r["date"]) for r in reader if lower<=r["date"]<=upper)
    rng=random.Random(SEED); rows=[]; metadata={}
    for group,n in (("FX",20),("Index",10)):
        pool=sorted(set(pools[group]))
        metadata[group]={"eligible_asset_days":len(pool),"eligible_assets":len({s for s,_ in pool}),
                         "pool_sha256":hashlib.sha256(json.dumps(pool,separators=(",",":")).encode()).hexdigest()}
        for sym,d in sorted(rng.sample(pool,n)):
            rows.append(dict(group=group,asset=sym,date=d))
    write_csv(sample,rows)
    meta.write_text(json.dumps({"seed":SEED,"lower":lower,"upper":upper,"pools":metadata,
        "sample_sha256":revision(sample),"locked_utc":datetime.now(UTC).isoformat()},indent=2)+"\n")
    print(meta.read_text())

def bar(row):
    try:
        o,h,l,c=map(float,row)
    except (TypeError, ValueError):
        return None
    if not all(map(math.isfinite,(o,h,l,c))) or not (0<l<=min(o,c)<=max(o,c)<=h):
        return None
    return o,h,l,c

def aggregate(series):
    ordered=[v for _,v in sorted(series.items())]
    if not ordered: raise ValueError("no valid hourly OHLC")
    return (ordered[0][0],max(x[1] for x in ordered),min(x[2] for x in ordered),ordered[-1][3])

def chart(raw):
    result=json.loads(raw)["chart"]["result"][0]
    values=result["indicators"]["quote"][0]
    return result["meta"], {
        ts: b for ts,i in zip(result["timestamp"],range(len(result["timestamp"])))
        if (b:=bar(values[k][i] for k in FIELDS)) is not None}

def fx_hours(root, sym, day):
    lo=int(datetime.combine(day-timedelta(days=1),time(17),NEW_YORK).timestamp())
    hi=int(datetime.combine(day,time(17),NEW_YORK).timestamp())
    expected=set(range(lo,hi,3600))
    if len(expected)!=24: raise ValueError("invalid 17:00 New York session")
    local=root/"raw"; duka={}; yahoo={}; used={"duka":[],"yahoo":[]}
    for f in sorted((local/"duka"/sym).glob("*.json.gz"),reverse=True):
        raw=gzip.decompress(f.read_bytes()).strip()
        payload=(json.loads(raw[4:-2]) or []) if raw.startswith(b"a45(") else []
        possible=duka_guard.chart(sym,payload)
        selected={ts//1000:b for ts,o,h,l,c,v in possible if ts//1000 in expected and ts%1000==0
                  and v and v>0 and (b:=bar((o,h,l,c))) is not None}
        if selected:
            duka.update(selected); used["duka"].append(str(f.relative_to(root)))
        if duka.keys()==expected:break
    for f in sorted((local/"yahoo_hour"/sym).glob("*.json.gz"),reverse=True):
        _,y=chart(gzip.decompress(f.read_bytes()))
        selected={ts:v for ts,v in y.items() if ts in expected}
        if selected:
            yahoo.update(selected);used["yahoo"].append(str(f.relative_to(root)))
        if yahoo.keys()==expected:break
    return {"duka":duka,"yahoo":yahoo},used

def archived_duka(root, sym, day, fetch):
    # Broker-hosted monthly BID candles. The exchange symbol is in the URL.
    # Five decimals for ordinary G10 spot, three for JPY quote; only G10
    # is decoded here. Non-G10 instruments can need different point scales.
    # Record layout: https://github.com/xxvw/Dukascopy-DL/blob/main/config.py
    g10={"USD","EUR","JPY","GBP","CHF","CAD","AUD","NZD","SEK","NOK"}
    manifest=root/"raw"/"qa_b"/"metadata"/"dukascopy_instruments.json"
    if not manifest.exists():
        if not fetch:raise FileNotFoundError("broker instrument registry absent")
        url=("https://raw.githubusercontent.com/Leo4815162342/dukascopy-node/"
             "b3b475f8c26676a8be51c1d134a55cc61a15739f/src/utils/instrument-meta-data/generated/instrument-meta-data.json")
        raw=transport.get_bytes(url,timeout=15)
        json.loads(raw)
        manifest.parent.mkdir(parents=True,exist_ok=True)
        manifest.write_bytes(raw);manifest.with_suffix(".url").write_text(url+"\n")
    registry=json.loads(manifest.read_bytes())
    if registry.get(sym.lower(),{}).get("name")!=sym[:3]+"/"+sym[3:]:
        raise ValueError("broker archive does not list the exact currency pair")
    if sym[:3] not in g10 or sym[3:] not in g10:
        raise ValueError("no independently verified Dukascopy point factor for this pair")
    start=datetime.combine(day-timedelta(days=1),time(17),NEW_YORK).astimezone(UTC)
    end=datetime.combine(day,time(17),NEW_YORK).astimezone(UTC)
    expected=set(range(int(start.timestamp()),int(end.timestamp()),3600))
    months=sorted({(start.year,start.month),(end.year,end.month)})
    out={};files=[];factor=1000 if sym.endswith("JPY") else 100000
    for year,month in months:
        file=root/"raw"/"qa_b"/"bi5"/sym/f"{year}_{month:02d}.bi5"
        if not file.exists():
            if not fetch:raise FileNotFoundError("no archived broker hourly response for "+sym)
            url=f"https://datafeed.dukascopy.com/datafeed/{sym}/{year}/{month-1:02d}/BID_candles_hour_1.bi5"
            raw=transport.get_bytes(url,timeout=12)
        else:
            raw=file.read_bytes()
        decoded=lzma.decompress(raw)
        if not decoded or len(decoded)%24:raise ValueError("unexpected binary hourly record size")
        epoch=int(datetime(year,month,1,tzinfo=UTC).timestamp())
        previous=None
        for i,(offset,o,c,l,h,v) in enumerate(struct.iter_unpack(">5If",decoded)):
            if offset!=i*3600:raise ValueError("unexpected archive offset")
            if not v>0:continue
            ts=epoch+offset
            values=tuple(x/factor for x in (o,h,l,c))
            problem=duka_guard.reason(sym,*values,previous=previous)
            if problem:
                duka_guard.note(sym,duka_guard.session(datetime.fromtimestamp(ts,UTC)),problem,"bi5")
                raise ValueError("unusable broker archive")
            previous=values[-1]
            if ts in expected:out[ts]=values
        if not file.exists():
            file.parent.mkdir(parents=True,exist_ok=True)
            file.write_bytes(raw);file.with_suffix(".url").write_text(url+"\n")
        files.append(str(file.relative_to(root)))
    return out,files

def capture(url, file, headers, fetch):
    url_file=file.with_suffix("").with_suffix(".url")
    error_file=file.with_suffix("").with_suffix(".error.json")
    if not file.exists():
        if not fetch:
            message=json.loads(error_file.read_text())["detail"] if error_file.exists() else "Missing frozen response for "+file.name
            raise ValueError(message)
        file.parent.mkdir(parents=True,exist_ok=True)
        url_file.write_text(url+"\n")
        try:
            raw=transport.get_bytes(url,timeout=18,headers=headers)
            if raw.lstrip()[:1] not in (b"{",b"["):raise ValueError("non-JSON source response")
        except Exception as exc:
            error_file.write_text(json.dumps({"detail":str(exc),"url":url})+"\n")
            raise ValueError(str(exc)) from exc
        file.write_bytes(gzip.compress(raw,compresslevel=6,mtime=0))
        error_file.unlink(missing_ok=True)
    return gzip.decompress(file.read_bytes())

def index_hours(root, sym, day, fetch):
    import exchange_calendars as xc
    calendars={"SPX":"XNYS","RTY":"XNYS","NDX":"XNAS","DAX":"XETR","SX5E":"XETR",
               "N225":"XTKS","HSI":"XHKG","HSCEI":"XHKG","KOSPI":"XKRX","STI":"XSES",
               "ASX200":"XASX","TAIEX":"XTAI","NIFTY":None}
    name,ticker,code,_=market_sources.INDEX[sym]
    base=root/"raw"/"qa_b"/"indices"/sym
    yfile=base/(day.isoformat()+"_yahoo.json.gz")
    ifile=base/(day.isoformat()+"_investing.json.gz")
    def epoch(d):return int(datetime.combine(d,time(),UTC).timestamp())
    query={"interval":"60m","period1":epoch(day-timedelta(days=1)),"period2":epoch(day+timedelta(days=2)),
           "includePrePost":"false"}
    yurl=market_sources.YAHOO+quote(ticker,safe="")+"?"+urlencode(query)
    iurl=market_sources.INVESTING+code+"?"+urlencode({"start-date":day-timedelta(days=2),"end-date":day+timedelta(days=2),"time-frame":"Daily"})
    errors=[]
    for file,url in ((yfile,yurl),(base/(day.isoformat()+"_730d.json.gz"),market_sources.YAHOO+quote(ticker,safe="")+"?interval=60m&range=730d")):
        try:
            meta,series=chart(capture(url,file,{"User-Agent":"Mozilla/5.0"},fetch))
            if meta["symbol"]!=ticker:raise ValueError("unexpected Yahoo listing")
            zone=ZoneInfo(meta["exchangeTimezoneName"])
            hours={t:v for t,v in series.items() if datetime.fromtimestamp(t,zone).date()==day}
            if not hours:raise ValueError("no exchange-local hourly bars")
            yfile=file;break
        except Exception as exc:
            errors.append(str(exc))
    else:
        raise ValueError("Yahoo hourly date window and rolling feed failed: "+" / ".join(errors))
    if sym=="NIFTY":
        opening=int(datetime.combine(day,time(9,15),zone).timestamp())
        close=int(datetime.combine(day,time(15,30),zone).timestamp())
        trading_minutes=range(opening,close,60)
    else:
        with CALENDAR_LOCK:
            calendar=xc.get_calendar(calendars[sym])
            mins=calendar.session_minutes(day.isoformat())
            closing=int(calendar.session_close(day.isoformat()).timestamp())
        trading_minutes=(int(m.timestamp()) for m in mins if m.timestamp()<closing)
    ticks=set(hours)
    # Check regular-session minutes were represented by an actual hour candle.
    covered={m for ts in ticks for m in range(ts,ts+3600,60)}
    missing=sum(m not in covered for m in trading_minutes)
    hourly=aggregate(hours)
    irows=json.loads(capture(iurl,ifile,HEADERS,fetch))["data"]
    match=[r for r in irows if r["rowDateTimestamp"][:10]==day.isoformat()]
    if len(match)!=1:raise ValueError("independent cash-index date absent/ambiguous")
    official=bar(match[0][k] for k in ("last_openRaw","last_maxRaw","last_minRaw","last_closeRaw"))
    if not official:raise ValueError("invalid independent cash-index OHLC")
    return hourly,official,len(hours),missing,str(yfile.relative_to(root)),str(ifile.relative_to(root))

def percent_errors(a,b):
    return [abs(x/y-1)*100 for x,y in zip(a,b)]

def run(root,out,fetch):
    spec=root/"raw"/"qa_b"/"sample.csv"
    assert revision(spec)==json.loads(spec.with_suffix(".json").read_text())["sample_sha256"]
    picks=load_csv(spec);assert len(picks)==30
    coverage={r["asset"]:r for r in load_csv(root/"coverage.csv")}
    def check(pick):
        group,sym,day=pick["group"],pick["asset"],date.fromisoformat(pick["date"])
        threshold=.1 if group=="FX" else .25
        row={**pick,"tolerance_pct":threshold,"result":"FAIL","primary":coverage[sym]["source"],"other_source":"",
             "hour_count":None,"other_hour_count":None,"missing_regular_minutes":None,
             **{k+"_error_pct":None for k in FIELDS},"primary_rebuild_max_error_pct":None,
             "primary_raw":"","other_raw":"","detail":""}
        try:
            prodrow=next(r for r in load_csv(root/"bars"/(sym+".csv")) if r["date"]==day.isoformat())
            production=bar(prodrow[k] for k in FIELDS)
            if production is None:raise ValueError("invalid sampled canonical OHLC")
            if group=="FX":
                frames,used=fx_hours(root,sym,day)
                primary="duka" if coverage[sym]["source"].startswith("Dukascopy") else "yahoo"
                other="yahoo" if primary=="duka" else "duka"
                row["other_source"]="Yahoo Finance 60m New York roll" if other=="yahoo" else "Dukascopy BID 1H New York roll"
                rejected=primary=="yahoo" and "chart rejected" in coverage[sym]["reason"]
                fallback_error=""
                if other=="duka" and (rejected or len(frames[other])!=24):
                    try:
                        alt,files=archived_duka(root,sym,day,fetch)
                        if len(alt)==24:
                            frames[other],used[other]=alt,files
                            rejected=False
                            row["other_source"]="Dukascopy instrument-addressed BID hourly .bi5, NY roll"
                    except Exception as exc:
                        fallback_error="; broker archive: "+str(exc)[:110]
                row["hour_count"],row["other_hour_count"]=len(frames[primary]),len(frames[other])
                row["primary_raw"],row["other_raw"]="|".join(used[primary]),"|".join(used[other])
                if row["hour_count"]!=24 or row["other_hour_count"]!=24:
                    raise ValueError("incomplete 24-hour NY roll on primary or independent feed"+fallback_error)
                if rejected:
                    raise ValueError("Dukascopy identity rejected in acquisition"+fallback_error)
                hourly,independent=aggregate(frames[primary]),aggregate(frames[other])
            else:
                row["other_source"]="Investing.com native cash-index daily OHLC"
                prefix="raw/qa_b/indices/"+sym+"/"+day.isoformat()
                row["primary_raw"],row["other_raw"]=prefix+"_yahoo.json.gz",prefix+"_investing.json.gz"
                hourly,independent,row["hour_count"],missing,row["primary_raw"],row["other_raw"]=index_hours(root,sym,day,fetch)
                row["missing_regular_minutes"]=missing
            errs=percent_errors(hourly,independent)
            row.update({k+"_error_pct":round(v,8) for k,v in zip(FIELDS,errs)})
            audit=max(percent_errors(hourly,production))
            row["primary_rebuild_max_error_pct"]=round(audit,8)
            reasons=[]
            if max(errs)>threshold:reasons.append("over tolerance: "+",".join(k for k,e in zip(FIELDS,errs) if e>threshold))
            if audit>threshold:reasons.append("canonical bar outside tolerance of hourly rebuild")
            if row["missing_regular_minutes"]:reasons.append("hourly tape misses regular-session minutes")
            row["result"]="FAIL" if reasons else "PASS"
            row["detail"]="; ".join(reasons) or "all four fields within tolerance"
        except Exception as e:
            row["detail"]=type(e).__name__+": "+str(e)[:230]
        return row
    with ThreadPoolExecutor(max_workers=5) as ex: results=list(ex.map(check,picks))
    write_csv(out,results)
    ok=sum(r["result"]=="PASS" for r in results)
    print(json.dumps({"n":len(results),"pass":ok,"fail":len(results)-ok,"sample_sha256":revision(spec)}))
    return ok==len(results)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    a=ap.add_mutually_exclusive_group(required=True);a.add_argument("--freeze",action="store_true");a.add_argument("--run",action="store_true")
    ap.add_argument("--root",type=Path,required=True);ap.add_argument("--asof");ap.add_argument("--fetch",action="store_true")
    ap.add_argument("--out",type=Path,default=Path("tests/check_b_evidence.csv"))
    args=ap.parse_args()
    if args.freeze and not args.asof:ap.error('--asof YYYY-MM-DD is required when freezing the date sample')
    if args.freeze:freeze(args.root,args.asof)
    else:raise SystemExit(0 if run(args.root,args.out,args.fetch) else 1)
