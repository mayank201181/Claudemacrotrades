"""Calendar-stratified shuffles for the frozen rule and D13's complete T08 sign family."""
from collections import defaultdict
import numpy as np
import pandas as pd
from inputs import CACHE, BASE, t08

B = 20000
SEED = 2026122702
TARGET = ('advance','M1_pct','all','D1')
# D13 selected both the topic and the direction. The replication tests "lower"
# first. The family permits either direction on every D13 row.
LINKED = ('2022-05-12','2022-06-30')


def unlinked(df):
    # Keep the first advance notice of the May/June episode. D13's no-overlap
    # filter also retains it. Never choose a date by looking at its return.
    return df.loc[~df.effective.between(*LINKED)]


def panel(m, asset, events):
    """Identical endpoint, bridge and state logic to D13/t08.py:path."""
    d = m.index
    calendar = d.to_series()
    jan = calendar.dt.year.ne(calendar.shift().dt.year) & calendar.dt.month.eq(1)
    dec = calendar.dt.year.ne(calendar.shift(-1).dt.year) & calendar.dt.month.eq(12)
    bridge = calendar.where(dec).ffill()
    ws = asset.endswith('_eur')
    z = t08.states_of(m.WS if ws else m.M1, ws).shift()
    for field,(a,b) in t08.WINDOWS.items():
        boundary = bridge.shift(-b)
        split = calendar.shift(-a).lt(boundary) & boundary.lt(calendar.shift(-b))
        z[field] = t08.moves(m, asset,b-a).round(9).shift(-b).where(~split)
    sub = events[events.effective.between(d[0],d[-1])].copy()
    sub.index = d[d.searchsorted(sub.effective)]
    adv = sub[sub.group.eq('advance')]
    groups = {
        'advance': (adv,z),
        'inclusive': (sub[sub.group.isin(['policy','scheduled','advance'])],z),
        'policy': (sub[sub.group.eq('policy')],z),
        'control': (sub[sub.group.eq('control')],z),
        'advance since 2022':(adv.loc['2022':], z.loc['2022':]),
        'advance outside 2022':(adv[adv.index.year!=2022], z[z.index.year!=2022]),
        'advance no overlapping D2':(adv[adv.index.to_series().diff().dt.days.fillna(100)>4],z),
        'January incl controls':(sub[sub.index.isin(d[jan])],z[jan])
    }
    return z, groups


def cells(curve, yahoo, events):
    """Replay the exact split list and check every count against pre-existing tables."""
    manifest = pd.read_csv(CACHE / 'splits.csv')
    for asset in t08.ASSETS:
        frame = yahoo if asset == 'TTF_yahoo_pct' else curve
        z,groups = panel(frame,asset,events)
        cond = dict(t08.conditions(z))
        for row in manifest[manifest.asset.eq(asset)].itertuples():
            key = (row.group,asset,row.split,row.metric)
            sub, ordinary = groups[row.group]
            outcome = ordinary[row.metric].dropna()
            if row.split!='all':
                outcome = outcome[cond[row.split].reindex(outcome.index)]
            orig = outcome.reindex(sub.index).dropna()
            assert (len(orig),len(outcome),int((orig>0).sum()),int((outcome>0).sum())) == (
                row.n,row.base_n,row.above,row.base_above), key
            actual = outcome.reindex(unlinked(sub).index).dropna()
            yield key, actual, outcome, row


def run(curve, yahoo, events):
    """Shared random calendar-day ranks per year, subset, take k smallest.
    Draws are without replacement and uniform conditional on that cell's
    realized counts by year. Common ranks preserve dependence across cells.
    Conditioning on the counts per split keeps the D13 split sizes fixed.
    """
    diagnostics, pieces = [], defaultdict(list)
    target = None
    for i,(key,actual,base,r) in enumerate(cells(curve, yahoo, events)):
        if key == TARGET:
            target = i
        expected = variance = 0.
        for year, data in actual.groupby(actual.index.year):
            pool = base.loc[str(year)]
            h = (pool < 0).to_numpy(dtype='int8')
            n, m = len(data), len(pool)
            assert n<=m and data.index.isin(pool.index).all()
            p = h.mean()
            expected += n*p
            variance += n*p*(1-p)*(m-n)/max(m-1,1)
            eligible = tuple(pool.index.dayofyear.to_numpy()-1)
            pieces[year, eligible].append((i,n,h))
        diagnostics.append(dict(group=key[0],asset=key[1],split=key[2],metric=key[3],
                          scan_n=r.n,n=len(actual),hits=int((actual<0).sum()),
                          base_n=len(base),base_hits=int((base<0).sum()),
                          flats=int((base==0).sum()),expected=expected,sd=np.sqrt(variance)))
    frame = pd.DataFrame(diagnostics)
    totals = np.zeros((len(diagnostics), B),dtype='int16')
    # One uniform rank array for a year shared across every cell and market.
    # Chunk the 366-day permutations to avoid storing all years at once.
    byyear = defaultdict(list)
    for (year, eligible), units in pieces.items():
        byyear[year].append((eligible, units))
    for year, groups in sorted(byyear.items()):
        rng = np.random.default_rng([SEED, int(year)])
        for start in range(0,B,2000):
            keys = rng.random((2000,366))
            for pool, units in groups:
                kmax = max(n for i,n,h in units)
                ranks = np.ascontiguousarray(keys[:,pool])
                if kmax==1:
                    idx = np.argmin(ranks, axis=1)[:,None]
                else:
                    first = np.argpartition(ranks,kmax-1,axis=1)[:,:kmax]
                    order = np.argsort(np.take_along_axis(ranks,first,axis=1),axis=1)
                    idx = np.take_along_axis(first, order, axis=1)
                for i,n,h in units:
                    totals[i,start:start+2000] += h[idx[:,:n]].sum(axis=1).astype('int16')
    assert target is not None
    t = frame.loc[target]
    z = (t.hits-t.expected)/t.sd
    # Do not use a Gaussian p-value. z only gives comparable scales across n.
    maxima = np.zeros(B)
    for i,row in frame.iterrows():
        if row.sd>0:
            maxima = np.maximum(maxima, np.abs((totals[i]-row.expected)/row.sd))
    raw = int((totals[target]>=t.hits).sum())
    search = int((maxima>=z-1e-10).sum())
    assert search>=raw
    frame['shuffle_mean'] = totals.mean(axis=1)
    frame['shuffle_sd'] = totals.std(axis=1)
    frame.to_csv(BASE/'search.csv',index=False,float_format='%.8g')
    return dict(raw_p=(1+raw)/(1+B),search_p=(1+search)/(1+B),
                raw_extreme=raw, search_extreme=search, shuffles=B,seed=SEED,
                n=int(t.n), hits=int(t.hits), base_n=int(t.base_n),
                base_hits=int(t.base_hits),flat=int(t.flats), expected=t.expected,z=z,
                family=len(frame),variable=int((frame.sd>0).sum()))
