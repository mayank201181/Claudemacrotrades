"""Clock and falsification contract. No real market observation required."""
import numpy as np
import pandas as pd

from definitions import GRID, UNIVERSE, FIXED
from exchanges import clean_open, cut
from inference import (CASES, adjust, calendar_shifts, date_means, grade, matched, periods, timing_null)
from panels import (attach_gap, compress, daily_change, move, normal, prior, slope, source_path)
from public import NY


def test_universe_and_cut():
    assert len(UNIVERSE) == len(set(UNIVERSE)) == 58
    assert set(UNIVERSE) <= FIXED.keys()
    x = pd.Series([1.]*21 + [1000., -17.])
    y = normal(x, 0.)
    assert y.isna().sum() == 21
    assert y.iloc[21] == 1.2533 and y.iloc[-1] > 1.2533
    assert normal(x, 5.).iloc[21] == 5.


def test_250_known_pairs():
    idx = pd.bdate_range('2010-01-01', periods=260)
    x = pd.Series(np.arange(260, dtype=float), index=idx)
    y = 2*x+7
    y.iloc[0] = np.nan
    y.iloc[251] = 7000
    b = slope(x, y)
    assert b.iloc[250:251].isna().all()
    assert abs(b.iloc[251]-2) < 1e-10
    assert b.iloc[252] > 2
    z = x.copy()
    z.index = z.index[:251].append(z.index[251:]+pd.Timedelta(days=700))
    assert np.isnan(slope(z, z).iloc[251])


def test_spring_and_fall():
    t = pd.to_datetime(['2024-03-08 21:00Z','2024-03-11 20:00Z','2024-11-01 20:00Z','2024-11-04 21:00Z'])
    y = pd.DataFrame({'close': [1.,2.,3.,4.]},index=t)
    assert cut(y, NY, 17, 'close').tolist() == [1.,2.,3.,4.]
    assert cut(y, NY, 16, 'close').empty


def fake_source():
    d = pd.DataFrame({'z': [-2., 2.2, 0.2, 1., -3.], 'sigma': 1.,
                      'increment': [1., 2., 1., 1., 11.]}, index=pd.bdate_range('2020-01-02', periods=5))
    return d.assign(big=d.z.abs() >= 2)


def test_reopening_and_reverse():
    s = fake_source()
    t = pd.to_datetime(['2020-01-07', '2020-01-08', '2020-01-09'])
    e = compress(s,t)
    assert e.legs.tolist() == [3,1,1]
    assert e.shocks.tolist() == [2,0,1]
    assert e.event.iat[0] == pd.Timestamp('2020-01-03')
    assert np.isclose(e.x.iat[0], .4)
    assert e.holiday.tolist() == [True, False, False]
    west = compress(s,t,reverse=True)
    assert west.legs.tolist() == [4,1]
    assert (west.event <= west.index).all()
    assert (e['last'] < e.index).all()
    # Friday to Monday alone is not a holiday carry.
    assert not compress(s.iloc[1:2], pd.to_datetime(['2020-01-06'])).holiday.any()


def test_attribution_no_future_ny_close():
    s = fake_source()
    d = compress(s, pd.to_datetime(['2020-01-07', '2020-01-08', '2020-01-09']))
    test = source_path(d, s, pd.to_datetime(['2020-01-08', '2020-01-09', None]))
    assert np.allclose(test[:2], [1., 11.])
    assert np.isnan(test[-1])


def test_regime_strictly_prior():
    t = pd.date_range('2000-01-01', periods=3)
    x = pd.Series([0., 1., 0.], index=t)
    y = prior(x, t)
    assert np.isnan(y.iat[0]) and y.iloc[1:].tolist() == [0., 1.]


def test_residual_classification_both_signs():
    d = pd.DataFrame({'pred': [1.,-1.,-1.,.24,1.], 'gap': [0.,0.,-2.,-2.,.25]})
    out = attach_gap(d)
    assert out.under.tolist() == [True,True,False,False,False]
    assert out.over.tolist() == [False,False,True,False,False]
    assert out.broken.tolist() == [True,True,False,False,True]
    assert out.aim.tolist() == [1.,-1.,1.,1.,1.]


