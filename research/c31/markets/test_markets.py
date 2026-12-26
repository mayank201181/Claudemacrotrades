"""Offline tests, no study data or network requests."""
from hashlib import sha256
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from .acquire import HERE, acquire, mark_home, save
from .benchmarks import japan_publication, replace_block
from .cash import index_hours
from .fx import broker_days, london_proxy, repeat_fields
from .instruments import CORE, FULL, SHARED, RATES
from .pinned import ROOT
from .quality import clock_fields, metrics, observed_z, write_ledgers
from .verify import check_links, receipt


def sample(n=4):
    idx = pd.bdate_range('2001-01-02', periods=n)
    return pd.DataFrame({'open': 1., 'high': 1.2, 'low': .9, 'close': 1.1,
                         'clock': 'NY17', 'source': 'sample'}, index=idx)


def test_fixed_names_and_units():
    assert len(set(SHARED)) == 56
    assert len(FULL) == len(set(FULL)) and set(CORE) <= set(FULL)
    cost = pd.read_csv(HERE / 'costs.csv', index_col='market')
    assert set(FULL) <= set(cost.index) and cost.index.is_unique and cost.cost.gt(0).all()
    assert set(cost.loc[RATES].unit) == {'bp'}
    assert cost.loc['USDKRW', 'unit'] == '%'
    assert cost.loc['KR10', 'unit'] == 'bp'


def test_workspace_must_be_external():
    with pytest.raises(ValueError, match='outside'):
        acquire(ROOT / 'research', core=True)
    with pytest.raises(ValueError, match='compact'):
        acquire(ROOT.parent, core=True, publish=True)


def test_save_and_validate(tmp_path):
    x = sample()
    digest = save('EURUSD', x, tmp_path)
    assert len(digest) == 64
    assert list(tmp_path.glob('*.csv')) == [tmp_path / 'EURUSD.csv']
    x.iloc[-1, 3] = 2.
    with pytest.raises(ValueError, match='bounds'):
        save('EURUSD', x, tmp_path)
    y = pd.read_csv(tmp_path / 'EURUSD.csv')
    assert np.allclose(y.close, 1.1)


@pytest.mark.parametrize('column,value', [('low', np.nan), ('high', .3), ('clock', 'NY18'),
                                          ('close', -1.), ('stale', 9)])
def test_unusable_observation(tmp_path, column, value):
    x = sample()
    x[column] = value
    with pytest.raises(ValueError):
        save('EURUSD', x, tmp_path)


def test_time_order_and_offsets():
    assert clock_fields('NY17')['jan_utc'] == '22:00'
    assert clock_fields('NY17')['jul_utc'] == '21:00'
    assert clock_fields('NY12_last')['jul_utc'] == '16:00'
    assert clock_fields('LON00_proxy')['jan_day_offset'] == 0
    assert clock_fields('LON00_proxy')['jul_day_offset'] == -1
    assert clock_fields('15:30 Asia/Tokyo')['jan_minutes'] < clock_fields('16:00 America/New_York')['jan_minutes']


def test_stale_quote_vs_absent():
    frame = sample(2)
    labels = frame.index.repeat(2)
    repeat = pd.Series([False, True, True, True])
    out = repeat_fields(frame, repeat, labels, pd.Index([8, 16, 8, 16]))
    assert list(out.stale) == [1, 1]
    assert out.fresh_clock.iloc[0] == 'NY09_last' and pd.isna(out.fresh_clock.iloc[1])
    assert out.close.equals(frame.close) and out.index.equals(frame.index)


def test_daily_never_borrows_same_day_range():
    x = sample(5)
    b = SimpleNamespace(START=x.index[0], END=x.index[-1], PROXY_START={},
                        fx_closed=lambda i: np.zeros(len(i), dtype=bool))
    before = london_proxy('USDVND', x, b)
    x.loc[x.index[-1], ['close', 'high']] = [5., 5.]
    after = london_proxy('USDVND', x, b)
    pd.testing.assert_frame_equal(before, after)
    assert before.clock.eq('LON00_proxy').all()
    assert before.close.equals(x.open.rename('close'))


