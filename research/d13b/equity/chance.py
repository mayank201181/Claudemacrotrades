"""One-sided fixed-rule shuffle and synchronized two-direction minP replay.

Each draw gives a common random ordering to entry years, restricted to the
eligible years in an arm. Pooled months retain their own eligible-year sets.
Rows with no outcomes make no discoveries. No new D13b grid enters the test.
"""
from collections import OrderedDict

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

from panel import export
from sources import read

DRAWS = 20000
SEED = 2026122703
FLAGS = dict(spx50=0, dxy50=0, us10_50=0, slope_bp=50, slope_change_bp=0, vix_ratio=1, move_ratio=1)
PRE = dict(week=0, month=0, ma50=0, ma200=0, y2w=0, y2m=0, rv=1, net=0, pctile=50, change=0)


class Search:
    def __init__(self):
        self.u = np.random.default_rng(SEED).random((DRAWS,32))
        self.records = []
        self.minimum = np.full(DRAWS + 1, DRAWS + 1)
        self.cache = OrderedDict()
        self.fixed = None

    def order(self, years):
        key = tuple(years)
        if key not in self.cache:
            assert min(key) >= 1995 and max(key) <= 2026
            p = self.u[:, np.array(key)-1995].argsort(axis=1)
            self.cache[key] = np.vstack([np.arange(len(key)), p]).astype(np.uint8)
            if len(self.cache) > 48:
                self.cache.popitem(last=False)
        return self.cache[key]

    def add(self, name, hits, n, fixed=False):
        # Sort every realization against the same permutation distribution.
        # Ties count in both inclusive tails. A missing portfolio cannot win.
        if np.isscalar(n):
            n = np.full(DRAWS + 1, n)
        valid = n > 0
        if not valid[0]:
            return
        rates = hits[valid] / n[valid]
        if np.ptp(rates) == 0:
            return
        _, inv, cnt = np.unique(rates, return_inverse=True, return_counts=True)
        lo = np.cumsum(cnt)[inv]
        hi = np.cumsum(cnt[::-1])[::-1][inv]
        # If a permuted tail has no members, count it as a non-discovery and
        # condition the per-cell ranks on realizations with a defined statistic.
        tails = np.full(DRAWS + 1, DRAWS + 1)
        tails[valid] = np.ceil(np.minimum(lo,hi) * (DRAWS + 1) / valid.sum()).astype(int)
        self.minimum = np.minimum(self.minimum, tails)
        self.records.append(dict(cell=name, n=int(n[0]), hits=int(hits[0]), valid=int(valid.sum()),
                                 p_more=hi[0]/valid.sum(), p_fewer=lo[0]/valid.sum()))
        if fixed:
            assert self.fixed is None and valid.all()
            assert hits[0] == 9 and n[0] == 10
            self.fixed = int(hi[0])

    def regime(self):
        data = read('spreads').merge(read('regime'), on='turn', validate='m:1')
        data['year'] = data.turn.str[:4].astype(int) + data.turn.str.endswith('-12').astype(int)
        data['month'] = data.turn.str[-2:].astype(int)
        for group, g in data.groupby('group'):
            for metric in ['spread5', 'spread20', 'cap20', 'strict5', 'strict20',
                           'best5', 'best20', 'worst5','worst20']:
                # T05 shows individual legs for DXY and the other flags for spreads.
                cuts = ['dxy50'] if metric.startswith(('best','worst')) else FLAGS
                for flag in cuts:
                    pool = np.zeros(DRAWS+1, dtype=int)
                    n_pool = 0
                    for month, frame in g.dropna(subset=[metric, flag]).groupby('month'):
                        frame = frame.sort_values('year')
                        x = (frame[flag] > FLAGS[flag]).to_numpy()
                        y = (frame[metric] < 0).to_numpy()
                        if not len(x):
                            continue
                        p = self.order(frame.year)
                        hits = x[p[:, y]].sum(axis=1)
                        n = int(x.sum())
                        pool += hits
                        n_pool += n
                        if month in [6, 12]:
                            tag = 'January' if month == 12 else 'July'
                            name = f'{group}/{tag}/{metric}/{flag}>{FLAGS[flag]}'
                            fixed = name == 'Equities/January/spread20/dxy50>0'
                            self.add(name, hits, n, fixed)
                    self.add(f'{group}/All/{metric}/{flag}>{FLAGS[flag]}', pool, n_pool)

    def asset_splits(self):
        """Replay annual selection by rank position in each tail, keeping whole years together."""
        win = read('windows')
        win = win[win.side.isin(['best','worst'])].copy()
        win['year'] = win.turn.str[:4].astype(int) + win.turn.str.endswith('-12').astype(int)
        win['entry'] = np.where(win.turn.str.endswith('-12'), 'January', 'July')
        win['slot'] = np.where(win.side == 'best', win['rank'], win.universe + 1 - win['rank'])
        for (group, entry), g in win.groupby(['group','entry']):
            years = np.sort(g.year.unique())
            p = self.order(years)
            rows = np.arange(len(years))
            idx = pd.MultiIndex.from_product([years, ['best','worst'], range(1, int(g.slot.max())+1)])
            side = g.set_index(['year','side','slot']).reindex(idx)

            def cube(col):
                return side[col].to_numpy().reshape(len(years), 2, -1)

            def paired(matrix):
                return matrix[rows, p].sum(axis=1)

            flags = {}
            for k in ['large','near','aligned']:
                for v in (0,1):
                    flags[f'{k}={v}'] = cube(k) == v
            flags['large+near'] = flags['large=1'] & flags['near=1']
            flags['large+near+aligned'] = flags['large+near'] & flags['aligned=1']
            for h in (5,20):
                outcomes = cube('ret' + str(h))
                # [outcome year, donor year, side, rank]. Each basket needs
                # all selected marks and at least one member on each side.
                for label, mask in flags.items():
                    available = np.isfinite(cube('formation'))[:,None,:,:]
                    pick = mask[None,:,:,:] & available
                    count = pick.sum(axis=3)
                    total = np.where(pick, outcomes[:,None,:,:], 0).sum(axis=3)
                    average = total / np.maximum(count,1)
                    diff = average[:,:,0] - average[:,:,1]
                    ok = (count.min(axis=2)>0) & np.isfinite(diff)
                    self.add(f'{group}/{entry}/spread{h}/{label}', paired(ok & (diff < 0)), paired(ok))
                # T05 also shows pooled sign counts for individual winners and
                # losers by pre-state. A whole year, not a name, is permuted.
                for k, cut in PRE.items():
                    values = cube(k)
                    for op, sel in [('>', values > cut), ('<=', values <= cut)]:
                        for leg, label in enumerate(['best','worst']):
                            pick = sel[None,:,leg,:]
                            ret = outcomes[:,None,leg,:]
                            ok = np.isfinite(ret) & pick
                            hits = paired((ok & (ret < 0)).sum(axis=2))
                            n = paired(ok.sum(axis=2))
                            self.add(f'{group}/{entry}/{label}{h}/{k}{op}{cut}', hits, n)
            if group == 'Equities' and entry == 'January':
                # D13 also reported the partial-members sensitivity for +20.
                vals = cube('ret20')
                n = np.isfinite(vals).sum(axis=2)
                avg = np.nansum(vals, axis=2) / np.maximum(n, 1)
                x = read('regime').set_index('turn').dxy50.reindex([f'{y-1}-12' for y in years]).to_numpy()
                ok = (n.min(axis=1)>0) & np.isfinite(x)
                positive = x[ok] > 0
                response = avg[ok,0] < avg[ok,1]
                h = positive[self.order(years[ok])[:,response]].sum(axis=1)
                self.add(f'{group}/{entry}/partial20/dxy50>0', h, int(positive.sum()))


def run():
    test = Search()
    test.regime()
    test.asset_splits()
    assert test.fixed and len(test.records) > 0
    raw = test.fixed / (DRAWS + 1)
    adjusted = (test.minimum <= test.fixed).mean()
    assert adjusted >= raw and test.minimum[0] <= test.fixed
    records = pd.DataFrame(test.records)
    export(records, 'search')
    # Numerical cross-check for the one specified, one-direction 9/10 cell.
    exact = hypergeom.sf(8, 25, 13, 10)
    assert abs(raw - exact) < 6 * np.sqrt(exact*(1-exact)/DRAWS)
    tally = {name: len(read(name)) for name in ['layers','pre','legs']}
    return dict(raw_p=float(raw), exact_p=float(exact), search_p=float(adjusted),
                draws=DRAWS, seed=SEED, cells=len(records), d13_rows=tally,
                raw_exceedances=test.fixed-1, adjusted_exceedances=int((test.minimum<=test.fixed).sum()-1),
                bonferroni=min(1., raw*2*sum(tally.values())))
