"""Random years for the seasonal question. Account for the other D15 screens too."""
import numpy as np
import pandas as pd
from scipy.stats import hypergeom
from vix_sources import CACHE, OUT, d15, scan_table

B = 200_000
SEED = 29121501
TARGETS = ('VIX', 'Jan', 'Feb')
YEARS = np.arange(1990, 2026)


def tails(prob):
    """Exact distribution of a sum of independent, non-identical Bernoulli draws."""
    mass = np.ones(1)
    for p in prob:
        mass = np.convolve(mass, [1 - p, p])
    assert abs(mass.sum() - 1) < 1e-10
    return mass.cumsum(), mass[::-1].cumsum()[::-1]


def grid(windows):
    # One pool per asset, horizon and year. No interpolation over missing closes.
    for a in TARGETS:
        yield a, 3, windows.rename(columns={a: 'change'})[['year', 'case', 'change']]
    src = d15()
    dates = src.grid('XNYS')
    dates = dates[dates.year <= 2025]
    for a in ('VIX', 'SPX', 'MOVE'):
        s = src.yahoo(a).close.reindex(dates)
        if a == 'MOVE':
            history = src.named(a)
            last = history.last_valid_index()
            s.loc[:last] = history.reindex(s.loc[:last].index)
        s = s.round(4 if a == 'MOVE' else 2)
        for h in (1, 2, 3, 4, 5, 7, 10):
            if (a, h) == ('VIX', 3):
                continue
            stop = s.index.to_series().shift(-h)
            valid = (stop.dt.year == s.index.year) & s.rolling(h+1).count().shift(-h).eq(h+1)
            last = s.groupby(s.index.year).cumcount(ascending=False).eq(h)
            yield a, h, pd.DataFrame(dict(year=s.index.year, case=last.astype(int),
                                           change=(s.shift(-h)-s).where(valid)))


def annual(windows):
    # Shared random location within each year. Two independent streams for the
    # raw one-sided tests and the two-sided annual minimum-p search.
    raw_rng, search_rng = [np.random.default_rng(s) for s in np.random.SeedSequence(SEED).spawn(2)]
    rank = search_rng.random((len(YEARS), B))
    best = np.ones(B)
    rows, families = [], []
    for a, horizon, panel in grid(windows):
        cases = panel.loc[panel.case.eq(1)].dropna(subset=['change']).set_index('year')
        assert cases.index.is_unique
        paths, years, prob = [], [], []
        for year, g in panel.dropna(subset=['change']).groupby('year'):
            if year not in cases.index:
                continue
            pool = g.change.to_numpy() > 0
            years.append(year)
            paths.append(pool[(rank[year - 1990] * len(pool)).astype(int)])
            prob.append(pool.mean())
        if not years:
            continue
        if horizon == 3 and a in TARGETS:
            k = int(cases.change.gt(0).sum())
            _, upper = tails(prob)
            # A random window is a uniform draw of a row from that year's finite pool.
            raw_hits = np.zeros(B, dtype=int)
            for year in years:
                values = panel.change[panel.year.eq(year)].dropna().to_numpy()
                raw_hits += raw_rng.choice(values, B) > 0
            rows.append(dict(asset=a, n=len(years), hits=k, draws=B, expected=sum(prob),
                             raw_exact=upper[k], raw_p=(1+np.sum(raw_hits >= k))/(B+1)))
        for lo, hi in [(1990, 2025), (1990, 2015), (2016, 2025), (2000, 2025), (2010, 2025)]:
            use = (np.array(years) >= lo) & (np.array(years) <= hi)
            if not use.any():
                continue
            count = np.asarray(paths)[use].sum(axis=0)
            lower, upper = tails(np.asarray(prob)[use])
            best = np.minimum(best, np.minimum(lower[count], upper[count]))
            families.append(dict(asset=a, sessions=horizon, start=lo, end=hi, n=use.sum()))
    assert {r['asset'] for r in rows} == set(TARGETS)
    pd.DataFrame(families).to_csv(OUT / 'annual_search.csv', index=False)
    for r in rows:
        r['annual_cells'] = len(families)
        r['annual_search_p'] = (1 + np.sum(best <= r['raw_exact'] + 1e-13))/(B+1)
    return rows


def other_cells():
    """Conditional permutation laws from the actual D15 table margins."""
    cells = []

    def put(table, f, successes='all_hits', pool='all_n'):
        part = pd.DataFrame(dict(table=table, draw_n=f.n, population=f[pool], up=f[successes]))
        cells.append(part)

    for name in ('summary', 'pre', 'regimes', 'upcoming'):
        frame = scan_table(name)
        put(name, frame)
        if name == 'regimes':
            put('regimes_fixed', frame, 'fixed_base_hits')
    # E to E+2/+7 are separate January legs. Charge their own exact margins
    # as well as allowing those horizons in the within-year calendar search.
    legs = scan_table('season')
    put('january_legs', legs.loc[legs.leg.eq('leg2')])
    for name, outcomes in [('joint', ('both', 'VIX_up_only', 'MOVE_down_only', 'neither')),
                           ('first', ('VIX_first', 'MOVE_first', 'tie', 'neither'))]:
        frame = scan_table(name)
        for outcome in outcomes:
            put(name + '_' + outcome, frame, 'all_' + outcome)
    put('links', scan_table('links'), 'base_VIX', 'base_n')
    c = pd.concat(cells, ignore_index=True).dropna()
    c = c[(c.draw_n > 0) & (c.draw_n < c.population) & (c.up > 0) & (c.up < c.population)]
    return c.astype({'population': int, 'up': int, 'draw_n': int})


def bound(cells, p):
    # For each discrete test count only attainable mass as extreme as the target.
    # The union bound requires no assumption about dependence across screens.
    if p >= .5:
        return np.ones(len(cells))
    M, K, n = (cells[k].to_numpy() for k in ('population', 'up', 'draw_n'))
    result = np.zeros(len(cells))
    for success in (K, M - K):
        q = hypergeom.ppf(p, M, success, n)
        cutoff = np.where(hypergeom.cdf(q, M, success, n) <= p + 1e-13, q, q - 1)
        result += hypergeom.cdf(cutoff, M, success, n)
    return np.minimum(result, 1.0)


def main():
    w = pd.read_csv(CACHE / 'windows.csv', parse_dates=['start', 'end']).sort_values('start')
    assert (w.start.dt.year == w.end.dt.year).all() and w.start.is_unique
    w = w[w.year.isin(YEARS)]
    assert (w.year == w.start.dt.year).all() and set(w.case.unique()) == {0, 1}
    rows = annual(w)
    c = other_cells()
    audit = c.groupby('table').size().to_frame('nondegenerate_cells')
    for r in rows:
        mass = pd.Series(bound(c, r['raw_exact']), index=c.index)
        audit[r['asset'] + '_bound'] = mass.groupby(c.table).sum()
        r['other_cells'] = len(c)
        r['other_bound'] = mass.sum()
        r['search_p'] = min(1., max(r['raw_exact'], r['annual_search_p'] + r['other_bound']))
    audit.to_csv(OUT / 'screen_search.csv')
    df = pd.DataFrame(rows)
    df.to_csv(OUT / 'chance.csv', index=False)
    print(df.to_string(index=False))


if __name__ == '__main__':
    main()
