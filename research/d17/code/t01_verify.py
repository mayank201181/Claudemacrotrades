"""Sanity checks independent of the output writer. Run after t01_study.py."""
from itertools import product
import numpy as np
import pandas as pd

import common
from t01_engine import HORIZONS, Series, tail
from t01_study import OUT, RT_COST, SYMS


def table(name):
    return pd.read_csv(OUT/f't01_{name}.csv')


def synthetic():
    # Exact 50% fails, exact 10% qualifies, touching a pivot is not breaking it.
    dates = pd.bdate_range('2024-12-20', periods=14)
    prices = [100, 90, 95, 95.1, 96, 90, 89, 88, 96, 96.1, 100, 88, 100.1, 54]
    q = pd.DataFrame({'close':prices, 'high':prices, 'low':prices}, index=dates, dtype=float)
    s = Series(q, 'C')
    eps, _, _, _ = s.episodes()
    event = eps[0]
    assert [event.peak, event.low1, event.qualify, event.bounce, event.undercut, event.low2,
            event.signal] == [0,1,3,4,6,7,9]
    assert s.races([9], 100., 88.)[1][0] == 12
    assert Series(q.iloc[:9], 'C').episodes()[0][-1].signal == -1
    assert Series(q.iloc[:10], 'C').episodes()[0][-1].signal == 9
    # A missing bar must break setup, forward mark and race.
    q.iloc[6, 0] = np.nan
    assert all(e.signal == -1 for e in Series(q, 'C').episodes()[0])
    q.iloc[6, 0] = 89
    q.iloc[10, 0] = np.nan
    z = Series(q, 'C')
    assert np.isnan(z.fwd[2][9]) and np.isnan(z.races([9], 100., 88.)[0][0])
    q.iloc[10] = [100, 101, 82]
    z = Series(q, 'HL')
    assert np.isnan(z.races([9], 100., 88.)[0][0])
    q.iloc[9] = [96, 97, 87]
    assert 'low_and_breakout' in Series(q, 'HL').episodes()[0][0].ambiguity
    # Independently sum all 2^n outcomes for the tail formula.
    p = [.25, .51, .68, .99]
    direct = sum(np.prod([v if bit else 1-v for bit, v in zip(bits,p)])
                 for bits in product((0,1),repeat=len(p)) if sum(bits) >= 3)
    assert np.isclose(tail(p, 3), direct)


