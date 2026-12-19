"""Independently audit A44 publication from the private source history and trade tape.

The checks read published strikes directly. Counts, fractions, joint probability,
HAC covariance and Monte Carlo verification are computed outside production code.
"""
from __future__ import annotations
import argparse
import base64
import csv
import gzip
import itertools
import json
import math
import random
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import median
import numpy as np
import pandas as pd
from scipy.integrate import quad
from scipy.special import ndtr, log_ndtr

SEED=20261202


def load(path):
    return json.loads(Path(path).read_text())


def unpack(doc):
    vals=json.loads(gzip.decompress(base64.b64decode(doc["data"])))
    return [dict(zip(doc["columns"],row,strict=True)) for row in vals]


def normal_joint(sa,sb,sc,a,b,days,sign_a,sign_b,k_a,k_b,drift_a=0.,drift_b=0.):
    """Check terminal spot levels using the Plackett correlation integral. k is % magnitude,
    sigma annualised as fraction, and drift is the tenor's log-forward/spot.
    Recover quote orientation from currency tokens; the third leg has no USD.
    """
    non_usd_a=a.replace("USD","")
    non_usd_b=b.replace("USD","")
    if len(non_usd_a)!=3 or len(non_usd_b)!=3 or non_usd_a==non_usd_b:
        raise ValueError("Require distinct USD bilaterals")
    # USD-per-foreign representation makes the cross a difference of the two variables.
    canonical=(sa*sa+sb*sb-sc*sc)/(2*sa*sb)
    rho=canonical*(1 if a.endswith("USD")==b.endswith("USD") else -1)
    if abs(rho)>1+1e-12:raise ValueError("Inconsistent ATM variance triangle")
    rho=max(-1.,min(1.,rho))
    T=days/365
    def cutoff(s,k,sgn,drift):
        return sgn*(math.log1p(sgn*k/100)-drift+0.5*s*s*T)/(s*math.sqrt(T))
    za=cutoff(sa,k_a,sign_a,drift_a);zb=cutoff(sb,k_b,sign_b,drift_b)
    signed=rho*sign_a*sign_b
    if signed>=1-1e-12:prob=ndtr(-max(za,zb))
    elif signed<=-1+1e-12:prob=max(0,ndtr(-zb)-ndtr(za))
    else:
        # Integrate dPhi2/drho from the independent copula using rho=sin(theta).
        # The producer instead integrates a conditional Gaussian over a price tail.
        def f(theta):
            r=math.sin(theta)
            exponent=(za- r*zb)**2/(math.cos(theta)**2)+zb**2
            return math.exp(-exponent/2)/(2*math.pi)
        independent=ndtr(-za)*ndtr(-zb)
        prob=independent+quad(f,0,math.asin(signed),epsabs=2e-14,epsrel=2e-12)[0]
        if signed<0 and prob<1e-6*independent:
            # Strongly opposed far tails cancel two nearly equal terms. Use a positive
            # quadrature with fixed Gauss–Legendre nodes and a log normal CDF for this case.
            nodes,w=np.polynomial.legendre.leggauss(128)
            width=max(16.,abs(za)+16.)
            z=za+width*(nodes+1)/2
            log_integrand=-z*z/2-math.log(2*math.pi)/2+log_ndtr((signed*z-zb)/math.sqrt(1-signed*signed))
            prob=width/2*np.dot(w,np.exp(log_integrand))
    return rho,float(prob)


def load_observations(cache,sym):
    root=Path(cache)
    if (root/"series").is_dir():root=root/"series"
    table=pd.read_csv(root/(sym+".csv"),usecols=["date","close"],float_precision="round_trip")
    values=table.set_index(pd.DatetimeIndex(table["date"]))["close"].sort_index()
    if not values.index.is_unique:raise ValueError(f"Duplicate date for {sym}")
    return values


