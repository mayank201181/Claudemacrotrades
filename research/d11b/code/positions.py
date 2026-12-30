"""Outright TFF nets, the publication clock and trailing calendar records.

Adapted from D11 PR #995 research/d11/code/t02.py (archive, tape, records)
and markets.py (March 2019 correction). No event counts hard-wired into the rule.
"""
from fractions import Fraction
from functools import lru_cache
from io import BytesIO
import re

import numpy as np
import pandas as pd

from sources import CACHE, CODES, C12, D11, git_file

START = pd.Timestamp('2010-12-03')
LAST = pd.Timestamp('2026-12-21')
FIRST = pd.Timestamp('2010-07-20')
CLOCK = 'America/New_York'


def archive(name):
    columns = {
        'CFTC_Contract_Market_Code': 'code', 'FutOnly_or_Combined': 'type',
        'As_of_Date_In_Form_YYMMDD': 'held', 'Open_Interest_All': 'oi',
        'Lev_Money_Positions_Long_All': 'lf_long', 'Lev_Money_Positions_Short_All': 'lf_short',
        'Asset_Mgr_Positions_Long_All': 'am_long', 'Asset_Mgr_Positions_Short_All': 'am_short'
    }
    raw = pd.read_csv(CACHE/name, encoding='latin1', dtype=str, usecols=list(columns)).rename(columns=columns)
    raw.code = raw.code.str.strip()
    x = raw[raw.code.isin(CODES.values())].copy()
    assert x.type.str.strip().eq('FutOnly').all()
    x['held'] = pd.to_datetime(x.held.str.strip(), format='%y%m%d')
    x = x[x.held <= LAST].drop(columns='type').set_index(['code', 'held']).sort_index()
    x = x.apply(pd.to_numeric)
    assert x.index.is_unique and x.ge(0).all().all() and x.oi.gt(0).all()
    assert x.le(x.oi, axis=0).all().all() and (x == x.astype('int64')).all().all()
    return x.astype('int64')


def backdate(d):
    """Legacy publication dates for an explicitly counterfactual pre-TFF test."""
    text = (CACHE/('cbt'+d.strftime('%m%d%y')+'.htm')).read_text(encoding='latin1')
    header = text.split('Code-043602')[1][:150]
    assert pd.Timestamp(re.search(r'Futures Only,\s*([A-Za-z]+ +\d+, +\d+)', header)[1]) == d
    stamp = pd.Timestamp(re.search(r'Updated ([^<]+)', text, re.I)[1])
    friday = d + pd.Timedelta(days=4-d.weekday())
    # 2008 instead of 2009 or before the release. Friday floor as in D11/C12.
    return max(stamp, friday)


@lru_cache(maxsize=1)
def tapes():
    years = pd.concat([archive(f'tff{y}.zip') for y in range(2010, 2027)]).sort_index()
    back = archive('back.zip')
    both = years.index.intersection(back.index)
    pd.testing.assert_frame_equal(years.loc[both], back.loc[both])
    assert years.index.is_unique and years.index.get_level_values('held').min() == FIRST
    full = pd.concat([back[back.index.get_level_values('held') < FIRST], years]).sort_index()
    d11 = pd.read_csv(BytesIO(git_file(D11, 't02_positions.csv')), parse_dates=['holdings','event'],
                      index_col='holdings')
    pd.testing.assert_frame_equal(full.loc['043602'], d11[full.columns], check_names=False)
    # Reuse D11's actual public clock. The 26 Mar 2019 correction concerned 043602 only here.
    cal = pd.read_csv(BytesIO(git_file(C12, 'tff_calendar.csv')), index_col=0,
                      parse_dates=['position_date', 'usable_ny']).usable_ny
    cal.loc[pd.Timestamp('2026-12-16')] = pd.Timestamp('2026-12-18')
    cal.loc[LAST] = pd.Timestamp('2026-12-23')
    for d in d11.loc['2009-06-01':'2010-07-19'].index:
        cal.loc[d] = backdate(d)
    out = {}
    for sym, code in CODES.items():
        x = full.loc[code].copy()
        assert x.index.is_unique and x.index.is_monotonic_increasing
        assert x.index[-1] == LAST
        x['release'] = cal.reindex(x.index)
        if sym == 'ZN':
            x.loc['2019-03-26', 'release'] = pd.Timestamp('2019-04-03')
            assert x.loc[FIRST:, 'release'].equals(d11.loc[FIRST:, 'event'])
            for day in [pd.Timestamp('2026-12-16'), LAST]:
                text = (CACHE/f'financial_lf{day:%m%d%y}.htm').read_text(encoding='latin1')
                m = re.search(r'CFTC Code #043602\s+Open Interest is\s+([\d,]+)\s+Positions\s+([^\r\n]+)', text)
                counts = [int(z.replace(',','')) for z in m[2].split()]
                row = x.loc[day]
                assert int(m[1].replace(',', '')) == row.oi
                assert counts[3:5] == [row.am_long, row.am_short]
                assert counts[6:8] == [row.lf_long, row.lf_short]
        assert x.release.dropna().is_monotonic_increasing
        x['lf'] = x.lf_long - x.lf_short
        x['am'] = x.am_long - x.am_short
        x['lf_share'] = x.lf/x.oi
        x['am_share'] = x.am/x.oi
        x['symbol'] = sym
        x['code'] = code
        x['held'] = x.index
        x['public'] = x.release >= START
        out[sym] = x
    return out


