"""Changes in dependence for a single fixed, full-history-calibrated terminal contract.

All dates are observed pair labels. Published chart records summarize trailing
annual cohorts at monthly intervals and never contain individual observations.
"""
from __future__ import annotations

from collections import defaultdict
import ctypes
from functools import lru_cache
import itertools
import math
from multiprocessing import get_context
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import pandas as pd

from . import scanner
from .monitor import dump, load

TENORS = (21,63,126)
COHORTS = ("full","2Y","1Y","6M","3M")
MONTH_SPANS = (None,24,12,6,3)
DRAW_COUNT = 199
SEED = 20261202
RANK_TOP = 150  # rows kept per ranked list file (top 50 on 3 Dec 2026; 150 from 15 Dec so class filters still fill a page)
INDEX_TOP = 50  # rows embedded in evolving.json / hybrid.json
COLS = "ci ti si side move target end n a c j effJ effC rho nr dlift dcond liftlo lifthi condlo condhi dexc exclo exchi djoint jointlo jointhi stale".split()
CHART_COLS = "ord side ti month n a c j rho nr".split()
CTX = {}


@lru_cache(maxsize=1)
def _kernel():
    tmp = tempfile.TemporaryDirectory(prefix="hybrid-evolving-")
    so = Path(tmp.name)/"evolving.so"
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++17","-O3","-fPIC","-shared",
                    str(Path(__file__).with_name("evolving_kernel.cpp")),"-o",str(so)],check=True)
    fn = ctypes.CDLL(str(so)).cohort_stats
    fn.argtypes = [scanner.U8_PTR,scanner.U8_PTR,ctypes.c_int,scanner.I32_PTR,ctypes.c_int,
                   ctypes.c_int,ctypes.c_uint64,ctypes.c_int,scanner.F64_PTR]
    fn.restype = None
    fn.tempdir = tmp
    return fn


def cohort_stats(a,c,starts,t,seed=SEED):
    a,c = (np.ascontiguousarray(v,dtype=np.uint8) for v in (a,c))
    indices = np.ascontiguousarray(starts,dtype=np.int32)
    result = np.full((len(indices),14),np.nan)
    _kernel()(a,c,len(a),indices,len(indices),t,seed,DRAW_COUNT,result)
    return result


def _block_intervals(a,c,first_recent,t,seed=SEED):
    """Return lift lo/hi, conditional lo/hi and excess-joint lo/hi and joint lo/hi for reproducibility checks."""
    return cohort_stats(a,c,[first_recent],t,seed)[0,6:]


def _day(value):
    return int(pd.Timestamp(value).to_datetime64().astype("datetime64[D]").astype(int))


def _month_bounds(cutoff):
    last = pd.Timestamp(cutoff)
    periods = pd.period_range(scanner.START,last,freq="M")
    ends = periods.to_timestamp(how="end").normalize().to_numpy("datetime64[D]").astype(np.int32)
    ends[-1] = _day(last)
    starts = (pd.to_datetime(ends.astype("datetime64[D]"))-pd.DateOffset(years=1)).to_numpy("datetime64[D]").astype(np.int32)
    months = np.array([p.year*100+p.month for p in periods],dtype=int)
    return starts,ends,months


def _calibrate(moves,valid_entries,is_rate,target):
    """App .01 floor, prevalent sign, midpoint after bracket update, half-up rounding."""
    if not len(moves) or not math.isfinite(target):
        return None,None
    floor = .01/100 if is_rate else .01
    sample = moves[valid_entries]
    sign = 1 if (sample>=floor).sum()>=(sample<=-floor).sum() else -1
    levels = np.sort(sign*sample)
    def rate(strike):
        cut = strike/100 if is_rate else strike
        return (len(levels)-int(levels.searchsorted(cut)))/len(moves)
    if rate(.01)<=target:
        return sign,.01
    lo,hi = 0.,200. if is_rate else 30.
    for _ in range(20):
        mid = (lo+hi)/2
        hr = rate(mid)
        if hr>target:
            lo=mid
        else:
            hi=mid
        if abs(hr-target)<.01:
            break
    return sign,math.floor((hi+lo)*5+.5)/10


