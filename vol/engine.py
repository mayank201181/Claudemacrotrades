"""Derived-only terminal, range, volatility and fixed-strike travel statistics."""
from __future__ import annotations

import base64
import bisect
from collections import defaultdict
import ctypes
from datetime import date
from functools import lru_cache
import gzip
import json
import math
from multiprocessing import get_context
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import pandas as pd

TENORS=(5,10,21,42,63,126,252)
LOOKBACKS={"full":None,"10Y":120,"5Y":60,"2Y":24,"1Y":12}
EPOCHS={"full":None,"2Y":24,"1Y":12,"6M":6,"3M":3}
HIT_PERIODS={"full":None,"2Y":24,"1Y":12}
HITS=("terminal","up_1","down_1","either_1","inside_1","up_1_5","down_1_5","either_1_5","inside_1_5")
E_METRICS=("terminal_abs","range","terminal_hit","touch_up","touch_down","touch_either","no_touch",
           "touch_up_1_5","touch_down_1_5","touch_either_1_5","no_touch_1_5")
PERCENT_FIELDS=("terminal_abs","range","rv","classic_rv","parkinson","iv","iv_rv","ratio","ratio_now")
CHART_COLS=("tenor","month","nt","terminal_abs","nr","range","iv","iv_date")
MAX_IV_DAYS=7
SEED=20261202
DRAWS=199
CTX={}


def day(s):
    return int(np.datetime64(str(s)[:10],"D").astype(int))


def iso(d):
    return None if d is None else str(np.datetime64(int(d),"D"))


def num(v):
    return round(float(v),8) if v is not None and math.isfinite(v) else None


def safe_div(a,b):
    if a is None or b is None or not np.isfinite(a) or not np.isfinite(b) or b<=0:return None
    return num(a/b)


def dump(path,doc):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(doc,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n")


def pack(rows):
    blob=json.dumps(rows,separators=(",",":"),allow_nan=False).encode()
    return base64.b64encode(gzip.compress(blob,compresslevel=3,mtime=0)).decode()


def boundaries(asof,periods):
    base=pd.Timestamp(iso(asof))
    return np.array([-2**30 if m is None else day(base-pd.DateOffset(months=m)) for m in periods.values()])


@lru_cache(maxsize=1)
def kernel():
    tmp=tempfile.TemporaryDirectory(prefix="vol-outcomes-")
    dll=Path(tmp.name)/"stats.so"
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++17","-O3","-shared","-fPIC",
                    str(Path(__file__).with_name("outcome_kernel.cpp")),"-o",str(dll)],check=True)
    fn=ctypes.CDLL(str(dll)).vol_stats
    ptr=lambda dtype:np.ctypeslib.ndpointer(dtype=dtype,flags="C_CONTIGUOUS")
    fn.argtypes=[ptr(np.float64),ctypes.c_int,ctypes.c_int,ptr(np.uint8),ptr(np.int32),
                 ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_uint64,ptr(np.float64)]
    fn.restype=None;fn.tempdir=tmp
    return fn


def summaries(values,is_median,first,t,draws=0,seed=SEED):
    x=np.ascontiguousarray(values,dtype=float)
    ans=np.full((len(first),x.shape[1],6),np.nan)
    ans[:,:,1]=0
    if len(x):
        kernel()(x,len(x),x.shape[1],np.ascontiguousarray(is_median,dtype="u1"),
                 np.ascontiguousarray(first,dtype="i4"),len(first),t,draws,seed,ans)
    return ans


def fix(t,row):
    rate=row.get("unit") in ("bp","bps") or row.get("asset_class")=="rates"
    ys=[10,25,40,60,80] if rate else [1,2,4,6,8]
    mult=1 if rate or (row.get("asset_class","").lower() in ("fx","forex","currency","fx_index") and
                        row["symbol"] not in ("XAUUSD","XAGUSD","GOLD","SILVER")) else 2
    return float(np.interp(t,[5,21,63,126,252],ys))*mult


def local_close_cut(row,asof,known_on,clock):
    """Advance a cash-index date only when its source confirms that session closed."""
    verified=row.get("latest_local_closed_date")
    if row.get("asset_class")!="equities" or not verified:return asof
    try:observed=day(verified)
    except (ValueError,TypeError):return asof
    return observed if asof<observed<=min(known_on,day(clock)) else asof