def flags(x, years, gap, units='share'):
    """Open calendar interval on holdings dates, all previous reports. No rounded shares.

    Skip every repeat, including a repeat of a suppressed record. A double-report
    week contributes two comparisons but counts as one week of elapsed time.
    """
    w = x.index.to_period('W-SUN').asi8
    lo = x.index.searchsorted(x.index - pd.DateOffset(years=years), side='right')
    begin = w.searchsorted(w-gap)
    ready = x.index >= x.index[0]+pd.DateOffset(years=years)
    scale = x.oi.to_numpy() if units == 'share' else np.ones(len(x), dtype=np.int64)
    lf, am = x.lf.to_numpy(), x.am.to_numpy()
    short, long, cash, prior = [np.zeros(len(x), dtype=bool) for _ in range(4)]
    low = np.full(len(x), np.nan)
    for i in np.flatnonzero(ready):
        h = slice(lo[i], i)
        assert i-lo[i] > 48*years
        # Cross products are < 10^15 for these contracts.
        short[i] = lf[i] < 0 and (lf[i]*scale[h] < lf[h]*scale[i]).all()
        long[i] = am[i] > 0 and (am[i]*scale[h] > am[h]*scale[i]).all()
        cash[i] = am[i] > 0 and am[i] > am[h].max()
        prior[i] = short[begin[i]:i].any()
        low[i] = (lf[h]/scale[h]).min()
    return x.assign(record=short, first=short & ~prior, blocked=prior, eligible=ready,
                    am_record=long, am_contract_record=cash, old_min=low)


@lru_cache(maxsize=None)
def reports(sym='ZN', years=3, gap=12, units='share'):
    return flags(tapes()[sym], years, gap, units)


def cohort(sym='ZN', years=3, gap=12, units='share', early=False):
    x = reports(sym, years, gap, units)
    period = x.public if not early else (x.release < START) & (x.held >= '2009-06-01')
    return x.loc[x.eligible & period].copy()


def threshold():
    x = reports()
    today = x.iloc[-1]
    def measure(day):
        history = x.loc[x.index > day-pd.DateOffset(years=3)]
        extreme = min(history.itertuples(), key=lambda r: Fraction(int(r.lf), int(r.oi)))
        magnitude = max(0, -int(extreme.lf))
        trigger = magnitude*int(today.oi)//int(extreme.oi)+1
        assert (trigger-1)*int(extreme.oi) <= magnitude*int(today.oi) < trigger*int(extreme.oi)
        return dict(held=extreme.held, release=extreme.release, net=extreme.lf, oi=extreme.oi,
                    fraction=extreme.lf_share, threshold=-trigger, more=trigger+int(today.lf))
    now = measure(LAST)
    expiry = now['held']+pd.DateOffset(years=3)
    return dict(today=today[['held','release','lf','oi','lf_share','lf_long','lf_short','blocked']].to_dict(),
                now=now, expiry=expiry, later=measure(expiry))
