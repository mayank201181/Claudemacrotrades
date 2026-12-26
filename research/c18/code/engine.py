"""Blockwise partially pooled logit / ridge. One unit of common loss per entry date.

Forecasts of both scores are additive in the linear predictor. Each new block
fits with previous blocks as frozen offsets. This makes the shrinkage target the
previous rung. The same functions run on the observed panel and each placebo.
"""
import math
import os
from pathlib import Path

os.environ.setdefault("NUMBA_CACHE_DIR",str(Path(__file__).resolve().parents[1]/".work"/"jit"))
os.environ.setdefault("NUMBA_NUM_THREADS","3")
import numpy as np
from numba import njit, prange

NAMES = ["any","calendar","linked","regime","interaction"]
FULL = 31
# 1 intercept, M/Q/Y, 10 partner signs + broad gap, 8 flags, 3 x 8 interactions.
BOUNDS = np.array([0,1,4,15,23,47])
PEN = np.array([.25,12.,8.,5.] + [12.]*11 + [12.]*8 + [12.]*24)


@njit(cache=True)
def expit(x):
    return 1./(1.+math.exp(-min(30.,max(-30.,x))))


@njit(cache=True)
def aggregate(y,groups):
    """D receives half when present. The rest share the balance equally."""
    n,a,_ = y.shape
    result = np.zeros((2*n,3))
    for i in range(n):
        nj = 0
        for j in range(a):
            nj += np.isfinite(y[i,j,0])
        if not nj:
            continue
        half = np.isfinite(y[i,0,0]) and nj>1
        for j in range(a):
            if not np.isfinite(y[i,j,0]):
                continue
            w = (.5 if j==0 else .5/(nj-1)) if half else 1./nj
            row = 2*i+groups[i,j]
            result[row,0] += w*y[i,j,0]
            result[row,1] += w*y[i,j,1]
            result[row,2] += w
        for row in (2*i,2*i+1):
            if result[row,2]>0:
                result[row,:2] /= result[row,2]
    return result


@njit(cache=True)
def regression(X, y, off, weights, penalty, nfit, nuse):
    """Summed likelihood, L2/2. y contains Bernoulli response, EM, case mass."""
    k = X.shape[1]
    b = np.zeros((k,2))
    H = np.empty((k,k))
    G = np.empty((k,k))
    grad = np.empty(k)
    rhs = np.zeros(k)
    # Sparse calendar/interaction rows and omitted cohorts carry no work.
    active = np.empty(nfit,np.int64)
    n = 0
    for i in range(nfit):
        if y[i,2]*weights[i]<=0:
            continue
        for j in range(k):
            if X[i,j]!=0:
                active[n] = i
                n += 1
                break
    if not n:
        return b
    G[:,:] = 0.
    for it in range(10):
        H[:,:] = 0.
        for j in range(k):
            grad[j] = -penalty[j]*b[j,0]
        for ii in range(n):
            i = active[ii]
            w = weights[i]*y[i,2]
            eta = off[i,0]
            for j in range(k):
                eta += X[i,j]*b[j,0]
            p = expit(eta)
            r = w*(y[i,0]-p)
            v = w*p*(1-p)
            for j in range(k):
                x = X[i,j]
                if x==0:
                    continue
                grad[j] += x*r
                if it==0:
                    rhs[j] += w*x*(y[i,1]-off[i,1])
                    for l in range(j+1):
                        G[j,l] += w*x*X[i,l]
                for l in range(j+1):
                    H[j,l] += v*x*X[i,l]
        for j in range(k):
            H[j,j] += penalty[j]
            for l in range(j):
                H[l,j] = H[j,l]
        if it==0:
            for j in range(k):
                G[j,j] += 4*penalty[j]
                for l in range(j):
                    G[l,j] = G[j,l]
            b[:,1] = np.linalg.solve(G,rhs)
        step = np.linalg.solve(H,grad)
        for j in range(k):
            b[j,0] += step[j]
        if np.max(np.abs(step))<1e-8:
            break
    for i in range(nuse):
        for j in range(k):
            if X[i,j]!=0:
                off[i,0] += X[i,j]*b[j,0]
                off[i,1] += X[i,j]*b[j,1]
    return b


@njit(cache=True)
def fit(x, own, group, y, common, weights, nfit, a, b, mask):
    """Expanding fit on [0,nfit), predictions on [a,b). Columns are 5 rungs x 2 scores."""
    na = y.shape[1]
    offset = np.zeros((2*b,2))
    individual = np.zeros((na,b,2))
    out = np.empty((b-a,na,5,2))
    wi = np.repeat(weights[:b],2)
    pair_y = np.empty((b,3))
    pair_x = np.empty((b,3))
    both = np.empty((b,2))
    for block in range(5):
        lo,hi = BOUNDS[block],BOUNDS[block+1]
        if mask & (1<<block):
            regression(x[:,lo:hi],common,offset,wi,PEN[lo:hi],2*nfit,2*b)
            # Each asset can differ from the common basket in intercept, calendar
            # slopes and its own rich/cheap gap response. No gap self-hedge for D.
            if block<=2:
                k = 3 if block==1 else 1
                pen = np.full(k,5. if block==0 else (15. if block==1 else 20.))
                for j in range(na):
                    if block==2 and j==0:
                        continue
                    for i in range(b):
                        g = 2*i+group[i,j]
                        pair_y[i,2] = 1. if np.isfinite(y[i,j,0]) else 0.
                        pair_y[i,0] = y[i,j,0]
                        pair_y[i,1] = y[i,j,1]
                        both[i,0] = offset[g,0]+individual[j,i,0]
                        both[i,1] = offset[g,1]+individual[j,i,1]
                        if block==2:
                            pair_x[i,0] = own[i,j]
                        else:
                            for l in range(k):
                                pair_x[i,l] = x[g,lo+l]
                    regression(pair_x[:,:k],pair_y,both,weights,pen,nfit,b)
                    for i in range(b):
                        g = 2*i+group[i,j]
                        individual[j,i,0] = both[i,0]-offset[g,0]
                        individual[j,i,1] = both[i,1]-offset[g,1]
        for i in range(a,b):
            for j in range(na):
                g = 2*i+group[i,j]
                out[i-a,j,block,0] = expit(offset[g,0]+individual[j,i,0])
                out[i-a,j,block,1] = offset[g,1]+individual[j,i,1]
    return out


