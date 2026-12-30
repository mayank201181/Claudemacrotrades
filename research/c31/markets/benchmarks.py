"""Extra benchmark histories using the pinned C32 draft's public source list.

Do not mix an official fixing with a secondary vendor's open, high or low.
Each benchmark block replaces whole observations. It has its own source id.
"""
from __future__ import annotations

from io import BytesIO
from urllib.parse import quote

import holidays
import numpy as np
import pandas as pd

from .instruments import OHLC

# Adapted from research/c32/sources.py at ac78c7f307e1a3b92c0ea07f194fbfb9f9f507fd.
GIT = 'https://raw.githubusercontent.com/'
PULSE = GIT + 'DarshitSarda/Global_Macro_Pulse/72e82880e2f2bcba8a46f4c1befe9dff2f46251a/'
DE_CURVE = GIT + 'julesvntr/sovereign-rates/620e74367c6b33fad541d4746fb05488abd1be48/docs/data/curves/de.csv'
CN_CASH = GIT + 'zhangxuegel/finance-agent/fe145fa353d989175397e33622e9e402c241dc9f/data/live/000300.csv'
MOF_CLOCK = 'https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm'
FILES = {
    'US2Y': ('dinggaoliu/AMSCANet/e5a2fef00d1a3f72a2867019c6bfcd5ea8d7cbe9/'
             'Data/United States 2-Year Bond Yield Historical Data.csv'),
    'DE2Y': ('RobertHennings/Internship_DeutscheBoerseEUREX/1750f1b4d4a0fe39e36424054d28a71fcd9c6259/'
             'ForecastingTradingVolume/Data/GermanGovBonds/Deutschland 2-Jahre Historische Daten der Anleiherenditen.csv'),
    'DE10Y': ('TRAVEL-GVM/Data/03c9962cfabd33b1599554026f72924fb75fd14a/'
              'Data/Gov Bonds/Germany 10-Year Bond Yield Historical Data.csv'),
    'JP10Y': ('detsubh/tail-risk-intercon/837c4324202d56de2c185bc655ef9ac1747eeac7/'
              'Japan 10-Year Bond Yield Historical Data.csv'),
    'UK10Y': ('maltamiranomontero/DSM-bocd/9d05117bc8c6e971c836ee1df0c49e2d2950862b/'
              'data/bond/United Kingdom 10-Year Bond Yield Historical Data.csv'),
}
REFERENCE = {'US2Y': 'USGG2YR', 'DE2Y': 'GDBR2', 'DE10Y': 'GDBR10',
             'JP10Y': 'GJGB10', 'UK10Y': 'GUKG10', 'AU10Y': 'GACGB10'}


def generic(fetch, name, section):
    link = PULSE + f'{section}/{name}_Index.xlsx'
    table = pd.read_excel(BytesIO(fetch(link)), header=None, usecols=[0, 1])
    if table.iat[0, 1] != name + ' Index':
        raise ValueError(f'Wrong benchmark workbook for {name}')
    start = table.index[table[0].eq('Date')][0]
    if table.iat[start, 1] != 'PX_LAST':
        raise ValueError('Missing daily close')
    body = table.iloc[start + 1:].dropna()
    s = body[1].set_axis(pd.to_datetime(body[0]))
    s = pd.to_numeric(s, errors='raise').sort_index().loc['2000-01-01':'2026-12-25']
    if not s.index.is_unique or s.index.hasnans:
        raise ValueError(f'Ambiguous {name} dates')
    return s.loc[s.index.weekday < 5].rename('close')


def prefix_equity(symbol, frame, readers, checks, audit):
    get, s = readers.other_fetch.get, readers.other_sources
    field = 'TPX' if symbol == 'TOPIX' else 'SX5E'
    early = generic(get, field, 'equities')
    if audit:
        s.compare(checks, symbol, f'{field} archive vs cash', early, frame.close)
    if symbol == 'TOPIX':
        # Some benchmark histories can repeat a prior close on a local holiday.
        nikkei, _, _ = s.chart(s.TICKERS['N225'])
        early = early.loc[early.index.isin(nikkei.index)]
    earlier = early.loc[early.index < frame.index.min()].to_frame().assign(segment=field + '_archive')
    return pd.concat([earlier, frame], verify_integrity=True)


def recent_china(readers, checks):
    """Use the cash closing print after the end of the BaoStock history."""
    s = readers.other_sources
    frame, _, _ = s.csi300(checks)
    recent = pd.read_csv(BytesIO(s.get(CN_CASH)), index_col='date', parse_dates=True)[OHLC].sort_index()
    base = frame.loc[~frame.segment.eq('CSI_1h_proxy')]
    s.compare(checks, 'CSI300', 'recent 000300 cash vs BaoStock', recent.close, base.close)
    tail = recent.loc[recent.index > base.index.max()].assign(segment='CSI_000300_cash')
    out = pd.concat([base, tail], verify_integrity=True)
    out, _ = s.clean('CSI300', out)
    out['clock'] = s.stamp(*s.CLOCK_MAP['CSI300'])['clock']
    return out


