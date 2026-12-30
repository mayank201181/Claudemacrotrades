"""A4 timing, missing data, disjoint comparisons and freeze checks on synthetic data."""
from hashlib import sha256
import json

import numpy as np
import pandas as pd
import pytest

import forward as f


def test_fresh_chain_precedes_censoring_and_uses_first_dated_target():
    axis = pd.date_range('2000-01-01', periods=2300)
    releases = axis[[0, 270, 540, 811, 1100, 1500, 1900, 2200]]
    # A missing phase on the first of three linked turns loses the whole chain.
    mask = pd.Series(True, index=axis)
    mask.iloc[1930] = False
    targets = axis[[841, 861, 1370, 1529, 1771, 1980]]
    frame, stats = f.alarms(releases, np.ones(8, bool), [''] + ['IP+']*7, targets, mask)
    assert frame.fresh.tolist() == [True, False, False, True, True, True, True, True]
    assert frame.false.tolist() == [False]*5 + [True, False, False]
    assert stats['n_no_phase'] == 1 and stats['n_no_support_after_phase'] == 2
    assert stats['n_alarms'] == 3 and stats['n_false_alarms'] == 1
    assert stats['false_alarm_rate'] == 1/3
    assert [stats[k] for k in ('lag_p25_days', 'lag_median_days', 'lag_p75_days')] == [90, 150, 210]


def test_signal_clocks_native_units_and_boundaries():
    dates = pd.bdate_range('2000-01-03', periods=60)
    x = pd.Series(1 + np.arange(len(dates)) / 100, index=dates)
    releases = [dates[0] - 8*f.DAY, dates[0] - 7*f.DAY, dates[0], dates[-23], dates[-22], dates[-1]]
    for unit in ('bp', 'pct'):
        i, y = f.moves(x, releases, 21, unit)
        assert i.tolist() == [0, 0, 1, 38, 39, 60]
        assert np.isfinite(y).tolist() == [False, True, True, True, False, False]
        expected = [21]*3 if unit == 'bp' else 21/x.iloc[i[1:4]].to_numpy()
        np.testing.assert_allclose(y[1:4], expected)
    # An unequal-tenor calendar must measure common closes only.
    x.iloc[1] = np.nan
    i, y = f.moves(x, [dates[0]], 21, 'pct')
    assert i[0] == 1 and y[0] == pytest.approx(100*(x.iloc[23]/x.iloc[2]-1))


def test_gap_and_density_are_separate_and_inclusive():
    dates = pd.bdate_range('2000-01-03', periods=110)
    for deleted, allowed in [([1, 4, 7, 10, 13], True), ([1, 4, 7, 10, 13, 16], False),
                             ([1, 2, 3, 4], True), ([1, 2, 3, 4, 5], False)]:
        assert f.coverage(dates.delete(deleted), 21)[0] == allowed
    assert f.coverage(dates.delete([1, 3]), 7)[0]  # 8 of 10 weekdays
    assert not f.coverage(dates[:21], 21).any()


@pytest.mark.parametrize('h', f.SESSIONS)
def test_realised_volatility_uses_two_complete_trailing_windows(h):
    dates = pd.bdate_range('2000-01-03', periods=250)
    x = pd.Series(np.exp(np.sin(np.arange(len(dates))/13)), index=dates)
    start, y = f.moves(x, dates[[61, 62, 99]], h, 'vol_points')
    assert start.tolist() == [62, 63, 100] and np.isnan(y[0])
    rv = np.log(x).diff().rolling(63).std(ddof=1)*np.sqrt(252)*100
    np.testing.assert_allclose(y[1:], [rv.iloc[i+h] - rv.iloc[i] for i in start[1:]], atol=1e-10)
    # A bad history does not slide the initial close to the next usable RV.
    _, bad = f.moves(x.drop(dates[20:26]), dates[[62]], h, 'vol_points')
    assert np.isnan(bad[0])