def change(x,y,unit):
    if unit!="bp":
        return 100*((y-x)/np.abs(x))
    # Score published basis-point strikes in bp, independently of scanner calibration.
    quoted=lambda v:np.abs(v-np.round(v,4))<=8*np.finfo(float).eps
    bp=100*(y-x)
    return np.where(quoted(x)&quoted(y),np.round(bp,2),bp)


def hac_neff(a,c,h):
    # Evaluate the sum of autocovariances with Bartlett weights directly.
    n=len(a);k=int(a.sum());j=a*c
    def value(residual,pop,denom):
        if not (n>=2*h and 0<pop<1) or denom<=0:return None
        variance=float(np.dot(residual,residual))
        for lag in range(1,min(h,n)):
            variance+=2*(1-lag/h)*float(np.dot(residual[lag:],residual[:-lag]))
        return min(denom,denom*denom*pop*(1-pop)/variance) if variance>1e-15 else None
    pj=float(j.mean())
    pc=float(j.sum()/k) if k else 0.
    return value(j-pj,pj,n),value(j-pc*a,pc,k)


def date_offset(end,span):
    return end-{"2Y":pd.DateOffset(years=2),"1Y":pd.DateOffset(years=1),
                "6M":pd.DateOffset(months=6),"3M":pd.DateOffset(months=3)}[span]


def thresholds(vals,forward,unit):
    return change(vals[:-forward],vals[forward:],unit)


def get_windows(left,right,h,as_of,unit_a,unit_b,anchor_side,partner_side,ka,kb,span):
    levels=pd.concat([left.rename("a"),right.rename("b")],axis=1,join="inner").sort_index()
    levels=levels.loc["2005-01-01":as_of].dropna()
    dates=levels.index
    x,y=levels.a.to_numpy(),levels.b.to_numpy()
    eligible=np.ones(len(dates[:-h]),dtype=bool)
    if unit_a!="bp":eligible&=(x[:-h]!=0)&(x[h:]!=0)
    if unit_b!="bp":eligible&=(y[:-h]!=0)&(y[h:]!=0)
    delta_a=thresholds(x,h,unit_a);delta_b=thresholds(y,h,unit_b)
    eligible&=np.isfinite(delta_a)&np.isfinite(delta_b)
    entries=dates[:-h][eligible];ends=dates[h:][eligible]
    events_a=(anchor_side*delta_a[eligible]>=ka).astype(float)
    events_b=(partner_side*delta_b[eligible]>=kb).astype(float)
    mask=np.ones(len(entries),dtype=bool) if span=="full" else entries>=date_offset(pd.Timestamp(as_of),span)
    aa,cc=events_a[mask],events_b[mask]
    return aa,cc,entries,ends,events_a,events_b,levels


def probabilities(aa,bb):
    n=len(aa);a=int(aa.sum());c=int(bb.sum());j=int(np.dot(aa,bb))
    return {"n":n,"a":a,"c":c,"j":j,"pa":a/n if n else None,"pc":c/n if n else None,
            "joint":j/n if n else None,"independent":a*c/(n*n) if n else None,
            "lift":j*n/(a*c) if a*c else None,"conditional":j/a if a else None}


def reaggregate_tape(path):
    """Per execution date + exact expiry + currency notation A2 accepted IV medians."""
    vols=defaultdict(list)
    with gzip.open(path,"rt") if str(path).endswith(".gz") else open(path) as f:
        for trade in csv.DictReader(f):
            iv=float(trade["iv"]);delta=abs(float(trade["delta"]))
            if .35<=delta<=.65 and math.isfinite(iv) and iv>0:
                vols[(trade["date_utc"],trade["expiry"],trade["pair"])].append(iv)
    return {key:(float(median(series)),len(series)) for key,series in vols.items() if len(series)>=3}

