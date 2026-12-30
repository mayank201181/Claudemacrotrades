"""Equity index sessions, US volatility and commodity inputs.

C13 validates intraday candles. Preserve individual closes even if a daily open
fails. C23 (b4c4555) supplies the front switch convention and bid reader.
"""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from types import SimpleNamespace

import exchange_calendars as xc
import numpy as np
import pandas as pd

from public import AS_OF, NY_CUT, ROOT, NY, dukascopy, get, read, save, yahoo
from analogs import markets
from hybrid import duka_guard
from research.c13 import prices

TICKERS = dict(zip(
    'SPX SOX NDX RUT SX5E DAX FTSE N225 KOSPI TAIEX HSI HSCEI NIFTY STI ASX200 JCI BOVESPA'.split(),
    '^GSPC ^SOX ^NDX ^RUT ^STOXX50E ^GDAXI ^FTSE ^N225 ^KS11 ^TWII ^HSI ^HSCE ^NSEI ^STI ^AXJO ^JKSE ^BVSP'.split(),
    strict=True))
CASH = {
    'SPX': ('XNYS', '09:30–16:00 New York'), 'SOX': ('XNYS', '09:30–16:00 New York'),
    'NDX': ('XNYS', '09:30–16:00 New York'), 'RUT': ('XNYS', '09:30–16:00 New York'),
    'N225': ('XTKS', '09:00–15:00 Tokyo, 15:30 from 5 Nov 2024'),
    'TOPIX': ('XTKS', '09:00–15:00 Tokyo, 15:30 from 5 Nov 2024'),
    'TAIEX': ('XTAI', '09:00–13:30 Taipei'), 'HSI': ('XHKG', '09:30–16:10 Hong Kong, 10:00 before Mar 2011'),
    'HSCEI': ('XHKG', '09:30–16:10 Hong Kong, 10:00 before Mar 2011'),
    'CSI300': ('XSHG', '09:30–15:00 Shanghai'), 'KOSPI': ('XKRX', '09:00–15:00 Seoul, 15:30 from Aug 2016'),
    'ASX200': ('XASX', '10:00–16:15 Sydney, staggered opens'), 'STI': ('XSES', '09:00–17:05 Singapore'),
    'NIFTY': ('XBOM', '09:15–15:30 India, earlier start conventions before 2010'),
    'FTSE': ('XLON', '08:00–16:35 London'), 'DAX': ('XETR', '09:00–17:40 Frankfurt'),
    'SX5E': ('XETR', '09:00–17:50 Central Europe'), 'JCI': ('XIDX', '09:00–16:15 Jakarta'),
    'BOVESPA': ('BVMF', '10:00–18:00 Sao Paulo, seasonal')
}
FUT = {'BRENT': 'BZ=F', 'WTI': 'CL=F', 'NATGAS': 'NG=F', 'TTF': 'TTF=F',
       'GOLD': 'GC=F', 'SILVER': 'SI=F', 'COPPER': 'HG=F'}
RAW = 'https://raw.githubusercontent.com/'
TOPIX = 'kohta-MGU/2026_DataVisualization/7215388021cf5863ff69bac551d10f34df8877f1/Lecture06/topix.csv'
TOPIX_EARLY = 'takahiro1127/LearningGo/eca2ca684849f06e90b10604ef20c7f200549588/tokyo-tech/portfolioselection/TOPIX4%E6%9C%AC%E5%80%A4.csv'
TOPIX_LATE = 'ckamonkoson-cloud/Global_Market_Technical_Dashboard/acaba967dbdea6ee0a849a3cd9d739871b70c8bf/site/data/assets/TOPIX.json'
CSI = 'ytzmzmq/financial_analysis/03b099938dc0c86eb496a201168de86107cce171/agriculture/data/raw/cache/idx_hs300.csv'
CSI_CHECKS = ['YellowPancake/quant-autoresearch/4d8b42d377609c86b3071f72d9266c00e017ef50/data/csi300/prices.csv',
              'cateatcatx/ai-theme-monitor/2ee44807055871ddb2500e5a5840dd80d142c655/data/000300.csv']
NSE = ('Raj11gitHUB/nifty_backtested/b77029f3635e97b4a40a6d2a2369f77694389da2/'
       'NIFTY%2050-01-01-{0}-to-31-12-{0}.csv')