def test_broker_start_is_not_the_session_date():
    starts = pd.to_datetime(['2025-03-06 22:00', '2025-03-07 22:00',
                             '2025-03-09 21:00', '2025-03-10 21:00'], utc=True)
    x = sample().assign(time=starts.as_unit('s').asi8, volume=[3, 2, 1, 0])
    b = SimpleNamespace(START=pd.Timestamp('2000-01-01'), NY='America/New_York',
                        terms=lambda v: v.close.gt(0), fx_closed=lambda ix: np.zeros(len(ix), dtype=bool))
    kept = broker_days(x, b)
    assert kept.index.tolist() == list(pd.to_datetime(['2025-03-07', '2025-03-10']))
    with pytest.raises(ValueError, match='boundary'):
        broker_days(x.assign(time=x.time - 3600), b)


def test_terminal_slot_is_required_but_lunch_is_not():
    x = sample(6)
    x.index = pd.date_range('2019-02-01 09:00', periods=6, freq='h')
    assert index_hours(x.iloc[:-1], 0).empty
    assert index_hours(x.drop(x.index[3]), 0).high.notna().all()
    assert index_hours(x.drop(x.index[1]), 0).high.isna().all()
    assert index_hours(x.drop(x.index[1]), 0).close.notna().all()
    with pytest.raises(ValueError, match='Duplicate'):
        index_hours(pd.concat([x, x]), 0)


def test_home_closure_does_not_delete_fx():
    ix = pd.DatetimeIndex(['2026-07-10', '2026-10-23'])
    assert mark_home('USDTWD', ix).eq(1).all()
    assert mark_home('USDVND', ix).index.equals(ix)
    assert mark_home('USDPHP', ix).index.equals(ix)


def test_z_uses_only_prior_21_and_restarts():
    x = sample(47)
    x['close'] = np.exp(.01 * np.arange(len(x)))
    x.loc[x.index[22], 'close'] *= np.exp(.02)
    x.loc[x.index[24]:, 'source'] = 'later'
    z, _, _, _ = observed_z('USDKRW', x)
    assert z.iloc[:22].isna().all()
    assert z.iloc[22] == pytest.approx(-3 / 1.2533)
    assert z.iloc[24:46].isna().all() and np.isfinite(z.iloc[46])


def test_z_on_stale_yields_and_signed_futures():
    x = sample(25)
    x.loc[x.index[22], 'close'] = 1.6
    z, binds, _, floor = observed_z('JP10Y', x)
    assert binds.iloc[22] and floor == .25 and z.iloc[22] == pytest.approx(2.)
    x['front'] = -10.
    x.loc[x.index[22], 'front'] = 0.
    z, binds, _, floor = observed_z('WTI', x)
    assert binds.iloc[22] and floor == .05 and z.iloc[22] == pytest.approx(100.)


def test_gaps_in_benchmark_block_stay_missing():
    reference = sample(7)
    quotes = reference.iloc[[1, 3, 4]].copy()
    quotes['close'] = 1.
    joined = replace_block(reference, quotes, 'cash')
    assert reference.index[2] not in joined.index
    assert joined.at[reference.index[3], 'close'] == 1.
    assert joined.at[reference.index[5], 'close'] == 1.1
    with pytest.raises(ValueError, match='ranges'):
        replace_block(reference, quotes.assign(high=np.nan), 'cash')
    with pytest.raises(ValueError, match='overlapping'):
        replace_block(reference, pd.concat([quotes, quotes]), 'cash')


def test_publication_beyond_year_end(tmp_path):
    x = sample(3)
    x.index = pd.DatetimeIndex(['2026-12-24', '2026-12-25', '2026-12-30'])
    x = x.drop(columns='source').assign(segment=['JP10Y_cash_2', 'MoF_3', 'MoF_3'])
    x['available'] = japan_publication(x)
    assert x.available.tolist() == list(pd.to_datetime(['2026-12-24', '2026-12-28', '2027-01-04']))
    save('JP10Y', x.iloc[:2], tmp_path)
    saved = pd.read_csv(tmp_path / 'JP10Y.csv')
    assert saved.available.tolist() == ['2026-12-24', '2026-12-28']
    x['available'] = x.index - pd.Timedelta(days=1)
    with pytest.raises(ValueError, match='availability'):
        save('JP10Y', x.iloc[:2], tmp_path)


