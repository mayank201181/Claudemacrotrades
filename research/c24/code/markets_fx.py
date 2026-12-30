"""Build real NY sessions from opening stamps. Fixings have their own clocks."""
from __future__ import annotations

from functools import lru_cache
from io import BytesIO
import re
import struct

import numpy as np
import pandas as pd

from markets_io import (BERLIN, END, NY, PRICES, START, c18, c23, check, fetch,
                        finish, github, session_frame, stamp, write)
from hybrid import duka_guard
from technicals.feeds import fx_closed

FX = dict(zip(
    'EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK USDCNH USDKRW USDINR USDIDR '
    'USDTHB USDSGD USDTWD USDMYR USDPHP USDBRL USDMXN USDZAR'.split(),
    'EU JP GB CH AU NZ CA SE NO CN KR IN ID TH SG TW MY PH BR MX ZA'.split(), strict=True))
PROXY = {'USDINR', 'USDIDR', 'USDMYR', 'USDPHP'}
OTHER = {'USDKRW', 'USDTWD', 'USDBRL'}
EARLY = {'EURUSD', 'USDJPY', 'GBPUSD', 'USDCHF', 'AUDUSD', 'NZDUSD', 'USDCAD', 'USDSEK', 'USDNOK'}
EXTRA = {'USDMXN': 'bd8f7e3ddfd35a6db5bb918e64cf37663c28d53c',
         'USDZAR': '03b2ab93582b9fd395e7335fe1068962b21bf928'}
YH_START = pd.Timestamp('2024-03-12')
CLOCK, AUX, ASOF = [], [], []


def ny(x, source):
    y = session_frame(x)
    return stamp(y.loc[~fx_closed(y.index)], source, NY, '17:00', ny=True)


def session_dates(starts):
    """OANDA D records start at the prior day's 17:00, including DST."""
    local = starts.tz_convert(NY).tz_localize(None)
    if not (local == local.normalize() + pd.Timedelta(hours=17)).all():
        raise ValueError('Unexpected OANDA bar start')
    return local.normalize() + pd.Timedelta(days=1)


def oanda(pair):
    """C18 broker loader. Keep open as well and remove non-trading days."""
    chunks = []
    for decade in range(2010 if pair == 'USDCNH' else 2000, 2030, 10):
        name = f'OANDA_{pair}_{pair}_D_{decade}-01-01_to_{decade+9}-12-31.parquet'
        if pair in EXTRA:
            url = f'https://raw.githubusercontent.com/bunqii/OANDA_{pair}_{pair}/{EXTRA[pair]}/D/{name}'
            raw = github(url)
        else:
            raw = c18(name)
        chunks.append(pd.read_parquet(BytesIO(raw), columns=['time', *PRICES, 'volume']))
    x = pd.concat(chunks, ignore_index=True)
    x.index = session_dates(pd.DatetimeIndex(pd.to_datetime(x.time, unit='s', utc=True)))
    ok = (x.volume > 0) & (x.low > 0) & (x.high.ge(x.low)) & x.close.between(x.low, x.high)
    return ny(x.loc[ok, PRICES].loc[:'2026-11-30'], 'OANDA NY17')


def minute_sessions(times, values):
    """C18/early_fx minute convention. A lone rolled daily record is ineligible."""
    bars = pd.DataFrame(values, columns=PRICES, index=times).sort_index()
    if bars.index.has_duplicates:
        raise ValueError('Duplicate minutes in FX archive')
    bars['last'] = bars.index
    groups = bars.groupby((bars.index + pd.Timedelta(hours=7)).normalize())
    days = groups.agg(open=('open', 'first'), high=('high', 'max'), low=('low', 'min'),
                      close=('close', 'last'), last=('last', 'max'), n=('close', 'size'))
    ok = days['last'].dt.hour.eq(16) & days['last'].dt.normalize().eq(days.index) & days.n.gt(1)
    return days.loc[ok, PRICES]