VIX = 'datasets/finance-vix/d3dd383f5ddfafe5a3aa4db7af5f6fdf2002b479/data/vix-daily.csv'
FIELDS = ['open', 'high', 'low', 'close']


def github(p, digest=None):
    raw = get(RAW + p, timeout=80)
    if digest and sha256(raw).hexdigest() != digest:
        raise ValueError('Unverified file: ' + p)
    d = pd.read_csv(BytesIO(raw))
    d.columns = d.columns.str.lower()
    d.index = pd.to_datetime(d.pop('date'))
    return d[FIELDS].sort_index().loc['2000-01-01':AS_OF].astype(float)


@lru_cache(None)
def sessions(exchange):
    return xc.get_calendar(exchange, start='2000-01-01', end='2026-12-25').sessions


def exchange_frame(ticker):
    data = yahoo(ticker)
    meta = data['meta']
    if meta['dataGranularity'] != '1d' or meta['instrumentType'] != ('FUTURE' if '=F' in ticker else 'INDEX'):
        raise ValueError(ticker)
    t = pd.to_datetime(data['timestamp'], utc=True, unit='s')
    idx = t.tz_convert(meta['exchangeTimezoneName']).tz_localize(None).normalize()
    x = pd.DataFrame(data['indicators']['quote'][0], index=idx).astype(float)
    x = x.loc[~x.index.duplicated(keep='first')].sort_index().loc[:AS_OF].dropna(subset=['close'])
    flat = x.high.eq(x.low) & (x.volume.fillna(0) == 0) & x.close.eq(x.close.shift())
    return x.loc[~flat, FIELDS].copy()


def clean_open(x):
    """Causal flag. A first tick often consists almost entirely of yesterday's marks."""
    prev = x.close.shift()
    gap = (x.open / prev - 1).abs()
    repeats = x.open.eq(prev) & prev.notna()
    rate = repeats.where(gap.notna()).shift().rolling(63, min_periods=42).mean()
    size = gap.shift().rolling(63, min_periods=42).median()
    return (~repeats & rate.le(.10) & size.gt(.0003) & x.open.between(x.low, x.high)
            & x.low.lt(x.high) & x.open.gt(0))


def topix():
    a = pd.read_csv(BytesIO(get(RAW + TOPIX_EARLY)), index_col=0, parse_dates=True).loc['2000':]
    a.columns = FIELDS
    b = github(TOPIX)
    doc = json.loads(get(RAW + TOPIX_LATE))
    if doc['source'] != 'TSE:TOPIX':
        raise ValueError('Unexpected Tokyo instrument')
    c = pd.DataFrame(doc['bars']).set_index('t')[['o', 'h', 'l', 'c']]
    c.columns = FIELDS
    c.index = pd.to_datetime(c.index)
    ab = (a - b).abs().dropna()
    bc = (b - c).abs().dropna()
    if (len(ab) < 4000 or ab.close.max() > .001 or len(bc) < 500 or bc.max().max() > .00011):
        raise ValueError('Unverified TOPIX splice')
    # The older file covers a June 2007 hole. Prefer it on its entire
    # segment, including the six differing opens. No scaling or averaging.
    x = pd.concat([a, b.loc['2020-08-13':'2025-01-31'], c.loc['2025-02-01':AS_OF]])
    return x.loc[x.high > x.low]


def nifty_prefix():
    annual = []
    for year in range(2000, 2008):
        d = pd.read_csv(BytesIO(get(RAW + NSE.format(year))))
        d.columns = d.columns.str.strip().str.lower()
        d.index = pd.to_datetime(d.date, format='%d-%b-%Y')
        annual.append(d[FIELDS].sort_index())
    prefix = pd.concat(annual).loc[:'2007-09-14']
    if len(prefix) != 1934 or not prefix.index.is_unique:
        raise ValueError('Incorrect NSE archive')
    return prefix


def stale_copies(frame, schedule):
    # A repeated complete candle can have a positive intraday range.
    # Some closed days reproduce just the prior endpoints or lone close.
    closed = ~frame.index.isin(schedule)
    copied = frame[FIELDS].eq(frame[FIELDS].shift()).all(axis=1)
    endpoints = frame.open.eq(frame.open.shift()) | frame.open.isna() | ~frame.high.gt(frame.low)
    return copied | (closed & endpoints & frame.close.eq(frame.close.shift()))