def test_stale_and_causal_open():
    x = pd.DataFrame({'open': [100.]*70+[102.]*70, 'close':100.,'low':99.,'high':103.})
    assert not clean_open(x).iloc[:72].any()
    assert clean_open(x).iat[-1]
    unchanged = clean_open(x).iloc[:-1]
    x.loc[139, 'open'] = 10.
    assert unchanged.equals(clean_open(x).iloc[:-1])


def test_no_roll_jump_and_yield_direction():
    d = pd.DataFrame({'open':[10.,20.], 'close':[11.,21.], 'roll':[0,1]},
                     index=pd.date_range('2000-01-01',periods=2))
    assert np.isclose(daily_change('COPPER',d).iat[1],1e4*np.log(21/20))
    assert move(4.,5.,'US10Y') == 1.
    assert move(4.,5.,'US2_F') < 0


def test_clustering_rotation_and_exhaustive_example():
    ids = np.array([0,0,1])
    days = np.array([0,0,1])
    v = np.array([[1.,2.,np.nan], [1.,-2.,4.]])
    shifts = np.array([[0,1,2],[1,2,0],[2,0,1]])
    z, n = timing_null(days, ids, np.ones(3), v, shifts)
    assert n.tolist() == [2.,2.,1.]
    assert np.allclose(z, [-1/np.sqrt(2.),6/np.sqrt(2.),1.])
    assert date_means(days,np.array([1.,2.,-1.]))[1].tolist() == [1.5,-1.]
    matrix = calendar_shifts(draws=3)
    assert (matrix != np.arange(len(GRID))[:,None]).all()
    assert np.all(GRID.year.to_numpy()[matrix] == GRID.year.to_numpy()[:,None])
    assert np.array_equal(np.sort(matrix[:,1]), np.arange(len(GRID)))


def test_controls_cannot_know_unfinished_return():
    days = np.arange(18000, 18010)
    ends = days + 5
    actual, win = matched(days, ends, np.zeros(10,dtype=int), np.ones(10,dtype=bool),
                          np.array([4,8]), np.arange(10,dtype=float))
    assert np.isnan(actual[0]) and actual[1] == 1
    assert np.isclose(win[1], 2/3)


def test_period_embargo_and_bh():
    v = np.zeros(3,dtype=CASES)
    v['date'] = GRID.get_indexer(pd.to_datetime(['2018-12-20','2018-12-31','2019-01-02']))
    v['end'] = np.array(['2018-12-24','2019-01-04','2019-01-09'],dtype='datetime64[D]').astype(int)
    assert [len(r) for _, r in periods(v)] == [3,1,1]
    assert np.allclose(adjust([.001,.35,.01]),[.003,.35,.015])
    assert np.isnan(adjust([np.nan])[0])
    sample = dict(n=40, q=.1, to18_q=.1, to18_n=20, from19_n=20, to18_net=.2, from19_net=.1,
                  matched_n=30, edge=.05, net=.15, gross=.2, hit=.55, drop_crises=.1)
    assert grade(sample)['grade']=='A'
    assert grade(dict(sample, q=.2))['grade']=='B'
    assert grade(dict(sample, to18_q=.5))['grade']=='B'
    assert grade(dict(sample, q=.2, edge=-.01))['grade']=='C'
    assert grade(dict(sample, gross=-.2, net=-.3))['grade']=='D'


