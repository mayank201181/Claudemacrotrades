"""Margin leverage study. Inputs are dated H.6 tables and the public FINRA file.

Run t03_inputs.py once to refresh the source ledger, then this file and
t03_chart.py. t03_inputs.csv is sufficient to reproduce the denominator.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from common import D, END, daily, states

C = D / 'cases'
HORIZONS = (21, 63, 126, 252)
THRESHOLDS = (5, 10, 15)
MODES = ('archive_eom', 'archive_21d', 'revised_eom', 'locked_eom', 'locked_21d')
DRAWS = 49_999
SPLITS = ('trend', 'w5', 'w21', 'vix', 'fed', 'era')
COST = .05  # round trip, percentage points
RULES = [f'{prefix}_{k}' for prefix in ('ratio', 'spx_delayed', 'spx_now') for k in THRESHOLDS]
RULES += ['growth_spread', 'extreme', 'extreme_start']


def save(df, name):
    df.to_csv(C / f't03_{name}.csv', index=False, float_format='%.8g')


def spx():
    s = daily('^GSPC').close.loc['1994':END]
    assert s.index.is_monotonic_increasing and s.index.is_unique
    assert s.index[-1] == END and s.gt(0).all(), 'Do not bridge any missing S&P mark'
    return s


def inputs():
    z = pd.read_csv(C/'t03_inputs.csv', parse_dates=['h6_release'], index_col='month')
    z.index = pd.PeriodIndex(z.index, freq='M')
    assert z.index.equals(pd.period_range('1997-01', '2026-11', freq='M'))
    return z


def first_hit(flag, eligible):
    """Require a prior eligible observation outside the region."""
    return (flag & ~flag.shift(1, fill_value=False)).where(
        eligible & eligible.shift(1, fill_value=False)).astype('boolean')


def month_panel(src, s, factors, mode):
    z = src.drop(columns=['sha256', 'h6_url', 'h6_status', *[f'm2_lag{i}_usd_bn' for i in range(1,12)]]).copy()
    revised = mode.startswith('revised')
    early = mode.endswith('21d')
    z['mode_id'] = mode
    z['month'] = z.index.astype(str)
    z['observed'] = z.index.to_timestamp('M')
    dates = s.index.to_series().groupby(s.index.to_period('M')).max()
    dates = dates.loc[dates.index < END.to_period('M')]  # no partial month
    z['spx_month_close'] = dates.reindex(z.index)
    z['spx_observed'] = s.reindex(z.spx_month_close).to_numpy()
    assert z.spx_observed.notna().all()
    if early:
        threshold = z.observed + pd.Timedelta(days=21)
        # Monthly H.6 arrives at 13:00 ET. For the earlier weekly regime the
        # selected H.6 is before day 21, allowing a session after its release.
        guard = z.h6_release + pd.to_timedelta(z.h6_release.lt('2021-02-01').astype(int), unit='D')
        required = pd.concat([threshold, guard], axis=1).max(axis=1)
        i = s.index.searchsorted(required)
        z['entry'] = [s.index[j] if j < len(s) else pd.NaT for j in i]
    else:
        z['entry'] = dates.reindex(z.index + 1).to_numpy()
    z['entry_lag_days'] = (z.entry-z.observed).dt.days
    z['entry_spx'] = s.reindex(z.entry).to_numpy()
    z['m2_usd_bn'] = z.m2_revised_usd_bn if revised else z.m2_archived_usd_bn.combine_first(
        z.seed_19990218_usd_bn)
    z['ratio_pct'] = z.debit_usd_mn / (10*z.m2_usd_bn)
    z['ratio_yoy_pct'] = 100*z.ratio_pct.pct_change(12, fill_method=None)
    z['debits_yoy_pct'] = 100*z.debit_usd_mn.pct_change(12, fill_method=None)
    z['spx_yoy_pct'] = 100*z.spx_observed.pct_change(12, fill_method=None)
    z['growth_gap_pp'] = z.debits_yoy_pct - z.spx_yoy_pct
    z['prior_q95_pct'] = z.ratio_pct.expanding(24).quantile(.95).shift()
    for col, field in [('ratio','ratio_pct'), ('spx_delayed','spx_observed'), ('spx_now','entry_spx')]:
        dd = 100*(1 - z[field]/z[field].rolling(12).max())
        if col == 'ratio' and mode.startswith('archive'):
            # In the current release all eleven earlier observations can have
            # been revised. This answers the real-time drawdown question. The
            # locked-print sensitivity instead chains each as-first-seen ratio.
            vintage = pd.DataFrame({i: z.debit_usd_mn.shift(i) /
                                     (10*src[f'm2_lag{i}_usd_bn']) for i in range(1,12)})
            vintage[0] = z.ratio_pct
            peak = vintage.max(axis=1, skipna=False)
            z['release_peak_pct'] = peak
            dd = 100*(1-z.ratio_pct/peak)
        z[col+'_dd_pct'] = dd
        for k in THRESHOLDS:
            z[f'{col}_{k}'] = first_hit(dd.ge(k), dd.notna())
    z['growth_spread'] = first_hit(z.growth_gap_pp.lt(0), z.growth_gap_pp.notna())
    z['extreme'] = z.ratio_pct.ge(z.prior_q95_pct).where(z.prior_q95_pct.notna()).astype('boolean')
    # The first visible run is left-censored if already extreme on first eligibility.
    z['extreme_start'] = z.extreme & ~z.extreme.shift().fillna(False)
    z['extreme_run'] = z.extreme_start.fillna(False).astype(int).cumsum().where(z.extreme)
    for name in SPLITS:
        z[name] = factors[name].reindex(z.entry).fillna('unknown').to_numpy()
    for j in (5, 21):
        z[f'prior_{j}s_pct'] = (100*s.pct_change(j, fill_method=None)).reindex(z.entry).to_numpy()
    for j in (50, 200):
        z[f'sma_{j}'] = s.rolling(j).mean().reindex(z.entry).to_numpy()
    bucket = pd.cut(z.spx_now_dd_pct, [-np.inf,5,10,15,np.inf], right=False,
                    labels=['0to5','5to10','10to15','15plus'])
    z['price_state'] = bucket.astype('string') + '_' + z.w21.astype('string')
    # A calibration history visible only from 18 Feb 1999 cannot make earlier signals.
    if not revised:
        z = z.loc['1999-01':].copy()
        assert (z.entry.isna() | z.entry.ge(z.h6_release)).all()
    if mode.startswith('locked'):
        for key in RULES[3:]:
            z[key] = pd.Series(pd.NA,index=z.index,dtype='boolean')
    z['expost_peak'] = False
    for year in (() if mode.startswith('locked') else (2000, 2007, 2026)):
        high = z[z.index.year == year].ratio_pct.idxmax()
        z.loc[high,'expost_peak'] = True
    assert z.entry.dropna().is_monotonic_increasing and z.entry.dropna().is_unique
    return z


def outcomes(s, row, h):
    rec = dict(mode_id=row.mode_id, month=row.month, entry=row.entry, horizon=h)
    if pd.isna(row.entry):
        return dict(rec, status='entry not yet observed'), []
    a = s.index.get_loc(row.entry)
    b = a+h
    if b >= len(s):
        return dict(rec, status='right censored'), []
    path = s.iloc[a:b+1]
    assert len(path) == h+1 and path.notna().all()
    price = path.to_numpy()
    raw = 100*(price[-1]/price[0]-1)
    low = price.argmin()
    dd = price / np.maximum.accumulate(price) - 1
    end = path.index[-1]
    # Keep a close at the boundary shared by consecutive legs. A window ending
    # exactly on the year's last session has no second leg.
    turns = np.flatnonzero(np.diff(path.index.year))
    delim = [0, *turns, h]  # keep even a zero first leg at the turn
    legs = []
    for k,(u,v) in enumerate(zip(delim, delim[1:]), start=1):
        legs.append(dict(rec, exit=end, leg=k, legs=len(delim)-1, start_date=path.index[u],
                         end_date=path.index[v], sessions=v-u,
                         gross_pct=100*(price[v]/price[u]-1),
                         worst_from_start_pct=100*(price[u:v+1].min()/price[u]-1)))
    assert np.isclose(np.prod([1+l['gross_pct']/100 for l in legs]),1+raw/100)
    return dict(rec, status='complete', exit=end, gross_pct=raw, long_net_pct=raw-COST,
                hedge_net_pct=-raw-COST, worst_from_entry_pct=100*(price[low]/price[0]-1),
                worst_date=path.index[low], max_drawdown_pct=100*dd.min(),
                drawdown_date=path.index[dd.argmin()], legs=len(legs)), legs


def regressions(src):
    rows = []
    for mode in ('archive_eom', 'revised_eom'):
        q = src[mode]
        for y, x in [('ratio_pct','spx_observed'), ('ratio_yoy_pct','spx_yoy_pct'),
                     ('debits_yoy_pct','spx_yoy_pct')]:
            for label, mask in [('all', np.ones(len(q), dtype=bool)),
                                ('pre2010', q.index.year < 2010), ('post2009', q.index.year >= 2010)]:
                pair = q.loc[mask, [y, x]].dropna()
                slope, constant = np.polyfit(pair[x], pair[y], 1)
                pred = constant + slope * pair[x]
                r2 = 1 - ((pair[y]-pred)**2).sum()/((pair[y]-pair[y].mean())**2).sum()
                rows.append(dict(mode_id=mode, dependent=y, independent=x, economic_period=label,
                                 start=str(pair.index.min()), end=str(pair.index.max()), n=len(pair),
                                 r_squared=r2, coefficient=slope, intercept=constant,
                                 latest_residual_pp=(pair[y]-pred).iloc[-1]))
    return pd.DataFrame(rows)


def cycle_test(y, signal):
    """One-sided cyclic shifts of all monthly outcomes, keeping clusters intact."""
    y = np.asarray(y, float)
    idx = np.flatnonzero(signal)
    assert len(idx) and np.isfinite(y).all()
    means = y[(idx[:,None]+np.arange(y.size)) % len(y)].mean(axis=0)
    return (means <= means[0] + 1e-12).mean()


@lru_cache(maxsize=8)
def random_blocks(n):
    # Give each consecutive year of monthly event indicators a random rank.
    # Preserve the shorter final block. A uniform circular offset avoids
    # mechanically aligning every reshuffle to the same month of the year.
    rng = np.random.default_rng(31122026+n)
    ranks = rng.random((DRAWS, (n+11)//12)).argsort(axis=1).astype('int16')
    offset = rng.integers(n, size=(DRAWS, 1), dtype='int16')
    return ranks, offset


def block_test(values, signal):
    """One-sided warning tests, the same shuffles for all four outcomes."""
    y = np.asarray(values, float)
    n = len(y)
    idx = np.flatnonzero(signal)
    ranks, offset = random_blocks(n)
    slot = ranks[:,idx//12]
    shift = (slot > ranks[:,[-1]]) * ((-n) % 12)
    mapped = (12*slot - shift + idx%12 + offset) % n
    obs = y[idx].mean(axis=0)
    return [(1 + np.count_nonzero(x[mapped].mean(axis=1) <= m+1e-12)) / (1+DRAWS)
            for x,m in zip(y.T,obs)]


def stats(v, base, group):
    """Same columns side-by-side for the signal and all eligible observations."""
    result = dict(group)
    for pre, x in [('',v), ('base_',base)]:
        result[pre+'n'] = len(x)
        if len(x) == 0:
            continue
        y = x.long_net_pct.to_numpy()
        result.update({pre+'mean_net_pct': y.mean(), pre+'median_net_pct': np.median(y),
                       pre+'down_net_pct': 100*(y < 0).mean(),
                       pre+'hedge_mean_net_pct': x.hedge_net_pct.mean(),
                       pre+'hedge_wins_pct': 100*(x.hedge_net_pct > 0).mean(),
                       pre+'mean_worst_pct': x.worst_from_entry_pct.mean(),
                       pre+'median_worst_pct': x.worst_from_entry_pct.median(),
                       pre+'worst_pct': x.worst_from_entry_pct.min(),
                       pre+'median_drawdown_pct': x.max_drawdown_pct.median()})
    return result


def summarize(panel, windows, legs):
    stats_rows, splits, incremental, turns = [], [], [], []
    cols = ['month','mode_id','entry',*SPLITS,'price_state','spx_now_dd_pct',*RULES]
    full = windows[windows.status.eq('complete')].merge(panel[cols],on=['month','mode_id','entry'],
                                                       validate='many_to_one')
    for (mode, h), sample in full.groupby(['mode_id','horizon'], sort=False):
        for rule in (RULES[:3] if mode.startswith('locked') else RULES):
            keys = dict(mode_id=mode, rule=rule, horizon=h)
            a = sample[sample[rule].notna() & sample.price_state.notna()].sort_values('entry')
            p = pd.PeriodIndex(a.month, freq='M')
            assert len(p) == len(pd.period_range(p.min(), p.max(), freq='M')), 'No missing months'
            mask = a[rule].to_numpy(dtype=bool)
            v = a[mask]
            row = stats(v, a, keys)
            if len(v):
                buckets = a.groupby('price_state')
                expected = buckets.long_net_pct.transform('mean')
                residual = a.long_net_pct - expected
                states_used = v.price_state.unique()
                adverse = a.worst_from_entry_pct
                expected_low = buckets.worst_from_entry_pct.transform('mean')
                p1,p2,p3,p4 = block_test(np.column_stack(
                    (a.long_net_pct, residual, adverse, adverse-expected_low)), mask)
                row.update(start=a.entry.min(), end=a.entry.max(), matched_n=a.price_state.isin(states_used).sum(),
                           matched_mean_net_pct=expected[mask].mean(),
                           matched_down_net_pct=100*a.long_net_pct.lt(0).groupby(a.price_state).transform('mean')[mask].mean(),
                           matched_delta_pp=residual[mask].mean(),
                           matched_mean_worst_pct=expected_low[mask].mean(),
                           p_raw=p1, p_matched=p2, p_adverse=p3, p_adverse_matched=p4,
                           p_cycle=cycle_test(a.long_net_pct, mask), p_cycle_matched=cycle_test(residual, mask),
                           n_nonoverlap=independent_windows(v))
            stats_rows.append(row)
            if mode != 'archive_eom':
                continue
            for field in SPLITS:
                for level, block in a.groupby(field, sort=False):
                    selected = block[block[rule]]
                    splits.append(stats(selected, block, dict(keys, split=field, level=level)))
            if rule.startswith('ratio_'):
                k = int(rule.split('_')[-1])
                for condition, t in [('index below threshold', a.spx_now_dd_pct.ge(k)),
                                     ('index not below threshold', a.spx_now_dd_pct.lt(k)),
                                     ('index crossing now', a['spx_now_'+str(k)].fillna(False)),
                                     ('no simultaneous index crossing', ~a['spx_now_'+str(k)].fillna(False))]:
                    block = a[t]
                    incremental.append(stats(block[block[rule]], block, dict(keys, condition=condition)))
            # Each turn is a real split of a single holding period. Summaries
            # compare only legs with the same horizon, leg count and ordinal.
            for (count, part), book in a[a.legs > 1].merge(
                    legs, on=['mode_id','entry','horizon','month','exit','legs'],suffixes=('_full','')
                    ).groupby(['legs','leg']):
                signal = book[book[rule]]
                turns.append(dict(keys, legs=count, part=part, n=len(signal),
                                  mean_gross_pct=signal.gross_pct.mean(), base_n=len(book),
                                  base_mean_gross_pct=book.gross_pct.mean()))
    results = pd.DataFrame(stats_rows)
    tests = ['p_raw','p_matched','p_adverse','p_adverse_matched','p_cycle','p_cycle_matched']
    family = len(results)*len(tests)
    results['tests'] = family
    for p in tests:
        results[p+'_adjusted'] = (results[p]*family).clip(upper=1)
    return results, pd.DataFrame(splits), pd.DataFrame(incremental), pd.DataFrame(turns)


def independent_windows(v):
    count, available = 0, pd.Timestamp.min
    for row in v.itertuples():
        if row.entry >= available:
            count += 1
            available = row.exit
    return count


def leave_one_out(panel, windows, clock='archive_eom'):
    """Descriptive influence under both preregistered publication clocks."""
    main = panel[panel.mode_id.eq(clock)]
    rows = []
    for h in HORIZONS:
        basis = windows.query('mode_id==@clock and status=="complete" and horizon==@h')
        dates = main[['month','price_state','ratio_10']].merge(basis,on='month',validate='one_to_one')
        dates = dates[dates.ratio_10.notna()]
        for event in dates.loc[dates.ratio_10,'month']:
            d = dates[dates.month.ne(event)]
            v = d[d.ratio_10]
            result = dict(rule='ratio_10',mode_id=clock,horizon=h,
                          excluded_observation=event,n=len(v),base_n=len(d),
                          matched_n=d.price_state.isin(v.price_state).sum())
            for field in ['long_net_pct','worst_from_entry_pct']:
                result['mean_'+field] = v[field].mean()
                result['base_mean_'+field] = d[field].mean()
                result['matched_mean_'+field] = d.groupby('price_state')[field].transform('mean')[d.ratio_10].mean()
            rows.append(result)
    return pd.DataFrame(rows)


def audit(s):
    grid = pd.date_range('2026-12-22',END)
    marks = pd.DataFrame({'date':grid,'spx':s.reindex(grid).to_numpy(),
                          'vix':daily('^VIX').close.reindex(grid).to_numpy()})
    closed = marks.date.dt.dayofweek.ge(5) | marks.date.eq('2026-12-25')
    assert marks.loc[~closed,['spx','vix']].notna().all().all()
    marks['status'] = np.where(closed,'exchange closed','dated close')
    marks['m2_h6'] = np.where(marks.date.eq('2026-12-22'),'November released','no monthly release')
    marks['finra'] = 'monthly only, publication day not supplied'
    return marks


def run():
    z, s = inputs(), spx()
    factors = states(s)
    bundles = {m:month_panel(z, s, factors, m) for m in MODES}
    regress = regressions(bundles)
    panel = pd.concat(bundles.values(), ignore_index=True)
    windows, legs = [], []
    for row in panel.itertuples():
        for h in HORIZONS:
            w, l = outcomes(s, row, h)
            windows.append(w)
            legs.extend(l)
    windows, legs = pd.DataFrame(windows), pd.DataFrame(legs)
    events = []
    for name in RULES + ['expost_peak']:
        q = panel[panel[name].astype('boolean').fillna(False)].copy()
        q['rule'] = name
        events.append(q)
    cases = pd.concat(events, ignore_index=True).merge(
        windows, on=['mode_id','month','entry'], validate='many_to_many')
    cases = cases.sort_values(['mode_id','rule','month','horizon'])
    cols = ['mode_id','rule','month','h6_release','entry','horizon','status','exit','gross_pct',
            'long_net_pct','hedge_net_pct','worst_from_entry_pct','worst_date','max_drawdown_pct',
            'drawdown_date','legs','ratio_pct','ratio_dd_pct','spx_delayed_dd_pct','spx_now_dd_pct',
            'growth_gap_pp','prior_q95_pct','extreme_run',*SPLITS]
    save(panel,'monthly')
    save(windows,'windows')
    save(legs,'legs')
    save(cases[cols],'cases')
    save(regress,'regressions')
    save(audit(s),'audit')
    save(leave_one_out(panel, windows),'influence')
    save(leave_one_out(panel, windows, 'archive_21d'),'fast_influence')
    result, splits, incremental, turns = summarize(panel, windows, legs)
    save(result,'tests')
    save(splits,'splits')
    save(incremental,'incremental')
    save(turns,'turn_summary')
    print(regress.to_string(index=False))
    print(result.query('mode_id=="archive_eom" and horizon==63').to_string(index=False))


if __name__ == '__main__':
    run()
