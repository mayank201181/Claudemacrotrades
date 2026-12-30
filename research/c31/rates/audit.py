"""Input checks only. The independent tenors and frequencies never extend the tape."""
from io import BytesIO
import json

import numpy as np
import pandas as pd

from .readers import bars, block, dates, generic_fr


def compare(name, anchor, other, freq='daily'):
    a = anchor.dropna().sort_index()
    b = other.dropna().sort_index()
    both = pd.concat([a.rename('x'), b.rename('y')], axis=1, join='inner').dropna()
    if len(both) < 10 or not both.index.is_unique:
        raise ValueError(f'Insufficient paired observations for {name}')
    gap = (both.x - both.y).abs()
    # Each shift acts on the same paired dates. Use short steps within source blocks.
    step = both.index.to_series().diff().dt.days
    limit = {'daily': 7, 'weekly': 10, 'monthly': 40, 'trade days': 14}[freq]
    diff = both.diff().where(step.le(limit), axis=0)
    result = dict(pair=name, frequency=freq, first=both.index[0].date(), last=both.index[-1].date(),
                  n=len(both), exact=int(gap.lt(1e-6).sum()), median_abs_gap_bp=gap.median(),
                  max_abs_gap_bp=gap.max(), within_10bp=int(gap.le(10 + 1e-8).sum()))
    for label, shift in [('prior', 1), ('same', 0), ('next', -1)]:
        x, y = diff.x, diff.y.shift(shift)
        n = (x.notna() & y.notna()).sum()
        result[label + '_n'] = n
        result[label + '_corr'] = x.corr(y) if n >= 30 else np.nan
    return result


def coverage(key, x, digest, role='outcome'):
    zone = x.clock.iat[0].split()[1]
    time = x.clock.iat[0].split()[0]
    jan, jul = [pd.Timestamp(f'2026-{m}-15 {time}', tz=zone).tz_convert('UTC').strftime('%H:%M')
                for m in ('01', '07')]
    for source, s in x.groupby('source', sort=False):
        step = s.index.to_series().diff().dt.days
        lag = (pd.to_datetime(s.available) - s.index).dt.days
        yield dict(ticker=key, role=role, source=source, first=s.index[0].date(), last=s.index[-1].date(),
                   close_n=len(s), ohlc_n=int(s.high.count()), flat_repeat_n=int(s.stale.sum()),
                   gap_days_max=int(step.max()) if len(s) > 1 else 0, gaps_over_7=int(step.gt(7).sum()),
                   later_release_n=int(lag.gt(0).sum()), max_lag_days=int(lag.max()),
                   local_clock=x.clock.iat[0], utc_jan=jan, utc_jul=jul, file_sha256=digest)


def ledgers(read, marks, refs, hashes, folder):
    from ..markets.acquire import save

    rows = [item for k, x in marks.items() for item in coverage(k, x, hashes[k])]
    fr_cash = pd.concat([bars(read, key) for key in ('fr_cash1', 'fr_cash2')], verify_integrity=True)
    fr = block('FR10', 'OAT_benchmark', fr_cash)
    fr_hash = save('FR10_cash', fr, folder)
    rows.extend(coverage('FR10_cash', fr, fr_hash, 'audit'))

    fr_tec = marks['FR10'].query('source == "BdF_TEC10"').close
    kr_vendor = pd.read_csv(BytesIO(read('kr_cash')), index_col='date')
    kr_naver = dates(kr_vendor.loc[kr_vendor.code.eq('KTB10Y'), 'value'])
    tw_check = dates(pd.read_csv(BytesIO(read('tw_tpex')), index_col='Date')['10Y'])
    tw_points = json.loads(read('tw_month'))['series']['tw_10y']
    if 'BDdys100' not in tw_points['source'] or tw_points['unit'] != '%':
        raise ValueError('Unexpected TPEx comparison')
    tw_month = dates(pd.Series(dict(tw_points['points']), dtype=float))
    tw_primary = marks['TW10'].query('source == "TW_benchmark"').close
    in_par = dates(pd.read_csv(BytesIO(read('in_par')), index_col='period').value)
    hk_month = dates(pd.read_csv(BytesIO(read('hk_month')), index_col='Date').Price, '%d/%m/%Y')
    hk_local = marks['HK10'].close.resample('MS').last()
    ph_week = pd.read_excel(BytesIO(read('ph_week')), index_col='Date')['10Y']
    ph_daily = marks['PH10'].close.resample('W-SUN').mean()
    vn1, vn2, vira = refs['VN10']
    kr1, kr2 = refs['KR10']
    checks = [
        compare('FR TEC10 vs GFRN10', fr_tec, generic_fr(read('fr_generic')) * 100),
        compare('FR TEC10 vs OAT cash', fr_tec, fr.close),
        compare('KR ECOS first vs second mirror', kr1 * 100, kr2 * 100),
        compare('KR ECOS vs Naver', marks['KR10'].close, kr_naver * 100),
        compare('TW vendor vs TPEx 2024', tw_primary, tw_check * 100),
        compare('TW vendor vs TPEx monthly', tw_primary, tw_month * 100, 'monthly'),
        compare('TW vendor vs active EBTS', tw_primary, refs['TW10'] * 100, 'trade days'),
        compare('TW TPEx 2024 vs TPEx monthly', tw_check * 100, tw_month * 100, 'monthly'),
        compare('IN benchmark vs FBIL par', marks['IN10'].query('source == "IN_benchmark"').close, in_par * 100),
        compare('IN RBI vs FBIL par', marks['IN10'].query('source == "RBI_benchmark"').close, in_par * 100),
        compare('PH weekly BVAL mean vs weekly study', ph_daily, ph_week * 100, 'weekly'),
        compare('HK last session vs archived month', hk_local, hk_month * 100, 'monthly'),
        compare('VN two vendor archives', vn1 * 100, vn2 * 100),
        compare('VN vendor vs VIRA', vn2 * 100, vira * 100),
    ]
    return {'coverage.csv': pd.DataFrame(rows), 'alignment.csv': pd.DataFrame(checks)}
