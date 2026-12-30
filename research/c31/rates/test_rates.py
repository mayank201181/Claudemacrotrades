"""Reader and audit tests use only synthetic quotes and dates."""
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from . import build
from .audit import compare, coverage
from .readers import (Capture, HERE, append_verified, bars, block, close_only,
                      dates, first_india_vintage, published, tw_benchmark)


def test_capture_guard(tmp_path):
    fetch = Capture(tmp_path, offline=True)
    meta = fetch.files['fr_tec']
    body = b'market-date'
    meta.update(bytes=str(len(body)), sha256=sha256(body).hexdigest())
    with pytest.raises(FileNotFoundError):
        fetch('fr_tec')
    path = tmp_path / 'fr_tec'
    path.write_bytes(body)
    assert fetch('fr_tec') == body
    path.write_bytes(b'market_date')
    with pytest.raises(ValueError, match='Digest mismatch'):
        fetch('fr_tec')
    original = meta['url']
    for bad in [original.replace('githubusercontent', 'example'),
                original + '?branch=main', original.replace(original.split('/')[5], 'main')]:
        meta['url'] = bad
        with pytest.raises(ValueError, match='Unpinned'):
            fetch('fr_tec')
    with pytest.raises(ValueError, match='outside'):
        build(HERE, offline=True)


def test_truncate_and_reject_ambiguous_dates():
    x = pd.Series([1, 2, 3], index=['01/03/2000', '12/25/2026', '12/26/2026'])
    assert dates(x, '%m/%d/%Y').index.tolist() == [pd.Timestamp('2000-01-03'), pd.Timestamp('2026-12-25')]
    with pytest.raises(ValueError, match='duplicate'):
        dates(x.iloc[[0, 1, 0]], '%m/%d/%Y')
    for ts in [pd.Timestamp('2026-09-01 08:00'), pd.Timestamp('2026-09-01', tz='UTC')]:
        with pytest.raises(ValueError, match='local rate dates'):
            dates(pd.Series([1], index=[ts]))


@pytest.mark.parametrize('key,head,point', [
    ('tw_early', '日期,收市,開市,高,低', '2025-03-04'),
    ('vn_revised', 'Ngày,Lần cuối,Mở,Cao,Thấp', '04/03/2025'),
    ('hk_cash', 'Date,Price,Open,High,Low', '03/04/2025'),
    ('in_cash', 'Date,Close,Open,High,Low', '2025-03-04')
])
def test_archive_locale(key, head, point):
    raw = f'{head}\n{point},3.25,3.31,3.5,3.2\n'.encode()
    x = bars(lambda _: raw, key)
    assert x.index.tolist() == [pd.Timestamp('2025-03-04')]
    assert x.iloc[0].to_dict() == dict(open=3.31, high=3.5, low=3.2, close=3.25)


def test_signed_bp_sparse_and_stale():
    idx = pd.bdate_range('2023-02-06', periods=4)
    x = pd.DataFrame({'open': [-.1, -.1, -.1, -.1], 'close': [-.1, -.1, -.1, -.1],
                      'low': [-.2, -.1, -.15, -.3], 'high': [.2, -.1, -.12, .9]}, index=idx)
    f = block('FR10', 'early', x)
    assert f.close.tolist() == [-10.] * len(x)
    assert f.stale.tolist() == [0, 1, 1, 1]
    assert f.high.notna().tolist() == [True, False, False, False]
    close = block('FR10', 'fixing', close_only(x.close), vendor=False)
    assert not close.stale.any()
    assert not close[['open', 'high', 'low']].notna().any().any()
    with pytest.raises(ValueError, match='scale'):
        block('HK10', 'broken', x)
    with pytest.raises(ValueError, match='scale'):
        block('FR10', 'bp supplied instead of percent', close_only(x.close * 100))


