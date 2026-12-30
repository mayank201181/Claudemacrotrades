"""CMT price proxies only. The dated rule cannot be filled on an indicative curve."""

import numpy as np
import pandas as pd

START = pd.Timestamp('1990-01-01')
LEVELS = (400, 450, 500, 550)
HORIZONS = (12, 20)
GRIDS = {'10y round': (10, 0), '10y placebo': (10, 15), '5y round': (5, 0)}


def spaced(df, span):
    """Keep the first signal then skip until its exit, irrespective of outcome."""
    chosen = []
    earliest = -1
    for idx, j in df.ix.items():
        if j >= earliest:
            chosen.append(idx)
            earliest = j + span
    return df.loc[chosen]


def tape(y, offset):
    """D08 t16.barriers, frames and returns. Quoted integer bp avoid floating equality errors."""
    x = pd.DataFrame(index=y.index)
    x['ix'] = np.arange(len(y))
    bp = (100 * y).round().astype(int)
    np.testing.assert_allclose(100 * y, bp, rtol=0, atol=1e-8)
    pp = bp.shift()
    ma50 = bp.rolling(50).mean().round(9)
    ma200 = bp.rolling(200).mean().round(9)
    x['prior_bp'], x['signal_bp'] = pp, bp
    x['prior_ma50_bp'], x['prior_ma200_bp'] = ma50.shift(), ma200.shift()
    x['week_bp'] = pp.diff(5)
    x['slope_bp'] = ma50.shift().diff(5).round(9)
    x['mixed'] = pp.lt(x.prior_ma50_bp) & pp.gt(x.prior_ma200_bp)
    x['eligible'] = x.mixed & pp.between(375, 575) & bp.gt(pp)
    x['level_bp'] = 0
    for level in LEVELS:
        threshold = level + offset
        crossed = bp.ge(threshold) & pp.lt(threshold)
        # One trade per day. Keep the lowest barrier as the attribution in a gap.
        x.loc[crossed & x.level_bp.eq(0), 'level_bp'] = threshold
    x['entry'] = x.index.to_series().shift(-1)
    x['entry_bp'] = bp.shift(-1)
    for h in HORIZONS:
        x[f'end{h}'] = x.index.to_series().shift(-h)
        x[f'long{h}'] = bp.shift(-1) - bp.shift(-h)  # negative of D08 late{h}
    return x


def classify(x):
    """Spacing precedes censoring so an open signal blocks later entries."""
    e = x[x.eligible & x.level_bp.gt(0)].copy()
    keep = spaced(e, 20).index
    e['sample'] = 'blocked'
    e.loc[keep, 'sample'] = 'open'
    complete = e.index.isin(keep) & e.end20.notna()
    e.loc[complete & (e.index < START), 'sample'] = 'earlier'
    post = e.index[complete & (e.index >= START)]
    cut = len(post) * 7 // 10
    e.loc[post[:cut], 'sample'] = 'fit'
    e.loc[post[cut:], 'sample'] = 'holdout'
    e['blocked_by'] = e.index.to_series().where(e.index.isin(keep)).ffill().where(e['sample'].eq('blocked'))
    e['strict_trade'] = np.select(
        [e['sample'].eq('blocked'), e['sample'].eq('open')],
        ['suppressed on signal clock', 'open proxy only'], default='missing issue quotes, repo and fees')
    # A suppressed row is never priced. Do not turn the 12 mark of an open trade into a 20 exit.
    future = ['entry', 'entry_bp', 'end12', 'end20', 'long12', 'long20']
    for col in future:
        e[col] = e[col].mask(e['sample'].eq('blocked'))
    base = x[x.eligible & x.level_bp.eq(0) & x.end20.notna() & (x.index >= START)]
    return e, base


def complete(e):
    return e[e['sample'].isin(['fit', 'holdout'])]


