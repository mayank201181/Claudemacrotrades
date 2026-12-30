"""Synthetic checks only. No live prices, network or data cache needed."""
from __future__ import annotations

from hashlib import sha256
import json

import numpy as np
import pandas as pd
import pytest

from . import changes, normal
from .cash import same_day
from .currencies import consistent_marks, crossings, partial_bars
from .metadata import close_time
from .readers import NY, OHLC, ROOT, cached, directory


def test_scale_uses_only_the_preceding_21_clean_changes():
    days = pd.bdate_range('2017-01-02', periods=24)
    x = pd.Series([1.] * 10 + [np.nan] + [-1.] * 11 + [5., 2.], index=days)
    z, bound = normal(x, .5)
    assert z.iloc[:22].isna().all()
    assert z.iat[22] == pytest.approx(5 / 1.2533)
    assert z.iat[23] == pytest.approx(2 / (25 / 21 * 1.2533))
    assert not bound.any()


def test_floor_after_scaling_and_big_boundary():
    z, bound = normal(pd.Series([0.] * 21 + [.2]), .1)
    assert z.iloc[:-1].isna().all()
    assert z.iat[-1] == 2 and bound.sum() == 1


def test_nominal_and_real_need_same_date():
    index = pd.bdate_range('2006-08-01', periods=3)
    a = pd.Series([235., 233.], index=index[:2])
    b = pd.Series([-35., 12.], index=index[1:])
    x = same_day(a, b)
    assert x.index.tolist() == [index[1]] and x.close.iat[0] == 268.


def test_omit_whole_switch_step_and_reset_across_new_basis():
    grid = pd.bdate_range('2018-04-02', periods=7)
    x = pd.DataFrame(dict(close=[100., 200., 202., 201., 209., 217.],
                          roll=[False, True, False, False, False, False],
                          segment=['a', 'a', 'a', 'b', 'b', 'b']), index=grid.delete(4))
    y = changes(x, True, grid)
    assert y.change.isna().tolist() == [True, True, False, True, True, False]
    assert y.change.iloc[2] == 2
    assert y.move.iloc[2] == pytest.approx(100 * np.log(1.01))


def test_nonpositive_price_can_be_a_yield_only():
    x = pd.DataFrame(dict(close=[-.5, .5], roll=False, segment='a'),
                     index=pd.bdate_range('2010-10-01', periods=2))
    with pytest.raises(ValueError, match='Nonpositive'):
        changes(x.copy(), True)
    assert changes(x, False).move.iat[-1] == 1.


def test_cross_requires_three_corresponding_paths():
    days = pd.bdate_range('2002-06-11', periods=3)
    paths = pd.DataFrame([[1, 1.0008, 1.0004, np.nan], [1, 1., 1.05, np.nan], [2, 2, np.nan, np.nan]],
                         columns=list('abcd'), index=days)
    x = consistent_marks(paths)
    assert x.to_dict() == {days[0]: 1.0004}


def test_cross_paths_have_the_right_quote_orientation():
    ix = pd.DatetimeIndex(['2010-01-12'])
    values = dict(EURINR=12, EURUSD=1.5, GBPINR=16, GBPUSD=2, AUDINR=4,
                  AUDUSD=.5, USDJPY=120, INRJPY=15, USDSGD=2, SGDINR=4)
    c = crossings('INR', lambda k: pd.Series(values[k], index=ix))
    assert c.iat[0] == 8


@pytest.mark.parametrize('date,utc', [('2026-01-08', '22:00'), ('2026-07-09', '21:00')])
def test_partial_ranges_stay_inside_the_new_york_day(date, utc):
    end = pd.Timestamp(date + ' 17:00', tz=NY)
    assert end.tz_convert('UTC').strftime('%H:%M') == utc
    assert close_time(NY, '17:00', end.month) == utc
    idx = pd.date_range(end - pd.Timedelta(hours=6), end, freq='h')
    hours = pd.DataFrame(dict(open=1., high=1.01, low=.99, close=1.), index=idx)
    hours.iloc[-1, :] = 5  # starts the next session
    frame = pd.DataFrame([[np.nan, np.nan, np.nan, 1.]], columns=OHLC, index=pd.DatetimeIndex([date]))
    y = partial_bars(frame.copy(), hours)
    assert y.high.iat[0] == 1.01 and y.partial.iat[0]
    assert partial_bars(frame.copy(), hours.iloc[1:]).high.isna().all()