def test_control_exclusions_and_false_alarm_weights():
    dates = pd.date_range('2000-01-01', periods=15, freq='YS')
    fire = np.isin(np.arange(len(dates)), [1, 5, 8, 10, 11, 14])
    turn = fire.copy()
    turn[4] = True
    frame = pd.DataFrame(dict(fresh=fire, turn=turn, false=dates.isin(dates[[5, 8, 10]]),
                              eligible=dates != dates[14], phase=['IP+']*6 + ['CLI+']*4 +
                              ['IP-']*3 + ['IP+']*2), index=dates)
    # Rows 0 and 13 overlap later cases. Row 2 touches a case at its endpoint.
    # Row 4 is a repeat turn. IP- has one control for two cases, so drops out.
    starts = np.array([0, 10, 31, 60, 90, 120, 160, 200, 240, 280, 310, 340, 370, 400, 415])
    values = np.arange(len(dates), dtype=float)
    observed, eligible, keep, w, wf = f.match(frame, starts, values, 21)
    assert observed.sum() == 6 and eligible.sum() == 5
    assert np.flatnonzero(keep).tolist() == [1, 5, 8]
    assert np.flatnonzero(w).tolist() == [2, 3, 6, 7, 9]
    np.testing.assert_allclose(w[w > 0], [1, 1, 1/3, 1/3, 1/3])
    np.testing.assert_allclose(wf[wf > 0], [.5, .5, 1/3, 1/3, 1/3])
    frame.index = dates.where(dates != dates[3], dates[3] + 35*f.DAY)
    assert np.flatnonzero(f.match(frame, starts, values, 21)[2]).tolist() == [8]
    assert not f.match(frame, starts, values, 21+63)[2].any()


def test_weighted_quartiles_positive_share_and_negative_direction_ties():
    x = np.array([10., 0., -2., -10., np.nan])
    s = f.describe(x, np.array([.25, .25, .25, .25, 0.]), -1)
    assert s == dict(n=4, p25=-6, median=-1, p75=5, positive_share=.25, directional_share=.5)
    t = f.describe(x, np.array([.2, .2, .5, .1, 0.]), -1)
    assert t['median'] == -2 and t['directional_share'] == pytest.approx(.6)
    z = f.describe(x, np.zeros(5), 1)
    assert z['n'] == 0 and np.isnan(z['median']) and np.isnan(z['positive_share'])


def test_comparison_keeps_missing_separate_and_reweights_false_alarms(monkeypatch):
    dates = pd.date_range('2000-01-01', periods=8, freq='YS')
    mask = pd.Series(True, index=pd.date_range(dates[0], dates[-1] + 10*f.DAY))
    fire = np.isin(np.arange(len(dates)), [0, 3, 5, 7])
    frame, counts = f.alarms(dates, fire, ['IP+']*4 + ['CLI+']*4, [dates[3] + 55*f.DAY], mask)
    move = np.array([-8., 2., 4., 6., 8., np.nan, 10., -2.])
    monkeypatch.setattr(f, 'moves', lambda *_: (np.arange(8)*260, move))
    result = f.comparison(frame, None, 21, 'pct', -1)
    assert counts['n_alarms'] == 3 and counts['n_false_alarms'] == 2
    assert result['n_all'] == 3 and result['n_eligible'] == result['n_matched'] == 2
    assert result['n_missing_market'] == 1
    assert result['n_false'] == result['n_false_matched'] == 1
    assert result['n_false_control'] == 2
    assert result['median_delta'] == -4 and result['false_median_delta'] == -11
    assert result['directional_delta_pp'] == 50 and result['false_directional_delta_pp'] == 100


