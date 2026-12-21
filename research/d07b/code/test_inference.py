"""Small artificial panels for clocks, overlap, resampling, frictions and grading."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import false_discovery_control, ttest_1samp

from family import primary_grade
from inference import bh, evaluate, stats


def quotes(dates, gross=1., cost=.1):
    dates = pd.to_datetime(dates)
    return pd.DataFrame(dict(date=dates, entry=dates, exit=dates, gross=gross, cost=cost,
                             w=0., ma50=0, ma200=1))


def test_chronology_no_leak_and_short_cost():
    d = pd.bdate_range('2010', '2026')
    x = quotes(d, np.arange(len(d)) * .001 - 1.)
    selected = x.iloc[::207].copy()
    other = x.drop(selected.index)
    selected.loc[selected.index[0], 'era'] = 'pre'
    selected['era'] = selected.era.fillna('main')
    a = evaluate('trade', selected.iloc[::-1], other, direction=-1)
    e = a.events
    main = e[e.era.eq('main')].sort_values('date')
    n_held = int(np.ceil(.3 * len(main)))
    assert main['sample'].tolist() == ['is'] * (len(main)-n_held) + ['holdout'] * n_held
    assert e['sample'].eq('pre').sum() == 1
    np.testing.assert_allclose(e.net, -e.gross - .1)
    selected.loc[selected.date.isin(main.tail(n_held).date), 'gross'] = -80.
    b = evaluate('trade', selected, other.sample(frac=1, random_state=8), direction=-1)
    pd.testing.assert_series_equal(a.summary.iloc[0], b.summary.iloc[0])
    pd.testing.assert_series_equal(a.summary.iloc[3], b.summary.iloc[3])
    assert a.summary.iloc[1]['mean'] != b.summary.iloc[1]['mean']


def test_bartlett_calendar_not_row_lags():
    v = np.array([2., -3., 7., -1.])
    z = quotes(['2016-11-01', '2016-11-04', '2016-11-11', '2017-02-01']).assign(net=v)
    z.loc[0, 'exit'] = z.at[0, 'entry'] + pd.Timedelta(days=5)
    u = v - v.mean()
    # The first window expands a requested 2-day lag to 5. Only one pair enters.
    expected = (u @ u + 2 * (1 - 3 / 6) * u[0] * u[1]) / 12
    b = stats(z, 2)
    assert b['se'] == pytest.approx(np.sqrt(expected))
    assert b['t'] == pytest.approx(v.mean()/np.sqrt(expected))
    assert b['lag_days'] == 5 and b['disjoint'] == 3
    spaced = z.assign(entry=pd.date_range('1980', periods=4, freq='YS'))
    spaced['exit'] = spaced.entry
    ref = ttest_1samp(v, 0, alternative='greater')
    assert stats(spaced, 30)['p'] == pytest.approx(ref.pvalue)


def test_placebos_keep_stratum_and_month_weekday():
    x = quotes(['2020-01-06', '2020-01-13', '2020-01-20', '2020-01-27'])
    # The split falls inside January, and both held events share one valid control.
    assert not set(x.date) & {pd.Timestamp('2021-01-04')}
    x['stratum'] = '7am'
    c = quotes(['2021-01-04', '2021-01-05', '2021-02-01', '2022-01-03'], [2., 100., 200., -100.])
    c['stratum'] = ['7am', '7am', '7am', '9am']
    a = evaluate('dates', x, c, direction=1)
    b = evaluate('dates', x, c.iloc[::-1], direction=1)
    pd.testing.assert_frame_equal(a.summary, b.summary)
    row = a.summary.iloc[1]
    assert row.matched_short_cells == 1 and row.matched_min_pool == 1
    assert row.matched_null_mean == pytest.approx(1.9) and row.matched_p == 1
    assert row.shuffle_min_pool == 3 and row.shuffle_draws == 1000
    assert row.shuffle_null_mean == pytest.approx((2 + 100 + 200 + 2) / 5 - .1, abs=4)
    assert a.summary.iloc[0].matched_missing_cells == 1 and np.isnan(a.summary.iloc[0].matched_rank)


def test_permutation_membership_ties_and_zeros():
    e = quotes(['2024-01-01'], .1)
    c = quotes(['2024-01-08'], .1)
    r = evaluate('zero', e, c, direction=1).summary.iloc[1]
    assert r.hits == 0 and r.matched_rank == 50 and r.shuffle_rank == 50
    assert r.matched_tied == 1000 and r.matched_p == 1 and np.isnan(r.t)
    r = evaluate('maximum', e.assign(gross=10.), c, direction=1).summary.iloc[1]
    assert r.matched_p == pytest.approx(1/1001)
    assert .44 < r.shuffle_p < .56  # observed row is a possible reallocation
    assert abs(r.shuffle_rank - 75.) < 4


def test_missing_cells_and_quality_guards():
    e = quotes(['2020-12-15'])
    c = quotes(['2020-12-16'])
    s = evaluate('sparse', e, c, direction=1).summary
    assert np.isnan(s.iloc[1].matched_p) and s.iloc[1].shuffle_draws == 1000
    assert not evaluate('none', e.iloc[:0], c, direction=1).summary.n.sum()
    for a, b in [(e, e), (pd.concat([e, e]), c), (e.assign(cost=-.2), c),
                 (e.assign(gross=np.nan), c), (e.assign(exit='2015-12-10'), c),
                 (e.assign(ma50=13.), c), (e.assign(sample='is'), c)]:
        with pytest.raises(ValueError):
            evaluate('bad', a, b, direction=1)


def test_bh_and_grades():
    p = [1., .01, .4, .01, .007, .1, .2, 1., .38]
    np.testing.assert_allclose(bh(p), false_discovery_control(p))
    assert primary_grade(True, True, True, True, 7, 1.) == 'A'
    assert primary_grade(True, True, True, False, 7, 1.) == 'B'
    assert primary_grade(True, False, True, False, 7, 1.) == 'B'
    assert primary_grade(False, False, False, False, 2, -1.) == 'C'
    assert primary_grade(False, False, False, False, 4, -1.) == 'D'
