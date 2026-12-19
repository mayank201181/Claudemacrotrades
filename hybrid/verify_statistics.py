"""Audit published derived-only anchor shards independently of the production scanner.

CSV evidence contains hit counts/probabilities/strikes/errors. No price levels or
daily observations are written. Optional --reference points at pinned a37/.
"""
from __future__ import annotations
import argparse
import base64
import csv
from datetime import date
import gzip
import json
import math
from pathlib import Path
import random
import sys
import numpy as np
import pandas as pd

SEED = 20261202
CASES = (("EURUSD","up"),("USDJPY","down"),("AUDUSD","down"),("USDINR","up"),("USDKRW","up"))
RESULT = ("test","status","anchor","direction","candidate","tenor","threshold","target",
          "field_count","cell_count","max_abs_delta","detail")


def read_shard(path):
    header = json.loads(path.read_bytes())
    data = json.loads(gzip.decompress(base64.b64decode(header["data"])))
    return header,[dict(zip(header["columns"],line,strict=True)) for line in data]


def normalized(path):
    if (path/"series").is_dir():
        path=path/"series"
    if path.is_dir():
        files=sorted(path.glob("*.csv"))+sorted(path.glob("*.csv.gz"))
        pieces={}
        for f in files:
            t=pd.read_csv(f,usecols=["date","close"],float_precision="round_trip")
            if len(t):
                pieces[f.name.split(".")[0]]=pd.Series(t.close.to_numpy(), index=pd.to_datetime(t.date))
        return pd.DataFrame(pieces)
    return pd.read_csv(path,index_col=0,parse_dates=True,float_precision="round_trip")


def rate_ids(frame):
    # Yield and curve symbols end in Y, with country and integer tenor(s).
    import re
    return {s for s in frame.columns if re.fullmatch(r"(?:US|EU|DE|JP|UK|AU)\d+Y(?:\d+Y)?",s)}


def summary(label,status,header,candidate="",tenor="",threshold="",target="",k=0,n=0,err="",detail=""):
    return dict(zip(RESULT,[label,status,header["anchor"],header["direction"],candidate,tenor,threshold,target,k,n,err,detail]))


def ratios(a,b):
    return a/b if b else 0.


def rate_change(a,b):
    # Independent scalar version. Preserve true off-grid differences.
    if abs(a-round(a,4)) <= 8*sys.float_info.epsilon and abs(b-round(b,4)) <= 8*sys.float_info.epsilon:
        return round((b-a)*100, 2)/100
    return b-a


def changes(x,t,rate):
    def change(a,b):
        if a==0 and not rate:
            return None
        return rate_change(a,b) if rate else (b-a)/abs(a)*100.
    return [change(a,b) for a,b in zip(x,x[t:])]


def hit(x,side,strike,rates):
    return x is not None and side*x >= (strike/100 if rates else strike)


def fit(values,t,target,rate):
    moves=changes(values,t,rate)
    def fraction(direction,cut):
        return ratios(sum(hit(v,direction,cut,rate) for v in moves),len(moves))
    lo,hi=0.,200. if rate else 30.
    up,down=fraction(1,.01),fraction(-1,.01)
    side=1 if up>=down else -1
    if max(up,down)<=target:
        return side,.01
    for _ in range(20):
        mid=(lo+hi)/2
        hr=fraction(side,mid)
        if hr>target: lo=mid
        else: hi=mid
        if abs(hr-target)<.01: break
    return side,math.floor((lo+hi)/2*10+.5)/10


def regimes(frame):
    def above(s):
        x=s.dropna()
        v=x.rolling(50,min_periods=50).mean()
        return {day:(x[day]>avg) for day,avg in v.dropna().items()}
    def col(s):
        return frame[s] if s in frame else pd.Series(dtype=float)
    two, ten = col("US2Y").align(col("US10Y"),join="inner")
    slopes = ((d,rate_change(a,b)) for d,a,b in zip(two.index,two,ten) if pd.notna(a) and pd.notna(b))
    factors=[above(col("DXY")),above(col("SPX")),
             {day:0 if x<15 else 1 if x<=20 else 2 for day,x in col("VIX").dropna().items()},
             {day:0 if x<0 else 1 if x<=.5 else 2 for day,x in slopes}]
    latest=next((d for d in reversed(frame.index) if sum(d in f for f in factors)>=3),None)
    return {d:sum(d in f and latest in f and f[d]==f[latest] for f in factors)>=3 for d in frame.index}