def early(pair):
    """Numeric MT5 minute records or the QHS4 minute blocks from C18.

    MT5 wall time is NY + 7h, already adjusted for DST. QHS4 stamps are UTC.
    Do not use isolated daily proxy blocks with no verifiable terminal hour.
    """
    if pair in {'EURUSD', 'USDJPY'}:
        bars = []
        for year in range(2000, 2006):
            raw = c18(f'{pair}_PS_M1_{year}.csv.gz')
            x = pd.read_csv(BytesIO(raw), compression='gzip', usecols=['ts', *PRICES, 'tick_volume'])
            if not x.tick_volume.gt(0).all():
                raise ValueError('MT5 contains inactive rows')
            times = pd.DatetimeIndex(pd.to_datetime(x.ts, unit='s')) - pd.Timedelta(hours=7)
            bars.append(minute_sessions(times, x[PRICES].to_numpy()))
        return ny(pd.concat(bars), 'MT5 NY17')
    import zstandard as zstd
    raw = c18(f'qhs_{pair}.qhs4')
    header = c18('qhs_xquotes_dictionary_candles.hpp').decode()
    dictionary = bytes(int(c, 16) for c in re.findall(r'0x([0-9A-Fa-f]{2})', header))
    offset, = struct.unpack_from('<I', raw)
    count, = struct.unpack_from('<I', raw, offset)
    if len(dictionary) != 102400 or offset + 8 + count*10 != len(raw):
        raise ValueError('QHS4 format')
    decompressor = zstd.ZstdDecompressor(dict_data=zstd.ZstdCompressionDict(dictionary))
    one_day = pd.Timedelta(days=1).value
    times, values = [], []
    for day, size, pos in struct.iter_unpack('<HII', raw[offset+4:-4]):
        if not START.value // one_day - 1 <= day < pd.Timestamp('2005-02-01').value // one_day:
            continue
        if not (4 <= pos < pos+size <= offset):
            raise ValueError('QHS4 block bounds')
        block = decompressor.decompress(raw[pos:pos+size], max_output_size=1440*16)
        data = np.frombuffer(block, dtype='<u4').reshape(1440, 4)
        slots = np.flatnonzero(data[:, 3] > 0)
        if len(slots) > 1:
            times.append(day * 1440 + slots)
            values.append(data[slots])
    if not times:
        return pd.DataFrame()
    t = pd.to_datetime(np.concatenate(times), unit='m', utc=True).tz_convert(NY).tz_localize(None)
    return ny(minute_sessions(t, np.concatenate(values)/1e5), 'MT4 NY17')


def hourly_candle(hours, symbol, source):
    """Reuse C23's terminal-hour, full-candle and isolated-wick checks."""
    hours = hours.sort_index()
    hours = hours.loc[~hours.index.duplicated(keep='last')]
    days = c23.session_bars(hours, symbol)
    if days.empty:
        raise ValueError('No complete trading close for ' + symbol)
    session = (hours.index.tz_convert(NY).tz_localize(None) + pd.Timedelta(hours=7)).normalize()
    days['open'] = hours.open.groupby(session).first().reindex(days.index).where(days.high.notna())
    return ny(days[PRICES], source)


def duka(pair):
    rows = [r for page in fetch.dukascopy(pair) for r in page]
    with duka_guard.capture():
        active = duka_guard.chart(pair, rows)
    data = pd.DataFrame(active, columns=['time', *PRICES, 'volume'])
    data.index = pd.to_datetime(data.pop('time'), unit='ms', utc=True)
    return hourly_candle(data, pair, 'Dukascopy BID NY17')


@lru_cache(maxsize=None)
def yahoo_rows(pair):
    y = fetch.yahoo(pair + '=X', True)
    if y['meta']['instrumentType'] != 'CURRENCY' or y['meta']['dataGranularity'] not in ('1h', '60m'):
        raise ValueError('Wrong FX interval')
    hours = pd.DataFrame(y['indicators']['quote'][0], index=pd.to_datetime(y['timestamp'], unit='s', utc=True))
    ok = ((hours.index == hours.index.floor('h')) & hours.low.gt(0) & hours.high.gt(hours.low)
          & hours.close.between(hours.low, hours.high) & hours.open.between(hours.low, hours.high))
    hours = hours.loc[ok].sort_index()
    return hours.loc[~hours.index.duplicated(keep='last')]


