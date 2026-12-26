"""D12b test 3. Re-run only the documented D12 choice sets on fixed panels.

All masks are built from the pinned D12 row-level tables and checked against
its reported cell counts. Jointly shuffle labels by permuting the outcome
vector once per available panel. Row zero of the tests is always reality.
"""
from io import BytesIO
import numpy as np
import pandas as pd
from shared import TABLES, d12

DRAWS = 19_999
SEED = 202612260
DOWN, UP, SIGNED, SIZE = 'down_share', 'up_share', 'median', 'median_abs'


def read(name):
    return pd.read_csv(BytesIO(d12('tables/' + name + '.csv')))


def tails(x):
    """Inclusive lower and upper ranks, including the identity. Pool exact ties."""
    _, inv, n = np.unique(np.round(x, 11), return_inverse=True, return_counts=True)
    c = n.cumsum()
    return c[inv], len(x) - (c - n)[inv]


def bh(probabilities):
    p = np.asarray(probabilities, float)
    order = np.argsort(p)
    raw = p[order] * len(p) / np.arange(1, len(p)+1)
    q = np.empty_like(p)
    q[order] = np.minimum.accumulate(raw[::-1])[::-1].clip(max=1)
    return q


def sides(col, side):
    # Reuse the thresholds actually printed by D12 common.splits, including ties.
    return {'>0': col > 0, '=0': col == 0, '<0': col < 0, '<=0': col <= 0,
            '>1': col > 1, '<=1': col <= 1, '>50': col > 50, '<=50': col <= 50}[side]


class Family:
    def __init__(self, item, index):
        self.item = item
        self.index = pd.Index(index)
        assert self.index.is_unique and self.index.is_monotonic_increasing
        self.blocks = (np.zeros(len(index), dtype=int) if item == 1 else
                       pd.to_datetime(index).year.to_numpy())
        self.seed = SEED + item
        self.keys = np.random.default_rng(self.seed).random((DRAWS, len(index)))
        self.best = np.full(DRAWS+1, DRAWS+1, dtype=int)
        self.audit, self.results, self.panels = [], [], {}

    def order(self, eligible):
        # Same permutation on identical grids. With missing endpoints restrict
        # the common random ranks to eligible dates before assigning labels.
        mask = eligible.tobytes()
        if mask in self.panels:
            return self.panels[mask]
        idx = np.flatnonzero(eligible)
        years = self.blocks[idx]
        mapping = np.arange(len(idx), dtype=np.int16)
        order = np.tile(mapping, (DRAWS + 1, 1))
        for year in np.unique(years):
            where = np.flatnonzero(years == year)
            order[1:, where] = where[self.keys[:, idx[where]].argsort(axis=1)]
        assert (years[order] == years).all()
        assert (np.sort(order, axis=1) == mapping).all()
        self.panels[mask] = order
        return order

    def finish(self):
        result, = self.results
        raw = result['raw_count']
        adjusted = int((self.best <= raw).sum())
        assert 1 <= raw <= adjusted <= DRAWS + 1
        result.update(search_count=adjusted, draws=DRAWS, seed=self.seed,
                      p_raw=raw/(DRAWS+1), p_search=adjusted/(DRAWS+1),
                      comparisons=sum(x['statistics'] for x in self.audit))
        return result


class Panel:
    def __init__(self, family, asset, horizon, y, eligible=None):
        self.f = family
        self.asset, self.h = asset, horizon
        assert y.index.equals(family.index)
        self.ok = np.isfinite(y.to_numpy())
        if eligible is not None:
            self.ok &= np.asarray(eligible, dtype=bool)
        self.n = int(self.ok.sum())
        self.outcomes = y.to_numpy()[self.ok][family.order(self.ok)]
        self.memo = {}
        self.seen = set()

    def stats(self, mask):
        key = mask.tobytes()
        if key not in self.memo:
            # Columns are dates. Copy once so the medians partition contiguous data.
            v = np.ascontiguousarray(self.outcomes[:, mask])
            vals = {DOWN: (v < 0).mean(axis=1), UP: (v > 0).mean(axis=1)}
            if self.f.item != 1:
                vals[SIZE] = np.median(np.abs(v), axis=1, overwrite_input=True)
            vals[SIGNED] = np.median(v, axis=1, overwrite_input=True)
            self.memo[key] = vals
        return self.memo[key]

    def add(self, group, control, scope, label, vs, n=None, main=None):
        g = np.asarray(group, dtype=bool)[self.ok]
        c = np.asarray(control, dtype=bool)[self.ok]
        if n is not None:
            assert g.sum() == n, (self.asset, self.h, scope, label, g.sum(), n)
        if not g.any() or not c.any() or np.array_equal(g, c):
            assert main is None
            return
        key = (g.tobytes(), c.tobytes())
        if key in self.seen and main is None:
            return
        self.seen.add(key)
        a, b = self.stats(g), self.stats(c)
        for stat in a:
            lo, hi = tails(a[stat] - b[stat])
            # Min-p over both directions, paired comparisons and units.
            np.minimum(self.f.best, np.minimum(lo, hi), out=self.f.best)
            if stat == main:
                self.f.results.append(dict(item=self.f.item, asset=self.asset, window=self.h,
                    statistic=stat, eligible=self.n, n=int(g.sum()), control_n=int(c.sum()),
                    observed=a[stat][0], control=b[stat][0], raw_count=int(hi[0])))
        self.f.audit.append(dict(item=self.f.item, asset=self.asset, window=self.h,
            scope=scope, condition=label, reference=vs, eligible=self.n, n=int(g.sum()),
            ref_n=int(c.sum()), statistics=len(a), tails=2*len(a)))


