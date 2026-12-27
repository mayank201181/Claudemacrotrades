"""Private Vol price collection. Output bars never mix a fixing-only close with another provider's range."""
from __future__ import annotations
import sys

from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date,datetime,timedelta,timezone
from itertools import combinations
import json
import math
import time
from pathlib import Path
from statistics import median

from scripts.freshness import last_fx_session
from hybrid import cache as legacy, collect, fx_sources, market_sources, transport, duka_guard
from . import source_bars as b

G10=("EUR","GBP","AUD","NZD","USD","CAD","CHF","JPY","NOK","SEK")
ASIA=set("CNH CNY KRW TWD SGD INR IDR PHP MYR THB HKD".split())
EM=(ASIA-{"SGD","HKD"})|set("MXN BRL ZAR TRY HUF PLN CZK ILS".split())
EXTRA_FX=set("USDMYR USDHKD USDDKK EURDKK EURHKD HKDJPY CNHJPY AUDHKD AUDINR AUDKRW CADSGD CHFSGD GBPCNH GBPSEK GBPNOK GBPTRY NZDSGD SGDHKD SGDTHB SGDINR USDCZK USDPLN EURTRY EURPLN USDILS".split())
SYNTH_FX=set("EURTWD GBPINR AUDTWD AUDTHB INRJPY KRWJPY THBJPY TWDJPY SGDKRW SGDTWD".split())
MARKETS={
    "SPX":("S&P 500","^GSPC"),"NDX":("Nasdaq 100","^NDX"),"RTY":("Russell 2000","^RUT"),
    "SX5E":("EURO STOXX 50","^STOXX50E"),"DAX":("DAX performance index","^GDAXI"),
    "N225":("Nikkei 225","^N225"),"HSI":("Hang Seng Index","^HSI"),"HSCEI":("Hang Seng China Enterprises","^HSCE"),
    "KOSPI":("KOSPI","^KS11"),"TAIEX":("Taiwan Weighted Index","^TWII"),
    "ASX200":("S&P/ASX 200","^AXJO"),"NIFTY":("Nifty 50","^NSEI"),"DJI":("Dow Jones Industrial Average","^DJI"),
    "EEM":("iShares MSCI Emerging Markets ETF","EEM"),"EWZ":("iShares MSCI Brazil ETF","EWZ"),
    "FXI":("iShares China Large-Cap ETF","FXI"),"GLD":("SPDR Gold Shares","GLD"),"USO":("United States Oil Fund","USO"),
    "TLT":("iShares 20+ Year Treasury Bond ETF","TLT"),"DXY":("ICE U.S. Dollar Index","DX-Y.NYB")}
ETF={"EEM","EWZ","FXI","GLD","USO","TLT"}
MARKETS.update(market_sources.ENERGY_FUTURES)
RATES={"US2Y","US10Y","DE10Y","JP10Y"}
METALS={"XAUUSD","XAGUSD"}
ALIASES={"TAIEX":["TWSE"],"N225":["NKY","NIKKEI"],"NIFTY":["NIFTY50"],"XAUUSD":["GOLD"],
         "XAGUSD":["SILVER"],"US2Y":["UST2Y"],"US10Y":["UST10Y"],"DE10Y":["BUND10Y"],"JP10Y":["JGB10Y"]}
FRED_ADD=fx_sources.H10_EXTRA
NO_RANGE="Publisher supplies a fixing, settlement or yield without a daily trading range."
WEEK=timedelta(days=7)
def fx_universe():
    orig={s for s,v in collect.inventory().items() if v['asset_class']=='fx' and len(s)==6}
    orig.update(fx_sources.H10);orig.add("USDCNH")
    for a,c in combinations(G10,2):
        if c+a not in orig:orig.add(a+c)
    return (orig|EXTRA_FX|SYNTH_FX)-collect.DROPPED