@lru_cache(maxsize=None)
def yahoo_hourly(pair):
    return hourly_candle(yahoo_rows(pair), pair, 'Yahoo hourly NY17').loc[YH_START:]


def asof_ny(hours):
    """Last active direct print in this NY session, no older than 16
    completed hours. Age is measured from the hourly interval's end.
    No forward-filling, including within the OHLC range.
    """
    local = hours.index.tz_convert(NY).tz_localize(None)
    labels = (local+pd.Timedelta(hours=7)).normalize()
    x = pd.DataFrame({'close': hours.close.to_numpy(), 'age_hours': (16-local.hour) % 24}, index=labels)
    x = x.loc[~x.index.duplicated(keep='last')].sort_index().loc[YH_START:END]
    keep = x.age_hours.le(16) & ~fx_closed(x.index)
    return session_frame(x.loc[keep])


def last_print(pair, ref):
    x = asof_ny(yahoo_rows(pair))
    direct = yahoo_hourly(pair)
    if not direct.index.isin(x.index).all() or not np.allclose(
            x.loc[direct.index, 'close'], direct.close, equal_nan=False):
        raise ValueError('Mismatch between terminal and last print')
    x.loc[direct.index, PRICES[:-1]] = direct[PRICES[:-1]]
    check(pair, 'Yahoo last active by NY17', ref.source.iat[0], x.close, ref.close,
          min_n=500, limit=100)
    # Keep the full partial-day segment out of the strict NY sensitivity.
    # A separate direct-plus-crosses tape can identify exact hours.
    x = stamp(x, 'Yahoo last active by NY17', NY, '17:00')
    a = x.age_hours
    ASOF.append(dict(market=pair, first=x.index[0].date(), last=x.index[-1].date(), n=len(x),
                     terminal=int(a.eq(0).sum()), n_full_candles=x.high.count(),
                     median_age_h=a.median(), p95_age_h=a.quantile(.95), max_age_h=a.max(),
                     last_age_h=a.iat[-1], before_0830_ny=a.ge(9).sum(), by_1400_ny=a.ge(3).sum()))
    return x


def triangulate(pair):
    """Use agreement as a plausibility screen, never as independent evidence."""
    cc = pair[3:]
    def close(s):
        return yahoo_hourly(s).close
    direct = yahoo_hourly(pair).copy()
    paths = {a: close(a+cc)/close(a+'USD') for a in ('EUR', 'GBP', 'AUD')}
    paths.update(JPY=close('USDJPY')/close(cc+'JPY'), SGD=close('USDSGD')*close('SGD'+cc))
    dates = pd.bdate_range(YH_START, END)
    dates = dates[~fx_closed(dates)]
    estimates = pd.DataFrame(paths, index=dates)
    median = estimates.median(axis=1)
    deviation = estimates.div(median, axis=0).sub(1).abs()
    agree = deviation.le(.0015).sum(axis=1).ge(3)
    fill = agree & ~dates.isin(direct.index)
    nearest = deviation.loc[fill].idxmin(axis=1)
    added = pd.Series({d: estimates.at[d, route] for d, route in nearest.items()}, dtype=float)
    check(pair, 'Yahoo 17 direct', 'Yahoo simultaneous crosses', direct.close, median, min_n=2)
    out = direct.reindex(direct.index.union(added.index)).sort_index()
    out.loc[added.index, 'close'] = added
    out = ny(out[PRICES], 'Yahoo NY17 direct or crosses')
    pos = pd.Series(dates.get_indexer(out.index), index=out.index)
    gap = pos.diff().gt(1)
    AUX.append(dict(market=pair, n_scheduled=len(dates), n_direct=len(direct), n_added=len(added),
                    n_total=len(out), longest_run=int(gap.groupby(gap.cumsum()).size().max()),
                    first=out.index.min().date(), last=out.index.max().date(),
                    use='main recent' if pair == 'USDBRL' else 'sensitivity only'))
    if pair != 'USDBRL':
        out['break'] = gap
    return out