def india():
    d = read('t5_windows').query("status == 'complete'").set_index('january')
    f = Family(1, d.index)
    s = read('t5_states')
    summary, splits = read('t5_summary'), read('t5_splits')
    flow, oil = d.flow_cr, d.brent_pct
    trend = d.Nifty_pre > d.Nifty_ma200_level
    full = d.index > 0
    masks = {'all': full, 'known flow': flow.notna(), 'negative flow': flow < 0,
             'positive flow': flow > 0, 'unknown flow': flow.isna(),
             'Nifty above 200': trend, 'Nifty below 200': ~trend,
             'Brent >= +5%': oil >= 5, 'Brent <= -5%': oil <= -5, 'Brent inside': oil.abs() < 5}
    for (a, h), rows in summary.groupby(['asset', 'sessions']):
        st = s[s.asset == a].set_index('january').loc[d.index]
        hcode = f'S{h}_pct'
        p = Panel(f, a, hcode, d[a+'_'+hcode])
        for r in rows.itertuples():
            main = DOWN if (a, h, r.split) == ('Nifty', 5, 'Brent <= -5%') else None
            p.add(masks[r.split], full, 'January', r.split, 'all', r.n, main)
            p.add(masks[r.split], masks['known flow'], 'January', r.split, 'known flow', r.n)
        for r in splits[(splits.asset == a) & (splits.horizon == hcode)].itertuples():
            p.add(sides(st[r.feature], r.side), full, 'January', r.feature+r.side, 'all', r.n)
    return f


def releases(item):
    is_us = item == 2
    if is_us:
        events, states = read('t7_reactions'), read('t7_states')
        summary, split, date = read('t7_groups'), read('t7_splits'), 'release'
    else:
        events, states = read('t3_events'), read('t3_pre')
        summary, split, date = read('t3_summary'), read('t3_splits'), 'day'
        for table in (events, states, summary, split):
            table['asset'] = 'USDTHB'
            table['scope'] = 'All months'
    dates = pd.Index(sorted(events[date].unique()), name=date)
    f = Family(item, dates)
    for (a, h), cells in summary.groupby(['asset', 'horizon']):
        x = events[events.asset == a].set_index(date).loc[dates]
        st = states[states.asset == a].set_index(date).loc[dates]
        assert st.index.equals(x.index) and x.index.is_unique
        whole = Panel(f, a, h, x[h])
        valid = Panel(f, a, h, x[h], x.z.notna())
        ordinary = x.group == 'Ordinary'
        assert (ordinary == (x.z.abs() < 1)).all()
        for scope, rows in cells.groupby('scope'):
            full = np.ones(len(dates), dtype=bool)
            in_scope = full if scope == 'All months' else x.early_Jan
            if scope != 'All months':
                whole.add(in_scope, full, scope, 'calendar', 'all dates')
            for row in rows.itertuples():
                group = in_scope if row.group == 'All' else in_scope & (x.group == row.group)
                whole.add(group, in_scope, scope, row.group, 'all in scope', row.n)
                if row.group in ('All', 'Warm-up', 'Ordinary'):
                    continue
                main = None
                if (a, h, scope, row.group) == ('10y', 'pre10_to_11', 'All months', 'Miss'):
                    main = DOWN
                if (a, h, row.group) == ('USDTHB', 'spot_d1', 'Larger deficit'):
                    main = SIZE
                valid.add(group, in_scope & ordinary, scope, row.group, 'ordinary', row.n, main)
            subs = split[(split.asset == a) & (split.horizon == h) & (split.scope == scope)]
            for r in subs.itertuples():
                group = in_scope & sides(st[r.feature], r.side)
                whole.add(group, in_scope, scope, r.feature+r.side, 'all in scope', r.n)
                if is_us:
                    # D12.t7 conditioning also printed ordinary days of this state.
                    whole.add(group, group & ordinary, scope, r.feature+r.side, 'ordinary in state', r.n)
    return f


def run():
    audit, rows = [], []
    for i in (1, 2, 3):
        f = india() if i == 1 else releases(i)
        rows.append(f.finish())
        audit.extend(f.audit)
        del f
    out = pd.DataFrame(rows)
    assert out.n.tolist() == [7, 9, 19] and out.control_n.tolist() == [25, 75, 85]
    assert np.allclose(out.observed.iloc[:2], 1)
    assert np.allclose(out.control.iloc[:2], [12/25, 34/75])
    assert round(out.observed.iat[2], 3) == .454 and round(out.control.iat[2], 3) == .221
    out['bh_q'] = bh(out.p_search)
    out['pass_10pct'] = out.bh_q <= .10
    out.to_csv(TABLES/'chance.csv', index=False, float_format='%.12g')
    pd.DataFrame(audit).to_csv(TABLES/'search_family.csv', index=False)
    print(out.to_string(index=False))


if __name__ == '__main__':
    run()
