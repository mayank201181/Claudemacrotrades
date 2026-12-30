"""Public FX aggregation. Observation times are interval *starts* until ny_session.

There are no entry, outcome or modelling rules here. All tabular diagnostics
are clocks, provenance or input-quality checks. No OHLC series enter git.
"""
from __future__ import annotations

from functools import lru_cache
from io import BytesIO
from zipfile import ZipFile

import numpy as np
import pandas as pd

import fx_fetch as f
from hybrid import cnh_repair, duka_guard
from technicals.feeds import fx_closed

NY = 'America/New_York'
END = pd.Timestamp('2026-12-24')
START = pd.Timestamp('2000-01-01')
YH_HOURS = pd.Timestamp('2024-03-13')  # omit the first, potentially partial session
OHLC = ['open', 'high', 'low', 'close']
EVENTS = []
MINUTE_CLOCK = []

# These are data blocks, not interpolated hours. The Dukascopy H1 chart
# has large holes in NZD and JPY. The pinned HistData archive is clock-tested against Duka below.
HIST = {
    'EURUSD': [(2000, 2003, '2000-01-01', '2003-08-04')],
    'USDJPY': [(2000, 2003, '2000-01-01', '2003-08-04'),
               (2010, 2010, '2010-01-01', '2010-10-01')],
    'GBPUSD': [(2000, 2003, '2000-01-01', '2003-08-04')],
    'USDCHF': [(2000, 2003, '2000-01-01', '2003-08-04')],
    'AUDUSD': [(2001, 2003, '2001-01-01', '2003-08-04'),
               (2007, 2010, '2007-01-01', '2011-01-01')],
    'USDCAD': [(2001, 2003, '2001-01-01', '2003-08-04')],
    'EURJPY': [(2002, 2003, '2002-01-01', '2003-08-04')],
    'AUDJPY': [(2002, 2003, '2002-01-01', '2003-12-01')],
    'EURGBP': [(2002, 2003, '2002-01-01', '2003-08-04')],
    'EURCHF': [(2002, 2003, '2002-01-01', '2003-08-04')],
    'NZDUSD': [(2005, 2010, '2005-01-01', '2010-01-01')],
    'EURNOK': [(2008, 2010, '2008-09-01', '2010-01-01')],
    'XAGUSD': [(2009, 2014, '2009-01-01', '2014-07-28')],
}
# Independent, same-hour BID cross-checks. No replacement of prices.
VERIFY_M1 = {
    'USDCHF': {2015}, 'EURCHF': {2015}, 'GBPUSD': {2016}, 'USDJPY': {2016},
    'AUDJPY': {2008, 2010}, 'EURGBP': {2016}, 'NZDUSD': {2011, 2015},
    'USDNOK': {2008}, 'USDCAD': {2007},
}


def event(symbol, source, when, reason, action, **extra):
    EVENTS.append(dict(symbol=symbol, source=source, date=str(pd.Timestamp(when).date()),
                       reason=reason, action=action, **extra))


def days(stamps):
    """NY session label of an hourly or minute interval, including Sunday."""
    local = stamps.tz_convert(NY).tz_localize(None)
    return (local + pd.Timedelta(hours=7)).normalize()


def terms(h):
    good = h.notna().all(axis=1) & np.isfinite(h).all(axis=1)
    return (good & h.low.gt(0) & h.high.ge(h.low)
            & h.open.between(h.low, h.high) & h.close.between(h.low, h.high))