@lru_cache(maxsize=6)
def month_ends(cut):
    periods=pd.period_range("2005-01",pd.Timestamp(iso(cut)),freq="M")
    months=periods.to_timestamp(how="end").normalize().to_numpy("datetime64[D]").astype(int)
    if len(months):months[-1]=cut
    return months


def _book(root,row,asof):
    sym=row["symbol"]
    p=root/"ohlc"/(sym+".csv")
    if not p.is_file():
        return pd.DataFrame(columns=["close","high","low"],index=pd.DatetimeIndex([]))
    f=pd.read_csv(p,float_precision="round_trip")
    d=pd.to_datetime(f["date"],format="%Y-%m-%d",errors="raise")
    if d.duplicated().any(): raise ValueError("Duplicate observation dates")
    f=f.set_index(d).sort_index().reindex(columns=["close","high","low"]).apply(pd.to_numeric,errors="coerce")
    f=f.loc[:iso(asof)].replace([np.inf,-np.inf],np.nan).dropna(subset=["close"])
    return f


def _partial(root,sym,f,asof,published_at):
    p=root/"intraday"/(sym+".json")
    if not p.is_file() or not len(f):return None
    try:
        bar=json.loads(p.read_bytes())
        d=bar.get("date") or bar.get("session_date")
        clock=bar.get("observed_at") or bar.get("as_of_utc") or bar.get("timestamp")
        if not d or not clock or not bar.get("source",bar.get("provider")):return None
        now=pd.Timestamp(clock)
        if now.tzinfo is None or bar.get("provisional") is False or bar.get("completed") is True:return None
        now=now.tz_convert("UTC")
        age=published_at-now
        if age<pd.Timedelta(0) or age>pd.Timedelta(hours=3):return None
        # A provisional mark must be a real timestamped observation in the
        # immediately following session, not a stored old mark or a filled close.
        dt=day(d)
        if dt<=day(f.index[-1]) or dt-day(f.index[-1])>7 or dt<asof or dt>asof+4:return None
        if abs(day(now)-dt)>1 or not np.isfinite(float(bar["close"])):return None
        v=[pd.to_numeric(bar.get(k),errors="coerce") for k in ("close","high","low")]
        frame=pd.DataFrame([v],index=[pd.Timestamp(d)],columns=f.columns)
        return pd.concat([f,frame]),str(clock),bar.get("source") or bar.get("provider")
    except (TypeError,ValueError,KeyError):
        return None


def outcomes(f,row,t):
    days=f.index.to_numpy("datetime64[D]").astype(int)
    p=f.close.to_numpy(float); hi=f.high.to_numpy(float); lo=f.low.to_numpy(float)
    rate=row.get("unit") in ("bp","bps") or row.get("asset_class")=="rates"
    m=max(0,len(p)-t)
    start,finish=days[:m],days[t:]
    if not m:
        return {"start":start,"end":finish,**{k:np.array([],dtype=float) for k in
                ("terminal_abs","spot_abs","range","up","down","rv","classic_rv","parkinson")}}
    # Keep exact rate-grid changes through subtraction and rolling sums of
    # squares. E.g. a 10bp change must tie other 10bp changes and never beat
    # a strict 10bp barrier. Finer, off-grid observations stay unrounded.
    per_bp=1.
    if rate:
        ticks=[np.rint(x*10000) for x in (p,hi,lo)]
        if all(np.array_equal(u/10000,x,equal_nan=True) for u,x in zip(ticks,(p,hi,lo))):
            p,hi,lo=ticks
            per_bp=100.
        else:
            per_bp=.01
    a,b=p[:-t],p[t:]
    okbar=np.isfinite(hi)&np.isfinite(lo)&(lo<=p)&(p<=hi)
    h=pd.Series(np.where(okbar,hi,np.nan)).rolling(t,min_periods=t).max().to_numpy()[t:]
    l=pd.Series(np.where(okbar,lo,np.nan)).rolling(t,min_periods=t).min().to_numpy()[t:]
    h=np.maximum(h,a);l=np.minimum(l,a)
    with np.errstate(divide="ignore",invalid="ignore"):
        if rate:
            move=np.abs(b-a)/per_bp;cash=move.copy()
            travel=(h-l)/per_bp; up=(h-a)/per_bp; down=(a-l)/per_bp
            width=travel.copy(); daily=np.diff(p)
        else:
            move=np.where((a>0)&(b>0),np.abs(np.log(b/a))*100,np.nan)
            cash=np.where(a>0,np.abs(b-a)/a*100,np.nan)
            travel=np.where(a>0,(h-l)/a*100,np.nan)
            up=np.where(a>0,(h-a)/a*100,np.nan);down=np.where(a>0,(a-l)/a*100,np.nan)
            width=np.where((h>0)&(l>0),np.log(h/l)*100,np.nan)
            daily=np.where((p[1:]>0)&(p[:-1]>0),np.log(p[1:]/p[:-1])*100,np.nan)
    sq=pd.Series(daily*daily).rolling(t,min_periods=t).mean().to_numpy()[t-1:]
    ann=math.sqrt(252/t)
    out=dict(terminal_abs=move,spot_abs=cash,range=travel,up=up,down=down,
             rv=move*math.sqrt(math.pi/2)*ann,parkinson=width*ann/math.sqrt(4*math.log(2)),
             classic_rv=np.sqrt(252*sq)/per_bp)
    breaks=set(row.get("coverage_breaks") or [])
    gap=row.get("backfill_gap")
    if isinstance(gap,(list,tuple)) and len(gap)==2:
        i=days.searchsorted(day(gap[1]),side="right")
        if 0<i<len(days):breaks.add(int(days[i]))
    if row.get("incomplete_history") or row.get("missing_source_blocks"):
        breaks.update(int(x) for x in days[1:][np.diff(days)>25])
    if breaks:
        epochs=np.searchsorted(sorted(breaks),days,side="right")
        same=epochs[:-t]==epochs[t:]
        for arr in out.values():arr[~same]=np.nan
    return {"start":start,"end":finish,**out}