def fixing(pair):
    if pair == 'USDTWD':
        noon = c23.h10()['TWD']
        return stamp(session_frame(noon.to_frame('close')), 'Fed H.10 noon', NY, '12:00', 10, '17:00')
    x = (c23.ecb(pair[3:])[0]/c23.ecb('USD')[0]).dropna()
    if pair == 'USDBRL':
        # C23 flagged this quote for a >15% gap to H.10.
        x = x.drop(index=pd.Timestamp('2000-02-11'), errors='ignore')
    if pair == 'USDMYR':
        # Exclude the pegged segment. H.10 exposes long identical runs that
        # rounded ECB cross-rates can obscure.
        x, _ = c23.stable_history(x.to_frame('close'), pair, c23.h10())
    else:
        x = x.to_frame('close')
    return stamp(session_frame(x), 'ECB common reference', BERLIN, '14:10', 0, '16:15')


def clock_audit(pair, independent):
    """Yahoo daily labelled date versus preceding, same and next benchmark date.

    Error in level bp on a common set of dates. No level or return is exported.
    """
    if pair == 'USDCNH':
        CLOCK.append(dict(market=pair, benchmark='Unavailable Yahoo daily history', n=0))
        return
    y = fetch.yahoo(pair + '=X')
    if y['meta']['instrumentType'] != 'CURRENCY' or y['meta']['dataGranularity'] != '1d':
        raise ValueError('Expected daily FX bars')
    labels = pd.to_datetime(y['timestamp'], unit='s', utc=True)
    labels = labels.tz_convert(y['meta']['exchangeTimezoneName']).tz_localize(None).normalize()
    vendor = pd.Series(y['indicators']['quote'][0]['close'], index=labels)
    vendor = vendor.loc[~vendor.index.duplicated(keep='last')].dropna().loc[START:END]
    for name, x in independent.groupby('source', sort=False):
        p = x.close.sort_index()
        comp = pd.concat({'daily': vendor, 'previous': p.shift(), 'same': p, 'next': p.shift(-1)},
                         axis=1, join='inner').dropna()
        # A preceding or following observation across an archive outage
        # cannot diagnose a one-session timestamp shift.
        span = p.index.to_series().diff().dt.days
        continuous = span.le(7) & span.shift(-1).le(7)
        comp = comp.loc[continuous.reindex(comp.index)]
        if len(comp) < 30:
            continue
        errors = comp.iloc[:, 1:].rdiv(comp.daily, axis=0).sub(1).abs().mul(1e4).median()
        CLOCK.append(dict(market=pair, benchmark=name, n=len(comp), first=comp.index.min().date(),
                          last=comp.index.max().date(), previous_bp=errors.previous, same_bp=errors.same,
                          next_bp=errors.next, closest=errors.idxmin()))


def combine(pair, frames, *, verify=True):
    """Prefer the last listed provider from its first clean observation."""
    out = frames[0]
    for right in frames[1:]:
        if verify:
            check(pair, right.source.iloc[0], out.source.iat[-1], right.close, out.close, min_n=20, limit=80)
        out = pd.concat([out.loc[out.index < right.index.min()], right]).sort_index()
    return out


def dealer_panel():
    """Use C23's same-hour parity guard, then discard all auxiliary pairs."""
    symbols = (set(FX)-PROXY-OTHER-{'USDTHB'}) | set(
        'EURJPY GBPJPY EURGBP EURCHF AUDJPY EURAUD AUDCHF AUDNZD AUDCAD EURCAD GBPCHF '
        'EURCNH GBPCNH AUDCNH CNHJPY SGDCNH SGDJPY EURSGD GBPUSD EURSEK EURNOK '
        'EURMXN EURZAR CADJPY NZDJPY EURNZD'.split())
    data = {key: duka(key) for key in sorted(symbols)}
    repairs = c23.corroborate_dollars(data)
    for pair, dates in repairs.items():
        data[pair].loc[dates, 'open'] = np.nan
    dealers = {pair: ny(data[pair][PRICES], 'Dukascopy BID NY17') for pair in symbols if pair in FX}
    return dealers, repairs