def _corr_series(days,px,py,gx,gy,ratex,ratey,native_x,native_y):
    # Both date labels must be neighboring observations in BOTH native calendars.
    x,y = scanner._changes(px,1,ratex),scanner._changes(py,1,ratey)
    ok = ((gx[:-1]==gx[1:])&(gy[:-1]==gy[1:])&np.isfinite(x)&np.isfinite(y)
          &(np.diff(native_x)==1)&(np.diff(native_y)==1))
    if not ratex: ok &= (px[:-1]>0)&(px[1:]>0)
    if not ratey: ok &= (py[:-1]>0)&(py[1:]>0)
    x,y = x[ok],y[ok]
    prefix = np.vstack((np.zeros(5),np.column_stack((x,y,x*x,y*y,x*y)).cumsum(axis=0)))
    return days[:-1][ok],days[1:][ok],prefix


def _corr(corr,from_day,end_day):
    start,end,prefix=corr
    lo=np.searchsorted(start,from_day)
    hi=np.searchsorted(end,end_day,side="right")
    lo=np.minimum(lo,hi)
    n=hi-lo
    x,y,xx,yy,xy=(prefix[hi]-prefix[lo]).T
    den=np.sqrt(np.maximum(0,n*xx-x*x)*np.maximum(0,n*yy-y*y))
    with np.errstate(invalid="ignore",divide="ignore"):
        rho=np.where((den>0)&(n>=2),(n*xy-x*y)/den,np.nan)
    return np.clip(rho,-1,1),n


def _float(v):
    return round(float(v),6) if math.isfinite(v) else None


def _metrics(n,a,c,j):
    return (j*n/(a*c) if a and c else None, j/a if a else None)


def _excess(n,a,c,j):
    """Joint hit rate minus the independence product (the 'correlation component')."""
    return j/n-(a/n)*(c/n) if n else None


def pair_overdue(a, b, end):
    """Require a usable observation through the last joint market session."""
    from datetime import date, timedelta
    from scripts.freshness import prior_close, symbol_calendar

    rows = [CTX["meta"][s] for s in (a, b)]
    if any(scanner.failed_input(m) or m.get("stale") or m.get("status") == "stale" for m in rows):
        return True
    if end == CTX["endday"]:
        return False
    calendars = []
    for m in rows:
        fixing = "" if m.get("fx_history") == "ny17-v1" else m.get("fixing") or ""
        calendars.append(symbol_calendar(m["symbol"], "hybrid", fixing))
    tomorrow = date.fromisoformat(CTX["as_of"]) + timedelta(days=1)
    expected = prior_close(tomorrow, "+".join(calendars), "daily")
    return scanner._iso(end) < expected.isoformat()