def _iv_book(rows,cut):
    unique={}
    for r in rows:
        try:
            qday=day(r["date"]); ad=day(r.get("available_date") or r["date"])
            value=float(r["iv"])
            if 0<value<2000 and math.isfinite(value) and qday<=cut and qday<=ad:
                unique[qday]=(ad,qday,value,r)
        except (KeyError,TypeError,ValueError,OverflowError):continue
    seq=sorted(unique.values(),key=lambda v:(v[0],v[1]))
    return (np.array([r[0] for r in seq],int),np.array([r[1] for r in seq],int),
            np.array([r[2] for r in seq],float),[r[3] for r in seq])


def _match(book,days,publication_lag=0):
    """Most recent observation dated by valuation and published by its information cutoff."""
    av,qd,iv,_=book
    days=np.atleast_1d(days)
    if not len(av):return np.full(len(days),np.nan),np.full(len(days),-1,dtype=int)
    if len(qd)<2 or np.all(qd[1:]>=qd[:-1]):
        # Standard feeds maintain valuation order and have a fixed publication clock.
        idx=np.minimum(qd.searchsorted(days,side="right"),
                       av.searchsorted(days+publication_lag,side="right"))-1
    else:
        # A late vintage of an older date must never displace a fresher known quote.
        eligible=np.maximum(qd,av-publication_lag)
        order=np.argsort(eligible,kind="stable")
        rank=np.argsort(qd,kind="stable")
        latest=rank[np.maximum.accumulate(np.searchsorted(qd[rank],qd[order]))]
        position=eligible[order].searchsorted(days,side="right")-1
        idx=np.where(position>=0,latest[np.maximum(position,0)],-1)
    valid=(idx>=0)&(days-qd[np.maximum(idx,0)]<=MAX_IV_DAYS)
    return np.where(valid,iv[np.maximum(idx,0)],np.nan),np.where(valid,idx,-1)


def _current_iv(book,market_date,known_on):
    """Separate valuation cutoff from latest possible publication of that day's mark."""
    av,qd,vals,_=book
    good=np.flatnonzero((av<=known_on)&(qd<=market_date)&(qd>=market_date-MAX_IV_DAYS))
    i=int(good[qd[good].argmax()]) if len(good) else -1
    return (float(vals[i]) if i>=0 else np.nan),i


