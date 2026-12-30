"""Audit all observed marginal contrasts and replay nine draws with a separate shuffler and gate."""
from dataclasses import replace
import numpy as np
import pandas as pd

from acquire import TABLES
from design import RULES, SEED, NDRAW
from panel import make


def read(file):
    return pd.read_csv(TABLES/(file+".csv"))


def check_raw():
    # Independently reconstruct test statistics from the published descriptive tables.
    rows = read("marginal_null")
    labels = ["window","asset","family"]
    raw = read("calendar").query("sample=='main'").set_index(labels)
    pair = {}
    for kind,file in [("linked","directions"),("regime","flags")]:
        signs = read(file).pivot(index=labels+["feature"],columns="positive",values="p")
        pair[kind] = signs[1]-signs[0]
    gaps = read("gap_calendar").pivot(index=labels,columns="bucket",values="p")
    interactions = read("interactions").set_index(["window","asset","level","flag"])
    actual = []
    for r in rows.itertuples():
        key = (r.window,r.asset,r.family)
        if r.kind=="calendar":
            v = raw.at[key,"delta"]
        elif r.kind=="gap":
            v = gaps.at[key,"rich"]-gaps.at[key,"cheap"]
        elif r.kind=="single_interaction":
            v = interactions.at[key+(r.feature,),"increment_logit"]
        else:
            v = pair[r.kind].at[key+(r.feature,)]
        actual.append(v)
    np.testing.assert_allclose(actual,rows.effect,atol=2e-8,equal_nan=True)
    print(f"Reconciled {len(rows)} observed statistics to separate summaries")


def shuffle(p,seed):
    # NumPy reference for the compiled implementation, preserving two information clocks.
    n = len(p.a)
    rng = np.random.RandomState(seed)
    design = p.x.reshape(n,2,47)
    x = np.zeros_like(design)
    x[:,:,0] = 1
    own = np.empty_like(p.own)
    for _,dates in p.a.groupby(p.a.dt.year):
        index = dates.index.to_numpy()
        c = np.roll(index,-rng.randint(1,len(index))) if len(index)>1 else index
        regime = rng.permutation(index)
        link = rng.permutation(index)
        x[index,:,1:4] = design[c,:,1:4]
        x[index,:,4:15] = design[link,:,4:15]
        x[index,:,15:23] = design[regime,:,15:23]
        own[index] = p.own[link]
    x[:,:,23:] = (x[:,:,1:4,None]*x[:,:,None,15:23]).reshape(n,2,-1)
    return replace(p,x=x.reshape(-1,47),own=own)


def loss(q,mask):
    dates = (q.x[::2,3]==1)&(q.a.dt.year.to_numpy()>=2005)
    p = q.walk(mask)[dates,:,:,0]
    y = q.y[dates,:,0,None]
    v = q.y[dates,:,1,None]
    s = np.stack([(p-y)**2,-np.log(np.where(y==1,p,1-p)),(2*p-1)*v],axis=-1)
    s[~np.isfinite(y[:,:,0])] = np.nan
    return np.concatenate([np.nanmean(s,axis=0),np.nanmean(np.nanmean(s,axis=1),axis=0)[None]])


def replay():
    saved = pd.read_csv(TABLES/"null_draws.csv.gz").set_index("seed")
    for w in RULES:
        p = make(w)
        for seed in [SEED,SEED+NDRAW//2,SEED+NDRAW-1]:
            q = shuffle(p,seed)
            full = loss(q,31)
            changes = full[:,:4]-full[:,1:]
            use = 1
            kept = full[:,0]
            for k in range(1,5):
                if not np.all(changes[[0,-1],k-1]>0):
                    continue
                proposed = use+2**k
                score = loss(q,proposed)[:,k]
                if np.all(score[[0,-1]]<kept[[0,-1]]):
                    use = proposed
                    kept = score
            observed = saved.loc[seed,[s for s in saved.columns if s.startswith(w+"_")]].values
            result = np.column_stack([changes[:,:,0],full[:,0,0]-kept[:,0]])
            np.testing.assert_allclose(observed,result.ravel(),atol=2e-9)
            print(w,seed,"matches all 100 gains, mask",use)


if __name__=="__main__":
    check_raw()
    replay()