def _fresh(a,b):
    s=CTX["assets"]
    left,right=s.get(a),s.get(b)
    if left is None or right is None:
        return {},[]
    days,ia,ib=np.intersect1d(left[0],right[0],assume_unique=True,return_indices=True)
    if not len(days):
        return {},[]
    levels=[left[1][ia],right[1][ib]]
    groups=[left[5][ia],right[5][ib]]
    refs=[left,right]
    israte=[left[2],right[2]]
    eligible=[scanner._valid_levels(p,rate) for p,rate in zip(levels,israte)]
    cutoffs=CTX["cutoffs"]
    mstart,mend,months=CTX["months"]
    # Stop the chart at the last month with an actual paired observation.
    last_month=int(np.datetime_as_string(np.datetime64(int(days[-1]),"D"),unit="M").replace("-",""))
    valid_month=months<=last_month
    mstart,mend,months=mstart[valid_month],mend[valid_month],months[valid_month]
    corr=_corr_series(days,*levels,*groups,*israte,ia,ib)
    rh,nn=_corr(corr,cutoffs,np.full(len(cutoffs),CTX["endday"]))
    mr,mn=_corr(corr,mstart,mend)
    out=defaultdict(list);chart=[]
    syms=(a,b)
    for ti,t in enumerate(TENORS):
        if len(days)<t+50: continue
        covered=(groups[0][:-t]==groups[0][t:])&(groups[1][:-t]==groups[1][t:])
        entries=[v[:-t][covered] for v in eligible]
        valid=entries[0] & entries[1] & (eligible[0][t:] & eligible[1][t:])[covered]
        start,expiry=days[:-t][covered][valid],days[t:][covered][valid]
        if len(start)<50: continue
        # Daily observations and selected terminal windows share observation dates, but
        # daily rho has its own denominator and does not depend on the terminal tenor.
        dm=[scanner._changes(p,t,rate)[covered] for p,rate in zip(levels,israte)]
        g=5 if t==21 else 3
        first=start.searchsorted(cutoffs[:g]).astype(np.int32)
        me=expiry.searchsorted(mend,side="right")
        ms=np.minimum(start.searchsorted(mstart),me)
        good_chart=(me-ms>0)&(mend>=expiry[0])
        ms,me=ms[good_chart],me[good_chart]
        mm=months[good_chart].tolist()
        rr=[_float(x) for x in mr[good_chart]]
        nc=mn[good_chart].tolist()
        nchart=(me-ms).tolist()
        end=int(expiry[-1])
        stale=int(pair_overdue(a,b,end))
        for order,anchor in enumerate(syms):
            oi=1-order
            pre=25. if israte[order] else 5.
            cut=pre/100 if israte[order] else pre
            # Native anchor marginal is computed independently of the partner's holiday schedule.
            targets=refs[order][3][t][0]
            legs=(dm[order][valid],dm[oi][valid])
            for di,adir in enumerate((1,-1)):
                target=float(targets[di*2+(0 if israte[order] else 1)])
                side,strike=_calibrate(dm[oi],entries[oi],israte[oi],target)
                if side is None: continue
                aevent=adir*legs[0]>=cut
                cevent=side*legs[1]>=(strike/100 if israte[oi] else strike)
                stats=cohort_stats(aevent,cevent,first,t)
                lf,cf=_metrics(*stats[0,:4]);ef=_excess(*stats[0,:4])
                cid=CTX["ci"][anchor][syms[oi]]
                for si,row in enumerate(stats):
                    nw,na,nb,nj=map(int,row[:4])
                    l,c=_metrics(nw,na,nb,nj)
                    dl=l-lf if si and l is not None and lf is not None else math.nan
                    dc=c-cf if si and c is not None and cf is not None else math.nan
                    e=_excess(nw,na,nb,nj)
                    de=e-ef if si and e is not None and ef is not None else math.nan
                    dj=nj/nw-stats[0,3]/stats[0,0] if si and nw and stats[0,0] else math.nan
                    out[(anchor,adir)].append([cid,ti,si,side,strike,_float(target),end,nw,na,nb,nj,
                        _float(row[4]),_float(row[5]),_float(rh[si]),int(nn[si]),_float(dl),_float(dc),
                        *[_float(v) for v in row[6:10]],_float(de),*[_float(v) for v in row[10:12]],_float(dj),*[_float(v) for v in row[12:14]],stale])
                # Prefix counts produce actual trailing-year matured cohorts for every month.
                ax,cx,jx=(np.r_[0,v.cumsum(dtype=np.int32)] for v in (aevent,cevent,aevent&cevent))
                chart.extend(zip(itertools.repeat(order),itertools.repeat(adir),itertools.repeat(ti),
                                 mm,nchart,(ax[me]-ax[ms]).tolist(),(cx[me]-cx[ms]).tolist(),
                                 (jx[me]-jx[ms]).tolist(),rr,nc))
    return out,chart