def test_complete_synthetic_clock_and_scoring(monkeypatch, tmp_path):
    """Exercise every stage through reporting on artificial marks only."""
    import panels
    import study
    import results
    import inference
    from types import SimpleNamespace
    rng = np.random.default_rng(191)
    ix = pd.bdate_range('2015-01-02', '2021-05-01')
    draw = rng.normal(0., .01, (len(ix), 6))
    frames = {}
    for i, name in enumerate(['SPX','N225','HSI']):
        op = 100*np.exp(np.cumsum(draw[:,i]*.4))
        cl = op*np.exp(draw[:,3+i])
        f = pd.DataFrame({'open': op,'close':cl}, index=ix)
        if i:
            f = f.drop(ix[[260, 450, 760, 999]])
        frames[name] = f
    frames['JP10Y'] = pd.DataFrame({'open':np.nan, 'close':np.cumsum(draw[:,1])*100},index=ix)
    controls = pd.DataFrame({s: np.arange(len(GRID))%2 for s in ['vix','move','corr']},index=GRID)
    monkeypatch.setattr(panels,'states',lambda: controls)
    monkeypatch.setattr(panels, 'tape', lambda symbol, kind='daily': frames[symbol])
    monkeypatch.setattr(panels, 'flags', lambda s, idx: pd.DataFrame({'news':np.arange(len(idx))%3==0,
                                                                    'known':np.arange(len(idx))%5==0}, index=idx))
    t = tmp_path / 'tables'
    monkeypatch.setattr(study, 'WORK', tmp_path / 'work')
    monkeypatch.setattr(study, 'TABLES', t)
    monkeypatch.setattr(results, 'TABLES', t)
    monkeypatch.setattr(study, 'east_specs', lambda: [('SPX', code, 'NY', 'daily', 'direct')
                                                    for code in ['N225','HSI','JP10Y']])
    monkeypatch.setattr(study, 'west_specs', lambda: [('N225', 'SPX', 'NY', 'main', 'direct')])
    monkeypatch.setattr(study, 'calendar_shifts', lambda: calendar_shifts(draws=21))
    monkeypatch.setattr(study, 'cost_table', lambda: pd.DataFrame({'round_trip':[2.]*4}, index=list(frames)))
    panels.source.cache_clear()
    panels.target.cache_clear()
    try:
        x = panels.east_panel('SPX','N225')
        assert ((x['last'] < x.index) & (x['first'] <= x.event)).all()
        assert np.allclose((x.gap+x.day).dropna(), x.total.dropna(), atol=1e-9)
        assert x.first_cross.dropna().isin([0,1,2]).all()
        assert x.loc[x.hit0 == 1, 'first_cross'].eq(1).all()
        study.build()
        study.score()
        results.tables()
        tests = pd.read_csv(t / 'tests.csv')
        assert tests.test.is_unique
        assert set(tests['state']) == set(inference.STATES)
        assert tests['grade'].isin(list('ABCD')).all()
        assert tests.loc[tests.measure == 'day', 'cost'].gt(0).all()
        assert tests.loc[tests.measure == 'open', 'cost'].eq(0).all()
        assert tests.loc[tests.measure == 'close', 'target'].eq('JP10Y').all()
        assert (t / 'holiday_dates.csv.gz').exists()
        assert pd.read_csv(t / 'events.csv.gz').columns.intersection(['mark', 'level', 'price']).empty
        assert len(pd.read_csv(t / 'late.csv')) > 0
    finally:
        panels.source.cache_clear()
        panels.target.cache_clear()


def test_repeated_bars_include_copied_ranges_and_closed_endpoints():
    from exchanges import stale_copies
    t = pd.bdate_range('2011-01-03', periods=6)
    x = pd.DataFrame(dict(open=[12,12,12,12,11,12],high=[15,15,13,13,13,16],
                          low=[11,11,12,12,11,12],close=[13,13,13,13,12,12]),index=t)
    assert stale_copies(x, t[[0,1,4]]).tolist() == [False,True,True,True,False,False]


def test_vix_invalid_range_and_early_vendor_disagreement():
    from exchanges import vix_audit
    d = pd.DataFrame(dict(open=[11.,9.,11.,11.], low=10, high=12, close=11),
                     index=pd.bdate_range('2016-04-12',periods=4))
    y = d.copy()
    y.loc[y.index[2]:,'open'] = 10.9
    bad, notes = vix_audit(d,y)
    assert bad.tolist() == [False,True,True,False]
    assert notes.discard_open.sum() == 2


def test_many_rows_one_date_do_not_qualify_for_placebo():
    from inference import p_value
    records = np.zeros(20,dtype=CASES)
    records['date'][10:]=1
    assert np.isnan(p_value(records,0.,None,None)[0])