def groups(s):
    if s in METALS:return ["metals"]
    if s not in fx_universe():return []
    a,c=s[:3],s[3:];legs={a,c}
    return [k for k,v in (("usd","USD" in legs),("cross","USD" not in legs),("g10",legs<=set(G10)),("em",bool(EM&legs)),
                          ("asia",bool(ASIA&legs)),("eur","EUR" in legs),("jpy","JPY" in legs),("audnzd",bool({"AUD","NZD"}&legs))) if v]

def spec(s):
    if s in METALS:
        name=("Gold" if s=="XAUUSD" else "Silver")+" spot, USD per troy ounce";group="metals"
    elif s in market_sources.ENERGY_FUTURES:
        name=MARKETS[s][0];group="commodities"
    elif s in MARKETS:
        name=MARKETS[s][0];group="etf" if s in ETF else "fx_index" if s=="DXY" else "equities"
    elif s in RATES: name={"US2Y":"US Treasury 2Y","US10Y":"US Treasury 10Y","DE10Y":"German Bund 10Y","JP10Y":"JGB 10Y"}[s];group="rates"
    elif s=="COPPER":name="LME Copper cash settlement";group="commodities"
    else:name=s[:3]+"/"+s[3:];group="fx"
    return dict(symbol=s,name=name,asset_class=group,unit="bp" if s in RATES else "%",
                aliases=ALIASES.get(s,[]),groups=groups(s))

def read(path):
    return json.loads(path.read_bytes()) if path.exists() else {}

def bars_at(root,symbol):
    path=Path(root)/"ohlc"/(symbol+".csv")
    if not path.exists():return {}
    with path.open(newline="") as f:
        rows = {r["date"]:tuple(float(r[k]) if r[k] else None for k in ("open","high","low","close")) for r in csv.DictReader(f)}
    if symbol in duka_guard.LEVELS:
        with duka_guard.record(root, symbol):
            rows = {day:bar for day,bar in rows.items() if duka_guard.stored(symbol, day, bar)}
    return rows

def write_bars(root,symbol,rows):
    def emit(f):
        w=csv.writer(f,lineterminator="\n");w.writerow(("date","open","high","low","close"))
        for d,v in sorted(rows.items()):w.writerow((d,*v))
    legacy.atomic_text(root/"ohlc"/(symbol+".csv"),emit)

def write_json(path,obj):
    legacy.atomic_text(path,lambda f:json.dump(obj,f,sort_keys=True,separators=(",",":"),allow_nan=False))

def independent_screen(rows,ref):
    """Catch a misidentified chart or gross OHLC errors against independent dated fixes."""
    if not rows or not ref:return rows,0
    found={k for k in rows.keys()&ref.keys() if ref[k]>0 and rows[k][3]>0}
    if not found:return rows,0
    diffs={k:abs(math.log(rows[k][3]/ref[k])) for k in found}
    if len(found)>=15 and median(diffs.values())>.10:raise ValueError("instrument differs from independent fixing")
    bad={k for k,delta in diffs.items() if delta>math.log(1.20)}
    for k in bad:rows.pop(k,None)
    return rows,len(bad)

def from_fixing(hybrid,sym,lo,hi):
    meta=legacy.read_meta(hybrid,sym);p=legacy.read_prices(hybrid,sym)
    if sym in FRED_ADD and not p:
        p=fx_sources.fred_one(FRED_ADD[sym],lo,hi)
        meta=dict(provider="Federal Reserve H.10",ticker=FRED_ADD[sym],fixing="12:00 America/New_York",
                  url=fx_sources.FRED+"id="+FRED_ADD[sym])
    if meta.get("provider")=="Calculated cross" and "mixed" in meta.get("fixing","").lower():
        raise ValueError("Cross legs have different observation cuts")
    if not p or not meta.get("provider"):raise ValueError("No matched independently verified fixing")
    data={d:(None,None,None,x) for d,x in p.items() if str(lo)<=d<=str(hi)}
    info = {k:meta[k] for k in ("provider","fixing","url","ticker","backfill_gap","incomplete_history",
                                  "expected_lag_days","bridge_status") if k in meta}
    return data,dict(info, range_source=NO_RANGE,
                     bridge_dates=[d for d in meta.get("bridge_dates") or [] if d in data],
                     bridge_yahoo_dates=[d for d in meta.get("bridge_yahoo_dates") or [] if d in data])