def _percentiles(value,dates,obs,cut,intervals=None):
    """Midrank vs strictly earlier actual observations, including ties."""
    slices=boundaries(cut,LOOKBACKS) if intervals is None else intervals
    values=np.asarray(obs);dates=np.asarray(dates);valid=np.isfinite(values)&(dates<cut)
    out={}
    for label,lo in zip(LOOKBACKS,slices):
        mask=valid&(dates>=lo);n=int(mask.sum())
        if n:
            xv=values[mask];dv=dates[mask]
            pct=100*((xv<value).sum()+.5*(xv==value).sum())/n if value is not None and np.isfinite(value) else None
            out[label]=dict(p=num(pct),n=n,first=iso(dv[0]),last=iso(dv[-1]))
        else:out[label]=dict(p=None,n=0,first=None,last=None)
    return out


def straddle(iv, t):
    """ATM premium in percent of spot, for scalar and vector IVs in vol points."""
    return iv*math.sqrt(t/252)*math.sqrt(2/math.pi)


def _ratios(o,book,t,publication_lag=0):
    ent,ie=_match(book,o["start"]);at,endix=_match(book,o["end"],publication_lag)
    with np.errstate(invalid="ignore",divide="ignore"):
        ivrv=np.where(o["classic_rv"]>0,at/o["classic_rv"],np.nan)
        # Ratio (PM definition, 3 Dec 2026): cost of an ATM straddle priced at the IV known at the window end,
        # sigma*sqrt(T/252)*sqrt(2/pi) in %, divided by the range the instrument travelled over those same T days.
        # Low = gamma cheap versus recently delivered travel; high = expensive.
        rat=np.where(o["range"]>0,straddle(at, t)/o["range"],np.nan)
    return ent,ie,ivrv,rat


def _snapshot(o,history,book,t,cut,asof,threshold,known_on,*,samples=None):
    ent,ix,_,ratio=_ratios(o,book,t)
    publication_lag=max(0,known_on-asof)
    _,_,ivrv_hist,ratio_hist=_ratios(history,book,t,publication_lag)
    current,i=_current_iv(book,asof,known_on)
    av,qd,vals,raw=book
    nq=raw[i].get("n") if i>=0 else None
    if nq is not None:
        try:nq=int(float(nq))
        except (TypeError,ValueError):nq=None
    x=dict(start=iso(o["start"][-1]) if len(o["start"]) else None,
           end=iso(o["end"][-1]) if len(o["end"]) else None)
    for k in ("terminal_abs","range","rv","classic_rv","parkinson"):
        x[k]=num(o[k][-1]) if len(o[k]) else None
    x.update(iv=num(current),iv_date=iso(qd[i]) if i>=0 else None,
             iv_n=nq,iv_source=raw[i].get("provider") if i>=0 else None,
             fixed=threshold,entry_iv=num(ent[-1]) if len(ent) else None,
             entry_iv_date=iso(qd[ix[-1]]) if len(ix) and ix[-1]>=0 else None,
             ratio=num(ratio[-1]) if len(ratio) else None)
    # Current Ratio prices the straddle at today's IV (the same quote the IV column shows).
    premium=straddle(current, t) if current is not None and np.isfinite(current) else np.nan
    ratio_cur=(premium/o["range"][-1] if len(o["range"]) and o["range"][-1]>0 and np.isfinite(premium) else np.nan)
    x["ratio"]=num(ratio_cur)
    x["iv_rv"]=safe_div(current,o["classic_rv"][-1]) if len(o["classic_rv"]) else None
    x["entry_iv_rv"]=safe_div(ent[-1],o["classic_rv"][-1]) if len(ent) else None
    # ratio_now keeps the old A45 reading: range delivered / range implied at the window START (entry IV).
    expected=(ent[-1]*math.sqrt(t/252)*math.sqrt(8/math.pi)) if len(ent) else np.nan
    ratio_now=(o["range"][-1]/expected if len(o["range"]) and expected>0 else np.nan)
    x["ratio_now"]=num(ratio_now)
    with np.errstate(invalid="ignore",divide="ignore"):
        ent_hist,_=_match(book,history["start"])
        ratio_now_hist=history["range"]/(ent_hist*math.sqrt(t/252)*math.sqrt(8/math.pi))
    # Rank unrounded values so that data with genuine repeated zeros/ties keep
    # their midrank; presentation rounding is a final step.
    rawv={k:(o[k][-1] if len(o[k]) else None) for k in ("terminal_abs","range","rv","classic_rv","parkinson")}
    rawv.update(ratio=ratio_cur,
                iv_rv=(current/o["classic_rv"][-1] if len(o["classic_rv"]) and o["classic_rv"][-1]>0 else None),ratio_now=ratio_now)
    distributions=dict(**{k:history[k] for k in ("terminal_abs","range","rv","classic_rv","parkinson")},
                       iv_rv=ivrv_hist,ratio=ratio_hist,ratio_now=ratio_now_hist)
    bounds=boundaries(cut,LOOKBACKS)
    pctl={k:_percentiles(rawv[k],history["end"],obs,cut,bounds) for k,obs in distributions.items()}
    # A quote-derived percentile is one historical observation per actual valuation date.
    iv_cut=int(qd[i]) if i>=0 else asof
    avail=av<=known_on
    iv_dates,iv_values=qd[avail],vals[avail]
    pctl["iv"]=_percentiles(current,iv_dates,iv_values,iv_cut)
    # Private, unrounded inputs to the exact same midranks. Collect only
    # completed snapshots and keep these arrays out of all public payloads.
    if samples is not None and i>=0:
        samples["iv"]=(current,iv_dates,iv_values,iv_cut)
        if t in (5,21) and np.isfinite(ratio_cur):
            samples["ratio"]=(ratio_cur,history["end"],ratio_hist,cut)
    x["pct"]={k:pctl[k]["full"]["p"] for k in PERCENT_FIELDS}
    return x,pctl