def scalar(frame,regime,h,r):
    sym=h["anchor"]
    other=h["candidates"][r["ci"]]
    t,k,target=h["tenors"][r["ti"]],h["thresholds"][r["ki"]],h["targets"][r["hi"]]
    ar,cr=sym in rate_ids(frame),other in rate_ids(frame)
    sg=1 if h["direction"]=="up" else -1
    rec=pd.Timestamp(h['as_of'])-pd.DateOffset(years=1)
    native=frame[sym].dropna().tolist()
    a_move=changes(native,t,ar)
    goal=ratios(sum(hit(x,sg,k,ar) for x in a_move),len(a_move)) if target=='match' else float(target)
    joined=frame[[sym,other]].dropna()
    aa,cc=joined[sym].tolist(),joined[other].tolist()
    side,strike=fit(cc,t,goal,cr)
    ax,bx=changes(aa,t,ar),changes(cc,t,cr)
    evidence=[]
    for i,(a,b) in enumerate(zip(ax,bx)):
        if (not ar and 0 in (aa[i],aa[i+t])) or (not cr and 0 in (cc[i],cc[i+t])):continue
        evidence.append((joined.index[i],hit(a,sg,k,ar),hit(b,side,strike,cr),b*(100 if cr else 1)))
    def counts(events):
        return len(events),sum(a for _,a,_,_ in events),sum(b for _,_,b,_ in events),sum(a and b for _,a,b,_ in events)
    n,a,c,j=counts(evidence)
    n1,a1,c1,j1=counts([x for x in evidence if x[0]>=rec])
    nr,_,_,jr=counts([x for x in evidence if regime.get(x[0],False)])
    qm=np.quantile([x[3] for x in evidence if x[1]],[.25,.5,.75]) if a else [None]*3
    return dict(side=side,move=strike,target=goal,n=n,a=a,c=c,j=j,n1=n1,a1=a1,c1=c1,j1=j1,
                nr=nr,jr=jr,q25=qm[0],q50=qm[1],q75=qm[2])


def difference(x,y):
    if x is None or y is None:
        return 0. if x is None and y is None else math.inf
    return abs(x-y)


def numeric(frame,shards):
    rng=random.Random(SEED)
    out=[]
    for mode,groups in [('co_mover',("side","move","target","n","a","c","j","n1","j1","nr","jr")),
                        ('conditional',("side","move","target","n","a","c","j","n1","a1","j1","q25","q50","q75"))]:
        for h,rows in shards:
            framepart=frame.loc[h["history_start"]:h["as_of"]]
            regime=regimes(framepart)
            eligible=[r for r in rows if r["n"]>=50 and r["a"]>=10]
            for r in rng.sample(eligible,2):
                d=scalar(framepart,regime,h,r)
                errs={key:difference(d[key],r[key]) for key in groups}
                # Serialization rounding for rates, quantiles and target. Counts are exact.
                bad=[k for k in errs if errs[k]>(0 if k in ('n','a','c','j','n1','a1','j1','nr','jr','side') else 5.01e-7)]
                out.append(summary(mode,"FAIL" if bad else "PASS",h,h['candidates'][r['ci']],h['tenors'][r['ti']],
                                   h['thresholds'][r['ki']],h['targets'][r['hi']],len(groups),1,max(errs.values()),
                                   "Mismatch "+",".join(bad) if bad else f"Independent scalar recalibration. Both hits={d['j']}, anchor hits={d['a']}, windows={d['n']}."))
    return out


