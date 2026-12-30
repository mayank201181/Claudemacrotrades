"""Condition the two existing KOSPI clocks on lagged drawdown and volatility. No new trade."""
from __future__ import annotations

from hashlib import sha256

import numpy as np
import pandas as pd

from kgrid import OUT, PRIMARY, write

FEATURES = ['week', 'gap50', 'gap200', 'rv20']
LIVE = '2026-12-17'
FIRST = '2005-01-03'


def read(name):
    return pd.read_csv(OUT/name)


def construct():
    from panels import RAW
    prices = pd.read_csv(RAW/'kospi_long.csv', parse_dates=['date'], index_col='date').kospi
    p = prices.sort_index().loc['1999':'2026-12-18']
    data = pd.read_csv(RAW/'kr_investors_krx.csv', parse_dates=['date'])
    f = data[data.market.eq('kospi')].set_index('date').foreign.sort_index().loc[FIRST:'2026-12-18']
    assert f.index.equals(p.loc[FIRST:].index) and f.notna().all()
    streak = f.lt(0).groupby(f.ge(0).cumsum()).cumsum().astype(int)
    d = p.rename('close').to_frame()
    d['mark'] = np.arange(len(p))
    d['age'] = streak
    d['week'] = 100*(p/p.shift(5) - 1).shift()
    d['gap50'] = 100*(p/p.rolling(50).mean() - 1).shift()
    d['gap200'] = 100*(p/p.rolling(200).mean() - 1).shift()
    d['rv20'] = (np.log(p).diff().rolling(20).std(ddof=1)*100*np.sqrt(252)).shift()
    d['prior'] = d.index.to_series().shift()
    for k in (0, 1):
        d[f'entry{k}'] = d.index.to_series().shift(-k)
        d[f'exit{k}'] = d.index.to_series().shift(-60-k)
        d[f'cash{k}'] = 100*(p.shift(-60-k) / p.shift(-k) - 1) - .02
    d.index.name = 'date'
    # Store only the opportunity set, including every historical signal whether or not held.
    d = d.loc[d.age.notna() & d.gap50.le(0) & d.gap200.le(0) & d.age.le(10)]
    assert d[FEATURES].notna().all().all()
    d['age'] = d.age.astype(int)
    for k in (0, 1):  # Unfinished marks are never observed outcomes.
        d.loc[d.index == LIVE, f'cash{k}'] = np.nan
    assert len(d[d.age == 10]) == 21 and d.index[d.age.eq(10)][-1] == pd.Timestamp(LIVE)
    write(d.reset_index(), 'stress_pool.csv.gz')


def percentile(arr, value):
    return ((arr < value).sum() + .5*(arr == value).sum()) / len(arr)


def diagnose():
    d = read('stress_pool.csv.gz').set_index('date')
    assert d.index.is_unique and d.index.is_monotonic_increasing
    events = read('events.csv.gz')
    prior = events[events.variant.eq(PRIMARY) & events.era.eq('main')].set_index('date')
    assert list(prior.index) + [LIVE] == list(d.index[d.age.eq(10)])
    held = list(prior.index[prior['sample'].eq('holdout')])
    assert len(held) == 6
    for delay, variant in [(0, PRIMARY), (1,'i04_d10_h60')]:
        ref = events[events.variant.eq(variant) & events.era.eq('main')].set_index('date')
        np.testing.assert_allclose(ref.net, d.loc[ref.index, f'cash{delay}'], atol=2e-10)
        assert list(ref.index[ref['sample'].eq('holdout')]) == held
    rows, matches = [], []
    for date in held + [LIVE]:
        signal = d.loc[date]
        pool = d[(d.age < 10) & (d.mark + 61 < signal.mark)].copy()
        assert pool.exit1.le(signal.prior).all()
        initial = len(pool)
        for a in d.loc[d.age.eq(10) & d.mark.lt(signal.mark), 'mark']:
            pool = pool[(pool.mark - a).abs() > 61]
        target = {k: percentile(pool[k], signal[k]) for k in FEATURES}
        ranks = (pool[FEATURES].rank(method='average') - .5)/len(pool)
        pool['d2'] = (ranks - pd.Series(target)).pow(2).sum(axis=1)
        used = []
        for row in pool.sort_values('d2', kind='stable').itertuples():
            if all(abs(x - row.mark) > 61 for x in used):
                used.append(row.mark)
            if len(used) == 5:
                break
        assert len(used) == 5
        group = pool[pool.mark.isin(used)].sort_values('d2', kind='stable')
        for j, (ref, z) in enumerate(group.iterrows(), start=1):
            matches.append(dict(signal=date, match=j, date=ref, entry0=z.entry0, exit0=z.exit0,
                                entry1=z.entry1, exit1=z.exit1, distance=np.sqrt(z.d2),
                                **{k:z[k] for k in FEATURES}, cash0=z.cash0, cash1=z.cash1))
        miss = [k for k in FEATURES if not group[k].min() <= signal[k] <= group[k].max()]
        rows.append(dict(date=date, prior=signal.prior, initial=initial, available=len(pool),
                         min_distance=np.sqrt(group.d2.min()), max_distance=np.sqrt(group.d2.max()),
                         **{k:signal[k] for k in FEATURES}, **{k+'_pct':v*100 for k,v in target.items()},
                         unbracketed='|'.join(miss), actual0=signal.cash0, matched0=group.cash0.mean(),
                         excess0=signal.cash0-group.cash0.mean(), actual1=signal.cash1,
                         matched1=group.cash1.mean(), excess1=signal.cash1-group.cash1.mean()))
    return pd.DataFrame(rows), pd.DataFrame(matches)


def check():
    for name, frame in zip(('stress.csv','stress_matches.csv'), diagnose()):
        x = read(name).fillna('')
        pd.testing.assert_frame_equal(x,frame.fillna(''),check_dtype=False,rtol=1e-9,atol=1e-10)
    print('Korean stress controls verified for six held triggers and the open event.')


if __name__ == '__main__':
    import sys
    if not __debug__:
        raise RuntimeError('Do not disable checks')
    assert sha256((OUT/'stress_design.md').read_bytes()).hexdigest() == (
        '04e13453abe5e21c66e4da5a044d4f9654f77c38fda92e14bd8a950afc926693')
    if sys.argv[1:] == ['--build']:
        construct()
        summary, matched = diagnose()
        write(summary, 'stress.csv')
        write(matched, 'stress_matches.csv')
    elif sys.argv[1:]:
        raise SystemExit('Use --build or no arguments')
    check()