def test_like_for_like_matched_rates_count_each_date_once():
    from inference import one_score
    r = np.zeros(5, dtype=CASES)
    r['date'] = [0, 0, 0, 1, 2]
    r['gross'] = [3., -1., 8., 2., -10.]
    r['base'] = [1., 0., np.nan, 1.5, np.nan]
    r['base_hit'] = [.25, .75, np.nan, 1., np.nan]
    s = one_score(r)
    assert s['n'] == 3 and s['matched_n'] == 2
    assert s['hit'] == 2/3 and s['paired_hit'] == s['matched_hit'] == .75
    assert s['paired_net'] == 1.5 and s['matched'] == 1.0 and s['edge'] == .5


def test_snapshot_never_uses_a_later_open_or_a_future_outcome(monkeypatch):
    import snapshot
    ix = pd.bdate_range(end=snapshot.CUT, periods=350)
    m = len(ix)
    rng = np.random.default_rng(412)
    z = rng.normal(0., .5, m)
    z[-1] = 3.
    s = pd.DataFrame(dict(z=z, sigma=1., big=np.abs(z)>=2), index=ix)
    values = np.r_[0., z[:-1]] * 40
    cl = 100*np.exp(np.cumsum(values)/1e4)
    extra = pd.bdate_range(ix[-1], periods=5)[1:]
    y = pd.DataFrame(dict(base=np.r_[np.nan, cl[:-1]], open=cl, close=cl,
                          move=values, sigma=40.), index=ix)
    future = pd.DataFrame(1.e9, index=extra, columns=y.columns)
    monkeypatch.setattr(snapshot, 'source', lambda *args: s)
    monkeypatch.setattr(snapshot, 'target', lambda *args: pd.concat([y, future]))
    pending = snapshot.snapshot_target('NDX', 'NY', ix[-1], 'N225', 5.)
    assert pending['status'] == 'awaiting local session or publication'
    assert pending['first_session'] is None and pending['done_z'] is None
    assert pending['expected_z'] == 3. and pending['last_published_observation'] == snapshot.NY_CUT
    s.loc[ix[-3], ['big','z']] = [True, 2.5]
    received = snapshot.snapshot_target('NDX', 'NY', ix[-3], 'N225', 5.)
    assert received['status'] == 'published local close'
    assert received['first_session'] == snapshot.day(ix[-2])
    assert received['as_of'] == snapshot.NY_CUT and received['expected_z'] == 2.5
    assert received['past_gaps']['checkpoint'] == 'close+1'


def test_snapshot_bands_and_endpoint_embargo_for_ny17_and_close(monkeypatch):
    import snapshot
    ix = pd.bdate_range('2019-02-01', periods=14)
    # A +1.00 opening miss belongs to [1,2). A +2.00 miss and a -1.00
    # miss are ineligible, as is a return ending exactly on the new shock.
    r = np.array([1.,1.2,1.9,2.,-1.,1.,1.,1.,1.,1.,1.,1.,1.,1.])
    d = pd.DataFrame(dict(event=ix-pd.offsets.BDay(1), last=ix-pd.offsets.BDay(1),
                          sigma=10., pred=-r, shocks=1, shock=2.1), index=ix)
    marks = np.full(len(ix), 100.)  # Exact ties without log rounding error
    price = pd.DataFrame(dict(base=100., close=marks), index=ix)
    ny = pd.DataFrame(dict(close=marks), index=pd.DatetimeIndex(d['last']))
    monkeypatch.setattr(snapshot,'tape',lambda _:ny)
    first = snapshot.past_gaps(d,price,1.2,0.,0,ix[10],'JPY',2.)
    interim = snapshot.past_gaps(d,price,1.2,0.,'NY17',ix[10],'JPY',2.)
    assert first['absolute_gap_from'] == 1 and first['absolute_gap_below'] == 2
    assert first['next_5']['n'] == 3 and interim['next_5']['n'] == 4
    assert all(v < snapshot.day(ix[10]) for v in first['next_5']['thin']['through'])
    assert interim['next_1']['n'] == 8 and interim['next_1']['mean_toward_z'] == 0.
    assert interim['next_1']['net_toward_z'] == -.2