def hit_values(o,breakeven,sigma):
    t=np.where(np.isfinite(o["spot_abs"]),(o["spot_abs"]>breakeven).astype(float),np.nan)
    result=[t]
    for multiple in (1.,1.5):
        ok=np.isfinite(o["up"])&np.isfinite(o["down"])
        u=o["up"]>=multiple*sigma;d=o["down"]>=multiple*sigma
        result.extend(np.where(ok,v.astype(float),np.nan) for v in (u,d,u|d,~(u|d)))
    return np.column_stack(result)


def _hits(o,iv,t,fixed,cut):
    sigma=iv*math.sqrt(t/252) if iv is not None else fixed
    be=sigma*math.sqrt(2/math.pi) if iv is not None else fixed
    matrix=hit_values(o,be,sigma)
    first=o["start"].searchsorted(boundaries(cut,HIT_PERIODS))
    res=summaries(matrix,np.zeros(len(HITS)),first,t)
    by={}
    for s,rows in zip(HIT_PERIODS,res):
        cells={}
        for name,r in zip(HITS,rows):
            p,n,ne=r[:3]
            cells[name]=dict(p=num(p),hits=int(round(p*n)) if n else 0,n=int(n),neff=num(ne))
        by[s]=cells
    return dict(basis="IV" if iv is not None else "FIXED",breakeven=num(be),sigma_move=num(sigma),cohorts=by)


def _evolving(o,t,fixed,cut,symbol,unit,stale):
    matrix=np.column_stack((o["terminal_abs"],o["range"],hit_values(o,fixed,fixed)))
    # A close can arrive without a high/low. The last usable expiry belongs to
    # the metric, not the instrument. Each non-empty cohort is a suffix.
    through=[iso(o["end"][mask][-1]) if mask.any() else None for mask in np.isfinite(matrix).T]
    labels=dict(list(EPOCHS.items())[:5 if t<=21 else 3])
    first=o["start"].searchsorted(boundaries(cut,labels))
    res=summaries(matrix,[1,1]+[0]*len(HITS),first,t,DRAWS)
    ans={};ranks=[]
    for gi,(name,stats) in enumerate(zip(labels,res)):
        cells={}
        for k,(label,v) in enumerate(zip(E_METRICS,stats)):
            val,n,ne,delta,lo,hi=v
            significant=bool(lo>0 or hi<0) if np.isfinite(lo) and np.isfinite(hi) else None
            cells[label]=dict(value=num(val),n=int(n),neff=num(ne),delta=num(delta),lo=num(lo),hi=num(hi),
                              significant=significant,end=through[k] if n else None)
            if gi==0 or not n or stale:continue
            full,_,fullne=res[0,k,:3]
            if (significant is None or not np.isfinite(ne) or ne<8 or
                not np.isfinite(fullne) or fullne<8 or not np.isfinite(full) or full<=0):continue
            change=100*delta/full
            if k<2:
                reading=(f"{symbol} {t}-session median {'range' if k==1 else 'absolute move'} "
                         f"{full:.2f}{unit} full and {val:.2f}{unit} over {name} ({change:+.1f}%). "
                         f"The block interval {'excludes' if significant else 'includes'} zero.")
            else:
                reading=(f"{symbol} {t}-session {label.replace('_',' ')} {full:.1%} full, {val:.1%} over {name}. "
                         f"The block interval {'excludes' if significant else 'includes'} zero.")
            ranks.append(dict(symbol=symbol,tenor=t,cohort=name,metric=label,full=num(full),recent=num(val),
                         delta=num(delta),change_pct=num(change),lo=num(lo),hi=num(hi),sig=significant,
                         n=int(n),neff=num(ne),end=through[k],unit=unit,reading=reading,stale=False))
        ans[name]=cells
    return ans,ranks


