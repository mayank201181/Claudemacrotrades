"""Independently recalculate the paired models, laggards and MA turns on seeded panels.
Run from the checked-out tree. No external fetches, raw fixtures or persistent outputs.
"""
from contextlib import redirect_stderr
from datetime import datetime, UTC, timedelta
from io import StringIO
from itertools import product
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path.cwd()))
from drivers_live import build as D, laggard as L
from drivers_live.audit import audit

SEED = 20261216
CLOCK = datetime.strptime(str(SEED),"%Y%m%d").replace(hour=23, tzinfo=UTC)
RNG = np.random.default_rng(SEED)
DATES = pd.bdate_range(end=CLOCK.date(), periods=720)


def check(actual, expected, places):
    assert actual is not None and abs(actual-expected) <= .500001*10**-places


def slope(x,y):
    a = x-x.mean()
    b = y-y.mean()
    return (a@b)/(a@a)


def ordered(series, keys):
    days = sorted(set.intersection(*(set(series[k]) for k in keys)))
    a = np.array([[series[k][d] for k in keys] for d in days])
    return days,a


def delta(q,k):
    if k in {"US2Y","UST10"}:
        return np.diff(q)*100
    if k.startswith("DIFF_") or k=="VIX":
        return np.diff(q)
    return np.diff(q)*100/q[:-1]


def inputs():
    def item(i):
        # Each input has a different calendar and endpoint.
        x = np.exp(.006*RNG.standard_normal(len(DATES)).cumsum())
        return {d:v for j,(d,v) in enumerate(zip(DATES.date,x)) if (j+i)%19!=0}
    q = {k:item(i) for i,k in enumerate([*D.YAHOO,"US2Y","EUR","JPY"])}
    for c in ("EUR","JPY"):
        q["DIFF_"+c] = {d:100*(q["US2Y"][d]-q[c][d]) for d in set(q[c])&set(q["US2Y"])}
    by_symbol = {sym:pd.Series(q[k]) for k,(_,sym,_) in D.YAHOO.items()}
    with TemporaryDirectory() as tmp, patch.multiple(D,NOW=CLOCK,yahoo=by_symbol.get,
             ust2y=lambda:pd.Series(q["US2Y"]),ecb2y=lambda:pd.Series(q["EUR"]),
             jgb2y=lambda:pd.Series(q["JPY"]),cftc_usd=lambda _:{}), \
             patch.object(D.time,"sleep",lambda _:None), redirect_stderr(StringIO()):
        doc = D.build(tmp)
        audit(Path(tmp)/"drivers.json")
    return q,doc


def drivers():
    q,d = inputs()
    pairs = models = parts = 0
    for t in d["targets"]:
        key = t["key"]
        for r in t["drivers"]:
            dkey = r["key"]
            days,p = ordered(q,[key,dkey])
            assert r["last_common"]==str(days[-1]) and dkey!=key
            x,y = delta(p[:,1],dkey),delta(p[:,0],key)
            for size in (20,60):
                check(r["corr"+str(size)],np.corrcoef(x[-size:],y[-size:])[0,1],2)
            check(r["corr60_1m_ago"],np.corrcoef(x[-81:-21],y[-81:-21])[0,1],2)
            check(r["beta60"],slope(x[-60:],y[-60:]),4)
            pairs+=1
        m = t["model"]
        keys = [key,*m["drivers"]]
        days,p = ordered(q,keys)
        assert str(days[-1])==m["to"] and str(days[-61])==m["fit_first"]
        z = np.column_stack([delta(p[:,i],k)[-60:] for i,k in enumerate(keys)])
        cent = z-z.mean(axis=0)
        y,x = cent[:,0],cent[:,1:]
        # Centred normal equations instead of design-matrix least squares.
        b = np.linalg.solve(x.T@x,x.T@y)
        check(m["r2_60"],np.sum((x@b)**2)/(y@y),2)
        w = p[-22:-1,0]/p[-22,0]
        costs = w@z[-21:,1:]*b
        check(m["act_1m"],100*(p[-1,0]/p[-22,0]-1),3)
        for i,part in enumerate(m["parts"]):
            check(part["beta"],b[i],4)
            check(part["contrib"],costs[i],3)
            parts+=1
        models+=1
    print("Generated paired 20/60 correlations, previous-month correlation and 60 beta", pairs)
    print("Centred OLS 60, dates, R² and linked 21-change totals", models,"factor contributions",parts)
    for r in d["dollar"]["rates"]:
        key = r["ccy"]
        pair = "EURUSD" if key=="EUR" else "USDJPY"
        days,p = ordered(q,[pair,"DIFF_"+key])
        assert r["fit_to"]==str(days[-1])
        usd = 1/p[:,0] if key=="EUR" else p[:,0]
        x,y = np.diff(p[:,1])[-120:],delta(usd,pair)[-120:]
        check(r["corr120"],np.corrcoef(x,y)[0,1],2)
        check(r["usd_1m"],(usd[-1]/usd[-22]-1)*100,2)
        check(r["rate_model_1m"],slope(x,y)*((usd[-22:-1]/usd[-22])@x[-21:]),2)
    print("120-session official-spread models incl exact reciprocal", len(d["dollar"]["rates"]))
    _,p = ordered(q,["DXY","SPX"])
    for size in (20,60):
        x = delta(p[:,1],"SPX")[-size:]
        y = delta(p[:,0],"DXY")[-size:]
        check(d["dollar"]["risk"]["hedge"+str(size)],-slope(x[x<0],y[x<0]),3)
    days,p = ordered(q,["DXY","SPX","UST10"])
    sell = [str(days[i]) for i in range(-20,0) if p[i,0]<p[i-1,0] and p[i,2]>p[i-1,2]
            and p[i,1]/p[i-1,1]<.995]
    assert d["dollar"]["sell_america"]["dates"]==sell
    print("Down-day betas and sell-America dates matched on common sample")


