"""Independent recomputation of published Vol cells from private native bars and quotes.

Run with python -m vol.verify --cache CACHE --out PUBLISHED --work AUDIT_DIR.
Raw reports are verified separately with vol.verify_dtcc. No production estimator
or reader is imported by this module.
"""
from __future__ import annotations
import argparse
import bisect
import csv
import gzip
import json
import math
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median
import numpy as np
from dateutil.relativedelta import relativedelta

SEED=20261202
MASK=(1<<64)-1
FIELDS=("section","case","symbol","tenor","cohort","metric","expected","actual","abs_error","tolerance","status","source","detail")
CBOE={("SPX",21):"VIX",("SPX",63):"VIX3M",("SPX",126):"VIX6M",("SPX",252):"VIX1Y",
      ("NDX",21):"VXN",("RTY",21):"RVX",("DJI",21):"VXD",("EEM",21):"VXEEM",
      ("EWZ",21):"VXEWZ",("FXI",21):"VXFXI",("GLD",21):"GVZ",("USO",21):"OVX",("TLT",21):"VXTLT"}


def number(x):
    try:
        y=float(x)
        return y if math.isfinite(y) else None
    except (TypeError,ValueError):
        return None


def audit(rows,section,case,sym,T,group,metric,expected,actual,source,detail="",tol=5.2e-5):
    x,y=number(expected),number(actual)
    error=None if x is None or y is None else abs(x-y)
    ok=(error<=tol if error is not None else expected==actual)
    rows.append(dict(zip(FIELDS,(section,case,sym,T,group,metric,expected,actual,error,tol,
                                  "PASS" if ok else "FAIL",source,detail),strict=True)))


def write(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,FIELDS,lineterminator="\n");w.writeheader();w.writerows(rows)


def read_csv(path):
    with Path(path).open(newline="") as f:return list(csv.DictReader(f))


def native(cache,sym,asof):
    p=cache/"vol"/"ohlc"/(sym+".csv")
    rows=[r for r in read_csv(p) if r["date"]<=asof and number(r["close"]) is not None]
    dates=[date.fromisoformat(r["date"]) for r in rows]
    if dates!=sorted(set(dates)):raise ValueError(f"{sym} dates repeated or out of order")
    return dates,[[number(r.get(k)) for k in ("close","high","low")] for r in rows]


def split_after(dates,meta):
    result=set()
    for k in meta.get("coverage_breaks") or []:
        result.add(date.fromordinal(date(1970,1,1).toordinal()+k) if isinstance(k,int) else date.fromisoformat(k))
    gap=meta.get("backfill_gap")
    if gap:
        j=bisect.bisect_right(dates,date.fromisoformat(gap[-1]))
        if j<len(dates):result.add(dates[j])
    if meta.get("incomplete_history") or meta.get("missing_source_blocks"):
        result.update(d for a,d in zip(dates,dates[1:]) if (d-a).days>25)
    return result


def history(dates,bars,T,bp=False,breaks=()):
    """Scalar iteration from first admissible entry; the entry high/low is excluded."""
    out=[];breaks=set(breaks)
    if bp:
        bars=[[Decimal(str(x)) if number(x) is not None else None for x in bar] for bar in bars]
    for i in range(len(bars)-T):
        sub=bars[i:i+T+1];close=[r[0] for r in sub]
        first,last=close[0],close[-1]
        row=dict(start=dates[i],end=dates[i+T],terminal_abs=None,spot_move=None,
                 rv=None,classic_rv=None,range=None,parkinson=None,up=None,down=None)
        if breaks.intersection(dates[i+1:i+T+1]):
            out.append(row)
            continue
        if bp or (first>0 and last>0):
            value=float(100*abs(last-first)) if bp else 100*abs(math.log(last/first))
            row["terminal_abs"]=value
            row["rv"]=value*math.sqrt(math.pi*.5*252/T)
        if bp or first>0:
            row["spot_move"]=value if bp else 100*abs(last-first)/first
        if bp or min(close)>0:
            increments=[100*(y-x) if bp else 100*math.log(y/x) for x,y in zip(close,close[1:])]
            row["classic_rv"]=math.sqrt(252*sum(d*d for d in increments)/T)
        if (bp or first>0) and all(h is not None and l is not None and l<=c<=h for c,h,l in sub[1:]):
            high=max([first]+[h for c,h,l in sub[1:]])
            low=min([first]+[l for c,h,l in sub[1:]])
            row["range"]=float(100*(high-low)/(1 if bp else first))
            row["up"]=float(100*(high-first)/(1 if bp else first))
            row["down"]=float(100*(first-low)/(1 if bp else first))
            if bp or (high>0 and low>0):
                span=row["range"] if bp else 100*math.log(high/low)
                row["parkinson"]=span*math.sqrt(252/(T*4*math.log(2)))
        out.append(row)
    return out


