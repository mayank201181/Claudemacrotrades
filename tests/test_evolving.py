"""Fixtures check fixed strikes, sample boundaries, nested bootstrap and stale carry."""
import base64
import gzip
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from hybrid import evolving as ev


def decode(path):
    doc=json.loads(path.read_bytes())
    values=json.loads(gzip.decompress(base64.b64decode(doc["data"])))
    return doc,[dict(zip(doc["columns"],r)) for r in values]


def independent_boot(a,b,cut,t):
    # Scalar reference, constructing the actual paired draw path (not prefix-sum operations).
    mask=(1<<64)-1
    state=ev.SEED^(len(a)<<32)^((len(a)-cut)<<12)^t
    def uint():
        nonlocal state
        state=(state+0x9e3779b97f4a7c15)&mask
        z=((state^(state>>30))*0xbf58476d1ce4e5b9)&mask
        z=((z^(z>>27))*0x94d049bb133111eb)&mask
        return z^(z>>31)
    def sample(lo,hi):
        n=hi-lo
        out=[]
        while len(out)<n:
            j=uint()%n
            out.extend(lo+(j+k)%n for k in range(min(t,n-len(out))))
        return np.asarray(out)
    cond,lift,exc,jt=[],[],[],[]
    for _ in range(ev.DRAW_COUNT):
        old,new=sample(0,cut),sample(cut,len(a))
        both=np.r_[old,new]
        def metric(idx):
            na,nb,nj=sum(a[idx]),sum(b[idx]),sum((a*b)[idx])
            return (nj*len(idx)/(na*nb) if na and nb else None,nj/na if na else None)
        lf,cf=metric(both);lr,cr=metric(new)
        if cr is not None and cf is not None: cond.append(cr-cf)
        if lr is not None and lf is not None: lift.append(lr-lf)
        if sum(a[new]):
            ex=lambda idx:sum((a*b)[idx])/len(idx)-(sum(a[idx])/len(idx))*(sum(b[idx])/len(idx))
            exc.append(ex(new)-ex(both))
            jt.append(sum((a*b)[new])/len(new)-sum((a*b)[both])/len(both))
    return np.r_[np.quantile(lift,[.025,.975]),np.quantile(cond,[.025,.975]),np.quantile(exc,[.025,.975]),np.quantile(jt,[.025,.975])]


def test_nested_bootstrap_both_strata_and_seed():
    a=np.tile([1,1,1,0,0,1,0,0,1,0],14).astype(int)
    b=np.r_[np.tile([1,0,0,1,1,1,0,0,0,0],9),np.tile([1,1,0,1,0,1,0,0,1,0],5)]
    out=ev._block_intervals(a,b,90,7)
    assert np.allclose(out,independent_boot(a,b,90,7),rtol=0,atol=1e-12)
    assert np.array_equal(out,ev._block_intervals(a,b,90,7))
    assert np.isnan(ev._block_intervals(a,b,130,7)).all()


def test_native_calendar_return_and_constant_marginal():
    days=np.array([0,1,4,5,6])
    x=np.array([1.,2.,5.,4.,8.]); y=np.array([4.,3.,9.,6.,2.])
    g=np.zeros(5,dtype=int)
    r=ev._corr_series(days,x,y,g,g,False,False,np.array([0,1,4,5,6]),np.arange(5))
    rho,n=ev._corr(r,np.array([0]),np.array([6]))
    # Calendar interval 1..4 skipped: A traded twice during B's holiday.
    use=[0,2,3]
    expected=np.corrcoef(np.diff(x)[use]/x[:-1][use],np.diff(y)[use]/y[:-1][use])[0,1]
    assert n[0]==3 and rho[0]==pytest.approx(expected)
    assert ev._metrics(40,0,12,0)==(None,None)
    assert ev._excess(100,50,60,45)==pytest.approx(.15)


def test_matured_starts_fixed_contract_monthly_counts_and_carry(tmp_path):
    raw=tmp_path/"series"; raw.mkdir()
    ds=pd.bdate_range("2017-01-02","2024-06-28")
    rng=np.random.default_rng(1234); common=rng.normal(0,.009,len(ds))
    meta=[]
    for sym in ("A","B"):
        v=100*np.exp(np.cumsum(common+rng.normal(0,.004,len(ds))))
        pd.DataFrame(dict(date=ds,close=v)).to_csv(raw/(sym+".csv"),index=False)
        meta.append(dict(symbol=sym,unit="%",asset_class="fx",status="ok",stale=False,last_date="2024-06-28"))
    first=tmp_path/"one"
    out=ev.build(raw,meta,"2024-06-28",first,{"A__B":["family"]},workers=1)
    assert out["coverage"]["cells"]==44
    assert not out["strengthening"] and not out["breaking_down"]
    h,rows=decode(first/"evolving/A_up.json")
    m21=[r for r in rows if r["ti"]==0]
    assert len(set(r["move"] for r in m21))==1
    stats=next(r for r in m21 if r["si"]==4)
    assert stats["n"]==sum((ds[:-21]>=pd.Timestamp("2024-03-28"))&(ds[21:]<=ds[-1]))
    path=Path("evolving/charts/A__B.json")
    _,chart=decode(first/path)
    for ym,mi in [(202001,pd.Timestamp("2020-01-31")),(202406,pd.Timestamp("2024-06-28"))]:
        r=next(q for q in chart if q["ord"]==0 and q["side"]==1 and q["ti"]==0 and q["month"]==ym)
        assert r["n"]==sum((ds[:-21]>=mi-pd.DateOffset(years=1))&(ds[21:]<=mi))
    (raw/"B.csv").unlink(); meta[1].update(status="carried",stale=True,error="timeout")
    second=tmp_path/"two"
    ev.build(raw,meta,"2024-07-01",second,{},workers=1,previous=first)
    h2,r2=decode(second/"evolving/A_up.json"); c2,hist2=decode(second/path)
    assert h2["candidate_status"][0]["status"]=="carried" and all(r["stale"]==1 for r in r2)
    assert c2["statistics_as_of"]=="2024-06-28" and hist2==chart
