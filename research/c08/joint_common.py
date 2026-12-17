"""DESCRIPTIVE: conditional terminal counts, signed attribution and matched nulls.

The outside-sample adapter compiles the repo's existing Hybrid source in
memory. It changes only the reference terms inside each bootstrap draw.
"""
from __future__ import annotations

import atexit
import ctypes
from functools import lru_cache
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from scipy.fft import irfft, rfft, next_fast_len

from snapshots import REPO, SEED, DRAWS, CACHE
from panel import rng

sys.path.insert(0, str(REPO))
from hybrid import evolving, attention

NAN = float("nan")
CELL = ("n_full", "n_windows", "n_ref", "a_full", "b_full", "j_full",
        "a_cond", "b_cond", "j_cond", "neff_full", "neff", "neff_ref",
        "J_full", "I_full", "X_full", "J_cond", "I_cond", "X_cond",
        "J_ref", "I_ref", "X_ref", "dJ", "legs_pp", "correl_pp",
        "joint_lo", "joint_hi", "correl_lo", "correl_hi", "n_free", "n_null",
        "placebo_J", "placebo_X", "placebo_pctl", "placebo_x_pctl", "p_j", "p", "reason")


@lru_cache(1)
def _native():
    fn = evolving._kernel()
    atexit.register(fn.tempdir.cleanup)
    return fn


@lru_cache(1)
def _outside():
    """Preserve Hybrid's exact paired block draws and compare inside to outside."""
    original = (REPO/"hybrid/evolving_kernel.cpp").read_text()
    source = original
    for full, outside in (
        ("double(j_new+j_old)/n", "double(j_old)/begin"),
        ("(double(a_new+a_old)/n)*(double(b_new+b_old)/n)",
         "(double(a_old)/begin)*(double(b_old)/begin)"),
    ):
        if full not in original:
            raise ValueError("Unexpected Hybrid kernel version")
        source = source.replace(full, outside)
    folder = tempfile.TemporaryDirectory(prefix="joint-outside-", dir=CACHE)
    atexit.register(folder.cleanup)
    binary = Path(folder.name)/"outside.so"
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++17","-O3","-fPIC","-shared",
                    "-x","c++","-","-o",str(binary)],input=source.encode(), check=True)
    fn = ctypes.CDLL(str(binary)).cohort_stats
    fn.argtypes = _native().argtypes
    fn.restype = None
    return fn


def _cohort(a, b, start, width, outside=False):
    """Return the unmodified Hybrid estimators except for the outside benchmark."""
    a, b = (np.ascontiguousarray(z,dtype=np.uint8) for z in (a,b))
    starts = np.array([start],dtype=np.int32)
    result = np.full(14,np.nan)
    fn = _outside() if outside else _native()
    fn(a,b,len(a),starts,1,width,SEED,evolving.DRAW_COUNT,result)
    return result


def count(a,b):
    return (len(a), int(np.count_nonzero(a)), int(np.count_nonzero(b)), int(np.count_nonzero(a & b)))


def rates(counts):
    n,a,b,j = map(int, counts)
    if n == 0:
        return (NAN,NAN,NAN)
    ex = (j*n-a*b)/(n*n)
    assert abs(ex-evolving._excess(n,a,b,j)) < 1e-12
    return j/n, (a*b)/(n*n), ex


def effect(selected, reference):
    """Retain exact integer signs when small changes almost cancel."""
    m,a,b,j = map(int,selected)
    n,c,d,k = map(int,reference)
    if not m or not n:
        return NAN,NAN,NAN
    scale = (m*n)**2
    dj = (j*n-k*m)/(m*n)
    di = (a*b*n*n-c*d*m*m)/scale
    dx = ((j*m-a*b)*n*n-(k*n-c*d)*m*m)/scale
    assert abs(dj-di-dx)<1e-12
    return dj,100*di,100*dx


def _eff(a,b,counts,width):
    n,_,_,j = counts
    if n<2*width or j in (0,n):
        return NAN
    return _cohort(a,b,0,width)[4]


def volatility_bins(va,vb):
    """Separate marginal quintiles, then the joint cell of two ranks."""
    if len(va) != len(vb):
        raise ValueError("Volatility support mismatch")
    if not len(va):
        return np.array([],dtype=np.int32)
    if not (np.isfinite(va).all() and np.isfinite(vb).all()):
        raise ValueError("Nonfinite realised volatility")
    result = np.zeros(len(va),np.int32)
    for values in (va,vb):
        limits = np.quantile(values,[.2,.4,.6,.8],method="linear")
        result *= 5
        result += np.searchsorted(limits,values,side="left").astype(np.int32)
    return result


@lru_cache(maxsize=4096)
def _stratum(bin_id,k,n0,n1,n2,n3):
    """Cache exchangeable finite populations. Each bin has a distinct stream."""
    sizes = [n0,n1,n2,n3]
    draws = rng("joint_vol",bin_id,k,*sizes).multivariate_hypergeometric(
        sizes,k,size=DRAWS,method="marginals")
    return np.stack([draws[:,1]+draws[:,3],draws[:,2]+draws[:,3],draws[:,3]]).astype(np.int32)