def test_opener_requires_both_seals_and_correct_committed_bytes(monkeypatch, tmp_path):
    monkeypatch.setattr(f, 'HERE', tmp_path)
    monkeypatch.setattr(f, 'git', lambda *_: b'synthetic')
    monkeypatch.setattr(f, 'verify', lambda: pytest.fail('Protocol read before receipts'))
    monkeypatch.setattr(f, 'market', lambda *_: pytest.fail('Market read before receipts'))
    for receipt, files in [('primary_receipt.json', ['primary.csv', 'null_top3.csv']),
                           ('shortlist_receipt.json', ['shortlist.csv'])]:
        with pytest.raises(FileNotFoundError):
            f.run()
        for filename in files:
            (tmp_path / filename).write_bytes(b'synthetic')
        fingerprints = {k: sha256(b'synthetic').hexdigest() for k in files}
        (tmp_path / receipt).write_text(json.dumps(dict(commit='test', sha256=fingerprints)))
    f.check_receipts()
    monkeypatch.setattr(f, 'git', lambda *_: b'different')
    with pytest.raises(ValueError, match='revision'):
        f.run()
    monkeypatch.setattr(f, 'git', lambda *_: b'synthetic')
    (tmp_path / 'shortlist.csv').write_bytes(b'edited')
    with pytest.raises(ValueError, match='shortlist.csv'):
        f.run()


def test_full_export_from_synthetic_calendar_and_private_input_hashes(monkeypatch, tmp_path):
    dates = pd.date_range('2000-01-01', periods=8, freq='YS')
    sessions = pd.bdate_range('1999-01-01', '2007-12-31', name='date')
    mask = pd.Series(True, index=pd.date_range(sessions[0], sessions[-1]))
    k = np.arange(len(sessions))
    panel = pd.DataFrame({name: np.exp(.03*np.cos(k/(17+j)))
                          for j, name in enumerate(['SPX', 'SP500TR', 'US2Y', 'US10Y', 'DXY'])},
                         index=sessions)
    panel.loc[sessions[300], 'US10Y'] = np.nan
    # Different clocks, including a source whose history starts partway through.
    panel.loc[:'2000-12-31', 'SP500TR'] = np.nan
    panel.loc['2007-12-31', 'DXY'] = np.nan
    cash = []
    for key, series in panel.items():
        close = series.dropna().rename('close').to_frame()
        if key == 'DXY':
            close['extra'] = False
            fx = dict(instrument=key, close_only_n=0,
                      close_and_flag_sha256=sha256(close.to_csv().encode()).hexdigest())
        else:
            cash.append(dict(instrument=key, close_sha256=sha256(close.to_csv().encode()).hexdigest()))
    pd.DataFrame(cash).to_csv(tmp_path / 'cash_sources.csv', index=False)
    pd.DataFrame([fx]).to_csv(tmp_path / 'fx_sources.csv', index=False)
    reports = {}
    for source, *_, sign in f.SPEC.values():
        reports[source] = pd.DataFrame(dict(available=dates, direction=np.tile([sign, 0], 4)))
    monkeypatch.setattr(f, 'HERE', tmp_path)
    monkeypatch.setattr(f, 'check_receipts', lambda: None)
    monkeypatch.setattr(f, 'verify', lambda: None)
    monkeypatch.setattr(f, 'market', lambda _: panel)
    monkeypatch.setattr(f, 'leads', lambda: reports)
    monkeypatch.setattr(f, 'support', lambda _: (None, None, mask))
    monkeypatch.setattr(f, 'phase', lambda *args: ['CLI+']*len(dates))
    monkeypatch.setattr(f, 'event_frame', lambda _: pd.DataFrame(dict(date=dates[::4]+30*f.DAY)))
    assert sessions[300] not in f.prices()['US10Y-US2Y'].index
    result = f.run()
    assert len(result) == 15 and not result.duplicated(['lead', 'leg', 'sessions']).any()
    assert (result.n_alarms == 4).all() and (result.n_false_alarms == 2).all()
    assert (result.n_matched == np.where(result.leg == 'SP500TR', 3, 4)).all()
    assert result.loc[result.leg == 'DXY', 'last_session'].eq(sessions[-2].date()).all()
    assert result.loc[result.leg == 'SPX_RV63', 'expected_direction'].eq('down').all()
    saved = pd.read_csv(tmp_path / 'forward.csv')
    np.testing.assert_allclose(saved.median_delta, saved.matched_median - saved.control_median)
    panel.iloc[123, -1] *= 2
    with pytest.raises(ValueError, match='Source mismatch for DXY'):
        f.prices()
