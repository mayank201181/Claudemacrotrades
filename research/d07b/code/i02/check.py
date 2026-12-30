"""Independent checks on the published tables, plus an optional raw-calendar replay."""
import argparse
from itertools import product
import os
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[2]
HERE = BASE / 'i02'
TAPES = ('dxy_daily', 'dxy_ny17', 'basket_ny17', 'eurusd_ny17', 'eurusd_native')
SPECS = {f'{a}_{h}{s}' for a, h, s in product(TAPES, (10, 20), ('', '_stop'))}
DATES = ['date', 'entry', 'exit', 'pre', 'scheduled', 'breach', 'run_start']


def close(x, y, tol=2e-8):
    np.testing.assert_allclose(x, y, rtol=1e-9, atol=tol, equal_nan=True)


def stat_checks(e, s, risk):
    """Recompute point statistics and the Bartlett variance with a triangular sum."""
    n = len(e)
    x = e.net.to_numpy()
    assert n == s.n == risk.n
    assert n > 1 and e.run_start.nunique() == risk.runs
    assert s.hits == sum(x > 0) == risk.net_hits
    close([x.mean(), np.median(x), x.mean(), np.median(x)],
          [s['mean'], s['median'], risk.net_mean, risk.net_median])
    close(risk.gross_signed_mean, x.mean() + e.cost.mean())
    u = x - x.mean()
    days = (e.entry - e.entry.min()).dt.days.to_numpy()
    span = max(35, (e.exit - e.entry).dt.days.max())
    var = np.dot(u, u)
    for i in range(n):
        for j in range(i):
            var += 2 * u[i] * u[j] * max(0, 1 - (days[i] - days[j]) / (span + 1))
    se = np.sqrt(var / (n * (n - 1)))
    close([se, x.mean() / se], [s.se, s.t])
    assert e.breach.notna().sum() == risk.breaches
    win = x[x > 0].mean() if (x > 0).any() else np.nan
    loss = -x[x < 0].mean() if (x < 0).any() else np.nan
    close([win, loss, win / loss], [risk.avg_win, risk.avg_loss_size, risk.reward_risk])
    for method in ('matched', 'shuffle'):
        draws = s[f'{method}_draws']
        if s[f'{method}_missing_cells']:
            assert not draws and pd.isna(s[f'{method}_rank'])
        else:
            assert draws == 1000
            below, tied = s[f'{method}_below'], s[f'{method}_tied']
            close((1001 - below) / 1001, s[f'{method}_p'])
            close((below + .5 * tied) / 10, s[f'{method}_rank'])


def offline():
    e = pd.read_csv(HERE / 'events.csv', parse_dates=DATES)
    stats = pd.read_csv(HERE / 'summary.csv').set_index(['variant', 'sample'], verify_integrity=True)
    risks = pd.read_csv(HERE / 'risk.csv').set_index(['variant', 'sample'], verify_integrity=True)
    omitted = pd.read_csv(HERE / 'exclusions.csv', parse_dates=['date'])
    omitted = omitted.assign(variant=omitted.variant.str.split()).explode('variant')
    controls = pd.read_csv(HERE / 'counts.csv').set_index('variant', verify_integrity=True)
    costs = pd.read_csv(HERE / 'costs.csv').set_index('leg')
    close((costs.full_bp * costs.abs_weight).sum(), 7.25201)
    assert set(e.variant) == set(controls.index) == SPECS
    assert not e.duplicated(['variant', 'date']).any()
    assert e.dxy_2.lt(e.dxy_t).all() and e.share_pct.lt(25).all()
    assert e.pre.lt(e.date).all() and e.date.lt(e.entry).all()
    assert e.entry.lt(e.exit).all() and e.exit.le(e.scheduled).all()
    assert e.scheduled.max() <= pd.Timestamp('2026-12-18')
    assert e.overshoot_bp.notna().equals(e.breach.notna())
    assert e.overshoot_bp.dropna().gt(0).all()
    close(100 * (e.exit_px / e.entry_px - 1), e.gross)
    close(e.direction * e.gross - e.cost, e.net)
    for variant, rows in e.groupby('variant'):
        assert rows.date.is_monotonic_increasing
        assert rows.direction.eq(1 if variant.startswith('eurusd') else -1).all()
        close(rows.cost, .0499 if variant.startswith('eurusd') else .0725201)
        n = len(rows)
        skips = omitted.loc[omitted.variant.eq(variant), 'date']
        assert n == controls.at[variant, 'n_completed'] and len(skips) == controls.at[variant, 'n_missing']
        assert pd.concat([rows.date, skips]).nunique() == n + len(skips) == 65
        count = (3 * n + 9) // 10
        assert rows['sample'].tolist() == ['is'] * (n - count) + ['holdout'] * count
        if variant.endswith('_stop'):
            assert rows.exit.equals(rows.breach.fillna(rows.scheduled))
            direct = e[e.variant.eq(variant[:-5])].set_index('date')
            b = rows.set_index('date')
            assert direct.index.equals(b.index)
            assert direct.breach.equals(b.breach)
            close(direct.entry_px, b.entry_px)
            same = b.exit.eq(b.scheduled)
            close(direct.net[same], b.net[same])
            if variant.startswith('dxy_daily'):
                crossed = b.breach.notna()
                assert b.net[crossed].lt(0).all()
                close(1e4 * (b.exit_px[crossed] / b.dxy_t[crossed] - 1), b.overshoot_bp[crossed])
        else:
            assert rows.exit.equals(rows.scheduled)
        for sample in ('is', 'holdout', 'main'):
            x = rows if sample == 'main' else rows[rows['sample'].eq(sample)]
            stat_checks(x, stats.loc[(variant, sample)], risks.loc[(variant, sample)])
    primary = e[e.variant.eq('dxy_daily_10') & e['sample'].eq('holdout')]
    assert len(primary) == 20 and (primary.net > 0).sum() == 8 and primary.breach.notna().sum() == 13
    close(primary.net.mean(), -.280106192155)
    return e