def parity(frame,shards,path):
    sys.path.insert(0,str(path))
    from hps.dashboard import scan
    from hps.legacy import Leg
    rate_set=rate_ids(frame)
    out=[]
    for h,rows in shards:
        cols=h["candidates"]; name=h["anchor"];tenor=63;strike=h["thresholds"][0]
        native={cols[r["ci"]]:r for r in rows if h['tenors'][r['ti']]==tenor and r['ki']==0 and h['targets'][r['hi']]=='match'}
        ref=scan(frame.loc[h['history_start']:h['as_of']],Leg(name,'above' if h['direction']=='up' else 'below',strike,name in rate_set),
                 tenor,h['lookback_years'],h['as_of'],rate_assets=rate_set,candidates=cols)
        for tab in ("comovers","table1","table2"):
            errors={};errmax=0.;nc=0
            baseline={rr["candidate"]:rr for rr in ref[tab]}
            def eligible(r):
                if tab=='comovers':return r['n']>=50
                if tab=='table1':return r['n']>=50 and r['a']>=10
                return r.get('side1') is not None and r['n1']>=20 and r['a1']>=5
            missing=set(baseline)^{s for s,r in native.items() if eligible(r)}
            if missing:errors['membership']=sorted(missing)
            for sym, rr in baseline.items():
                if sym not in native:continue
                r=native[sym]; recent=tab=='table2'; ne=r['n1'] if recent else r['n']
                ae=r['a1'] if recent else r['a'];j=r.get('jR1') if recent else r['j'];c=r.get('cR1') if recent else r['c']
                if j is None or c is None: errors.setdefault("missing_fit",[]).append(sym);continue
                source_side=r.get('side1') if recent else r['side'];source_move=r.get('move1') if recent else r['move']
                comp={"direction":(source_side,1 if rr['direction']=='above' else -1),"move":(source_move,rr['move']),
                      "target":(r['target1'] if recent else r['target'],rr['target_hr']),
                      "n":(ne,rr['n_windows']),"a":(ae,rr['anchor_hits']),"j":(j,rr['both_hits']),"c":(c,rr['candidate_hits']),
                      "joint":(ratios(j,ne),rr['joint_hr']),"conditional":(ratios(j,ae),rr['cond_hr'])}
                if not recent:
                    comp.update(q25=(r['q25'],rr['p25']),q50=(r['q50'],rr['median']),q75=(r['q75'],rr['p75']),
                                neffJ=(r['neffJ'],rr['joint_n_eff']),neffC=(r['neffC'],rr['cond_n_eff']))
                if tab=='comovers':
                    reg=ratios(r['jr'],r['nr']) if r['nr']>10 else ratios(j,ne)
                    rec=ratios(r['j1'],r['n1']) if r['n1']>20 else ratios(j,ne)
                    comp.update(regime=(reg,rr['regime_hr']),recent=(rec,rr['recent_hr']),nr=(r['nr'],rr['regime_windows']))
                else:
                    fullhits=r['jF1'] if recent else r['j']
                    rechits=r['jR1'] if recent else r['j1']
                    comp.update(full=(ratios(fullhits,r['a']),rr['full']['cond_hr']),
                                recent=(ratios(rechits,r['a1']),rr['recent']['cond_hr']))
                for field,(x,y) in comp.items():
                    delta=difference(x,y)
                    tol=5.01e-7 if field in ('move','target','q25','q50','q75','neffJ','neffC') else 1e-11
                    errmax=max(errmax,delta)
                    if delta>tol:errors.setdefault(field,[]).append(sym)
                nc+=len(comp)
            def score(r):
                if tab == 'table1':
                    return ratios(r['j'],r['a'])
                if tab == 'table2':
                    return ratios(r['jR1'],r['a1'])
                full=ratios(r['j'],r['n'])
                conditioned=ratios(r['jr'],r['nr']) if r['nr']>10 else full
                return conditioned/full if full else 1.
            # Original tab ranking (including stable ties); modern UI can re-sort on joint HR.
            rank_ref=[s for s in baseline]
            rank_got=sorted([s for s,r in native.items() if eligible(r)],key=lambda s:-score(native[s]))
            if rank_ref!=rank_got:
                errors['rank']=[f"{x}/{y}" for x,y in zip(rank_ref,rank_got) if x!=y]
            detail="; ".join(f"{k}: {','.join(v[:5])} ({len(v)})" for k,v in errors.items())
            out.append(summary("A37_"+tab,"FAIL" if errors else "PASS",h,"*",tenor,strike,"match",nc,len(baseline),
                               errmax,detail or "All eligible membership, sides, strikes, counts and HRs on the same private panel."))
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw',type=Path,required=True);p.add_argument('--anchors',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--reference',type=Path)
    args=p.parse_args()
    frame=normalized(args.raw)
    shards=[read_shard(args.anchors/f"{s}_{d}.json") for s,d in CASES]
    results=numeric(frame,shards)
    if args.reference:results.extend(parity(frame,shards,args.reference))
    with args.output.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=RESULT,lineterminator='\n');w.writeheader();w.writerows(results)
    print(f"{sum(r['status']=='PASS' for r in results)}/{len(results)} statistical verification rows passed.")
    if any(r['status']=='FAIL' for r in results):raise SystemExit(1)


if __name__=='__main__':main()