@njit(cache=True)
def walk(x, own, group, y, common, folds, mask):
    weights = np.ones(len(y))
    preds = np.full((len(y),y.shape[1],5,2),np.nan)
    for start,nfit,a,b in folds:
        weights[:start] = 0.
        preds[a:b] = fit(x,own,group,y,common,weights,nfit,a,b,mask)
    return preds


@njit(cache=True)
def losses(p,r,y,e):
    # Probability-weighted exposure. A negative signed USD return earns positive
    # payoff when p>1/2. Also track the independent ridge forecast's loss.
    return (p-y)**2, -math.log(p if y==1 else 1-p), (1-2*p)*e, (r-e)**2


@njit(cache=True)
def stats(x,y,pred):
    """YE score levels across targets plus date-weighted pool."""
    n,m = y.shape[:2]
    result = np.zeros((m+1,5,4))
    count = np.zeros(m+1)
    for i in range(n):
        if x[2*i,3]!=1 or not np.isfinite(pred[i,0,0,0]):
            continue
        nj = 0
        for j in range(m):
            nj += np.isfinite(y[i,j,0])
        if nj==0:
            continue
        count[m] += 1
        for j in range(m):
            if not np.isfinite(y[i,j,0]):
                continue
            count[j] += 1
            for k in range(5):
                loss = losses(pred[i,j,k,0],pred[i,j,k,1],y[i,j,0],y[i,j,1])
                for l in range(4):
                    result[j,k,l] += loss[l]
                    result[m,k,l] += loss[l]/nj
    for j in range(m+1):
        if count[j]:
            result[j] /= count[j]
        else:
            result[j] = np.nan
    return result


@njit(cache=True)
def improves(scores,k):
    # Retain only a joint improvement in D AND the pooled date score.
    for j in (0,len(scores)-1):
        if not (scores[j,k,0]<scores[j,k-1,0] and scores[j,k,1]<scores[j,k-1,1]
                and scores[j,k,2]>scores[j,k-1,2]):
            return False
    return True


@njit(cache=True)
def select(x,own,groups,y,common,folds,full_stats):
    """Gate on full adjacent gain. Re-check every survivor against retained predecessors."""
    mask = 1
    kept = full_stats[:,0].copy()
    for k in range(1,5):
        if not improves(full_stats,k):
            continue
        candidate = mask | (1<<k)
        if candidate==(1<<(k+1))-1:
            check = full_stats
        else:
            check = stats(x,y,walk(x,own,groups,y,common,folds,candidate))
        if improves(check,k):
            mask = candidate
            kept = check[:,k].copy()
    return mask,kept


@njit(cache=True)
def shuffled(x,own,starts,ends,seed):
    """Roll the three calendar columns together. Shuffle intact dated rows across pairs."""
    np.random.seed(seed)
    n = len(own)
    xp = np.empty_like(x)
    op = np.empty_like(own)
    for a,b in zip(starts,ends):
        if b<=a:
            continue
        shift = np.random.randint(1,b-a) if b-a>1 else 0
        order = np.random.permutation(b-a)
        partners = np.random.permutation(b-a)
        for i in range(a,b):
            c = a+(i-a+shift)%(b-a)
            l = a+partners[i-a]
            u = a+order[i-a]
            op[i] = own[l]
            for g in range(2):
                row = 2*i+g
                xp[row,0:4] = x[2*c+g,0:4]
                xp[row,4:15] = x[2*l+g,4:15]
                xp[row,15:23] = x[2*u+g,15:23]
                for j in range(3):
                    for k in range(8):
                        xp[row,23+8*j+k] = xp[row,j+1]*xp[row,15+k]
    return xp,op


@njit(cache=True,parallel=True)
def placebos(x,own,groups,y,folds,starts,ends,seeds):
    """Repeat all folds, gates, targets and blocks. No fixed fitted coefficients."""
    out = np.empty((len(seeds),y.shape[1]+1,5))
    masks = np.empty(len(seeds),np.int64)
    common = aggregate(y,groups)
    for r in prange(len(seeds)):
        xp,op = shuffled(x,own,starts,ends,seeds[r])
        s = stats(xp,y,walk(xp,op,groups,y,common,folds,FULL))
        mask,kept = select(xp,op,groups,y,common,folds,s)
        masks[r] = mask
        out[r,:,:4] = s[:,:4,0]-s[:,1:,0]
        out[r,:,4] = s[:,0,0]-kept[:,0]
    return out,masks


@njit(cache=True,parallel=True)
def refits(x,own,group,y,weights,mask):
    """End-of-panel row is a query, with no outcome. Refit by resampled years."""
    n = len(y)-1
    common = aggregate(y,group)
    out = np.empty((len(weights),y.shape[1],5,2))
    for r in prange(len(weights)):
        out[r] = fit(x,own,group,y,common,weights[r],n,n,n+1,mask)[0]
    return out