def _swap(o,book,t):
    av,qd,iv,_=book
    dates=o["start"];tot=[];starts=[];ends=[];quotes=[]
    win=np.full((len(dates),1),np.nan)
    if len(dates):
        # One native entry per available observation; if multiple reports arrive before a
        # holiday reopen, choose the latest one available at that entry close.
        use={}
        for i,ad in enumerate(av):
            j=int(dates.searchsorted(ad))
            if j<len(dates) and dates[j]-qd[i]<=MAX_IV_DAYS and np.isfinite(o["rv"][j]):
                use[j]=i
        for j,i in sorted(use.items()):
            tot.append(iv[i]*iv[i]-o["rv"][j]**2)
            win[j,0]=float(tot[-1]>0)
            starts.append(dates[j]);ends.append(o["end"][j]);quotes.append(qd[i])
    return dict(n=len(tot),mean_variance_pnl=num(np.mean(tot)) if tot else None,
                positive_rate=num(np.mean(np.asarray(tot)>0)) if tot else None,
                positive_hits=int(np.sum(np.asarray(tot)>0)),
                positive_neff=num(summaries(win,[0],[0],t)[0,0,2]) if tot else None,
                first_entry=iso(starts[0]) if starts else None,last_entry=iso(starts[-1]) if starts else None,
                last_expiry=iso(ends[-1]) if ends else None,iv_first=iso(min(quotes)) if quotes else None,
                iv_last=iso(max(quotes)) if quotes else None)


def _chart(o,book,t,months):
    starts,ends=o["start"],o["end"];rows=[]
    if not len(ends):return rows
    months=months[(months>=ends[0])&(months<=ends[-1]+31)]
    if not len(months):return rows
    vdates=pd.to_datetime(months.astype("datetime64[D]"))
    begin=(vdates-pd.DateOffset(years=1)).to_numpy("datetime64[D]").astype(int)
    lc=starts.searchsorted(begin);rc=ends.searchsorted(months,side="right")
    iv,iq=_match(book,months)
    lastmonth=iso(ends[-1])[:7]
    for i,stamp in enumerate(vdates):
        if stamp.strftime("%Y-%m")>lastmonth or lc[i]>=rc[i]:continue
        m=o["terminal_abs"][lc[i]:rc[i]];r=o["range"][lc[i]:rc[i]]
        m=m[np.isfinite(m)];r=r[np.isfinite(r)]
        if not len(m) and not len(r):continue
        rows.append([t,stamp.year*100+stamp.month,len(m),num(np.median(m)) if len(m) else None,
                     len(r),num(np.median(r)) if len(r) else None,num(iv[i]),
                     int(book[1][iq[i]]) if iq[i]>=0 else None])
    return rows


def _slopes(outcomes_by_t,ivbooks,cut,known_on):
    answer=[]
    for group,short,long in (("short",5,10),("gamma",21,42),("gamma",42,63),("gamma",21,63),("vega",126,252)):
        for k in ("rv","iv"):
            def series(t):
                if k=="rv":
                    o=outcomes_by_t[t];return o["end"],o["classic_rv"]
                av,qd,v,_=ivbooks[t];ok=av<=known_on
                return qd[ok],v[ok]
            ds,vs=series(short);dl,vl=series(long)
            dates,si,li=np.intersect1d(ds,dl,return_indices=True)
            slope=vs[si]-vl[li]
            keep=np.isfinite(slope);dates,slope=dates[keep],slope[keep]
            fresh=len(dates) and (k!="iv" or cut-dates[-1]<=MAX_IV_DAYS)
            c=int(dates[-1]) if len(dates) else cut
            answer.append(dict(group=group,short=short,long=long,metric=k,date=iso(c) if len(dates) else None,
                               value=num(slope[-1]) if fresh else None,
                               pct=_percentiles(slope[-1] if fresh else None,dates,slope,c)))
    return answer