def independent_ci(aa,cc,first,t,seed=SEED,draws=199):
    """Generate explicit row-index samples. The production implementation uses C++ prefix sums."""
    n=len(aa); nr=n-first
    if first<2*t or nr<2*t or not (aa[first:].sum()>0 and cc[first:].sum()>0):
        return [None]*4
    state=seed^(n<<32)^(nr<<12)^t
    mask=(1<<64)-1
    def next_u64():
        nonlocal state
        state=(state+0x9e3779b97f4a7c15)&mask
        z=state
        z=((z^(z>>30))*0xbf58476d1ce4e5b9)&mask
        z=((z^(z>>27))*0x94d049bb133111eb)&mask
        return z^(z>>31)
    def indices(size,off):
        starts=np.array([next_u64()%size for _ in range(math.ceil(size/t))],dtype=int)
        return ((starts[:,None]+np.arange(t))%size).ravel()[:size]+off
    diffs={"lift":[],"conditional":[]}
    for _ in range(draws):
        early=indices(first,0);recent=indices(nr,first);full=np.concatenate((early,recent))
        metrics=[probabilities(aa[ix],cc[ix]) for ix in (full,recent)]
        for k in diffs:
            full_value,recent_value=(r[k] for r in metrics)
            if recent_value is not None and full_value is not None:
                diffs[k].append(recent_value-full_value)
    result=[]
    for vals in diffs.values():
        q=np.quantile(vals,[.025,.975]).tolist() if len(vals)>=.8*draws and max(vals)>min(vals) else [None,None]
        result.extend(q)
    return result


def daily_rho(left,right,asof,span,unit_a,unit_b):
    cutoff=pd.Timestamp("2005-01-01") if span=="full" else date_offset(pd.Timestamp(asof),span)
    def moves(prices,unit):
        p=prices.loc["2005-01-01":asof]
        start,end=p.index[:-1],p.index[1:]
        x=p.to_numpy()[:-1];y=p.to_numpy()[1:]
        ok=(start>=cutoff)&np.isfinite(x)&np.isfinite(y)
        if unit!="bp":ok&=(x>0)&(y>0)
        return pd.Series(change(x[ok],y[ok],unit),index=pd.MultiIndex.from_arrays([start[ok],end[ok]]))
    aligned=pd.concat([moves(left,unit_a),moves(right,unit_b)],axis=1,join="inner").dropna()
    return (float(aligned.iloc[:,0].corr(aligned.iloc[:,1])) if len(aligned)>1 else None),len(aligned)


class Ledger:
    def __init__(self):self.rows=[]
    def verify(self,component,cell,measure,expected,actual,tol=0.,source="real published row"):
        def clean(v):
            if v is None or isinstance(v,(int,float,np.number)) and not math.isfinite(v):return None
            return v
        expected,actual=clean(expected),clean(actual)
        err=None
        if isinstance(expected,(int,float,np.number)) and isinstance(actual,(int,float,np.number)):
            err=abs(float(expected)-float(actual));ok=err<=tol
        else:ok=expected==actual
        self.rows.append(dict(component=component,cell=cell,measure=measure,expected=expected,
                              actual=actual,error=err,tolerance=tol,status="PASS" if ok else "FAIL",evidence=source))
    def unavailable(self,component,cell,reason):
        self.rows.append(dict(component=component,cell=cell,measure="coverage",expected=None,
                              actual=None,error=None,tolerance=None,status="UNAVAILABLE",evidence=reason))
    def save(self,path):
        with Path(path).open("w",newline="") as f:
            w=csv.DictWriter(f,self.rows[0].keys(),lineterminator="\n");w.writeheader();w.writerows(self.rows)


# Prespecified checks span every cohort, useful holiday contrasts, negative rate changes,
# two anchor directions, and the long, medium and short holding period. If a slim export
# lacks an anchor, substitute deterministically from the actual candidate shards provided.
DESIRED=(("EURUSD","up","XAUUSD",21,"full"),("EURUSD","down","US10Y",21,"1Y"),
         ("AUDUSD","down","N225",21,"3M"),("USDJPY","down","BRENT",21,"6M"),
         ("USDCNH","up","USDKRW",63,"1Y"),("XAUUSD","up","AUDUSD",126,"2Y"),
         ("US10Y","down","VIX",63,"2Y"),("US2Y","up","USDJPY",126,"full"),
         ("USDINR","up","XAUUSD",21,"1Y"),("USDKRW","up","EURUSD",63,"full"))


