"""Shuffle across comparable releases with a joint random-key search over D16 t02."""
from collections import defaultdict
import numpy as np
import pandas as pd
from scipy.stats import hypergeom
from gold_inputs import ROOT, scan

B, SEED = 20_000, 161603
WINDOWS = ['m30','m60','close','next','after30','daily0','daily1','overnight']
CUTS = dict(w5=0,w21=0,ma50=0,ma200=0,rv=1,y5=0,y21=0,pos=0,pctile=50)


def candidates(x):
    # D16 t02_tables.read/groups/write. Fixed prior-state strata are pools.
    # Treat survey-based splits as part of the shuffled condition.
    x = x.copy()
    diff = x.headline_z.abs() - x.prices_z.abs()
    x['larger_z'] = np.select([diff.gt(0),diff.lt(0)],['headline','prices'],'unscaled_or_equal')
    x['alignment'] = np.select([x.headline.mul(x.employment).gt(0), x.prices.mul(x.employment).gt(0)],
                               ['with_headline','with_prices'],'no_vote')
    for asset, a in x.groupby('asset'):
        a = a.sort_values('date').set_index('date')
        selectors = {'beat_miss': a.cell.eq('beat_miss'), 'miss_beat': a.cell.eq('miss_beat'),
                     'discord': a.discord}
        pools = {'all': np.ones(len(a),dtype=bool)}
        for k in a.regime.unique():
            pools['regime_'+k] = a.regime.eq(k)
        for k,t in CUTS.items():
            bucket = np.select([a[k].gt(t), a[k].lt(t), a[k].eq(t)],
                               ['above','below','equal'],'missing')
            for level in np.unique(bucket):
                pools[k+'_'+level] = bucket == level
        for window in WINDOWS:
            for label, mask in pools.items():
                eligible = a[window].notna() & mask
                ix = np.flatnonzero(eligible)
                if len(ix) < 2:
                    continue
                values = a[window].to_numpy()[ix]
                choices = selectors.copy()
                if label=='all' and asset in ('TU','TY'):
                    for k in ('larger_z','alignment','emp_side'):
                        for level in a[k].unique():
                            for cell,sel in selectors.items():
                                choices[f'{cell}/{k}={level}'] = sel & a[k].eq(level)
                for name, sel in choices.items():
                    take = sel.to_numpy()[ix]
                    if take.all() or not take.any():
                        continue
                    for side, hit in [('down',values < 0),('up',values > 0)]:
                        if not hit.all() and hit.any():
                            yield (asset, window, label, name, side), ix, hit, take
                # In t02_bond_votes the pooled disagreement may follow either
                # component. Include first/second/third votes with signs, too.
                if asset in ('TU','TY') and (label=='all' or label.startswith('regime_')):
                    for component in ('headline','prices','employment'):
                        sign = np.sign(a[component].to_numpy()[ix])
                        for direction in (-1,1):
                            for name,sel in choices.items():
                                take = sel.to_numpy()[ix] & (sign==direction)
                                if take.all() or not take.any():
                                    continue
                                hit = values * direction < 0
                                if not hit.all() and hit.any():
                                    yield (asset,window,label,name,f'{component}{direction:+}'),ix,hit,take


def chance(x):
    # The fixed rule and its incremental prices test use exact sample sizes.
    rng = np.random.default_rng(SEED)
    g = x[x.asset.eq('Gold') & x.m30.notna()].sort_values('date')
    raw = {}
    for label, v in [('all',g), ('beats',g[g.headline.gt(0)])]:
        down, case = v.m30.lt(0).to_numpy(), v.cell.eq('beat_miss').to_numpy()
        n, k, h = case.sum(), down.sum(), (down & case).sum()
        orders = rng.random((B,len(v))).argsort(axis=1)
        counts = down[orders[:,:n]].sum(axis=1)
        raw[label] = dict(N=len(v), K=int(k), n=int(n), hits=int(h),
                          exact=float(hypergeom.sf(h-1,len(v),k,n)),
                          p=float((1+(counts>=h).sum())/(B+1)))
    threshold = raw['all']['exact']
    # Common random ranks restricted to each eligible pool keep the joint
    # surprise vector intact and preserve sample sizes despite missing windows.
    # Collapse duplicate tests and impossible tails before simulation.
    groups = defaultdict(set)
    labels = []
    for key, ix, hit, take in candidates(x):
        N, K, n = len(ix), int(hit.sum()), int(take.sum())
        labels.append((*key,N,K,n))
        groups[tuple(ix)].add((hit.tobytes(),take.tobytes(),K,n))
    test = pd.DataFrame(labels,columns=['asset','window','pool','cell','direction','N','K','n'])
    assert set(test.asset) == {'TU','TY','DXY','DX','ES','USDJPY','Gold'}
    assert set(test.window) == set(WINDOWS)
    test.to_csv(ROOT/'gold_search.csv', index=False)
    # Find minimal count whose one-sided tail is no larger than the primary
    # exact tail. Vectorise once, including equality at the primary count.
    specs = test[['N','K','n']].drop_duplicates().to_numpy()
    dist = hypergeom(*specs.T)
    c = dist.isf(threshold).astype(int) + 1
    c -= (dist.sf(c-2)<=threshold+1e-13)
    assert (dist.sf(c-1)<=threshold+1e-13).all() and (dist.sf(c-2)>threshold-1e-13).all()
    minimum = dict(zip(map(tuple,specs),c))
    keys = rng.random((B, x.date.nunique()))
    exceeded = np.zeros(B,dtype=bool)
    count = 0
    for ix, pairs in sorted(groups.items()):
        n_pool = len(ix)
        keep = [(h,t,minimum[n_pool,k,n]) for h,t,k,n in sorted(pairs)
                if minimum[n_pool,k,n] <= min(k,n)]
        if not keep:
            continue
        active = np.flatnonzero(~exceeded)
        perm = keys[np.ix_(active, ix)].argsort(axis=1)
        # Several tests often share the exact same selector.
        by_selector = defaultdict(list)
        for h,t,cut in keep:
            by_selector[t].append((h,cut))
            count += 1
        for t, outcomes in by_selector.items():
            take = np.frombuffer(t,dtype=bool)
            v = np.array([np.frombuffer(h,dtype=bool) for h,_ in outcomes],dtype=np.float32)
            cuts = np.array([cut for _,cut in outcomes])
            scores = v[:,perm[:,take]].sum(axis=2)
            exceeded[active] |= (scores >= cuts[:,None]).any(axis=0)
    return dict(raw=raw,search=float((1+exceeded.sum())/(B+1)),draws=B,seed=SEED,
                candidate_labels=len(labels),distinct_tests=sum(map(len,groups.values())),
                attainable_tests=count)