def archived_rates(get, name):
    raw = get(GIT + quote(FILES[name]))
    german = name == 'DE2Y'
    x = pd.read_csv(BytesIO(raw), decimal=',' if german else '.', usecols=range(5))
    if list(x.columns[:2]) != (['Datum', 'Zuletzt'] if german else ['Date', 'Price']):
        raise ValueError(f'Unexpected fields for {name}')
    x.columns = ['date', 'close', 'open', 'high', 'low']
    fmt = '%d.%m.%Y' if german else '%b %d, %Y' if name == 'UK10Y' else '%m/%d/%Y'
    x.index = pd.to_datetime(x.pop('date'), format=fmt)
    if not x.index.is_unique or x.index.hasnans:
        raise ValueError(f'Bad yield dates for {name}')
    x = x.loc[x.index.weekday < 5, OHLC].sort_index().apply(pd.to_numeric, errors='coerce')
    return (100 * x.dropna(subset=['close'])).round(7)


def replace_block(base, quotes, source):
    """Restrict to reference calendar, never backfill an archive hole with a fixing."""
    common = quotes.loc[quotes.index.isin(base.index)].sort_index()
    active = common.loc[common.high.gt(common.low)]
    if active.empty:
        raise ValueError('No observed yield ranges')
    first, last = active.index[[0, -1]]
    block = common.loc[first:last].assign(segment=source)
    return pd.concat([base.loc[base.index < first], block,
                      base.loc[base.index > last]], verify_integrity=True)


def japan_publication(x):
    """The MoF constant-maturity mark is published the next Tokyo banking day."""
    dates = x.index.to_numpy(dtype='datetime64[D]')
    closed = holidays.financial_holidays('XJPX', years=range(x.index.year.min(), x.index.year.max() + 2))
    next_day = np.busday_offset(dates + np.timedelta64(1, 'D'), 0, roll='forward',
                                holidays=np.array(sorted(closed), dtype='datetime64[D]'))
    return pd.to_datetime(np.where(x.segment.str.startswith('MoF_'), next_day, dates))


def rates(name, x, readers, checks, audit):
    s, fetch = readers.other_sources, readers.other_fetch.get
    if name == 'DE2Y':
        newer = pd.read_csv(BytesIO(fetch(DE_CURVE)), index_col='date', parse_dates=True)['2Y'].dropna()
        newer = (100 * newer.sort_index()).round(7)
        if audit:
            s.compare(checks, name, 'Sovereign rates vs BBSIS', newer, x.close, bp=True)
        suffix = newer.loc[newer.index > x.index.max()].rename('close').to_frame().assign(segment='BBSIS_recent')
        x = pd.concat([x, suffix], verify_integrity=True)
    if name in FILES:
        quotes = archived_rates(fetch, name)
        if name == 'JP10Y':
            # Protect the early dates from a later constant-maturity backfill.
            # Keep the JP-specific business dates published by the ministry.
            g = generic(fetch, REFERENCE[name], 'rates').mul(100).round(7)
            early = g.loc[g.index.isin(x.index) & (g.index < '2010-07-01')]
            x = pd.concat([early.to_frame().assign(segment='GJGB10'),
                           x.loc['2010-07-01':]], verify_integrity=True)
        if name in {'JP10Y', 'DE10Y'}:
            # Preserve the separately checked C28 cash block from Nov 2023.
            quotes = quotes.loc[quotes.index < '2023-11-01']
        if audit:
            ref = generic(fetch, REFERENCE[name], 'rates') * 100
            s.compare(checks, name, f'{FILES[name].split("/")[0]} vs {REFERENCE[name]}',
                      quotes.close.loc[quotes.high.gt(quotes.low) & quotes.index.isin(x.index)],
                      ref, bp=True)
        x = replace_block(x, quotes, FILES[name].split('/')[0] + '_cash')
    if name == 'JP10Y' and audit:
        fetch(MOF_CLOCK)
    x, _ = s.clean(name, x)
    clocks = {k: s.stamp(*s.clock(name, k))['clock'] for k in x.segment.unique()}
    if name == 'US2Y':
        clocks['dinggaoliu_cash'] = '17:00 America/New_York'
    x['clock'] = x.segment.map(clocks)
    if name == 'JP10Y':
        x['available'] = japan_publication(x)
    return x