def _read_old(previous,symbol,d):
    if not previous:
        return {},{}
    path=previous/"evolving"/f"{symbol}_{d}.json"
    if not path.is_file():
        return {},{}
    h,rows=scanner.load_shard(path)
    if h.get("as_of","")>CTX["as_of"] or h.get("columns")!=COLS:
        return {},{}
    by=defaultdict(list)
    for r in rows:
        by[h["candidates"][r["ci"]]].append([r[c] for c in COLS])
    return h,by


def _chart_path(root,a,b):
    return root/"evolving"/"charts"/f"{a}__{b}.json"


def _process(pair):
    a,b=pair
    current=CTX["meta"]
    previous=CTX["previous"]
    missing=any(s not in CTX["assets"] or scanner.failed_input(current[s]) for s in pair)
    old=CTX["old"]
    saved={}
    for anchor,partner in ((a,b),(b,a)):
        for ad in (1,-1):
            stored=old.get((anchor,ad),{})
            if partner in stored:
                saved[(anchor,ad)]=stored[partner]
    if missing and saved:
        rows,chart={},[]
    else:
        rows,chart=_fresh(a,b)
    def coverage(by):
        return {(key,r[1]):(r[7],r[6]) for key,v in by.items() for r in v if r[2]==0}
    older,new=coverage(saved),coverage(rows)
    incomplete=any(current[s].get("error") or current[s].get("history_sufficient") is False for s in pair)
    lost=any(k not in new or new[k][0]<v[0] or new[k][1]<v[1] for k,v in older.items())
    use_old=bool(saved) and (missing or not rows or (incomplete and lost))
    status="current"
    dated=CTX["as_of"]
    if use_old:
        rows={}
        for (anchor,ad),prev in saved.items():
            partner=b if a==anchor else a
            rows[(anchor,ad)]=[[CTX["ci"][anchor][partner],*r[1:-1],1] for r in prev]
        file=_chart_path(previous,a,b)
        doc=load(file,{})
        dated=doc.get("statistics_as_of") or doc.get("as_of") or None
        status="carried"
        chartdata=doc.get("data") or scanner._encode([])
    else:
        chartdata=scanner._encode(chart)
        if not rows:
            status="unavailable";dated=None
        elif any(r[-1] for v in rows.values() for r in v):
            status="stale"
    last=max((r[6] for v in rows.values() for r in v),default=None)
    doc=dict(v=1,as_of=CTX["as_of"],statistics_as_of=dated,a=a,b=b,end=scanner._iso(last) if last else None,
             status=status,stale=status!="current",tenors=list(TENORS),columns=CHART_COLS,
             codec="gzip+base64+json",data=chartdata)
    dump(_chart_path(CTX["stage"],a,b),doc)
    return a,b,rows,status,last