def test_no_inserted_weekdays_or_publication_backdating():
    idx = pd.to_datetime(['2022-12-23', '2022-12-24', '2022-12-26', '2022-12-29'])
    quotes = close_only(pd.Series(1., index=idx))
    b = block('FR10', 'vendor', quotes)
    assert b.index.tolist() == [idx[0], idx[-1]]
    with pytest.raises(ValueError, match='weekday'):
        block('FR10', 'fixing', quotes, vendor=False)
    sample = pd.DataFrame({'value': [1.]}, index=[pd.Timestamp('2026-12-23')])
    def released(when):
        return published(sample, pd.Series([when], index=sample.index))
    assert released('2026-12-24').iloc[0] == pd.Timestamp('2026-12-24')
    for invalid in (None, '2026-12-23', '2026-12-26'):
        with pytest.raises(ValueError, match='publication'):
            released(invalid)


def test_revisions_ignore_impossible_vintage():
    idx = pd.to_datetime(['2026-12-07', '2026-12-08'])
    x = pd.DataFrame({'value': [3., 4.], 'vintage': ['2026-12-09'] * 2,
                      'note': ['benchmark A'] * 2}, index=idx)
    rev = pd.DataFrame({'old_value': [2., 5.], 'new_value': [3., 4.], 'new_vintage': x.vintage,
                        'old_vintage': ['2026-12-08', '2026-11-03']}, index=idx)
    first = first_india_vintage(x, rev)
    selected = block('IN10', 'daily', close_only(first.value), vendor=False, release=first.vintage)
    assert selected.close.tolist() == [200., 400.]
    assert selected.available.tolist() == ['2026-12-08', '2026-12-09']
    with pytest.raises(ValueError, match='revision'):
        first_india_vintage(x, rev.assign(new_value=9.))


def test_full_mirror_overlap_required():
    x = pd.Series(np.arange(150.), index=pd.bdate_range('2019-01-02', periods=150))
    early, late = x.iloc[:-20], x.iloc[20:]
    assert append_verified(early, late).equals(x)
    for corrupt in (late.drop(late.index[55]), late + .01, x.iloc[-30:]):
        with pytest.raises(ValueError, match='Inconsistent'):
            append_verified(early, corrupt)


def test_taiwan_tenor_asof_and_trades_only():
    auction = pd.DataFrame([
        ('A', 10, 300, '2025-01-01'), ('B', 10, 50, '2025-01-06'),
        ('C', 30, 300, '2025-01-07'), ('D', 10, 200, '2025-01-08')
    ], columns=['code', 'tenor', 'amount', 'issue'])
    trades = pd.DataFrame([
        ('2025-01-06', 'A', 1), ('2025-01-06', 'B', 2),
        ('2025-01-07', 'D', 3), ('2025-01-07', 'C', 4),
        ('2025-01-08', 'A', 5), ('2025-01-08', 'D', 6),
        ('2025-01-09', 'D', 0), ('2025-01-10', 'D', 8)
    ], columns=['d', 'code', 'face']).assign(mk='等殖成交系統', rem=9.94, ylo=1., yhi=2., yavg=1.7)
    trades.loc[7, 'mk'] = 'OTC'
    chosen = tw_benchmark(trades, auction)
    assert chosen.index.tolist() == [pd.Timestamp('2025-01-06'), pd.Timestamp('2025-01-08')]
    assert chosen.code.tolist() == ['A', 'D']
    with pytest.raises(ValueError, match='outside'):
        tw_benchmark(trades.assign(yavg=3.), auction)
    with pytest.raises(ValueError, match='remaining tenor'):
        tw_benchmark(trades.assign(rem=5.), auction)
    with pytest.raises(ValueError, match='Ambiguous'):
        tw_benchmark(trades, pd.concat([auction, auction]))


def test_audit_date_convention_and_correlation():
    idx = pd.bdate_range('2018-01-01', periods=90)
    x = pd.Series(np.random.default_rng(10).normal(size=len(idx)).cumsum(), index=idx)
    delayed = compare('lag', x, x.shift(1))
    assert delayed['next_corr'] == pytest.approx(1.)
    assert delayed['n'] == len(x) - 1
    same = compare('lag', x, x)
    assert same['same_corr'] == pytest.approx(1.)
    assert same['median_abs_gap_bp'] == 0
    single = block('FR10', 'tiny', close_only(x.iloc[:1]), vendor=False)
    row = next(coverage('FR10', single, 'test'))
    assert (row['utc_jan'], row['utc_jul']) == ('17:00', '16:00')
    assert row['gap_days_max'] == 0