def yahoo_raw(symbol, hourly):
    doc = f.yahoo(symbol, hourly)
    meta = doc['meta']
    if meta['exchangeTimezoneName'] != 'Europe/London' or meta.get('currency') != symbol[3:]:
        raise ValueError(f'Check Yahoo clock and currency for {symbol}')
    stamps = pd.to_datetime(doc['timestamp'], unit='s', utc=True)
    if not hourly:
        stamps = stamps.tz_convert(meta['exchangeTimezoneName']).tz_localize(None)
        if ((stamps <= END) & (stamps != stamps.normalize())).any():
            raise ValueError(f'Unexpected daily timestamp for {symbol}')
    x = pd.DataFrame(doc['indicators']['quote'][0], index=stamps, dtype=float)[OHLC]
    if hourly:
        x = x.loc[(x.index == x.index.floor('h')) & (days(x.index) <= END)]
        if x.empty or min(days(x.index)) > YH_HOURS:
            raise ValueError('Yahoo rolling H1 no longer spans this edition. Restore the pinned cache.')
        good = terms(x)
        x = x.loc[good].sort_index()
        # Exclude repeated flat placeholders. A first changed quote may be a flat hour.
        x = x.loc[~(x.close.eq(x.close.shift()) & x.high.eq(x.low))]
    else:
        x = x.loc[(x.index >= START) & (x.index <= END) & (x.index.weekday < 5)
                  & ~fx_closed(x.index)]
    if x.index.has_duplicates:
        raise ValueError(f'Duplicate Yahoo date inside the cut for {symbol}')
    return x.sort_index()