def cash(symbol):
    exch, clock = CASH[symbol]
    if symbol == 'TOPIX':
        x = topix()
        name = ' | '.join(RAW + p for p in (TOPIX_EARLY, TOPIX, TOPIX_LATE))
    elif symbol == 'CSI300':
        x = github(CSI, 'c4c5416f13003bbb8ea450134ceae2b21723002a131fcc82e228630797330e3c').loc['2005-04-08':]
        for other, tol in zip(CSI_CHECKS, [.0011, .0051]):
            check = (x - github(other)).abs().dropna()
            if len(check) < 2500 or check.max().max() > tol:
                raise ValueError('Unconfirmed CSI 300 series')
        name = RAW + CSI
    else:
        ticker = TICKERS[symbol]
        name = 'Yahoo Finance ' + ticker
        x = exchange_frame(ticker)
        if symbol == 'NIFTY':
            x = pd.concat([nifty_prefix(), x.loc['2007-09-17':]])
            name += ' | ' + RAW + NSE
        if symbol == 'ASX200':
            x = x.loc['2000-04-03':]
    if not x.index.is_unique or (x.close <= 0).any():
        raise ValueError(symbol)
    # Keep actual trading on exceptional dates. A missing bar on an expected
    # trading day is a hole, never an excuse to wait for a more convenient open.
    schedule = sessions(exch)
    repeated = stale_copies(x, schedule)
    audit = [dict(market=symbol, date=day.date(), action='missing scheduled print' if day in schedule
                  else 'closed, remove copy') for day in x.index[repeated]]
    x = x.loc[~repeated].copy()
    expected = schedule if symbol not in ('JCI', 'BOVESPA', 'SX5E', 'FTSE', 'DAX') else x.index
    if exch == 'XTKS':
        x = x.drop(pd.Timestamp('2020-10-01'), errors='ignore')
        expected = expected.drop(pd.Timestamp('2020-10-01'), errors='ignore')
    observed = x.index
    x = x.reindex(x.index.union(expected[(expected >= x.index[0]) & (expected <= x.index[-1])]))
    valid = x.high.gt(x.low) & x.open.between(x.low, x.high) & x.close.between(x.low, x.high)
    x.loc[~valid, ['open', 'high', 'low']] = np.nan
    x['usable'] = clean_open(x).astype(int)
    x['missing'] = (~x.index.isin(observed)).astype(int)
    notes = (f'{exch} local dates. {int(x.usable.sum())} opens pass the stale-print screen. '
             f'{int(x.missing.sum())} expected sessions missing. Close is retained on opening failures.')
    save(symbol, x, name, clock, notes)
    return audit


def hourly(ticker):
    # Reuse C13's date, identity and OHLC checks. Pin the actual raw response as well.
    ctx = SimpleNamespace(cache=ROOT / 'c13', as_of=AS_OF, missing=set())
    f = prices.yahoo(ctx, ticker, '1h', volume=True)
    if f.empty:
        raise ValueError(ctx.missing)
    return f


def cut(h, zone, hour, field='open'):
    """Index by local wall date. Only an observed interval may supply a mark."""
    wall = h.index.tz_convert(zone).tz_localize(None)
    if field == 'close':
        wall += pd.Timedelta(hours=1)
    z = h[field].set_axis(wall)
    z = z.loc[(wall.hour == hour) & (wall.minute == 0)]
    return z.set_axis(z.index.normalize())


def auction_check():
    # Use the first full cash hour as a delayed checkpoint. Preserve the
    # entire close history for the beta and leave missing hours empty.
    start = {'N225': (9,0), 'KOSPI': (9,0), 'TAIEX': (9,0), 'HSI': (9,30),
             'CSI300': (9,30), 'NIFTY': (9,15), 'ASX200': (10,0), 'STI': (9,0)}
    for name, (hour, minute) in start.items():
        ticker = TICKERS.get(name,'000300.SS')
        h = hourly(ticker)
        t = h.index.tz_convert(yahoo(ticker)['meta']['exchangeTimezoneName']).tz_localize(None)
        ok = (t.hour == hour) & (t.minute == minute) & h.high.gt(h.low)
        checkpoint = h.close.loc[ok].set_axis(t[ok].normalize())
        cash = read(name)
        if checkpoint.index.has_duplicates:
            raise ValueError('Duplicate first hour in ' + name)
        price = checkpoint.reindex(cash.index)
        # Foreign data providers can silently rescale history. A midpoint
        # outside the daily range is rejected, never clipped to its bounds.
        within = price.between(cash.low*.99999, cash.high*1.00001)
        d = pd.DataFrame({'close':cash.close,'open':price.where(within)})
        save(name, d, 'C13 Yahoo Finance 1h ' + ticker,
             CASH[name][1] + ', first completed 60 minutes to close',
             'Delayed entry sensitivity only. No substitution for first print.', 'hour')