def evolving_checks(root,raw,ledger):
    from functools import lru_cache
    index=load(root/"hybrid.json")
    meta={r["symbol"]:r for r in index["universe"]}
    asof=index["as_of"]
    @lru_cache(None)
    def series(sym):return load_observations(raw,sym)
    @lru_cache(None)
    def shard(anchor,direction):
        doc=load(root/"evolving"/(anchor+"_"+direction+".json"))
        return doc,unpack(doc)
    first_boot=None;chosen=set();chart_checked=False
    available=sorted((root/"evolving").glob("*_*.json"))
    for idx,(anchor,direction,b,t,span) in enumerate(DESIRED):
        if not (root/"evolving"/(anchor+"_"+direction+".json")).exists() and available:
            anchor,direction=available[idx%len(available)].stem.rsplit("_",1)
        doc,rows=shard(anchor,direction)
        possible=[r for r in rows if doc["tenors"][r["ti"]]==t and doc["cohorts"][r["si"]]==span and r["n"]]
        preferred=[r for r in possible if doc["candidates"][r["ci"]]==b]
        if not preferred:
            possible=[r for r in possible if doc["candidates"][r["ci"]]!=anchor]
            if not possible:
                ledger.unavailable("Evolving",str((anchor,direction,b,t,span)),"No eligible published row.");continue
            preferred=[possible[(SEED+idx)%len(possible)]]
        row=preferred[0];b=doc["candidates"][row["ci"]]
        key=f"{anchor} {direction}/{b}/{t}/{span}"
        chosen.add(key)
        ua,ub=meta[anchor]["unit"],meta[b]["unit"]
        aa,bb,entries,ends,fulla,fullb,_=get_windows(series(anchor),series(b),t,asof,ua,ub,
                1 if direction=="up" else -1,row["side"],doc["anchor_move"],row["move"],span)
        metrics=probabilities(aa,bb);full=probabilities(fulla,fullb)
        rho,nr=daily_rho(series(anchor),series(b),asof,span,ua,ub)
        end_day=(ends[-1]-pd.Timestamp("1970-01-01")).days
        for field,exp in {**{k:metrics[k] for k in ("n","a","c","j")},"nr":nr,"end":end_day}.items():
            ledger.verify("Evolving",key,field,exp,row[field])
        n,a_cnt,c_cnt,j=(row[k] for k in ("n","a","c","j"))
        published={"pa":a_cnt/n if n else None,"pc":c_cnt/n if n else None,
                   "joint":j/n if n else None,"independent":a_cnt*c_cnt/(n*n) if n else None,
                   "lift":j*n/(a_cnt*c_cnt) if a_cnt*c_cnt else None,
                   "conditional":j/a_cnt if a_cnt else None}
        for k in published:ledger.verify("Evolving",key,k,metrics[k],published[k],1e-12)
        e1,e2=hac_neff(aa,bb,t)
        for field,exp in (("rho",rho),("effJ",e1),("effC",e2)):
            ledger.verify("Evolving",key,field,exp,row[field],1e-6)
        for field,kind in (("dlift","lift"),("dcond","conditional")):
            difference=metrics[kind]-full[kind] if span!="full" and full[kind] is not None and metrics[kind] is not None else None
            ledger.verify("Evolving",key,field,difference,row[field],1e-6)
        if span!="full" and first_boot is None and row["liftlo"] is not None:
            first_boot=(fulla,fullb,len(fulla)-len(aa),t,row,key)
        chart_path=root/"evolving"/"charts"/("__".join(sorted([anchor,b]))+".json")
        if not chart_checked and chart_path.is_file():
            chart=load(chart_path)
            ord_index=0 if chart["a"]==anchor else 1
            chart_rows=[x for x in unpack(chart) if x["ord"]==ord_index and x["side"]==(1 if direction=="up" else -1)
                        and chart["tenors"][x["ti"]]==t]
            # Audit an interior month, independently truncating the quotes at its month-end.
            if len(chart_rows)>6:
                g=chart_rows[len(chart_rows)//2]
                y,m=divmod(g["month"],100)
                month_end=(pd.Timestamp(year=y,month=m,day=1)+pd.offsets.MonthEnd(0)).date().isoformat()
                args=(series(anchor),series(b),t,month_end,ua,ub,1 if direction=="up" else -1,row["side"],
                      doc["anchor_move"],row["move"],"1Y")
                qa,qb,*_=get_windows(*args)
                q=probabilities(qa,qb)
                rho,nr=daily_rho(series(anchor),series(b),month_end,"1Y",ua,ub)
                for k,v in {**{k:q[k] for k in ("n","a","c","j")},"rho":rho,"nr":nr}.items():
                    ledger.verify("rolling_chart",key+" cutoff "+month_end,k,v,g[k],1e-6)
                chart_checked=True
    ledger.verify("Evolving","coverage","distinct real cells",10,len(chosen))
    if first_boot:
        a,b,at,t,r,key=first_boot
        one=independent_ci(a,b,at,t);two=independent_ci(a,b,at,t)
        for i,f in enumerate(("liftlo","lifthi","condlo","condhi")):
            ledger.verify("bootstrap",key,f,one[i],r[f],1e-6)
            ledger.verify("bootstrap",key,f+" repeated seed",one[i],two[i])
    else:ledger.unavailable("bootstrap","real cell","No eligible interval in supplied shards.")


def option_checks(root,marks,tape,ledger):
    all_rows=[]
    for f in sorted((root/"implied").glob("*.json")):
        all_rows.extend(load(f)["rows"])
    genuine=[r for r in all_rows if r["status"]=="ok" and r["implied_joint"] is not None]
    if not genuine:
        ledger.unavailable("implied","five current real cells","No published contemporaneous triangle supports the pricing comparison.")
        from .implied import joint as production_joint
        # Dated real tape and matched contract strikes, outside current eligibility.
        for r in all_rows:
            if r.get("rho") is None or r.get("bmove") is None or r.get("status")!="stale":continue
            if r.get("bdir")=="down" and r["bmove"]>=100:continue
            r=r.copy();r["implied_joint"]=production_joint(r["adir"],r["bdir"],r["amove"],r["bmove"],
                    r["iv_a"],r["iv_b"],r["rho"],r["t_years"])
            r["validation_replay"]=True;genuine.append(r)
    rng=random.Random(SEED);rng.shuffle(genuine)
    # Prefer diversity of triangles before reusing an economic triple in other orientations.
    seen=set();diverse=[];others=[]
    for r in genuine:
        k=(r["cross"],r["quote_date"],r["expiry"])
        (others if k in seen else diverse).append(r);seen.add(k)
    selected=(diverse+others)[:5]
    for r in selected:
        day=(date.fromisoformat(r["expiry"])-date.fromisoformat(r["quote_date"])).days
        a,b=r["a"],r["b"]
        key=f"{a} {r['adir']}/{b} {r['bdir']}/{r['tenor']}/{r['quote_date']}"
        args=(r["iv_a"],r["iv_b"],r["iv_cross"],a,b,day,1 if r['adir']=="up" else -1,
              1 if r['bdir']=="up" else -1,r['amove'],r['bmove'])
        corr,p=normal_joint(*args)
        classification="implied_historical_replay" if r.get("validation_replay") else "implied"
        ledger.verify(classification,key,"signed rho",corr,r["rho"],1e-8)
        ledger.verify(classification,key,"ACT/365",day/365,r["t_years"],1e-8)
        ledger.verify(classification,key,"spot joint probability",p,r["implied_joint"],max(2e-15,p*1e-8))
        if r["forward_ratio_a"] and r["forward_ratio_b"]:
            _,pf=normal_joint(*args,math.log(r["forward_ratio_a"]),math.log(r["forward_ratio_b"]))
            ledger.verify(classification,key,"forward joint probability",pf,r["forward_joint"],1e-8)
        for cohort in ("full","2y","1y"):
            if r["realised_"+cohort] is not None and r.get("gap_"+cohort) is not None:
                ledger.verify(classification,key,"gap "+cohort,p-r["realised_"+cohort],r["gap_"+cohort],1e-8)
    ledger.verify("implied_historical_replay" if selected and selected[0].get("validation_replay") else "implied","coverage","real price comparisons",5,len(selected))
    exact=reaggregate_tape(tape) if tape else {}
    evidence={}
    for m in marks:
        with open(m) as f:
            for x in csv.DictReader(f):evidence[(x["date"],x["expiry"],x["pair"])]=(float(x["iv"]),int(x["n"]))
    seen=set()
    # Historical stale records still qualify for historical triangle consistency checks, with dated status.
    pool=diverse+[r for r in all_rows if r.get("rho") is not None]
    def legs(r):
        return [(r['quote_date'],r['expiry'],s) for s in (r["a"],r["b"],r["cross"])]
    pool.sort(key=lambda r:0 if r.get("status")=="ok" else 1)
    for r in pool:
        triple=(r["quote_date"],r["expiry"],r["cross"])
        if triple in seen:continue
        keys=legs(r)
        from_tape=r.get("spot_timing")=="a2_containing_hour" and all(k in exact for k in keys)
        if not from_tape and not all(k in evidence for k in keys):continue
        subset=[(exact if from_tape else evidence)[k] for k in keys]
        seen.add(triple)
        key="/".join(triple)
        for (iv,n),tag in zip(subset,("a","b","cross")):
            which="Raw accepted ATM print median" if from_tape else "Dated completed-hour DTCC aggregate input"
            ledger.verify("triangle",key,"annualized IV "+tag,iv,r["iv_"+tag],1e-8,which)
            ledger.verify("triangle",key,"ATM contract print count "+tag,n,r["n_"+tag],0,which)
        implied_rho,_=normal_joint(*(x[0] for x in subset),r['a'],r['b'],
                (date.fromisoformat(r['expiry'])-date.fromisoformat(r['quote_date'])).days,1,1,0.,0.)
        ledger.verify("triangle",key,"signed rho from three source vols",implied_rho,r["rho"],1e-8)
        if len(seen)==3:break
    ledger.verify("triangle","coverage","distinct dated triangles",3,len(seen))
    archives=[r for r in all_rows if r.get("spot_timing")=="a2_containing_hour" and r.get("rho") is not None
              and all(k in exact for k in legs(r))]
    hist=set()
    for r in archives:
        tri=(r["quote_date"],r["expiry"],r["cross"])
        if tri in hist:continue
        hist.add(tri)
        key="/".join(tri)
        for k,tag in zip(legs(r),("a","b","cross")):
            val,count=exact[k]
            ledger.verify("archived_ATM_prints",key,"median "+tag,val,r["iv_"+tag],1e-8,"Raw accepted ATM print median")
            ledger.verify("archived_ATM_prints",key,"n "+tag,count,r["n_"+tag],0,"Raw accepted ATM print count")
        if len(hist)==3:break


def main():
    import sys
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out",type=Path,required=True,help="Published data root")
    cli.add_argument("--cache",type=Path,required=True,help="Frozen private series directory")
    cli.add_argument("--atm-prints",type=Path,help="A2 accepted print CSV or CSV.GZ")
    cli.add_argument("--marks",type=Path,action="append",default=[])
    cli.add_argument("--checks",type=Path,required=True)
    opts=cli.parse_args()
    ledger=Ledger()
    evolving_checks(opts.out,opts.cache,ledger)
    option_checks(opts.out,opts.marks,opts.atm_prints,ledger)
    ledger.save(opts.checks)
    failures=[r for r in ledger.rows if r["status"]!="PASS"]
    if failures:print(failures[:4],file=sys.stderr)
    return int(bool(failures))


if __name__=="__main__":
    raise SystemExit(main())
