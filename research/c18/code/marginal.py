"""Companion null for the entire fixed marginal scan. No outcome-picked subset."""
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import false_discovery_control

from panel import make, boundaries
from design import ASSETS, FLAGS, LINKS, RULES, SEED, NDRAW
from feeds import table
from analog import interaction_design


def partial(yes,n):
    """Refit each single-flag pooled logit via six sufficient cells per draw."""
    # M-only, Q-ex-Y, Y, each off/on.
    x = np.array([[1,q,y,u,q*u,y*u] for q,y in [(0,0),(1,0),(1,1)] for u in [-.5,.5]])
    xx = (x[:,:,None]*x[:,None,:]).reshape(6,36)
    prior = np.array([.25,8,5,12,12,12])
    b = np.zeros_like(yes)
    for _ in range(9):
        p = expit(b@x.T)
        H = (n*p*(1-p)@xx).reshape(-1,6,6)+np.diag(prior)
        g = (yes-n*p)@x-b*prior
        step = np.linalg.solve(H,g[...,None]).squeeze(-1)
        b += step
        if np.max(np.abs(step))<1e-8:
            break
    return b[:,4:]


def contrasts(hits,available,design,cal,own):
    # Six tallies per sign, vectorized over the target universe.
    a = hits.shape[1]
    y = np.column_stack([hits,available])
    event = cal[:,2].astype(bool)
    z = np.asarray(design)
    flags = z[:,10:]
    exclusive = np.column_stack([cal[:,0]-cal[:,1],cal[:,1]-cal[:,2],cal[:,2]])
    cells = np.stack([flags<0,flags>0],axis=-1).astype(float)
    tab = (exclusive[:,:,None,None]*cells[:,None,:,:]).reshape(len(y),-1).T@y
    tab = tab.reshape(3,8,2,2*a).transpose(1,3,0,2).reshape(8,2*a,6)
    def difference(v):
        p = v[...,:a]/v[...,a:]
        return p[1]-p[0]
    binary = np.ascontiguousarray(
        np.column_stack([z<0,z>0]),dtype=float)
    tests = []
    with np.errstate(invalid="ignore",divide="ignore"):
        c = cal.T@y
        tests.append(c[:,:a]/c[:,a:] - hits.sum(axis=0)/available.sum(axis=0))
        for sl in [slice(None),event]:
            tests.append(difference((binary[sl].T@y[sl]).reshape(2,z.shape[1],2*a)))
            rich,cheap = (own[sl]>0),(own[sl]<0)
            gc = ((rich*hits[sl]).sum(axis=0)/(rich*available[sl]).sum(axis=0)
                  -(cheap*hits[sl]).sum(axis=0)/(cheap*available[sl]).sum(axis=0))
            tests.append(gc[None,:])
    return np.vstack(tests),tab[:,:a],tab[:,a:]


def one_window(w):
    p = make(w).train()
    starts,ends = boundaries(p.a)
    n = len(p.a)
    a = len(p.names)
    labels = [("calendar",f,"calendar") for f in ("M","Q","Y")]
    for f in ["all","Y"]:
        labels.extend([("linked" if key in LINKS else "regime",f,key) for key in LINKS+FLAGS])
        labels.append(("gap",f,"rich_minus_cheap"))
    rows = []
    # The same permutation is used across both clocks, all assets and all tests.
    date_order = np.arange(n)
    shifts,links,flags = [np.tile(date_order,(NDRAW+1,1)) for _ in range(3)]
    for r in range(1,NDRAW+1):
        rng = np.random.RandomState(SEED+r-1)
        for i,j in zip(starts,ends):
            sh = rng.randint(1,j-i) if j-i>1 else 0
            shifts[r,i:j] = i+(np.arange(j-i)+sh)%(j-i)
            flags[r,i:j] = i+rng.permutation(j-i)
            links[r,i:j] = i+rng.permutation(j-i)
    for cohort in [0,1]:
        ix = np.flatnonzero(p.group[0]==cohort)
        assert np.all(p.group[:,ix]==cohort)
        X = p.x[cohort::2]
        valid = np.isfinite(p.y[:,ix,0]).astype(float)
        hits = np.nan_to_num(p.y[:,ix,0])
        own = p.own[:,ix].copy()
        # Gap test for D is against its partners.
        results,c1,c2 = [],[],[]
        for r in range(NDRAW+1):
            u = np.column_stack([X[links[r],4:14],X[flags[r],15:23]])
            C = X[shifts[r],1:4]
            v,b,c = contrasts(hits,valid,u,C,own[links[r]])
            results.append(v)
            c1.append(b)
            c2.append(c)
        nt = (NDRAW+1)*8*len(ix)
        coef = []
        y1,y2 = np.reshape(c1,(nt,6)),np.reshape(c2,(nt,6))
        for i in range(0,nt,10000):
            coef.append(partial(y1[i:i+10000],y2[i:i+10000]))
        beta = np.concatenate(coef).reshape(NDRAW+1,8,len(ix),2)
        tests = np.concatenate([results,beta[...,0],beta[...,1]],axis=1)
        names = labels+[("single_interaction",f,k) for f in ["Q","Y"] for k in FLAGS]
        assert len(names)==tests.shape[1]
        for j,(kind,f,field) in enumerate(names):
            for l,col in enumerate(ix):
                v = tests[:,j,l]
                # A missing two-sided contrast has unit p, never a perfect result.
                support = int(np.isfinite(v[1:]).sum())
                exceed = int(np.sum(np.abs(v[1:])>=abs(v[0])-1e-12))
                pv = ((1+exceed+NDRAW-support)/(NDRAW+1) if np.isfinite(v[0]) else 1.)
                rows.append(dict(window=w,asset=p.names[col],kind=kind,family=f,feature=field,
                                 effect=v[0],draws=NDRAW,valid=support,exceed=exceed,p=pv))
    return rows


if __name__=="__main__":
    rows = []
    for w in RULES:
        print("marginals",w,flush=True)
        rows.extend(one_window(w))
    f = pd.DataFrame(rows)
    f["q_marginal"] = false_discovery_control(f.p.values)
    table("marginal_null",f)