def hist_file(symbol, year):
    """Read the timestamped minute file, ignoring the archive's text report."""
    name = f'DAT_ASCII_{symbol}_M1_{year}.csv'
    with ZipFile(BytesIO(f.histdata(symbol, year))) as z, z.open(name) as body:
        x = pd.read_csv(body, sep=';', names=['time', *OHLC, 'volume'], usecols=range(5),
                        dtype={'time': str})
    # Purely numeric clocks. Parsing the date and adding HHMM avoids creating
    # millions of timezone-aware Python objects.
    stamps = x.pop('time').str.replace(' ', '', regex=False).astype('int64')
    d = pd.to_datetime(stamps // 10**6, format='%Y%m%d')
    if not ((d.dt.year == year) & (stamps % 100 == 0)
            & (stamps // 100 % 100 < 60) & (stamps // 10000 % 100 < 24)).all():
        raise ValueError(f'Bad HistData minute stamps for {symbol} {year}')
    mins = (stamps // 10000 % 100) * 60 + stamps // 100 % 100
    wall = d + pd.to_timedelta(mins, unit='min')
    # The old GitHub snapshot labels New York *wall time*. In the summer
    # the fixed-EST interpretation in the README lags the observed market
    # by one hour. See fx_archive_clock.csv. Clock changes are on weekends.
    x.index = pd.DatetimeIndex(wall).tz_localize(NY, ambiguous='NaT',
                                                 nonexistent='NaT').tz_convert('UTC')
    x = x.loc[x.index.notna() & terms(x)].sort_index()
    if x.index.has_duplicates:
        raise ValueError(f'Duplicate HistData minutes for {symbol} {year}')
    return x


@lru_cache(maxsize=2)
def independent_minutes(symbol, year):
    return hist_file(symbol, year)


def ohlc_per_hour(x):
    return x.groupby(x.index.floor('h')).agg(open=('open', 'first'), high=('high', 'max'),
                                             low=('low', 'min'), close=('close', 'last'))


def early_clock(x, year):
    """Clock evidence in the minute archive before Duka overlap."""
    t = x.index.tz_convert(NY)
    dst = t.hour == (x.index.hour - 4) % 24
    width = np.log(x.high / x.low).clip(0, .01) * 10000
    for label, mask in [('EDT', dst), ('EST', ~dst)]:
        minutes = pd.Series(t.hour * 60 + t.minute, index=t.tz_localize(None).normalize())
        end = minutes[mask & (t.weekday == 4)].groupby(level=0).max()
        check = {}
        for hr in (7, 8, 9):
            rows = width[mask & (t.hour == hr) & (t.minute == 30)]
            check[f'n_{hr:02}30'] = len(rows)
            check[f'mean_width_{hr:02}30_bp'] = rows.mean()
        MINUTE_CLOCK.append(dict(symbol='EURUSD', year=year, zone=label, fridays=len(end),
                                 median_last_friday_minute=end.median(), **check))


def isolated_minutes(x):
    """A disputed M1 wick requires support in another minute of that hour."""
    hi, lo = x[['open', 'close']].max(axis=1), x[['open', 'close']].min(axis=1)
    bad = x.high.gt(1.35 * x.low)
    for field, base, sign in [('high', hi, 1.), ('low', lo, -1.)]:
        wick = sign * (x[field] - base)
        for stamp in x.index[wick.gt(.01 * base)]:
            hour = stamp.floor('h')
            subset = x[field].loc[hour:hour + pd.Timedelta(minutes=59)]
            if (sign * (subset - base.at[stamp]) >= .5 * wick.at[stamp]).sum() < 2:
                bad.at[stamp] = True
    return bad


def hist_hours(symbol, first, last):
    # Whole files preserve December sessions that span two UTC dates.
    hours = []
    for year in range(first, last + 1):
        x = hist_file(symbol, year)
        # One isolated quote can contain four equal and equally wrong values.
        # Use only the current session to diagnose grossly wrong units.
        day = days(x.index)
        center = x.close.groupby(day).transform('median')
        units = (x.high > 2 * center) | (x.low < .5 * center)
        invalid = day[units].unique()
        for d in invalid:
            event(symbol, 'HistData', d, 'wrong minute units', 'reject minute and no H/L')
        x = x.loc[~units]
        if symbol == 'EURUSD' and year <= 2003:
            early_clock(x, year)
        bad = isolated_minutes(x)
        for d in days(x.index[bad]).unique():
            event(symbol, 'HistData', d, 'unconfirmed minute wick', 'no H/L')
        part = ohlc_per_hour(x)
        part['suspect'] = days(part.index).isin(days(x.index[bad]).union(invalid))
        hours.append(part)
    return pd.concat(hours).sort_index()


def minute_check(symbol, ts, row):
    """Preserve genuine jumps, including the CHF floor break.

    Check only observations inside the suspect hour. At least two distinct
    traded minutes must confirm half the disputed wick. A second publisher
    reaching that same distance during the hour also suffices.
    """
    end = ts + pd.Timedelta(hours=1)
    raw = f.chart(symbol, '1MIN', int(end.timestamp()) * 1000, 65)
    bars = [r for r in raw if ts.timestamp() * 1000 <= r[0] < end.timestamp() * 1000
            and r[-1] > 0 and r[0] % 60000 == 0 and not duka_guard.reason(symbol, *r[1:5])]
    quotes = (pd.DataFrame(bars, columns=['stamp', *OHLC, 'volume'])
              .drop_duplicates('stamp').sort_values('stamp'))
    ext = pd.DataFrame(columns=OHLC)
    if ts.year in VERIFY_M1.get(symbol, set()):
        verify = independent_minutes(symbol, ts.year)
        ext = verify.loc[(verify.index >= ts) & (verify.index < end)]
    ok = True
    supported = []
    for field, anchor, sign in [('high', max(row.open, row.close), 1.),
                                ('low', min(row.open, row.close), -1.)]:
        wick = sign * (row[field] - anchor)
        if wick <= .02 * anchor:
            continue
        count = int((sign * (quotes[field] - anchor) >= .5 * wick).sum())
        second = int((sign * (ext[field] - anchor) >= .5 * wick).sum())
        supported.append((field, count, second))
        ok &= count >= 2 or second >= 1
    if not supported:
        # Large but directional moves, or an internally malformed candle.
        ok = (len(quotes) >= 2 and terms(row[OHLC].astype(float).to_frame().T).iloc[0]
              and abs(quotes.open.iloc[0] / row.open - 1) <= .005
              and abs(quotes.close.iloc[-1] / row.close - 1) <= .005)
    return bool(ok), supported


def scrutinise(symbol, h):
    """C23's 2% intrahour check with an explicit same-hour verification step."""
    h = h.copy()
    h['suspect'] = False
    bad = ((h.high > h[['open', 'close']].max(axis=1) * 1.02)
           | (h.low < h[['open', 'close']].min(axis=1) * .98)
           | h.flagged)
    for ts, row in h.loc[bad].iterrows():
        day = days(pd.DatetimeIndex([ts]))[0]
        if row.high > 2 * row.low:
            # A wick test cannot validate a wrong-scale open or close.
            h = h.drop(ts)
            h.loc[days(h.index) == day, 'suspect'] = True
            event(symbol, 'Dukascopy', day, 'wrong units', 'reject hour and no H/L',
                  hour_utc=ts.isoformat())
            continue
        good, checks = minute_check(symbol, ts, row)
        if not good:
            if row.flagged:
                h = h.drop(ts)
            h.loc[days(h.index) == day, 'suspect'] = True
        for field, same, other in checks or [('bounds', 0, 0)]:
            event(symbol, 'Dukascopy', day, field, 'confirmed' if good else
                  'reject hour and no H/L' if row.flagged else 'no H/L', hour_utc=ts.isoformat(),
                  supporting_minutes=same, independent_minutes=other)
    return h.drop(columns='flagged')


def duka_hours(symbol):
    rows = [r for page in f.dukascopy(symbol) for r in page]
    with duka_guard.capture() as rejected:
        verified = duka_guard.chart(symbol, rows)
    if not verified:
        return pd.DataFrame(columns=OHLC, index=pd.DatetimeIndex([], tz='UTC'))
    accepted = {r[0] for r in verified}
    # A range rejection is not conclusive. Require separate minute checks.
    # Never reinstate a wrong level, negative, crossed or nonfinite candle.
    pending = []
    if symbol not in {'USDBRL', 'USDCNH'} and rejected:
        for r in rows:
            if r[0] not in accepted and r[-1] and r[-1] > 0 and (
                    duka_guard.reason(symbol, *r[1:5]) == 'range'):
                pending.append(r)
    h = pd.DataFrame(verified + pending, columns=['stamp', *OHLC, 'volume'])
    h['flagged'] = ~h.stamp.isin(accepted)
    h.index = pd.to_datetime(h.pop('stamp'), unit='ms', utc=True)
    h = h.drop(columns='volume').sort_index()
    if h.index.has_duplicates:
        raise ValueError(f'Duplicate Dukascopy hour for {symbol}')
    floor = {'USDZAR': '2004-11-16', 'USDCNH': '2014-04-22', 'USDBRL': '2011-10-03',
             'EURNOK': '2010-01-04'}.get(symbol, '2003-08-04' if symbol in f.METALS
                                        else '2000-01-01')
    dd = days(h.index)
    h = h.loc[(dd >= floor) & (dd <= END) & (dd.weekday < 5) & ~fx_closed(dd)]
    if symbol == 'NZDUSD':
        h = h.loc[~((days(h.index) >= '2005-01-01') & (days(h.index) < '2010-01-01'))]
    if symbol == 'USDBRL':
        # Discontinued stream. Only one sustained active block. Its flat
        # fillers can jump many percent even when reported volume is positive.
        h = h.loc[(days(h.index) < '2013-01-01') & h.high.gt(h.low)]
    # An entire hour can be quoted in different units. Check both adjacent
    # intervals *inside this session*, so even the NY close is known in time.
    group = h.groupby(days(h.index))
    before = group.close.shift()
    after = group.open.shift(-1)
    isolated = (np.log(h.open / before).abs().gt(.015)
                & np.log(h.close / after).abs().gt(.015)
                & np.log(after / before).abs().lt(.01))
    bad_sessions = days(h.index[isolated]).unique()
    for d in bad_sessions:
        event(symbol, 'Dukascopy', d, 'isolated hour', 'reject hour and no H/L')
    h = h.loc[~isolated]
    h = scrutinise(symbol, h)
    h.loc[days(h.index).isin(bad_sessions), 'suspect'] = True
    for r in rejected:
        if r['date'] >= floor and r['reason'] != 'range':
            event(symbol, 'Dukascopy', r['date'], r['reason'], 'reject hour')
            h.loc[days(h.index) == r['date'], 'suspect'] = True
    return h


def ny_session(symbol, h, source):
    """Observe from previous 17 NY (Sunday for Monday) to today's 17.

    A sparse feed never receives a fictitious last price at 17. Missing
    hours do not add any range. Only complete grids supply the H1 check.
    """
    h = h.sort_index().copy()
    if h.index.has_duplicates or not (h.index == h.index.floor('h')).all():
        raise ValueError('Not a unique hourly grid')
    h['date'] = days(h.index)
    h['hr'] = h.index.tz_convert(NY).hour
    if 'suspect' not in h:
        h['suspect'] = False
    d = pd.DatetimeIndex(h.date)
    h = h.loc[(d >= START) & (d <= END) & (d.weekday < 5) & ~fx_closed(d)]
    x = h.groupby('date').agg(open=('open', 'first'), high=('high', 'max'),
                              low=('low', 'min'), close=('close', 'last'),
                              n=('close', 'size'), last_hr=('hr', 'last'),
                              hh=('close', 'max'), ll=('close', 'min'),
                              suspect=('suspect', 'max'))
    if x.n.gt(24).any():
        raise ValueError('More than 24 observations in NY session')
    x['segment'] = source
    x['clock'] = [f'NY{i+1:02}_last' if i != 16 else 'NY17' for i in x.last_hr]
    grid = 23 if symbol in f.METALS else 24
    onshore = source == 'YahooH'
    minimum = 6 if onshore else 16 if symbol == 'USDTHB' else 18
    x['complete'] = (x.n >= grid) & x.last_hr.eq(16)
    x['partial'] = (x.n < minimum) | x.high.le(x.low) | x.suspect
    x.loc[x.partial, ['high', 'low']] = np.nan
    x.loc[x.partial | ~x.complete, ['hh', 'll']] = np.nan
    # No stale price from a previous NY session is used. Exclude sessions
    # with no prints during the labelled date (only previous-evening scraps).
    return x.loc[x.last_hr.le(16)].copy()

# Only data hygiene determines the start of a proxy. These provider
# exceptions are diagnosed by pre-2019 calendar coverage and fixing checks.
PROXY_START = {'USDIDR': '2014-01-01',
               'USDKRW': '2008-01-01', 'USDMYR': '2007-01-01',
               'USDTWD': '2006-01-01'}


@lru_cache(None)
def ecb(ccy):
    x = pd.read_csv(BytesIO(f.ecb(ccy)), index_col='TIME_PERIOD')
    if x.index.has_duplicates or set(x.CURRENCY) != {ccy}:
        raise ValueError('Unexpected ECB reference observations')
    return pd.to_numeric(x.OBS_VALUE).dropna().rename(index=pd.Timestamp).sort_index().loc[START:END]


def prior_reference(symbol, idx):
    """The prior ECB reference is public before the next London opening."""
    a, b = symbol[:3], symbol[3:]
    if b == 'TWD' or idx.empty:  # no ECB TWD, H.10 can be published later
        return pd.Series(np.nan, index=idx)
    official = (ecb(b) / (1 if a == 'EUR' else ecb(a))).dropna()
    latest = official.reindex(idx - pd.Timedelta(days=1), method='ffill',
                              tolerance=pd.Timedelta(days=4))
    return latest.set_axis(idx)


def opening_check(symbol, opening):
    """Check only the opening itself and information known by then.

    Two triangular routes from the same publisher are weak corroboration.
    They cannot override a gross error shared by all legs.
    """
    ref = prior_reference(symbol, opening.index)
    distance = np.log(opening / ref).abs()
    jump = np.log(opening).diff().abs()
    flag = (distance.gt(.03) & jump.gt(.03)) | distance.gt(.10)
    suspect = opening.loc[flag]
    if suspect.empty:
        return flag
    a, b = symbol[:3], symbol[3:]
    check = {}
    for c in (['EUR', 'GBP'] if a == 'USD' else ['USD', 'GBP']):
        leg = yahoo_raw(c + b, False).open
        divisor = (1 / yahoo_raw(a + c, False).open if c == 'USD'
                   else yahoo_raw(c + a, False).open)
        check[c] = np.log(suspect / (leg / divisor).reindex(suspect.index)).abs()
    route = pd.DataFrame(check)
    supported = route.le(.01).all(axis=1) & distance.loc[flag].le(.10)
    for d in suspect.index:
        event(symbol, 'YahooD', d, 'opening vs prior ECB',
              'corroborated' if supported.at[d] else 'omit and restart',
              prior_ecb_gap_bp=round(1e4 * distance.at[d], 3),
              **{c.lower() + '_route_gap_bp': round(1e4 * route.at[d, c], 3) for c in check})
    flag.loc[supported.index] = ~supported
    return flag


def proxy_daily(symbol, rows):
    """Prior London bar plus the newly observed opening, never today's H/L.

    A fresh opening at date t is *not* backdated to t-1. The interval starts
    with the previous opening and terminates at today's opening. The extreme
    is the max/min of actual observations, never an interpolated range.
    """
    r = rows.loc[PROXY_START.get(symbol, '2000-01-01'):].copy()
    if symbol == 'USDTWD':
        r = r.loc[(r.index < '2011') | (r.index >= '2017')]
    if symbol == 'USDBRL':
        r = r.loc[(r.index < '2005') | ((r.index >= '2007') & (r.index < '2009'))
                  | (r.index >= '2013')]
    r = r.loc[r.open.gt(0) & np.isfinite(r.open)]
    rejected = opening_check(symbol, r.open)
    r = r.loc[~rejected]
    new = r.index.to_series().diff().gt(pd.Timedelta(days=7))
    section = new.cumsum() + rejected.cumsum().reindex(r.index)
    label = ('YahooD' + section.astype(str)).replace('YahooD0', 'YahooD')
    prev = r.shift()
    # Exclude ranges crossing omitted business dates. Closes remain observed.
    idx = pd.bdate_range(START, END)
    idx = idx[~fx_closed(idx)]
    linked = pd.Series(idx.get_indexer(r.index), index=r.index).diff().eq(1)
    h = np.maximum(prev.high, r.open)
    l = np.minimum(prev.low, r.open)
    top = np.maximum(prev.open, r.open)
    bottom = np.minimum(prev.open, r.open)
    bounds = prev.open.between(prev.low, prev.high) & prev.low.gt(0) & prev.high.gt(prev.low)
    extreme = (h > top * 1.02) | (l < bottom * .98)
    valid = bounds & linked & ~extreme
    x = pd.DataFrame(dict(open=prev.open.where(linked), high=h.where(valid),
                          low=l.where(valid), close=r.open, segment=label,
                          clock='LON00_proxy', n=0, hh=np.nan, ll=np.nan,
                          complete=False, suspect=extreme, partial=~valid))
    # A repeated, wholly flat previous bar is neither fresh nor a new session.
    return x.loc[~(prev.high.eq(prev.low) & prev.open.eq(r.open))]


def cn_crosses():
    """Simultaneous independent routes for the Yahoo CNH check. No CNY."""
    direct = {}
    for pair in ['EURCNH', 'GBPCNH', 'EURUSD', 'GBPUSD']:
        with duka_guard.capture():
            records = duka_guard.chart(pair, f.chart(pair, '1HOUR', f.END * 1000, 16000))
        z = pd.DataFrame(records, columns=['stamp', *OHLC, 'volume'])
        z.index = pd.to_datetime(z.pop('stamp'), unit='ms', utc=True)
        direct[pair] = z.close.loc[z.index.tz_convert(NY).hour == 16]
    return pd.DataFrame({cc: direct[cc + 'CNH'] / direct[cc + 'USD'] for cc in ('EUR', 'GBP')})


def cn_repair(h):
    """Only the identified corrupt sessions. Replace the entire day's tape.

    The day's endpoint must agree with two independently observed cross
    instruments and no synthesized intraday extremes may enter the study.
    """
    flagged = {r['date'] for r in EVENTS if r['symbol'] == 'USDCNH'
               and r['source'] == 'Dukascopy' and r['action'] == 'reject hour'}
    if not flagged:
        return h
    y = yahoo_raw('USDCNH', True)
    crosses = cn_crosses()
    distance = (crosses.div(y.close.reindex(crosses.index), axis=0) - 1).abs() * 10000
    distance.index = days(distance.index)
    if distance.index.has_duplicates:
        raise ValueError('Duplicate NY17 verification hour')
    chosen = []
    for d in sorted(flagged):
        if (d not in distance.index or not distance.loc[d].le(10).all()
                or (days(y.index) == d).sum() < 18):
            raise ValueError(f'No independently confirmed CNH tape for {d}')
        chosen.append(pd.Timestamp(d))
        event('USDCNH', 'YahooH', d, 'direct chart level failed', 'whole-session replacement',
              eur_route_gap_bp=round(distance.at[d, 'EUR'], 4),
              gbp_route_gap_bp=round(distance.at[d, 'GBP'], 4))
    y = y.loc[days(y.index).isin(chosen)].copy()
    if not (y.low.ge(3) & y.high.le(15) & y.high.lt(y.low * 1.12)).all():
        raise ValueError('Yahoo CNH units')
    y['suspect'] = False
    return pd.concat([h.loc[~days(h.index).isin(chosen)], y]).sort_index()


def cn_before_chart(months):
    """Positive-volume monthly BID from the public binary feed.

    Feed dates use month zero = January. Skip unobserved months, never bridge
    an incomplete month. Only months listed in the pinned receipt are read.
    """
    frames = []
    for month in months:
        stamp = pd.Timestamp(month)
        with duka_guard.capture():
            h = cnh_repair._binary('USDCNH', stamp.date(), f.binary('USDCNH', stamp))
        if not h:
            raise ValueError('Empty CNH archive')
        frames.append(pd.DataFrame.from_dict(h, orient='index', columns=OHLC))
    if not frames:
        return pd.DataFrame()
    h = pd.concat(frames).sort_index()
    h['flagged'] = False
    x = ny_session('USDCNH', scrutinise('USDCNH', h), 'DukaBI5')
    return x.loc[x.index < '2014-04-22']


def yh_hours(symbol):
    h = yahoo_raw(symbol, True)
    h['suspect'] = ((h.high > h[['open', 'close']].max(axis=1) * 1.02)
                    | (h.low < h[['open', 'close']].min(axis=1) * .98))
    x = ny_session(symbol, h, 'YahooH')
    return x.loc[x.index >= YH_HOURS]


def assemble(symbol, monthly, clock_test):
    blocks = []
    direct = duka_hours(symbol)
    if symbol == 'USDCNH':
        direct = cn_repair(direct)
        prefix = cn_before_chart(monthly)
        if not prefix.empty:
            blocks.append(prefix)
    if not direct.empty:
        source = 'DukaCNH' if symbol == 'USDCNH' else 'DukaH'
        d = ny_session(symbol, direct, source)
        if symbol in f.ONSHORE:
            d = d.loc[d.index < YH_HOURS]
        for first, last, start, end in HIST.get(symbol, []):
            archive = hist_hours(symbol, first, last)
            clock_test(symbol, direct, archive, start, end)
            x = ny_session(symbol, archive, 'HistData')
            x = x.loc[(x.index >= start) & (x.index < end)]
            blocks.append(x)
            d = d.loc[(d.index < start) | (d.index >= end)]
        blocks.append(d)
    if symbol in f.ONSHORE:
        blocks.append(yh_hours(symbol))
    if not blocks:
        raise ValueError(f'No usable source for {symbol}')
    core = pd.concat(blocks).sort_index()
    if symbol != 'USDCNH' and symbol not in f.METALS:
        raw = yahoo_raw(symbol, False)
        eligible = raw.index < (YH_HOURS if symbol == 'USDBRL' else core.index[0])
        proxy = proxy_daily(symbol, raw.loc[eligible])
        # Avoid starting a separate history too short for one 21-day forecast.
        if len(proxy) >= 22:
            core = pd.concat([proxy, core]).sort_index()
    if core.index.has_duplicates or (core.index.weekday >= 5).any():
        raise ValueError(f'Bad market calendar for {symbol}')
    if core.index[-1] != END or not core.close.gt(0).all() or not np.isfinite(core.close).all():
        raise ValueError(f'Nonpositive or incomplete market close for {symbol}')
    if not terms(core.loc[core.high.notna(), OHLC]).all():
        raise ValueError(f'Bad market interval bounds for {symbol}')
    return core