def clear_unconfirmed_ranges(rows):
    # An unchanged single-price vendor bar has no evidence of intraday trading.
    # Preserve its published terminal level; do not count a carried fixing as zero range.
    last=None;count=0
    for day in sorted(rows):
        v=rows[day]
        if last and v[0] is not None and (v==last or v[0]==v[1]==v[2]==v[3]==last[3]):
            rows[day]=(None,None,None,v[3]);count+=1
        last=v
    return count

def noon_cross(symbol,hybrid,lo,hi):
    # Qualify both quote conventions against their own Federal Reserve H.10 noon cut.
    legs={}; provisional=set(); yahoo_days=set(); metadata=[]
    for c in (symbol[:3],symbol[3:]):
        key=c+"USD" if c+"USD" in fx_sources.H10 else "USD"+c
        info=legacy.read_meta(hybrid,key)
        if key not in fx_sources.H10 or info.get("fixing")!="12:00 America/New_York":
            raise ValueError("No common H.10 fixing for both dollar legs")
        legs[key]=legacy.read_prices(hybrid,key)
        provisional.update(info.get("bridge_dates") or ())
        yahoo_days.update(info.get("bridge_yahoo_dates") or ())
        metadata.append(info)
    quote,left,right=fx_sources.cross(symbol,legs)
    data = {d:(None,None,None,v) for d,v in quote.items() if str(lo)<=d<=str(hi)}
    status = fx_sources.fx_bridge.cross_status(*metadata)
    return data, dict(
        provider="Calculated Federal Reserve H.10 cross",fixing="12:00 America/New_York",
        ticker=left+" and "+right,url=fx_sources.FRED+"id="+fx_sources.H10[left]+","+fx_sources.H10[right],
        range_source="Synchronous noon USD fixes; no observed intraday cross range",expected_lag_days=3,
        bridge_dates=sorted(provisional & data.keys()), bridge_yahoo_dates=sorted(yahoo_days & data.keys()), **({"bridge_status":status} if status else {}))

def merge_cache(old,old_meta,new,info):
    # A new source or session convention gets its own complete history, never an old-source tail.
    if info.get("fixing")==fx_sources.fx_bridge.NOON and "bridge_dates" in info:
        # Both fixing loaders return the complete matched history; official ND
        # rows must delete a formerly bridged point instead of reviving it.
        return new
    if old_meta.get("provider")==info.get("provider") and old_meta.get("fixing")==info.get("fixing"):
        merged={**old,**new}
        for d,v in new.items():
            if v[1] is None and d in old and old[d][1] is not None and old[d][3]==v[3]:
                merged[d]=old[d]
        return merged
    return new

def completed_local(sym,native,as_of,now,previous=None):
    """Confirm the local trading day independently by the exchange's intraday clock and its native D1 bar."""
    ticker=MARKETS[sym][1]
    part,ended=b.yahoo_open(ticker,as_of,now)
    if not ended:return part,{},previous
    if ended==previous:return part,{},previous
    d=date.fromisoformat(ended)
    if d<=as_of or d>now.date()+timedelta(days=1):return part,{},previous
    observations,source=b.yahoo(sym,ticker,d-timedelta(days=1),d)
    value=observations.get(ended)
    if not value or not b.valid(*value) or source.get("ticker")!=ticker or source.get("fixing")!=native.get("fixing"):
        return part,{},previous
    return part,{ended:value},ended

def ny_generation_ready(hybrid, as_of):
    manifest = read(hybrid / "ny17" / "manifest.json")
    if manifest.get("as_of") != str(as_of) or manifest.get("fx_history") != "ny17-v1":
        return False
    symbols = fx_universe()
    return (symbols.issubset(manifest.get("symbols") or ()) and
            all((hybrid / "ny17" / (s + ".csv")).is_file() for s in symbols))