def _ranking_object(anchor,adir,b,row,full,metric,related):
    si,ti=row[2],row[1]
    conditional=metric=="conditional";excess=metric=="excess";joint=metric=="joint"
    ne=12 if conditional else 11
    if row[-1] or full[-1] or not row[7] or not full[7]: return None
    if row[10]/row[7]<.03 or full[10]/full[7]<.03: return None
    if min(row[ne] or 0,full[ne] or 0)<8: return None
    delta,lo,hi=((row[16],row[19],row[20]) if conditional else (row[21],row[22],row[23]) if excess
                 else (row[24],row[25],row[26]) if joint
                 else (row[15],row[17],row[18]))
    if delta is None or not delta or lo is None or hi is None: return None
    l0,c0=_metrics(*full[7:11]);l1,c1=_metrics(*row[7:11])
    if c0 is None or c1 is None: return None
    e0,e1=_excess(*full[7:11]),_excess(*row[7:11])
    f1,f2=((c0,c1) if conditional else (e0,e1) if excess else (full[10]/full[7],row[10]/row[7]) if joint
           else (l0,l1))
    sig = lo>0 or hi<0
    ad="up" if adir==1 else "down";bd="up" if row[3]==1 else "down"
    direction="strengthening" if delta>0 else "breaking down"
    # The direction describes change in the selected ranking statistic.
    change = (f"Conditional HR {direction}" if conditional else
              f"Excess joint {e0*100:+.1f}pp to {e1*100:+.1f}pp, {direction}" if excess else
              f"Joint HR {f1:.1%} to {f2:.1%}, {direction}" if joint else
              f"Lift {l0:.2f}× to {l1:.2f}×, {direction}")
    reading=(f"{anchor} {ad} with {b} {bd}. Conditional {c0:.1%} full, {c1:.1%} last {COHORTS[si]}. "
             f"{change}, {'significant' if sig else 'not significant'} at 95%.")
    amove=25 if CTX["meta"][anchor]["unit"]=="bp" else 5
    # Table columns (15 Dec 2026): joint, excess joint and daily return correlation, full vs recent, plus classes.
    result=dict(a=anchor,adir=ad,b=b,bdir=bd,amove=amove,bmove=row[4],tenor=TENORS[ti],
                cohort=COHORTS[si],metric=metric,full=_float(f1),recent=_float(f2),delta=delta,lo=lo,hi=hi,
                sig=bool(sig),n=row[8 if conditional else 7],neff=row[ne],end=scanner._iso(row[6]),
                related=bool(related),reading=reading,
                jf=_float(full[10]/full[7]),jr=_float(row[10]/row[7]),exf=_float(e0),exr=_float(e1),
                rf=full[13],rr=row[13],ac=CTX["meta"][anchor].get("asset_class") or "unknown",
                bc=CTX["meta"][b].get("asset_class") or "unknown")
    payoff=(tuple(sorted(((anchor,ad,amove),(b,bd,row[4])))) if not conditional else (anchor,ad,b,bd))
    return result,payoff


def _offer(bucket,record,key):
    """Keep deterministic top rows, suppressing equal reversed payoffs for symmetric lift."""
    order=(-abs(record["delta"]),record["a"],record["adir"],record["b"])
    if key in bucket and bucket[key][0]<=order: return
    if len(bucket)>=RANK_TOP and key not in bucket:
        worst=max(bucket,key=lambda k:bucket[k][0])
        if bucket[worst][0]<=order: return
        del bucket[worst]
    bucket[key]=(order,record)


def _rank_lists(collection,tenor,cohort,metric,mode,top=RANK_TOP):
    def side(direction):
        block=collection[tenor,cohort,metric,mode,direction]
        return [r for key,r in sorted(block.values(),key=lambda v:v[0])][:top]
    return {k:side(k) for k in ("strengthening","breaking_down")}