def cut(asof,cohort):
    if cohort=="full":return date.min
    n=int(cohort[:-1])
    return asof-relativedelta(**({"years":n} if cohort[-1]=="Y" else {"months":n}))


def mark_series(cache,sym,T):
    spec=CBOE.get((sym,T))
    if spec:
        p=cache/"vol"/"iv"/"cboe"/(spec+".csv.gz")
        if not p.exists():return []
        with gzip.open(p,"rt",encoding="utf-8-sig",newline="") as f:rows=list(csv.DictReader(f))
        result={}
        for r in rows:
            day=datetime.strptime(r["DATE"].strip(),"%m/%d/%Y").date()
            v=number(r.get("CLOSE",r.get(spec)))
            if v and v>0:result[day]=(day+timedelta(days=1),day,v)
        return sorted(result.values())
    p=cache/"vol"/"iv"/"fx_dtcc.csv"
    if not p.exists():return []
    return sorted((date.fromisoformat(r["available_date"]),date.fromisoformat(r["date"]),float(r["iv"]))
                  for r in read_csv(p) if r["symbol"]==sym and int(r["tenor"])==T)


def known(marks,asof,available_by=None):
    pos=bisect.bisect_right(marks,(available_by or asof,date.max,math.inf))-1
    while pos>=0:
        _,trade,iv=marks[pos]
        if trade<=asof:return (trade,iv) if (asof-trade).days<=7 else None
        pos-=1
    return None


def threshold_for(T,bp,asset_class):
    t=np.array([5,21,63,126,252])
    amounts=np.array([10,25,40,60,80]) if bp else np.array([1,2,4,6,8])
    factor=1 if bp or asset_class in ("fx","forex","currency") else 2
    # Interpolate absolute barriers on the published trading-session tenor grid.
    return factor*float(np.interp(T,t,amounts))


def events(rows,k,breakeven,barrier):
    result=[]
    for r in rows:
        if k=="terminal":
            hit=r["spot_move"]>breakeven if r["spot_move"] is not None else None
        elif r["up"] is None:
            hit=None
        else:
            side,mult=k.split("_",1)
            scale=barrier*(1.5 if mult=="1_5" else 1.)
            up,down=r["up"]>=scale,r["down"]>=scale
            hit={"up":up,"down":down,"either":up or down,"inside":not(up or down)}[side]
        result.append(hit)
    return result


def effective(events,T):
    eligible=[x for x in events if x is not None]
    n=len(eligible)
    if not n:return None
    p=sum(eligible)/n
    if not 0<p<1 or n<2*T:return None
    u=np.array([0 if x is None else float(x)-p for x in events])
    weighted=float(u@u)
    for j in range(1,min(T,len(u))):
        weighted+=2*(1-j/T)*float(u[:-j]@u[j:])
    return min(n,n*n*p*(1-p)/weighted) if weighted>0 else None


def midrank(history,x):
    return None if not history or x is None else 100*(sum(z<x for z in history)+.5*sum(z==x for z in history))/len(history)


def circrand(seed):
    while True:
        seed=(seed+0x9e3779b97f4a7c15)&MASK
        z=seed
        z=((z^(z>>30))*0xbf58476d1ce4e5b9)&MASK
        z=((z^(z>>27))*0x94d049bb133111eb)&MASK
        yield z^(z>>31)


def paired_ci(values,nr,T,seed=SEED,nrep=199):
    """Directly materialize circular blocks in each disjoint stratum and take the sample median."""
    a=np.asarray([float('nan') if v is None else v for v in values],dtype=float)
    n=len(a);old=n-nr
    if min(nr,old)<2*T:return None,None
    random=circrand(seed^(n<<32)^(nr<<12)^T)
    def draw(k):
        starts=np.fromiter((next(random)%k for _ in range(math.ceil(k/T))),dtype=int)
        return ((starts[:,None]+np.arange(T))%k).ravel()[:k]
    diffs=[]
    for _ in range(nrep):
        older=a[draw(old)]
        newer=a[old+draw(nr)]
        if np.isfinite(newer).any() and np.isfinite(older).any():
            diffs.append(float(np.nanmedian(newer)-np.nanmedian(np.concatenate((older,newer)))))
    if len(diffs)<.8*nrep or min(diffs)==max(diffs):return None,None
    return tuple(float(v) for v in np.percentile(diffs,[2.5,97.5]))