def offline_catalog(root, as_of):
    rows = read(root / "catalog.json")
    fx = {r["symbol"] for r in rows if r.get("asset_class") == "fx" and
          r.get("as_of") == str(as_of) and r.get("fx_history") == "ny17-v1"}
    if fx != fx_universe():
        raise ValueError("Offline Vol requires a complete private 17:00 New York FX generation for its as-of date")
    return rows


def refresh_ny_fx(root, hybrid, symbol, as_of, now):
    from hybrid import ny_fx
    with duka_guard.record(root, symbol):
        if duka_guard.ledger(hybrid, symbol).is_file():
            with duka_guard.record(hybrid, symbol):
                pass
        panel = ny_fx.read_panel(hybrid, symbol)
    coverage = ny_fx.coverage(panel)
    proof = legacy.read_meta(hybrid, symbol)
    if (proof.get("fx_history") != "ny17-v1" or proof.get("as_of") != str(as_of)
            or proof.get("fx_coverage") != coverage or (coverage["last_date"] or "") > str(as_of)):
        raise ValueError(f"{symbol} has inconsistent private 17:00 NY history and coverage")
    rows = {d: (bar.open, bar.high, bar.low, bar.close) for d, bar in panel.items()}
    ranges = sorted(d for d, row in rows.items() if row[1] is not None and row[2] is not None)
    days = [date.fromisoformat(d) for d in sorted(panel)]
    epoch = date(1970, 1, 1)
    breaks = [(right - epoch).days for left, right in zip(days, days[1:]) if (right - left).days > 20]
    # On 25 December and 1 January the latest close is the session before (scripts/freshness.py).
    fresh = coverage["last_date"] == str(last_fx_session(as_of))
    source = coverage["latest_source"]
    part = error = None
    live_session = b.ny_label(now)
    if fresh and source == "ny17-dukascopy" and live_session and as_of < live_session <= as_of + timedelta(days=4):
        try:
            with duka_guard.record(root, symbol):
                part = b.ny_partial(b.duka(symbol, "1HOUR", now, 100), as_of, now)
        except (KeyError, IndexError, OSError, ValueError, TypeError, RuntimeError) as exc:
            error = f"{type(exc).__name__}: {str(exc)[:120]}"
    meta = dict(spec(symbol), as_of=str(as_of), fx_history="ny17-v1", fx_coverage=coverage,
                source=source, provider="Technicals NY close / Federal Reserve H.10",
                fixing="17:00 America/New_York; labelled Federal Reserve fills use noon New York",
                range_source="Native Technicals session highs and lows where available",
                first_date=coverage["first_date"], last_date=coverage["last_date"], rows=len(rows),
                range_first=ranges[0] if ranges else None, range_last=ranges[-1] if ranges else None,
                ohlc_rows=len(ranges), coverage_breaks=breaks, stale=not fresh,
                status="ok" if fresh else "stale" if rows else "missing",
                reason=None if ranges else "No observed daily range" if rows else "No qualified FX observations",
                provisional_as_of=part["as_of_utc"] if part else None, provisional_error=error)
    # Replace the complete panel, including withdrawals and source reclassifications.
    # Neither UTC vendor highs/lows nor old noon-only closes can cross a migration.
    write_bars(root, symbol, rows)
    intraday = root / "intraday" / (symbol + ".json")
    if part:
        write_json(intraday, part)
    else:
        intraday.unlink(missing_ok=True)
    write_json(root / "metadata" / (symbol + ".json"), meta)
    return meta