def build(raw,meta,as_of,stage,mechanical,workers=2,previous=None):
    """Return the derived global index; write lazy ranks, all anchors and pair charts."""
    stage=Path(stage); previous=Path(previous) if previous else None
    as_of=str(as_of)[:10]
    prior=load(previous/"hybrid.json",{}) if previous else {}
    old_meta={r["symbol"]:r for r in prior.get("universe",[])}
    metadata,books,_,_=scanner._setup(raw,meta,as_of,old_meta)
    syms=sorted(metadata);allpairs=list(itertools.combinations(syms,2))
    ci={s:{x:i for i,x in enumerate(v for v in syms if v!=s)} for s in syms}
    cutoffs=np.array([_day(scanner.START)]+[_day(pd.Timestamp(as_of)-pd.DateOffset(months=m))
                                           for m in MONTH_SPANS[1:]],dtype=np.int32)
    CTX.update(assets=books,meta=metadata,as_of=as_of,endday=_day(as_of),stage=stage,previous=previous,
               ci=ci,cutoffs=cutoffs,months=_month_bounds(as_of))
    old={}
    if previous and (previous/"evolving").is_dir():
        for s in syms:
            for d,ad in (("up",1),("down",-1)):
                _,rows=_read_old(previous,s,d)
                if rows:old[(s,ad)]=rows
    CTX["old"]=old
    _kernel()
    aggregated=defaultdict(list); statuses=defaultdict(list);ranks=defaultdict(dict);totals=defaultdict(int)
    pair_count=cell_count=fresh_count=0
    def gather(iterator):
        nonlocal pair_count,cell_count,fresh_count
        for a,b,part,status,last in iterator:
            if part:pair_count+=1
            if status=="current":fresh_count+=1
            for left,right in ((a,b),(b,a)):
                statuses[left].append((ci[left][right],status,scanner._iso(last) if last else None))
            related=mechanical.get(a+"__"+b,[])
            for (anchor,ad),records in part.items():
                bname=b if anchor==a else a
                aggregated[anchor,ad].extend(records);cell_count+=len(records)
                full={r[1]:r for r in records if r[2]==0}
                for r in records:
                    if r[2]==0:continue
                    for metric in ("lift","conditional","excess","joint"):
                        hit=_ranking_object(anchor,ad,bname,r,full[r[1]],metric,related)
                        if hit is None:continue
                        value,key=hit
                        rank_key=(value["tenor"],value["cohort"],metric)
                        direction="strengthening" if value["delta"]>0 else "breaking_down"
                        _offer(ranks[(*rank_key,"all",direction)],value,key)
                        totals[(*rank_key,"all",direction)]+=1
                        if not related:
                            _offer(ranks[(*rank_key,"unrelated",direction)],value,key)
                            totals[(*rank_key,"unrelated",direction)]+=1
    if workers>1 and len(allpairs)>1:
        with get_context("fork").Pool(workers) as pool:
            gather(pool.imap_unordered(_process,allpairs,chunksize=2))
    else:
        gather(map(_process,allpairs))
    for anchor in syms:
        cand=sorted(ci[anchor]); by_status=sorted(statuses[anchor])
        row_status=[dict(status=st,end=end) for _,st,end in by_status]
        for di,sign in enumerate((1,-1)):
            direction="up" if sign==1 else "down"
            rows=sorted(aggregated[anchor,sign],key=lambda r:r[:3])
            unit="bp" if metadata[anchor]["unit"]=="bp" else "%"
            doc=dict(v=1,as_of=as_of,anchor=anchor,direction=direction,unit=unit,anchor_move=25 if unit=="bp" else 5,
                     candidates=cand,candidate_status=row_status,tenors=list(TENORS),cohorts=list(COHORTS),
                     columns=COLS,codec="gzip+base64+json",data=scanner._encode(rows))
            dump(stage/"evolving"/f"{anchor}_{direction}.json",doc)
    for ti,t in enumerate(TENORS):
        for si in range(1,5 if t==21 else 3):
            for metric in ("lift","conditional","excess","joint"):
                c=COHORTS[si]
                # counts = qualifying rows before the top-N cut (orientations, not unique pairs).
                counts={mode:{d:totals[(t,c,metric,mode,d)] for d in ("strengthening","breaking_down")} for mode in ("unrelated","all")}
                doc=dict(v=1,as_of=as_of,tenor=t,cohort=c,metric=metric,counts=counts,
                         **{mode:_rank_lists(ranks,t,c,metric,mode) for mode in ("unrelated","all")})
                dump(stage/"evolving"/"ranks"/f"{t}_{c}_{metric}.json",doc)
    coverage=dict(symbols=len(syms),unordered_pairs=len(allpairs),pairs_with_stats=pair_count,
                  current_pairs=fresh_count,related_pairs=len(mechanical),cells=cell_count)
    summary=dict(v=1,as_of=as_of,tenors=list(TENORS),cohorts=list(COHORTS),metrics=["excess","joint","conditional","lift"],
                 defaults=dict(tenor=21,cohort="1Y",metric="excess",related=False),draws=DRAW_COUNT,seed=SEED,
                 coverage=coverage,**_rank_lists(ranks,21,"1Y","excess","unrelated",INDEX_TOP))
    dump(stage/"evolving.json",summary)
    return summary