def direct_series(pair, broker, direct):
    """Use a single source per period and never splice through an outage."""
    check(pair, direct.source.iat[0], 'OANDA NY17', direct.close, broker.close, min_n=100, limit=80)
    # Keep the continuous broker backup through years with a dealer outage
    # of at least one week. Do not mix isolated repaired dates into that year.
    starts = direct.index[direct.index.to_series().diff().dt.days.ge(7)]
    if len(starts):
        direct = direct.loc[str(starts[-1].year + 1):]
    frames = [broker, direct]
    if pair in EARLY:
        early_ny = early(pair)
        if len(early_ny) and early_ny.index[0] < min(broker.index[0], direct.index[0]):
            # Prefer active minute records to the broker's early flat candles.
            boundary = min(direct.index[0], pd.Timestamp('2005-01-03'))
            if (early_ny.index[-1] >= boundary and early_ny.index[0] < boundary
                    and early_ny.index.to_series().diff().dt.days.max() <= 20):
                if boundary == direct.index[0]:
                    frames = [early_ny, direct]
                else:
                    check(pair, early_ny.source.iat[0], 'OANDA NY17', early_ny.close, broker.close,
                          min_n=20, limit=80)
                    frames = [early_ny, broker.loc[boundary:], direct]
            else:
                frames.insert(0, early_ny)
    return combine(pair, frames)


def fx():
    dealers, repairs = dealer_panel()
    summaries, scope = [], []
    for pair, country in FX.items():
        if pair in PROXY:
            comparator = fixing(pair)
            latest = last_print(pair, comparator)
            out = combine(pair, [comparator, latest], verify=False)
            digest = finish(pair, 'FX', country, triangulate(pair), 'Partial NY sessions', alt=True)
            AUX[-1]['tape_sha256'] = digest
        elif pair in OTHER:
            ref = fixing(pair)
            latest = triangulate(pair) if pair == 'USDBRL' else yahoo_hourly(pair)
            check(pair, 'Yahoo NY17', ref.source.iat[0], latest.close, ref.close, min_n=100, limit=100)
            if pair == 'USDBRL':
                old = duka(pair)
                check(pair, old.source.iat[0], 'ECB', old.close, ref.close, min_n=100, limit=100)
                ref = pd.concat([ref.loc[ref.index < old.index[0]], old, ref.loc[ref.index > old.index[-1]]])
            out = combine(pair, [ref, latest], verify=False)
            comparator = ref
        else:
            broker = oanda(pair)
            direct = yahoo_hourly(pair) if pair == 'USDTHB' else dealers[pair]
            out = direct_series(pair, broker, direct)
            comparator = broker if pair == 'USDTHB' else pd.concat([broker, direct])
        if pair in repairs:
            dates = out.index[out.source.eq('Dukascopy BID NY17')].intersection(repairs[pair])
            summaries.extend(dict(market=pair, date=day.date()) for day in dates)
        clock_audit(pair, comparator)
        primary = out.zone.eq(NY) & out.cut.eq('17:00')
        first, last = out.index[primary][[0, -1]]
        scope.append(dict(market=pair, primary_first=first.date(), primary_last=last.date(),
                          n_primary=primary.sum(), n_strict_ny=out.fx_ny.sum(),
                          n_asof=out.loc[primary, 'fx_ny'].eq(0).sum(),
                          n_auxiliary_fix=(~primary).sum(), n_total=len(out)))
        sources = ' / '.join(out.source.drop_duplicates())
        finish(pair, 'FX', country, out, sources)
    write('fx_parity', pd.DataFrame(summaries, columns=['market', 'date']))
    write('fx_scope', pd.DataFrame(scope))
    write('fx_clock', pd.DataFrame(CLOCK))
    write('fx_asof', pd.DataFrame(ASOF))
    write('fx_ny_coverage', pd.DataFrame(AUX))
