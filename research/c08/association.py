"""Paired, nonoverlapping block resampling and circular-mask placebos.

The first variable defines the variance regime in the Forbes–Rigobon adjustment.
Dates must be ordered, and the pairing and regime clocks applied, by the caller.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.fft import rfft, irfft, next_fast_len

from panel import rng
from snapshots import DRAWS


def moments(x, y):
    """Use scaled inputs so the zero-variance tolerance is independent of units."""
    def scale(z):
        d = z.std()
        return (z-z.mean())/d if d>0 else np.zeros_like(z)
    a, b = scale(x), scale(y)
    return np.stack((np.ones(len(a)),a,b,a*a,b*b,a*b),axis=1)


def compute(s):
    n,a,b,aa,bb,ab = np.moveaxis(s,-1,0)
    with np.errstate(divide="ignore",invalid="ignore"):
        xx,yy = aa-a*a/n,bb-b*b/n
        ok = (n>=2.99999) & (xx>1e-11*n) & (yy>1e-11*n)
        r = np.where(ok,np.clip((ab-a*b/n)/np.sqrt(xx*yy),-1,1),np.nan)
        variance = np.where(ok,xx/(n-1),np.nan)
    return r,variance


def adjust(r, variance, base_variance):
    with np.errstate(divide="ignore",invalid="ignore"):
        return r/np.sqrt(r*r+(variance/base_variance)*(1-r*r))


def corr(x,y):
    if len(x)<3:
        return np.nan
    return float(compute(moments(np.asarray(x,float),np.asarray(y,float)).sum(axis=0))[0])


@lru_cache(32)
def weights(n_blocks):
    """Each row resamples the same blocks for the conditional and full estimates."""
    w = rng("blocks",n_blocks).integers(n_blocks,size=(DRAWS,n_blocks))
    i = w + np.arange(DRAWS)[:,None]*n_blocks
    return np.bincount(i.ravel(),minlength=DRAWS*n_blocks).reshape(DRAWS,n_blocks).astype(float)


def bootstrap(rows, mask, block):
    start = np.arange(0,len(mask),block)
    z = np.column_stack((rows,rows*mask[:,None]))
    bins = np.add.reduceat(z,start,axis=0)
    active = np.count_nonzero(bins[:,6])
    if active<2:
        return int(active),np.empty((0,4))
    out = weights(len(bins)) @ bins
    r0,v0 = compute(out[:,:6])
    r,v = compute(out[:,6:])
    fr = adjust(r,v,v0)
    b = np.column_stack((r,fr,r-r0,fr-r0))
    return int(active), b[np.isfinite(b).all(axis=1)]


@lru_cache(256)
def shifts(n):
    return rng("shift",n).integers(1,n,size=DRAWS)


def rotated(rows,mask):
    """Sums of moments for np.roll(mask,k). Linear convolution, then wrap."""
    n = len(mask)
    k = shifts(n)
    length = next_fast_len(2*n-1,real=True)
    a = rfft(rows.T, length, axis=1)
    b = rfft(mask.astype(float),length)
    v = irfft(a*np.conj(b),length,axis=1)
    return (v[:,k]+v[:,length-n+k]).T


def percentile(a,observed):
    lower, equal = (a<observed-1e-10).sum(), (abs(a-observed)<=1e-10).sum()
    return (lower+.5*equal)/len(a) if len(a) else np.nan


def mc_p(draws,value):
    if not len(draws) or not np.isfinite(value):
        return np.nan
    return (1+np.count_nonzero(abs(draws)>=abs(value)-1e-10))/(1+len(draws))


def conditional(x,y,mask,block):
    """Single mask over the full, label-observable paired sample."""
    x,y = np.asarray(x,dtype=float),np.asarray(y,dtype=float)
    mask = np.asarray(mask,dtype=bool)
    assert len(x)==len(y)==len(mask) and np.isfinite(x).all() and np.isfinite(y).all()
    n,n0 = int(mask.sum()),len(x)
    d = dict(n=n,n_full=n0,r_full=np.nan,r=np.nan,fr=np.nan,diff=np.nan,fr_diff=np.nan,
             var_ratio=np.nan,n_blocks=0,n_boot=0,n_null=0,
             lo=np.nan,hi=np.nan,fr_lo=np.nan,fr_hi=np.nan,diff_lo=np.nan,diff_hi=np.nan,
             fr_diff_lo=np.nan,fr_diff_hi=np.nan,null_r=np.nan,null_fr=np.nan,
             null_pct=np.nan,p_shift=np.nan,p_boot=np.nan,p=np.nan,reason="")
    if n0<3:
        return dict(d,reason="no_base")
    a = moments(x,y)
    r0,v0 = compute(a.sum(axis=0))
    d["r_full"] = float(r0)
    r,v = compute(a[mask].sum(axis=0))
    if not np.isfinite(r0) or not np.isfinite(r):
        return dict(d,reason="n_lt3" if n<3 else "constant")
    fr = adjust(r,v,v0)
    d.update(r=float(r),fr=float(fr),diff=float(r-r0),fr_diff=float(fr-r0),var_ratio=float(v/v0))
    active,draws = bootstrap(a,mask,block)
    d.update(n_blocks=active,n_boot=len(draws))
    if len(draws)>=800:
        lo, hi = np.quantile(draws,[.05,.95],axis=0)
        for name,l,h in zip(("", "fr_", "diff_", "fr_diff_"),lo,hi):
            d[name+"lo"],d[name+"hi"] = float(l),float(h)
        d["p_boot"] = mc_p(draws[:,3]-d["fr_diff"],d["fr_diff"])
    if n==n0:
        return dict(d,n_null=DRAWS,null_r=float(r0),null_fr=float(r0),null_pct=.5,
                    p_shift=1.,p=1.,reason="full")
    pr,pv = compute(rotated(a,mask))
    pf = adjust(pr,pv,v0)
    take = np.isfinite(pf)
    d["n_null"] = int(take.sum())
    if take.any():
        d.update(null_r=float(pr[take].mean()),null_fr=float(pf[take].mean()),
                 null_pct=percentile(np.abs(pf[take]-r0),abs(fr-r0)),
                 p_shift=mc_p(pf[take]-r0,fr-r0))
    if n<10 or active<5:
        d["reason"]="thin"
    elif min(d["n_boot"],d["n_null"])<800:
        d["reason"]="unstable"
    else:
        d["p"]=d["p_shift"]
    return d