def audit():
    data = table('cases')
    assert data.event_id.is_unique
    assert not data.race.isna().any()
    assert data.signal.max() <= common.END.strftime('%Y-%m-%d')
    assert (data.n_C_asof.dropna() <= data.n_C[data.n_C_asof.notna()]).all()
    assert (data.n_D_asof.dropna() <= data.n_D[data.n_D_asof.notna()]).all()
    for field in data.columns[data.columns.str.startswith('p_')]:
        assert data[field].dropna().between(0,1).all()
    # Independent slicing checks for every case, including neighbouring cutoffs.
    for (market, mode), subset in data.groupby(['market','mode']):
        base = common.daily(SYMS[market.split('_')[0]])
        if market=='Dow' and mode=='C':
            from dow_history import dow_close
            base = dow_close(base)
        if market == 'SPX_reset':
            base = base.loc['1950':]
        c = base.close.to_numpy()
        h, l = (base.high.to_numpy(),base.low.to_numpy()) if mode.startswith('HL') else (c,c)
        good = (c >= l) & (c <= h)
        if mode == 'HL':
            good &= h > l
        for row in subset.itertuples():
            p,a,q,b,u,d,i = base.index.get_indexer(pd.to_datetime(
                [row.peak,row.low1,row.qualify,row.bounce,row.undercut,row.low2,row.signal]))
            assert p <= a < q <= b < u <= d < i
            assert good[p:i+1].all()
            assert h[p] >= h[good & (np.arange(len(h))<p)].max(initial=-np.inf)
            assert h[p] >= h[p:i].max() and l[a] == l[p:q].min()
            assert l[a] <= h[p]*(1-row.fall/100.) and h[q]>l[a]+(h[p]-l[a])*row.bounce_rule/100.
            assert h[b] == h[q:u].max() and l[u] < l[a] and l[d] == l[u:i].min()
            assert h[i] > h[b] and h[u:i].max(initial=-np.inf) <= h[b]
            assert np.isclose(100*(h[p]/c[i]-1),row.to_H_pct)
            assert np.isclose(100*(l[d]/c[i]-1),row.to_L2_pct)
            if pd.notna(row.p_A):
                assert np.isclose(row.p_A, np.log(c[i]/l[d])/np.log(h[p]/l[d]))
            if row.race in ['high','low','open','missing_bar','both_same_bar']:
                # This loop intentionally makes no call to the search tables.
                end = i
                result = 'open'
                for j in range(i+1,len(c)):
                    if not good[j]:
                        result = 'missing_bar'
                        break
                    end = j
                    if h[j] > h[p] or l[j] < l[d]:
                        result = ('both_same_bar' if h[j] > h[p] and l[j] < l[d]
                                  else ('high' if h[j] > h[p] else 'low'))
                        break
                assert row.race == result and end-i == row.sessions
                assert np.isclose(row.worst_from_entry_pct, 100*(l[i+1:end+1].min(initial=c[i])/c[i]-1))
            for k in HORIZONS:
                net = getattr(row, f'net_{k}_pct')
                if i+k >= len(c) or not good[i:i+k+1].all():
                    assert pd.isna(net)
                else:
                    assert np.isclose(net, 100*(c[i+k]/c[i]-1)-RT_COST, atol=1e-7)
    # Recompose every annual leg and reconcile correction controls to the case ledger.
    legs = table('year_legs')
    assert (legs.leg_from <= legs.leg_to).all()
    for _, f in legs.groupby(['event_id','window']):
        assert len(f)>=2 and (f.leg_to.to_numpy()[:-1] == f.leg_from.to_numpy()[1:]).all()
        assert np.isclose(100*((1+f.leg_pct/100).prod()-1), f.full_pct.iloc[0], atol=1e-5)
    controls = table('correction_controls')
    for key, f in controls.groupby('event_id'):
        row = data[data.event_id == key].iloc[0]
        assert np.isclose(f.high_first.mean(),row.p_D,equal_nan=True)
        assert f.high_first.count() == row.n_D
        assert f.dropna(subset=['high_first']).own_H.nunique() == row.cycles_D
    # The 1929 bounce survives all intervening closes until 1954 on this archived vintage.
    x = common.daily('^GSPC').close
    assert np.isclose(x.loc[:'1929-10-04'].max(), 31.86)
    assert x.loc['1929-10-11':'1954-07-29'].max() < x.loc['1929-10-10'] < x.loc['1954-07-30']
    assert x.loc['1929-10-11':'1954-07-29'].idxmin() == pd.Timestamp('1932-06-01')
    assert x.loc['2026-12-04':'2026-12-23'].max() <= x.loc['2026-12-03'] < x.loc['2026-12-24']
    primary = data[(data.market=='SPX') & (data['mode']=='C') & data.fall.eq(10) & data.bounce_rule.eq(50)]
    assert primary.high_first.count()==9 and primary.high_first.sum()==8 and primary.race.eq('open').sum()==1
    assert primary[primary.race.eq('low')].signal.item()=='1957-05-17'
    coverage = table('coverage')
    assert coverage.last_valid.eq('2026-12-30').all()
    for name in ['cases','tests','splits','specs','forward','clusters','coverage','funnel',
                 'year_legs','correction_controls','prospective','today']:
        assert len(table(name)) > 0
    print(f'PASS. Checked {len(data)} dated setups, {len(legs)} annual legs, '
          f'{len(controls)} correction-control rows, ties, unknowns, timing and tails.')


if __name__ == '__main__':
    synthetic()
    audit()