def test_roll_pair_and_nonroll_adjustments():
    x = sample(5).assign(front=[1.1, 1.1, 1.3, 1.3, 1.3])
    x.loc[x.index[2], 'open'] = 1.1
    links = pd.DataFrame({'incoming': [x.index[2]], 'outgoing': [x.index[1]],
                          'link': ['opening gap']})
    check_links(x, links)
    with pytest.raises(ValueError, match='date pair'):
        check_links(x, links.assign(outgoing=x.index[0]))
    x.loc[x.index[2], 'open'] = 1.
    with pytest.raises(ValueError, match='Gap link'):
        check_links(x, links)
    x.loc[x.index[-1], 'front'] = 1.4
    with pytest.raises(ValueError, match='Undeclared'):
        check_links(x, links)


def test_receipts_detect_substitution(tmp_path):
    url = 'https://example.org/sample'
    body = b'synthetic'
    meta = {'url': url, 'sha256': sha256(body).hexdigest()}
    row = SimpleNamespace(book='FX/spot', **meta)
    f = tmp_path / 'fx' / 'example.org' / sha256(url.encode()).hexdigest()
    f.parent.mkdir(parents=True)
    f.write_bytes(body)
    f.with_suffix('.json').write_text(json.dumps(meta))
    receipt(tmp_path, row)
    f.write_bytes(body + b'altered')
    with pytest.raises(ValueError, match='edition'):
        receipt(tmp_path, row)


def test_printed_ledgers_reject_prices_and_detect_changes(tmp_path):
    with pytest.raises(ValueError, match='Unexpected'):
        write_ledgers({'coverage': sample()}, directory=tmp_path)
    records = {'coverage': pd.DataFrame({'n': [1]}),
               'sources': pd.DataFrame({'url': ['https://example.org'], 'utc': ['2001-01-03']})}
    write_ledgers(records, directory=tmp_path)
    records['sources']['utc'] = '2001-02-02'
    write_ledgers(records, verify=True, directory=tmp_path)
    assert '2001-01-03' in (tmp_path / 'sources.csv').read_text()
    records['coverage']['n'] = 3
    with pytest.raises(ValueError, match='mismatch'):
        write_ledgers(records, verify=True, directory=tmp_path)


def test_coverage_excludes_london_and_separates_repeats():
    x = sample(25).assign(stale=0, fresh_clock='NY17', home_closed=0)
    x.loc[x.index[0], 'clock'] = 'LON00_proxy'
    x.loc[x.index[1], 'clock'] = 'NY14_last'
    x.loc[x.index[2], ['stale', 'fresh_clock']] = [1, None]
    row = metrics('USDKRW', x, 'synthetic')
    assert (row['closes'], row['study_closes'], row['n_z_early']) == (25, 24, 2)
    assert row['terminal_hour'] == 23 and row['fresh_terminal'] == 22
    assert row['no_active_quote'] == row['london_proxy'] == row['earlier_cut'] == 1


@pytest.mark.parametrize('symbol', ['USDJPY', 'USDKRW', 'AUDUSD', 'KOSPI', 'WTI', 'JP10Y'])
def test_coverage_and_event_engine_use_same_synthetic_scale(symbol):
    from ..prices import Tape
    x = sample(100).assign(stale=0, front=np.linspace(-4., 5., 100))
    x['close'] += .09 * np.sin(np.arange(100) / 7.)
    x.loc[x.index[30]:, 'source'] = 'changed_provider'
    x = x.drop(x.index[60:70])
    z, *_ = observed_z(symbol, x)
    study = Tape(symbol, x, .25)
    np.testing.assert_allclose(study.z, z, atol=1e-12, equal_nan=True)
    assert z.iloc[30:52].isna().all() and z.iloc[60:82].isna().all()