def laggards(kind):
    is_fx = kind=="%"
    names = list(L.FX if is_fx else L.RATES)
    groups = {k:("g10" if is_fx else L.RATES[k][2]) for k in names}
    signs = {k:(-1 if k.endswith("USD") else 1) for k in names}
    p = len(names)
    n = len(DATES)
    own = RNG.normal(0,.45,(n,p))
    shocks = RNG.normal(0,1,(n,1))
    shocks[-5:]=1.5
    path = (own+shocks).cumsum(axis=0)*np.linspace(.002,.01,p)
    path[-5:,0]=path[-6,0]
    levels = np.exp(path*np.array(list(signs.values()))) if is_fx else 1+path
    df = pd.DataFrame(levels,index=DATES,columns=names)
    res = L.analyse(df,kind,groups,signs if is_fx else None)
    assert len(res)==p
    # Independently difference signed levels on non-overlapping weeks.
    zlevels = np.log(levels)*np.array(list(signs.values())) if is_fx else levels
    def moves(period):
        return (zlevels[period:]-zlevels[:-period])*100
    weeks = moves(5)[-501::5]
    weeks /= weeks.std(axis=0,ddof=1)
    count = 0
    flags = 0
    for i,k in enumerate(names):
        peers = [j for j,key in enumerate(names) if i!=j and
                 (groups[key]=="g10" or groups[k]!="g10" and groups[key]=="asia")]
        beta = min(3,max(0,slope(weeks[:,peers].mean(axis=1),weeks[:,i])))
        check(res[k]["beta"],beta,10)
        for name,h in [("1w",5),("1m",21),("3m",63)]:
            ch = moves(h)[-504:]
            sd = ch.std(axis=0,ddof=1)
            basket = (ch[:,peers]/sd[peers]).mean(axis=1)
            expected = beta*basket*sd[i]
            rr = ch[:,i]-expected
            z = rr[-1]/rr.std(ddof=1)
            bz = basket[-1]/basket.std(ddof=1)
            v = res[k]["h"][name]
            for key,value in {"move":ch[-1,i],"peer":ch[-1,peers].mean(),"expected":expected[-1],
                              "resid":rr[-1],"z":z,"peer_z":bz}.items():
                check(v[key],value,9)
            expected_flag = ""
            if abs(bz)>=1 and expected[-1]!=0:
                opposite = expected[-1]*rr[-1]<0
                if abs(z)>=1.5:
                    expected_flag = "laggard" if opposite else "leader"
                elif abs(z)>=1 and opposite:
                    expected_flag = "near"
            assert v["flag"]==expected_flag
            flags += bool(v["flag"])
            count+=1
    print("Lag",kind,"weekly beta windows",p,"horizon checks",count,"nonempty flags",flags)


def turns():
    total = correct = 0
    for closes in product(range(1,4),repeat=6):
        for sign in [-1,1]:
            total+=1
            x = [n*sign for n in closes]
            # Compare integer sums instead of constructing either average.
            cross = x[5]*4>sum(x[1:5]) and x[4]*4<=sum(x[:4])
            turn = cross or x[5]>max(x[:5])
            s = pd.Series([closes[0],*closes],index=DATES[-7:])
            t = L.trigger(s,sign==1)
            correct += (t["status"]=="TRIGGERED")==turn
    print("MA5 crosses, ties and strict 5-close breakouts",correct,"of",total)
    assert correct==total


if __name__=="__main__":
    drivers()
    laggards("bp")
    laggards("%")
    turns()