def _iv_info(book,asof,known_on):
    av,qd,v,rows=book
    eligible=np.flatnonzero(av<=known_on)
    counts={"n_forward":None,"n_ndo":None,"pool_sessions":None}
    if not len(eligible):
        return dict(date=None,n=None,**counts,history_start=None,history_end=None,history_n=0,provider=None,available_date=None,status="missing")
    i=int(eligible[qd[eligible].argmax()]);r=rows[i];n=r.get("n")
    try:n=int(float(n)) if n is not None else None
    except (ValueError,TypeError):n=None
    for field in counts:
        try:
            v=int(r[field]);counts[field]=v if v>=0 else None
        except (KeyError,TypeError,ValueError):pass
    late = asof - qd[i] > MAX_IV_DAYS
    if (r.get("provider") or "").startswith("Cboe "):
        from .cboe import overdue
        late = overdue(iso(qd[i]), iso(asof))
    return dict(date=iso(qd[i]),n=n,**counts,history_start=iso(qd[eligible].min()),history_end=iso(qd[eligible].max()),
                history_n=len(eligible),provider=r.get("provider") or None,available_date=iso(av[i]),
                status="stale" if late else "current")


def _carried(symbol):
    previous=CTX.get("previous")
    if previous is None:return None
    path=previous/"assets"/(symbol+".json")
    if not path.is_file():return None
    prior=json.loads(path.read_bytes())
    if prior.get("as_of","")>iso(CTX["asof"]) or not prior.get("date"):return None
    if prior["date"]>iso(min(CTX["known"],day(CTX["clock"]))):return None
    prior.pop("build_id",None)
    # Prior publications may use terminal RV for slopes. Only a fresh rebuild
    # can restore matched histories and their close-to-close RV percentiles.
    prior["slopes"]=[s for s in prior.get("slopes",[]) if s["metric"]!="rv"]
    prior["statistics_as_of"]=prior.get("statistics_as_of") or prior["as_of"]
    prior.update(as_of=iso(CTX["asof"]),stale=True,status="carried")
    top=dict(symbol=symbol,unit=prior["unit"],date=prior["date"],stale=True,status="carried",tenors={})
    for key,d in prior["tenors"].items():
        d["provisional"]=None
        d["provisional_percentiles"]=None
        d["current"]["provisional_available"]=False
        d["iv_info"]["status"]="carried" if d["iv_info"].get("date") else "missing"
        for field in ("n_forward","n_ndo","pool_sessions"):d["iv_info"].setdefault(field,None)
        top["tenors"][key]=d["current"]
    dump(CTX["out"]/"assets"/(symbol+".json"),prior)
    return top,[]


