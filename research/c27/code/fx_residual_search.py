"""Exploratory joint-control residuals. Repeat the complete 45-pair search."""
import numpy as np
import pandas as pd

from fx import CCY, PAIRS, SPENT, TABLE, load, save
from fx_factors import align
from fx_search import CAP, N, SEED, bh, controls, pval, scores


def candidates(f,c):
    v,_ = align(f,'NY17',c)
    factors = v[['SPX','Copper','Gold','China']].to_numpy()
    currencies = 100*np.log(f[CCY].to_numpy())
    x = np.column_stack([factors,currencies])
    dx = np.diff(x,axis=0,prepend=np.nan)
    eligible = np.isfinite(currencies).all(axis=1)
    pairs = np.array([(CCY.index(p[:3]),CCY.index(p[3:])) for p in PAIRS])
    def residual(i,k):
        train = dx[max(0,i-251):i+1]
        move = x[k]-x[i]
        if not np.isfinite(move).all():
            return None
        # Pair-specific deletion is identical to the original one-pair calculation.
        # For the null, a common candidate date must work for all 45 crosses.
        mat = train[:,4:]
        signs = mat[:,pairs[:,0]]-mat[:,pairs[:,1]]
        actual = move[4+pairs[:,0]]-move[4+pairs[:,1]]
        ok = np.isfinite(train[:,:4]).all(axis=1)
        finite = np.isfinite(signs)&ok[:,None]
        if finite.sum(axis=0).min()<180:
            return None
        vals = np.empty(45)
        masks,classes = np.unique(finite.T,axis=0,return_inverse=True)
        for j,keep in enumerate(masks):
            sel = np.flatnonzero(classes==j)
            a = train[keep,:4]
            b = signs[keep,:][:,sel]
            beta,_,rank,_ = np.linalg.lstsq(a-a.mean(axis=0),b-b.mean(axis=0),rcond=None)
            if rank<4:
                return None
            vals[sel] = actual[sel]-move[:4]@beta
        return vals
    events, pools, rows = [],[],[]
    for year in SPENT:
        i,k,a = controls(f,year,eligible)
        real = residual(i,k)
        assert real is not None
        sub = [(u,r) for u in a if (r:=residual(u,u+k-i)) is not None]
        assert len(sub)>=100
        events.append(real)
        pools.append(np.array([r for u,r in sub]))
        rows.append(dict(year=year,h=k-i,entry=f.index[i],exit=f.index[k],raw_dates=len(a),
                         eligible=len(sub),**dict(zip(PAIRS,real))))
    save('fx_residual_years',rows)
    return np.array(events),pools


def main():
    p,c = load()
    obs,pools = candidates(p['NY17'],c)
    original = pd.read_csv(TABLE/'fx_factors.csv').query("sample=='spent' and model=='full'").sort_values('year')
    assert np.allclose(obs[:,PAIRS.index('EURAUD')],original.residual_log_pct,rtol=0,atol=1e-7)
    dp = np.array([(x<0).mean(axis=0) for x in pools])
    up = np.array([(x>0).mean(axis=0) for x in pools])
    args = [dp.sum(axis=0),up.sum(axis=0),np.sqrt((dp*(1-dp)).sum(axis=0)),
            np.sqrt((up*(1-up)).sum(axis=0))]
    dn = (obs<0).sum(axis=0)
    z = scores(dn,(obs>0).sum(axis=0),*args)
    rng = np.random.default_rng(SEED)
    sims,best = [],[]
    for at in range(0,N,CAP):
        n = min(N-at,CAP)
        draw = np.stack([pool[rng.integers(0,len(pool),size=n)] for pool in pools],axis=1)
        counts = [(draw<0).sum(axis=1),(draw>0).sum(axis=1)]
        sims.append(scores(*counts,*args))
        best.extend(np.maximum(*counts).max(axis=1))
    test = np.vstack(sims)
    own = pval(test,z)
    q = bh(own)
    rows = []
    for j,pair in enumerate(PAIRS):
        h = max(dn[j],(obs[:,j]>0).sum())
        rows.append(dict(pair=pair,n=len(obs),draws=N,down=dn[j],median_residual_log_pct=np.median(obs[:,j]),
                         ordinary_down=dp[:,j].mean(),z=z[j],p_two_sided=own[j],q_45=q[j],
                         p_max=pval(test.max(axis=1),z[j]),p_best_count=pval(best,h)))
    save('fx_residual_search',rows)


if __name__=='__main__':
    main()