def check_scan(x, e, b, scan):
    """Reconcile against D08's independent event file, keeping all pending labels."""
    d = scan['t16_crossings.csv'].copy()
    d.index = pd.to_datetime(d.event)
    z = x[x.level_bp.gt(0) & (x.index >= START)]
    assert d.index.equals(z.index)
    np.testing.assert_array_equal(d.threshold * 100, z.level_bp)
    np.testing.assert_array_equal(d.between, z.mixed)
    active = e[(e.index >= START) & e['sample'].ne('blocked')]
    assert active.index.equals(d.index[d.kept20])
    for h in HORIZONS:
        np.testing.assert_allclose(-d.loc[active.index, f'y_late{h}'], active[f'long{h}'])
    row = scan['t16_summary.csv'].set_index(['group', 'h']).loc[('Other rises', 20)]
    assert (len(b), b.long20.median()) == (row.delayed_n, -row.delayed_median)
    return d


def stats(q, h):
    """Cluster intercept t on connected components of overlapping holding intervals."""
    obs = q.dropna(subset=[f'long{h}']).sort_index()
    n = len(obs)
    if not n:
        return dict(n=0, wins=0, hit=np.nan, median=np.nan, mean=np.nan, t=np.nan, clusters=0)
    v = obs[f'long{h}'].to_numpy()
    left, right = obs.entry.to_numpy(), obs[f'end{h}'].to_numpy()
    assert (right > left).all()
    cid = np.cumsum(np.r_[True, left[1:] > np.maximum.accumulate(right)[:-1]]) - 1
    groups = cid[-1] + 1
    errors = np.bincount(cid, weights=v - v.mean())
    t = np.nan
    if groups > 1 and (errors @ errors) > 0:
        t = v.sum() / np.sqrt((errors @ errors) * groups / (groups - 1))
    return dict(n=n, wins=int((v > 0).sum()), hit=(v > 0).mean(), median=np.median(v),
                mean=v.mean(), t=t, clusters=int(groups))


def diagnostic_sets(e, b):
    trade = complete(e)
    yield 'earlier', e[e['sample'].eq('earlier')]
    for name in ('fit', 'holdout'):
        yield name, trade[trade['sample'].eq(name)]
    yield 'original', trade
    yield 'all non-crossing rises', b
    yield 'spaced non-crossing rises', spaced(b, 20)
    for name, mask in [('prior week', trade.week_bp > 0), ('prior MA50 slope', trade.slope_bp > 0)]:
        yield name + ' up', trade[mask]
        yield name + ' flat or down', trade[~mask]
    for year, group in trade.groupby(trade.index.year // 10 * 10):
        yield f'{year}s', group
    for level, group in trade.groupby('level_bp'):
        yield f'level {level}', group
    for level, group in e[e['sample'].eq('earlier')].groupby('level_bp'):
        yield f'earlier level {level}', group


def cost_sensitivity(frame, ff):
    """Independent carry and spread budget in bp of synthetic par DV01. No net fills."""
    q = frame.dropna(subset=['end20'])
    rows = []
    funds = ff.reindex(pd.date_range(ff.index[0], ff.index[-1]), method='ffill',
                       tolerance=pd.Timedelta(days=5))
    for d, t in q.iterrows():
        y = t.entry_bp / 10000
        # Par yield, semiannual cash flows, 10 years, $100 face, derivative in one bp units.
        dv01 = .01 * (1 - (1 + y / 2) ** -20) / y
        half_year = (t.entry + pd.DateOffset(months=6) - t.entry).days
        for h in HORIZONS:
            last = t[f'end{h}']
            days = (last - t.entry).days
            window = funds.loc[t.entry:last - pd.Timedelta(days=1)]
            assert len(window) == days and window.notna().all() and 0 < days < half_year
            accrued = 50 * y * days / half_year
            funding = window.sum() / 360  # percent per annum on $100
            rows.append(dict(signal=d, sample=t['sample'], horizon=h, calendar_days=days,
                             gross_bp=t[f'long{h}'], par_dv01_usd=dv01, avg_effr_pct=window.mean(),
                             accrual_bp=accrued / dv01, funding_bp=funding / dv01,
                             carry_bp=(accrued - funding) / dv01,
                             spread_bp=4.5 / 256 / dv01, stress_spread_bp=8 / 256 / dv01))
    return pd.DataFrame(rows)