def vix_audit(x, check):
    # The historical archive contains isolated opening-field corruption.
    # No substitution. Compare only like-session opens at published precision.
    complete = (x.high.gt(x.low) & x.close.between(x.low,x.high) & x.open.between(x.low,x.high))
    agree = x.open.round(2).eq(check.open.reindex(x.index).round(2))
    rejected = ~complete | (~agree & (x.index < '2016-04-15'))
    status = pd.DataFrame({'invalid_range':~complete,'opening_disagrees':~agree,
                           'discard_open':rejected,
                           'close_differs_keep_cboe':x.close.round(2).ne(check.close.reindex(x.index).round(2))})
    return rejected, status.loc[status.any(axis=1)]


def volatility():
    x = github(VIX).reindex(sessions('XNYS'))
    y = exchange_frame('^VIX')
    common = (x.close - y.close).abs().dropna()
    if len(common) < 5000 or common.median() > .011:
        raise ValueError('VIX failed independent check')
    rejected, audit = vix_audit(x,y)
    audit.to_csv(ROOT/'vix_dates.csv',index_label='date')
    x.loc[rejected,['open','low','high']] = np.nan
    save('VIX', x, RAW + VIX, 'Cboe session, 16:15 New York (early closes apply)',
         'Extended session open in recent years. Only close used for regimes. '
         'Invalid or unconfirmed early opening fields omitted. See vix_dates.csv.')
    h = hourly('^VIX')
    z = x.copy()
    # Regular-hour open before extended dissemination began, separate modern NY clock.
    z.loc['2016-04-15':, 'open'] = np.nan
    at9 = cut(h, NY, 9)
    z.loc[at9.index.intersection(x.index), 'open'] = at9
    save('VIX', z[['open', 'close']], 'Cboe via datasets/finance-vix + Yahoo ^VIX 1h',
         '09:30 NY until 14 Apr 2016, 09 NY where hourly since 2024 to Cboe close',
         'No extended-hours open substituted. Interrupted series.', 'ny')


def expiry_days(symbol, idx):
    """Approximate front switches from C23, not inferred from jump sizes."""
    if symbol in ('WTI', 'NATGAS'):
        return markets._rolls(symbol, idx)
    months = pd.period_range(idx[0], idx[-1], freq='M')
    calendar = 'XLON' if symbol in ('BRENT', 'TTF') else 'XNYS'
    closed = xc.get_calendar(calendar).regular_holidays.holidays(months[0].start_time, months[-1].end_time)
    holidays = np.busdaycalendar(holidays=closed.to_numpy(dtype='datetime64[D]'))

    def prev(d, k=1):
        return pd.Timestamp(np.busday_offset(d.to_datetime64().astype('datetime64[D]'),
                                             -k, roll='forward', busdaycal=holidays))
    dates = []
    for month in months:
        first = (month + 1).start_time
        if symbol == 'BRENT':
            if first < pd.Timestamp('2016-02-01'):
                dates.append(prev(prev(first - pd.Timedelta(days=14))))
            else:
                last = prev(first)
                dates.append(prev(last) if (last.month, last.day) in [(12, 31), (12, 24)] else last)
        elif symbol == 'TTF':
            dates.append(prev(first, 2))
        elif symbol == 'GOLD' and first >= pd.Timestamp('2020-06-01'):
            if month.month in {1, 3, 5, 7, 11}:
                dates.append(prev(first, 2))
        else:
            dates.append(prev(first, 3))
    return pd.DatetimeIndex(dates)