def test_external_only_and_reject_changed_capture(tmp_path):
    with pytest.raises(ValueError):
        directory(ROOT)
    raw = b'synthetic'
    (tmp_path / 'doc').write_bytes(raw)
    (tmp_path / 'doc.json').write_text(json.dumps(dict(url='x', utc='2000-01-01',
                                                       sha256=sha256(raw).hexdigest())))
    store = {}
    assert cached(tmp_path, 'doc', 'x', store, True) == raw
    assert store['x']['bytes'] == len(raw)
    (tmp_path / 'doc').write_bytes(b'changed')
    with pytest.raises(ValueError, match='Receipt'):
        cached(tmp_path, 'doc', 'x', store, True)
    with pytest.raises(FileNotFoundError):
        cached(tmp_path, 'missing', 'x', store, True)


@pytest.fixture(scope='module')
def fx_reader(tmp_path_factory):
    from .readers import readers
    return readers(tmp_path_factory.mktemp('market_fixture')).fx


@pytest.mark.parametrize('hour,utc', [('2026-03-08 17:00', 20), ('2026-11-01 17:00', 21)])
def test_end_of_session_is_the_terminal_hour_across_dst(fx_reader, hour, utc):
    index = pd.date_range(hour, periods=25, freq='h', tz=NY).tz_convert('UTC')
    v = 2 + np.arange(len(index)) / 100
    h = pd.DataFrame(dict(open=v, high=v+.02, low=v-.02, close=v+.01), index=index)
    day = fx_reader._hour_days(h)
    assert len(day) == 1 and day.index[0].weekday() == 0
    assert index[-2].hour == utc and day.close.iat[0] == h.close.iat[-2]
    assert day.high.iat[0] == h.high.iloc[:-1].max()
    # A missing final hour must not promote the hour immediately before.
    assert fx_reader._hour_days(h.drop(index[-2])).empty
    assert fx_reader._hour_days(h.drop(index[3])).high.isna().all()


def test_ny_broker_start_stamp_becomes_next_local_date(fx_reader):
    idx = pd.DatetimeIndex(['2024-03-10 17:00'], tz=NY)
    row = pd.DataFrame([dict(time=int(idx[0].timestamp()), open=1, low=.9, high=1.1,
                             close=1.02, volume=23)])
    assert fx_reader._broker_days(row).index.equals(pd.DatetimeIndex(['2024-03-11']))
    row['time'] += 3600
    with pytest.raises(ValueError, match='New York'):
        fx_reader._broker_days(row)


@pytest.mark.parametrize('shift, expected', [(1, 'minus1'), (-1, 'plus1'), (0, 'same')])
def test_alignment_direction_does_not_relabel_the_tape(fx_reader, shift, expected):
    idx = pd.bdate_range('2015-01-01', periods=100)
    ref = pd.Series(np.exp(np.random.default_rng(44).normal(0, .01, len(idx)).cumsum()), idx)
    y = ref.shift(shift)
    before = y.copy()
    result = fx_reader._alignment(y, ref, idx[0], idx[-1])
    assert result['best_relabel'] == expected
    pd.testing.assert_series_equal(y, before)


def test_export_contains_dimensions_only(tmp_path):
    from . import export_z

    days = pd.bdate_range('2018-11-01', periods=55)
    frame = pd.DataFrame(dict(known=days, move=1., close=20.), index=days)
    frame.attrs['floor'] = .5
    export_z({'TEST': frame}, tmp_path)
    z = pd.read_csv(tmp_path / 'markets' / 'market_z.csv.gz')
    counts = pd.read_csv(tmp_path / 'markets' / 'normal_counts.csv')
    assert set(z.columns) == {'date', 'known', 'z', 'market', 'big', 'floor_bound'}
    assert len(z) == counts.valid_z.sum() == len(frame) - 21
    assert z.z.iloc[0] == pytest.approx(1 / 1.2533)


def test_clock_comparison_uses_a_separate_reference(fx_reader, monkeypatch, tmp_path):
    from types import SimpleNamespace
    from .currencies import clock_diagnostics

    dates = pd.bdate_range('2022-01-03', periods=80)
    x = pd.Series(np.exp(np.random.default_rng(33).normal(0, .01, len(dates)).cumsum()), dates)
    frame = x.to_frame('close').assign(segment='Yahoo hourly')
    daily = pd.DataFrame({k: x.shift(1) for k in OHLC})
    monkeypatch.setattr(fx_reader, 'PAIRS', ['USDINR'])
    monkeypatch.setattr(fx_reader, '_reference', lambda root: {'USDINR': ('other', x)})
    monkeypatch.setattr(fx_reader, '_yahoo', lambda root, pair, freq: daily)
    y = clock_diagnostics(tmp_path, SimpleNamespace(fx=fx_reader), {'USDINR': frame})
    assert set(y.reference) == {'other'}
    recent = y.loc[y.period == '2019-2026']
    assert recent.best_relabel.tolist() == ['minus1', 'minus1', 'same']