def replay(e):
    """Rebuild trigger dates by a separate least-squares implementation, then walk each path."""
    work = Path(os.environ['D07_WORK']) / 'prices'

    def price(asset):
        return pd.read_csv(work / f'{asset}.csv', index_col='date', parse_dates=['date']).value

    d, eur = price('DXY'), price('EURUSD')
    raw = pd.DataFrame({c: price(c + '2Y') for c in ['US', 'EU', 'JP', 'UK', 'CA']})
    grid = raw.index.union(d.index).sort_values()
    panel = raw.reindex(grid)
    for col in panel.columns:
        stamp = grid.to_series().where(panel[col].notna()).ffill()
        panel[col] = panel[col].ffill().where((grid.to_series() - stamp).dt.days <= 5)
    rates = panel.reindex(d.index)
    ds = (25 * (4 * rates.US - rates.iloc[:, 1:].sum(axis=1, min_count=4))).diff(21)
    move = 100 * (d / d.shift(21) - 1)
    data = pd.DataFrame({'x': ds, 'r': move}).dropna()
    selected = {}
    for t, high in d.loc['2004-03-02':].items():
        prior = d.loc[t - pd.Timedelta(days=364):t].iloc[:-1]
        if high < prior.max():
            continue
        j = d.index.get_loc(t)
        anchor = d.index[j - 21]
        z = data.loc[(data.index > anchor - pd.DateOffset(years=3)) & (data.index <= anchor)]
        _, slope = np.linalg.lstsq(np.column_stack([np.ones(len(z)), z.x]), z.r, rcond=None)[0]
        if move.at[t] > 0 and t in data.index:
            share = 100 * slope * ds.at[t] / move.at[t]
            if share < 25 and j + 2 < len(d) and d.iloc[j + 2] < d.loc[t]:
                selected[t] = share
    assert len(selected) == 65 and max(selected) == pd.Timestamp('2026-12-16')
    assert set(e.date) == set(selected) - {max(selected)}
    for row in e.itertuples():
        t = row.date
        horizon = 10 if '_10' in row.variant else 20
        close(row.share_pct, selected[t], 5e-7)
        assert d.index[d.index.get_loc(t) + 2] == row.entry
        native = eur.index if row.variant.startswith('eurusd_native') else d.index
        assert native[native.get_loc(t) + horizon] == row.scheduled
        stop = d.loc[(d.index > row.entry) & (d.index <= row.scheduled) & (d > d[t])]
        assert (stop.empty and pd.isna(row.breach)) or (len(stop) and row.breach == stop.index[0])
        if row.variant.startswith(('dxy_daily', 'eurusd')):
            x = eur if row.variant.startswith('eurusd') else d
            close([x[row.entry], x[row.exit]], [row.entry_px, row.exit_px])
        hist = (eur if row.variant.startswith('eurusd') else d).loc[:t - pd.Timedelta(days=1)]
        assert hist.index[-1] == row.pre
        close(row.w, 100 * (hist.iloc[-1] / hist.iloc[-6] - 1))
        assert (hist.iloc[-1] > hist.tail(50).mean()) == row.ma50
        assert (hist.iloc[-1] > hist.tail(200).mean()) == row.ma200


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache', action='store_true')
    args = parser.parse_args()
    events = offline()
    if args.cache:
        replay(events)
    print(f'Item 2 verified · {events.variant.nunique()} variants, {len(events):,} return rows')