def commodities():
    for symbol, ticker in FUT.items():
        x = exchange_frame(ticker).loc[:NY_CUT]
        x = x.loc[x.index.weekday < 5].copy()
        valid = x.high.gt(x.low) & x.open.between(x.low, x.high) & x.close.between(x.low, x.high)
        x.loc[~valid, ['high', 'low']] = np.nan
        pos = x.index.searchsorted(expiry_days(symbol, x.index), side='right')
        x['roll'] = np.isin(np.arange(len(x)), pos[(pos > 0) & (pos < len(x))]).astype(int)
        # Remove switch-night jumps even where F2 is unavailable. Never splice levels.
        clock = '17:00 New York availability bound, vendor settlement' if symbol != 'TTF' else 'NY dated Dutch TTF calendar future, by NY 17'
        save(symbol, x, 'Yahoo Finance ' + ticker, clock, 'Estimated switch dates. Exclude overnight link on flagged days. No contract IDs.')
    for symbol, contract in [('GOLD', 'XAU/USD'), ('BRENT', 'BRENT.CMD/USD'),
                             ('COPPER', 'COPPER.CMD/USD'), ('SPX', 'USA500.IDX/USD')]:
        rows = [r for page in dukascopy(contract) for r in page]
        with duka_guard.capture():
            rows = duka_guard.chart(contract.replace('/', ''), rows)
        h = pd.DataFrame(rows, columns=['stamp', *FIELDS, 'volume'])
        h.index = pd.to_datetime(h.pop('stamp'), unit='ms', utc=True)
        h = h[~h.index.duplicated()].sort_index()
        sg = pd.DataFrame({'open': cut(h, 'Asia/Singapore', 8),
                           'close': cut(h, 'Asia/Singapore', 17, 'close')})
        sg = sg.loc[(sg.index.weekday < 5) & (sg.index <= AS_OF)]
        save(symbol, sg, 'Dukascopy BID 1h ' + contract, '08–17 Singapore',
             'Synchronous attribution check only. ' + ('Spot' if symbol == 'GOLD' else 'CFD proxy.'), 'asia')
        zone = 'Europe/London'
        w = pd.DataFrame({'open': cut(h, zone, 8), 'late': cut(h, zone, 10), 'later': cut(h, zone, 11),
                          'eight': cut(h, NY, 8), 'nine': cut(h, NY, 9),
                          'sgt': cut(h, 'Asia/Singapore', 17)})
        # Use completed intervals ending at the cut, never the bar starting at it.
        end = {'COPPER': 13, 'BRENT': 14}.get(symbol, 16)
        w['close'] = cut(h, NY, end, 'close')
        w = w.loc[(w.index.weekday < 5) & (w.index <= NY_CUT)]
        w = w.reindex(sessions('XNYS')[sessions('XNYS') >= w.index.min()])
        early = xc.get_calendar('XNYS', start='2000-01-01', end='2026-12-25').early_closes
        early = early.intersection(w.index)
        w.loc[early, 'close'] = cut(h, NY, 13, 'close')
        w['short'] = w.index.isin(early).astype(int)
        save(symbol, w, 'Dukascopy BID 1h ' + contract, f'08/10/11 London, 08/09 NY to {end} NY (13 on NYSE short days)',
             'Spot' if symbol == 'GOLD' else 'CFD proxy. Same-day windows only.', 'west')
    # Independent, true futures NY-hour checks, deliberately no cross-roll returns.
    for symbol in ['BRENT', 'COPPER', 'GOLD']:
        h = hourly(FUT[symbol])
        end = {'COPPER': 13, 'BRENT': 14}.get(symbol, 16)
        w = pd.DataFrame({'open': cut(h, 'Europe/London', 8), 'late': cut(h, 'Europe/London', 10),
                          'later': cut(h, 'Europe/London', 11),
                          'eight': cut(h, NY, 8), 'nine': cut(h, NY, 9), 'close': cut(h, NY, end, 'close')})
        w = w.reindex(sessions('XNYS')[sessions('XNYS') >= w.index.min()])
        short = xc.get_calendar('XNYS').early_closes.intersection(w.index)
        w.loc[short, 'close'] = cut(h, NY, 13, 'close')
        save(symbol, w, 'Yahoo Finance 1h ' + FUT[symbol], f'08/10/11 London, 08/09 to {end} NY, 13 on NYSE short days',
             'Front futures, within-day only', 'futures')


def main():
    copies = [item for symbol in CASH for item in cash(symbol)]
    pd.DataFrame(copies).to_csv(ROOT/'repeated_bars.csv',index=False)
    save('DXY', exchange_frame('DX-Y.NYB'), 'Yahoo Finance DX-Y.NYB',
         'ICE US dollar index, NY date', 'Official index inventory and independent date audit only.', 'reference')
    auction_check()
    volatility()
    commodities()


if __name__ == '__main__':
    main()