def refresh(root, as_of, hybrid_cache=None, now=None, workers=6, offline=False, budget=540):
    root=Path(root);catalog=root/"catalog.json"
    if offline:
        if not catalog.exists():raise FileNotFoundError(catalog)
        return offline_catalog(root, as_of)
    as_of=date.fromisoformat(str(as_of))
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    hybrid=Path(hybrid_cache or root.parent)
    if not ny_generation_ready(hybrid, as_of):
        raise ValueError("Vol requires the complete matching private Hybrid NY FX panel")
    fx=fx_universe()
    symbols=sorted(fx|RATES|METALS|set(MARKETS)|{"COPPER"})
    prior={s:read(root/"metadata"/(s+".json")) for s in symbols}
    def priority(s):
        r=prior[s]
        return (0 if r and r.get("status") in ("missing","carried","stale") else
                1 if not r or r.get("as_of")!=str(as_of) else 2 if s in MARKETS else 3,s)
    def one(sym):
        if sym in fx:
            return refresh_ny_fx(root, hybrid, sym, as_of, now)
        old_meta=prior[sym]
        verified_local=old_meta.get("latest_local_closed_date") if old_meta.get("local_close_verified") and old_meta.get("provider")=="Yahoo Finance" and old_meta.get("as_of")==str(as_of) else None
        old={k:v for k,v in bars_at(root,sym).items() if k<=str(as_of) or (k==verified_local and v[1] is not None)}
        local_keep=verified_local if verified_local in old and verified_local>str(as_of) else None
        since=max(b.START,date.fromisoformat(max(old))-2*WEEK) if old else b.START
        # A cross-asset series cached from the Hybrid close file has no high/low: reload its native bars in full.
        if sym in MARKETS and old_meta.get("range_source")==NO_RANGE:since=b.START
        if old_meta.get("source_version")!=2 and old_meta.get("provider")=="Dukascopy":since=b.START
        ref=legacy.read_prices(hybrid,sym) if sym!="COPPER" else {}
        notices=[];rows={};info={};part=None;dropped=0;accepted=False;local_finish=local_keep;partial_error=None
        recheck=sym in METALS and old_meta.get("ohlc_rows",0)==0 and (not old_meta.get("last_native_attempt") or (as_of-date.fromisoformat(old_meta["last_native_attempt"])).days>=1)
        attempt=old_meta.get("last_native_attempt")
        providers=[]
        # A prior "ok" can be several days behind. A rerun for the same
        # desk date still needs to check for a late close or missing range.
        last=max(old,default="")
        needs_range=old_meta.get("provider") in ("Yahoo Finance","Dukascopy")
        complete=last>=str(as_of) and (not needs_range or None not in old[last][1:3])
        already_verified=complete and old_meta.get("status")=="ok" and old_meta.get("as_of")==str(as_of) and since>b.START
        # A matching Hybrid generation can carry a newly posted or corrected
        # official curve even when this Vol cache has the same service date.
        if already_verified and not recheck and sym not in RATES:
            providers.append(lambda:(old,old_meta))
        def allow(name):
            # On warm runs retain source identity. A brief transport failure cannot replace history.
            return not old or old_meta.get("provider")==name or recheck
        if sym in METALS and allow("Dukascopy"):
            def native():
                nonlocal attempt
                attempt=str(as_of)
                native_since=since if old_meta.get("provider")=="Dukascopy" else b.START
                prices=b.daily_history(sym,native_since,as_of,native_since>b.START)
                rsource="Native positive-volume Dukascopy BID daily High/Low"
                if not prices:raise ValueError("no native trading sessions")
                if (as_of-date.fromisoformat(max(prices))).days>10:raise ValueError("native history has stopped updating")
                return prices,dict(provider="Dukascopy",ticker=sym,fixing=b.DUKA_FIX,range_source=rsource,url=b.DUKA.rstrip("?"))
            providers.append(native)
        if sym in MARKETS and allow("Yahoo Finance"):
            providers.append(lambda:b.yahoo(sym,MARKETS[sym][1],since if old_meta.get("provider")=="Yahoo Finance" else b.START,as_of))
        if sym=="COPPER":
            providers.append(lambda:b.copper(since,as_of))
        if sym in RATES or (sym != "COPPER" and (not old or old_meta.get("range_source")==NO_RANGE)):
            providers.append(lambda:from_fixing(hybrid,sym,b.START,as_of))
        for loader in providers:
            try:
                candidate,details=loader()
                if not candidate:raise ValueError("no observations")
                if sym in METALS:candidate,dropped=independent_screen(candidate,ref)
                if not candidate:raise ValueError("no observations pass identity checks")
                rows=candidate if sym in RATES else merge_cache(old,old_meta,candidate,details)
                info=details;accepted=True;break
            except (KeyError,IndexError,OSError,ValueError,TypeError,RuntimeError) as exc:
                part=None;notices.append(f"{type(exc).__name__}: {str(exc)[:105]}")
        if not accepted and old:rows,info=old,old_meta
        if accepted and 0<(now.date()-as_of).days<=4:
            try:
                if info.get("provider")=="Dukascopy":
                    part=b.intraday(b.duka(sym,"1HOUR",now,100),as_of,now)
                elif info.get("provider")=="Yahoo Finance" and sym in MARKETS:
                    if not local_keep:
                        part,new_local,local_finish=completed_local(sym,info,as_of,now,local_keep)
                        rows.update(new_local)
            except (KeyError,IndexError,OSError,ValueError,TypeError,RuntimeError) as exc:
                partial_error=type(exc).__name__+": "+str(exc)[:120]
        if info.get("provider")=="Yahoo Finance":
            clear_unconfirmed_ranges(rows)
        days=sorted(rows);ranges=[d for d in days if rows[d][1] is not None and rows[d][2] is not None]
        # Mark substantial source gaps for the analysis engine, never bridge an outage in a window.
        broken=[date.fromisoformat(y).toordinal()-date(1970,1,1).toordinal() for x,y in zip(days,days[1:])
                if (date.fromisoformat(y)-date.fromisoformat(x)).days>20]
        fresh=bool(days) and (as_of-date.fromisoformat(days[-1])).days<=int(info.get("expected_lag_days") or 5)
        meta={**info,**spec(sym),"as_of":str(as_of),"first_date":days[0] if days else None,
              "last_date":days[-1] if days else None,"rows":len(days),"ohlc_rows":len(ranges),
              "range_first":ranges[0] if ranges else None,"range_last":ranges[-1] if ranges else None,
              "provider":info.get("provider") or "Unavailable","fixing":info.get("fixing") or "No accepted observation",
              "range_source":info.get("range_source") or NO_RANGE,"coverage_breaks":broken,"stale":not (accepted and fresh),
              "status":"missing" if not days else "carried" if not accepted else "ok" if fresh else "stale",
              "reason":None if ranges and accepted else info.get("range_source",NO_RANGE) if days and accepted else " | ".join(notices)[:250] or "No accepted market observation.",
              "provisional_as_of":part["as_of_utc"] if part else None,"identity_quarantined":dropped,"source_attempts":notices,"source_version":2,"last_native_attempt":attempt,"latest_local_closed_date":local_finish,"local_close_verified":bool(local_finish),"provisional_error":partial_error}
        if sym in MARKETS and not ranges:print(f"vol sources: {sym} has no high/low; attempts: {notices}",file=sys.stderr,flush=True)
        if accepted and rows:write_bars(root,sym,rows)
        ip=root/"intraday"/(sym+".json")
        if part:write_json(ip,part)
        elif ip.exists():ip.unlink()
        write_json(root/"metadata"/(sym+".json"),meta)
        return meta
    old_deadline=transport.SHARED.deadline
    deadline=time.monotonic()+budget
    transport.SHARED.deadline=min(deadline,old_deadline) if old_deadline is not None else deadline
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:meta=sorted(pool.map(one,sorted(symbols,key=priority)),key=lambda m:m["symbol"])
    finally:
        transport.SHARED.deadline=old_deadline
    write_json(catalog,meta)
    return meta