def swap(history,marks,dates,T):
    by_entry={r["start"]:r for r in history}; selected={}
    for available,trade,iv in marks:
        pos=bisect.bisect_left(dates,available)
        if pos>=len(dates):continue
        entry=dates[pos]
        if entry in by_entry and by_entry[entry]["rv"] is not None and (entry-trade).days<=7 and available<=entry:
            if entry not in selected or trade>selected[entry][0]:selected[entry]=(trade,iv)
    pnl=[iv**2-by_entry[d]["rv"]**2 for d,(_,iv) in selected.items()]
    return dict(n=len(pnl),mean_variance_pnl=sum(pnl)/len(pnl) if pnl else None,
                positive_rate=sum(p>0 for p in pnl)/len(pnl) if pnl else None,
                positive_neff=effective([(v[1]**2>by_entry[d]["rv"]**2) if (v:=selected.get(d)) else None for d in by_entry],T),
                positive_hits=sum(p>0 for p in pnl),
                first_entry=str(min(selected)) if pnl else None,last_entry=str(max(selected)) if pnl else None,
                last_expiry=str(by_entry[max(selected)]["end"]) if pnl else None)


def check_dtcc(cache,clean,rows):
    source=read_csv(clean);p=cache/"vol"/"iv"/"fx_dtcc.csv"
    if not p.exists():return
    pub={(r["symbol"],r["date"]):r for r in read_csv(p) if int(r["tenor"])==21}
    dates=sorted(set.intersection(*[{r["date"] for r in source if r["pair"]==sym and int(r["count"])>=3} for sym in ("EURUSD","USDJPY","AUDUSD")]))
    if len(dates)<3:raise ValueError("Fewer than three common raw report dates")
    # Three dates span the available raw-report cohort, chosen before checking production marks.
    dates=[dates[0],dates[(len(dates)-1)//2],dates[-1]]
    for r in source:
        if r["date"] not in dates:continue
        sym=r["pair"];cell=pub.get((sym,r["date"]),{})
        url="https://pddata.dtcc.com/ppd/api/report/cumulative/cftc/"+r["file"]
        for label,pred,observed,tol in [("ATM IV annual %",100*float(r["iv"]),number(cell.get("iv")),6e-6),
                                        ("accepted ATM prints",int(r["count"]),number(cell.get("n")),0)]:
            audit(rows,"b","raw tape: "+sym+" "+r["date"],sym,21,r["date"],label,pred,observed,url,
                  "Raw NEWT/TRAD reports; backward completed-hour spot and earlier executed outrights; independent Brent inversion.",tol)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--work",type=Path,required=True);p.add_argument("--dtcc",type=Path)
    args=p.parse_args();rows=[]
    timing=args.work/"timing.json"
    known_on=date.fromisoformat(json.loads(timing.read_text())["known_on"]) if timing.exists() else None
    analyze(args.cache,args.out,rows,known_on)
    if args.dtcc:check_dtcc(args.cache,args.dtcc,rows)
    write(args.work/"independent_a45.csv",rows)
    print(json.dumps({"rows":len(rows),"failed":[r for r in rows if r["status"]!="PASS"]},default=str))
    if any(r["status"]!="PASS" for r in rows):raise SystemExit(1)


def analyze(cache,out,rows,known_on=None,selected=None):
    # Preset native assets and horizons span FX, equity, commodity ETF and sovereign rates.
    # One row per asset/tenor, with independently evaluated formulas and their data bounds.
    presets=[("EURUSD",5),("USDJPY",10),("AUDUSD",21),("USDCNH",42),("SPX",21),
             ("NDX",63),("GLD",126),("US2Y",21),("US10Y",252),("XAUUSD",5)]
    hit_specs={("EURUSD",5):("2Y","up_1"),("AUDUSD",21):("1Y","down_1_5"),
               ("SPX",21):("full","inside_1"),("GLD",126):("2Y","either_1_5"),
               ("US2Y",21):("1Y","terminal")}
    for sym,T in presets:
        if selected is not None and (sym,T) not in selected:continue
        doc=json.loads((out/"assets"/(sym+".json")).read_bytes());d=doc["tenors"][str(T)];cur=d["current"]
        global_cut=date.fromisoformat(doc["as_of"]);dates,bars=native(cache,sym,doc["as_of"])
        meta=json.loads((cache/"vol"/"metadata"/(sym+".json")).read_bytes())
        source=meta.get("url") or doc.get("source") or sym+" native candles"
        bp=doc["unit"]=="bp";br=split_after(dates,meta);h=history(dates,bars,T,bp,br)
        if not h:raise ValueError(f"No real completed {sym} {T}-session window")
        current=h[-1];case=f"{sym}/{T}"
        cutoff=current["end"];marks=[m for m in mark_series(cache,sym,T) if m[1]<=global_cut]
        def add(group,metric,expected,actual,desc="",section="a",tol=5.2e-5):
            audit(rows,section,case,sym,T,group,metric,expected,actual,source,desc,tol)
        for k in ("start","end","terminal_abs","range","rv","classic_rv","parkinson"):
            v=current[k];add("latest completed",k,str(v) if type(v) is date else v,cur[k],
                             "Actual native session close endpoints; range from subsequent bars and the entry close.")
        for k in ("terminal_abs","range"):
            for cohort in ("full","10Y","5Y","2Y","1Y"):
                hist=[r[k] for r in h if cut(cutoff,cohort)<=r["end"]<cutoff and r[k] is not None]
                cell=d["percentiles"][k][cohort]
                add(cohort,k+" percentile",midrank(hist,current[k]),cell["p"],"Strictly earlier completed observations; ties receive half weight.")
                add(cohort,k+" rank denominator",len(hist),cell["n"])
        init=known(marks,current["start"])
        availability_lag=(known_on or global_cut+timedelta(days=1))-global_cut
        now=known(marks,global_cut,global_cut+availability_lag)
        rr=(now[1]*math.sqrt(T/252)*math.sqrt(2/math.pi)/current["range"]) if current["range"] and now else None
        expected_ratios={"entry_iv":init[1] if init else None,"entry_iv_date":str(init[0]) if init else None,
                         "iv":now[1] if now else None,"iv_date":str(now[0]) if now else None,"ratio":rr,
                         "iv_rv":now[1]/current["classic_rv"] if now and current["classic_rv"] else None,
                         "entry_iv_rv":init[1]/current["classic_rv"] if init and current["classic_rv"] else None,
                         "ratio_now":current["range"]/(init[1]*math.sqrt(T/252)*math.sqrt(8/math.pi)) if init and current["range"] is not None else None}
        for k,v in expected_ratios.items():add("matched timestamps",k,v,cur[k],"Current quote uses publication cutoff. Entry quote uses window start.")
        if sym in ("SPX","AUDUSD") and T==21:
            for field,x in (("iv_rv",expected_ratios["iv_rv"]),("ratio",rr),("iv",expected_ratios["iv"])):
                day0=now[0] if now and field=="iv" else cutoff
                if field=="iv":
                    records=[(q,v) for a,q,v in marks if a<=(known_on or global_cut+timedelta(days=1)) and q<day0]
                else:
                    records=[]
                    for r in h:
                        if r["end"]>=day0:continue
                        val=None
                        if field=="iv_rv" and r["classic_rv"]:
                            q=known(marks,r["end"],r["end"]+availability_lag)
                            if q:val=q[1]/r["classic_rv"]
                        elif field=="ratio" and r["range"]:
                            q=known(marks,r["end"],r["end"]+availability_lag)
                            if q:val=q[1]*math.sqrt(T/252)*math.sqrt(2/math.pi)/r["range"]
                        if val is not None:records.append((r["end"],val))
                for group in ("full","1Y"):
                    hist=[val for when,val in records if when>=cut(day0,group)]
                    stat=d["percentiles"][field][group]
                    add(group,field+" percentile",midrank(hist,x),stat["p"],"Point-in-time IV availability and prior-only historical denominator.")
                    add(group,field+" rank denominator",len(hist),stat["n"])
        if d.get("provisional"):
            p=d["provisional"];raw=json.loads((cache/"vol"/"intraday"/(sym+".json")).read_text())
            stamp=date.fromisoformat(raw.get("date") or raw["session_date"])
            provisional=history(dates[-T:]+[stamp],bars[-T:]+[[number(raw.get(k)) for k in ("close","high","low")]],T,bp)[-1]
            for k in ("range","terminal_abs","rv"):add("in progress",k,provisional[k],p[k],"Timestamped subsequent-session observation kept separate from completed histories.")
            add("in progress","provisional flag",True,p["provisional"])
            add("in progress","observation timestamp",raw.get("observed_at") or raw.get("as_of_utc") or raw.get("timestamp"),p["observed_at"])
        if (sym,T) in hit_specs:
            cohort,k=hit_specs[sym,T];basis=d["hits"];summary=basis["cohorts"][cohort][k]
            klass=meta.get("asset_class","").lower()
            if sym in ("XAUUSD","XAGUSD","GOLD","SILVER"):klass="commodities"
            fixed=threshold_for(T,bp,klass)
            sigma=now[1]*math.sqrt(T/252) if now else fixed
            be=sigma*math.sqrt(2/math.pi) if now else fixed
            add(cohort,k+" basis","IV" if now else "FIXED",basis["basis"])
            add(cohort,k+" fixed reference",fixed,d["fixed"])
            add(cohort,k+" sigma",sigma,basis["sigma_move"])
            add(cohort,k+" breakeven",be,basis["breakeven"])
            sample=[r for r in h if r["start"]>=cut(global_cut,cohort)]
            y=events(sample,k,be,sigma);nn=sum(x is not None for x in y);nh=sum(bool(x) for x in y)
            for label,z in (("n",nn),("hits",nh),("p",nh/nn if nn else None),("neff",effective(y,T))):
                add(cohort,k+" "+label,z,summary[label],"Entry-cohort filter, matured native endpoints, strict terminal, inclusive side-specific touch. Bartlett lag T−1.")
        if sym in ("SPX","AUDUSD") and T==21:
            for k,z in swap(h,marks,dates,T).items():
                add("variance P&L",k,z,d["swap"][k],
                    "Unique native entry at or after actual quote availability. Long-run mean of entry IV² minus subsequent annual terminal-outcome variance.")
        if sym=="SPX" and T==21:
            cohort="1Y";c=d["evolving"][cohort]["range"];fixed=cut(global_cut,cohort)
            v=[r["range"] for r in h];recent=[r["range"] for r in h if r["start"]>=fixed]
            lo,hi=paired_ci(v,len(recent),T)
            d0=median(x for x in recent if x is not None)-median(x for x in v if x is not None)
            for label,x in (("lo",lo),("hi",hi),("delta",d0),("significant",bool(lo>0 or hi<0) if lo is not None else None)):
                add(cohort,label,x,c[label],f"Independent seed {SEED}, 199 paired circular bootstrap replications, T-length blocks.",section="e")
            other=paired_ci(v,len(recent),T,seed=SEED+1)
            add(cohort,"new seed moves interval",True,(lo,hi)!=other,"Second independent run with changed seed.",section="e")

    if selected is None:
        # A separate later-closed Asian session can be reported beside the global US cutoff.
        sym="ASX200"
        meta=json.loads((cache/"vol"/"metadata"/(sym+".json")).read_bytes())
        doc=json.loads((out/"assets"/(sym+".json")).read_bytes())
        day0=date.fromisoformat(doc["as_of"])
        verified=meta.get("latest_local_closed_date") if meta.get("local_close_verified") else None
        native_day=max(day0,min(known_on or day0+timedelta(days=1),date.fromisoformat(verified))) if verified else day0
        dates,bars=native(cache,sym,str(native_day))
        end=dates[-1]
        curr=doc["tenors"]["21"]["current"]
        vals=history(dates[-22:],bars[-22:],21)[-1]
        for k,x,y in (("end",str(end),curr["end"]),("terminal_abs",vals["terminal_abs"],curr["terminal_abs"]),
                       ("range",vals["range"],curr["range"]),("global cutoff",str(day0),doc["as_of"])):
            audit(rows,"a","ASX200 official local close",sym,21,"Asia session timing",k,x,y,
                  meta.get("url","Yahoo Finance"),"Latest verified local cash close and mature native 21-session window.")

if __name__=="__main__":main()