def matched_draws(a,b,mask,bins):
    codes = bins*4 + a.astype(np.int32) + 2*b.astype(np.int32)
    population = np.bincount(codes,minlength=100).reshape(25,4)
    need = np.bincount(bins[mask],minlength=25)
    total = np.zeros((3,DRAWS),dtype=np.int32)
    fixed,free = np.zeros(3,dtype=np.int32),0
    for i in np.flatnonzero(need):
        k = int(need[i])
        sizes = population[i]
        n = int(sizes.sum())
        if k<n:
            free += k
        if k==n:
            fixed += np.array([sizes[1]+sizes[3],sizes[2]+sizes[3],sizes[3]],dtype=np.int32)
        elif np.count_nonzero(sizes)==1:
            flag = int(sizes.argmax())
            fixed += np.array([k*(flag&1),k*(flag>>1),k*(flag==3)],dtype=np.int32)
        else:
            total += _stratum(int(i),k,*map(int,sizes))
    total += fixed[:,None]
    return total.astype(np.int64), free


@lru_cache(maxsize=512)
def shift_offsets(n):
    return rng("joint_shift",n).integers(1,n,size=DRAWS)


def shift_draws(a,b,mask):
    """Count hits for all forward circular shifts by linear correlation and fold."""
    n = len(a)
    length = next_fast_len(2*n-1,real=True)
    hits = np.stack([a,b,a&b])
    weight = rfft(mask.astype(float),length).conj()
    cross = irfft(rfft(hits.astype(float),length,axis=1)*weight,n=length,axis=1)
    cross[:,1:n] += cross[:,-(n-1):]
    return np.rint(cross[:,shift_offsets(n)]).astype(np.int64)


def midrank(values,point):
    """Attention half-tie percentile, with the prespecified numerical tolerance."""
    delta = np.asarray(values)-point
    return 100*(np.count_nonzero(delta < -1e-12)+.5*np.count_nonzero(np.abs(delta)<=1e-12))/len(delta)


def two_sided(values,point):
    d = np.asarray(values)-point
    low = np.count_nonzero(d<=1e-12)
    high = np.count_nonzero(d>=-1e-12)
    return min(1.,2*(1+min(low,high))/(len(d)+1))


def compare(a,b,cond,tenor,mode="outside",bins=None,width=None):
    """One observed comparison. Both dated samples use the same paired windows."""
    a,b,cond = (np.asarray(arr,dtype=bool) for arr in (a,b,cond))
    if mode not in ("outside","full") or a.ndim!=1 or a.shape!=b.shape or a.shape!=cond.shape:
        raise ValueError("Bad support or benchmark")
    outside = mode=="outside"
    width = int(tenor if width is None else width)
    n,k = len(a),int(np.count_nonzero(cond))
    m = n-k
    d = dict.fromkeys(CELL,NAN)
    full = count(a,b)
    aa, bb = a[cond], b[cond]
    on = count(aa,bb)
    off = tuple(x-y for x,y in zip(full,on))
    ref = off if outside else full
    d.update(n_windows=k, n_full=n, n_ref=ref[0], n_free=0, n_null=0,
             neff_full=_eff(a,b,full,width),reason="no_base" if not n else "no_selection")
    d["neff_ref"] = _eff(a[~cond],b[~cond],off,width) if outside else d["neff_full"]
    for suffix,values in [("full",full),("cond",on),("ref",ref)]:
        if suffix!="ref":
            d["a_"+suffix],d["b_"+suffix],d["j_"+suffix] = values[1:]
        d["J_"+suffix],d["I_"+suffix],d["X_"+suffix] = rates(values)
    if not k:
        return d
    d["dJ"], d["legs_pp"], d["correl_pp"] = effect(on,ref)
    if not m:
        d.update(neff=d["neff_full"],reason="no_outside" if outside else "fixed",n_null=DRAWS,
                 placebo_J=d["J_cond"],placebo_X=d["X_cond"],placebo_pctl=50.,placebo_x_pctl=50.)
        if not outside:
            d.update(p=1.,p_j=1.)
        return d
    enough = min(m,k) >= 2*width
    if enough and on[1] and on[2]:
        seq_a = np.concatenate((a[~cond],aa))
        seq_b = np.concatenate((b[~cond],bb))
        stats = _cohort(seq_a,seq_b,m,width,outside)
        assert tuple(stats[:4]) == on
        d["neff"] = stats[4]
        d["correl_lo"],d["correl_hi"],d["joint_lo"],d["joint_hi"] = stats[10:]
    else:
        d["neff"] = _eff(aa,bb,on,width)
    if outside:
        (ac,bc,jc),d["n_free"] = shift_draws(a,b,cond),k
    else:
        if bins is None or len(bins)!=n:
            raise ValueError("Missing volatility bins")
        (ac,bc,jc),d["n_free"] = matched_draws(a,b,cond,bins)
    joint = jc/k
    excess = (jc*k-ac*bc)/(k*k)
    d.update(n_null=DRAWS,placebo_J=float(joint.mean()),placebo_X=float(excess.mean()),
             placebo_pctl=midrank(joint,d["J_cond"]),placebo_x_pctl=midrank(excess,d["X_cond"]))
    if enough:
        if outside:
            ar,br,jr = full[1]-ac,full[2]-bc,full[3]-jc
            dj = joint-jr/m
            dx = excess-(jr*m-ar*br)/(m*m)
        else:
            dj,dx = joint-d["J_ref"],excess-d["X_ref"]
        d.update(p_j=two_sided(dj,d["dJ"]),p=two_sided(dx,d["correl_pp"]/100))
    d["reason"] = ("thin" if not enough else "fixed" if not d["n_free"] else
                   "constant" if not np.isfinite(d["neff"]) else
                   "low_neff" if d["neff"] < attention.MIN_NEFF else "ok")
    return d