def _one(row):
    sym=row["symbol"]; root=CTX["root"];asof=CTX["asof"];known=CTX["known"]
    invalid=False
    native=local_close_cut(row,asof,known,CTX["clock"])
    try:
        f=_book(root,row,native)
        # The source flag alone is insufficient: require that exact official bar.
        if native>asof and (not len(f) or day(f.index[-1])!=native):
            native=asof
            f=f.loc[:iso(asof)]
    except (ValueError,OSError,KeyError):
        invalid=True;native=asof
        f=pd.DataFrame(columns=["close","high","low"],index=pd.DatetimeIndex([]))
    failed=row.get("status") in {"missing","error","carried","previous_stats","invalid_input","failed"}
    # Canonical FX panels are authoritative even when a series was withdrawn.
    # A retained outcome from a different fixing has no place in this generation.
    if (not len(f) or failed) and not row.get("fx_history"):
        old=_carried(sym)
        if old is not None:return (*old,{})
    last=day(f.index[-1]) if len(f) else None;stale=bool(row.get("stale") or failed or last is None or asof-last>max(7,int(row.get("expected_lag_days") or 0)))
    unit="bp" if row.get("unit") in ("bp","bps") or row.get("asset_class")=="rates" else "%"
    status=row.get("status") or ("current" if last is not None else "unavailable")
    if invalid:status="invalid_input"
    elif last is None and not failed:status="unavailable"
    top=dict(symbol=sym,unit=unit,date=iso(last),stale=stale,status=status,tenors={})
    doc=dict(v=1,as_of=iso(asof),statistics_as_of=iso(native),symbol=sym,name=row.get("name") or sym,unit=unit,date=iso(last),stale=stale,status=status,
             source=(row.get("source") if row.get("fx_history") else row.get("provider") or row.get("source")),fixing=row.get("fixing") or None,tenors={})
    partial=None if stale else _partial(root,sym,f,asof,CTX["clock"])
    ranks=[];chart=[];obs_by={};books={};samples={}
    for t in TENORS:
        fixed=fix(t,row);book=_iv_book(CTX["iv"].get((sym,t),[]),asof)
        books[t]=book;o=outcomes(f,row,t);obs_by[t]=o
        cut=last if last is not None else asof
        inputs={} if CTX["collect_attention"] else None
        cur,pct=_snapshot(o,o,book,t,cut,asof,fixed,known,samples=inputs)
        if inputs:samples[t]=inputs
        if cur["end"] is None and last is not None:cur["end"]=iso(last)
        pp=None;ps=None
        if partial is not None:
            pf,clock,src=partial
            live=outcomes(pf,row,t);d=day(pf.index[-1])
            if len(live["end"]):
                ps,pp=_snapshot(live,o,book,t,d,asof,fixed,known)
                ps.update(provisional=True,observed_at=clock,source=src)
        cur["provisional_available"]=ps is not None
        raw_iv,_=_current_iv(book,asof,known)
        hits=_hits(o,float(raw_iv) if np.isfinite(raw_iv) else None,t,fixed,native);hits["iv_date"]=cur["iv_date"]
        evo,rank=_evolving(o,t,fixed,native,sym,unit,stale)
        ranks.extend(rank);chart.extend(_chart(o,book,t,month_ends(native)))
        doc["tenors"][str(t)]=dict(tenor=t,fixed=fixed,current=cur,provisional=ps,percentiles=pct,
                           provisional_percentiles=pp,iv_info=_iv_info(book,asof,known),hits=hits,evolving=evo,swap=_swap(o,book,t))
        top["tenors"][str(t)]=cur
    doc["slopes"]=_slopes(obs_by,books,asof,known)
    doc["chart"]=dict(columns=list(CHART_COLS),codec="gzip+base64+json",data=pack(chart))
    dump(CTX["out"]/"assets"/(sym+".json"),doc)
    return top,ranks,samples


def build(cache_root,metadata,iv_rows,as_of,out_dir,workers=3,previous=None,known_on=None,now_utc=None,
          *,attention_samples=None):
    """Build per-series payloads and return compact snapshot and rank inputs.

    Input volatilities are annual percentage points (or annual bp for rates),
    not decimals. The caller enforces source-to-underlier and tenor mappings.
    """
    root=Path(cache_root)
    if (root/"vol"/"ohlc").is_dir() and not (root/"ohlc").is_dir():root=root/"vol"
    asof=day(as_of);out=Path(out_dir)
    (out/"assets").mkdir(exist_ok=True,parents=True)
    iv=defaultdict(list)
    for r in iv_rows:
        try:iv[(r["symbol"],int(r["tenor"]))].append(r)
        except (TypeError,KeyError,ValueError):continue
    clock=pd.Timestamp(now_utc).tz_convert("UTC") if now_utc is not None else pd.Timestamp.now(tz="UTC")
    CTX.update(root=root,out=out,iv=iv,asof=asof,clock=clock,known=max(asof,min(asof+1,day(known_on) if known_on else asof)),previous=Path(previous) if previous else None)
    CTX["collect_attention"]=attention_samples is not None
    kernel()
    ordered=sorted(metadata,key=lambda r:r["symbol"])
    if workers>1 and len(ordered)>1:
        with get_context("fork").Pool(workers) as pool:
            rebuilt=list(pool.imap(_one,ordered,chunksize=1))
    else:rebuilt=list(map(_one,ordered))
    if attention_samples is not None:
        attention_samples.update({s["symbol"]:tapes for s,_,tapes in rebuilt if tapes})
    return {"assets":[s for s,_,_ in rebuilt],"evolving":[r for _,rr,_ in rebuilt for r in rr]}
