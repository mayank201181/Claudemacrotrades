"""C26 FX clocks. Run this file to build external quote tapes, --audit only after freeze.

Dukascopy BID chart/json3 via C23 source_fetch, C20 markets_data end-of-bar
timestamps, C23 corroborate_dollars triangles and main's duka_guard/FX closure
calendar. Prices are foreign currency units per USD except native, validation-
only cross rates and DXY. No forward fills.
"""
from __future__ import annotations

import argparse
from io import BytesIO
import json
from urllib.parse import quote
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import exchange_calendars as xc
import numpy as np
import pandas as pd

from public import AS_OF, NY, NY_CUT, ROOT, dukascopy, get, read, save, yahoo
from analogs.reference import H10
from hybrid import duka_guard
from hybrid.fx_sources import ECB
from technicals.feeds import fx_closed

# Load the three intermediate legs before any cross reconstruction.
DIRECT = 'EUR GBP AUD JPY CHF NZD CAD SEK NOK CNH THB SGD MXN ZAR'.split()
INVERSE = {'EUR', 'AUD', 'GBP', 'NZD'}
ASIAN = {'JPY', 'CNH', 'SGD', 'AUD', 'THB', 'DXY'}
# Where no venue-identified intraday feed is available, retain indicative
# local-hour observations separately, never as verified onshore opens. Minutes
# below are UTC, with no DST in any of these six observation zones.
# (cash holiday proxy, start minute, end minute, label, earliest session).
LOCAL = {
    'KRW': ('XKRX', 0, 540, '09–18 Seoul', '2024-07-01'),
    'TWD': ('XTAI', 60, 480, '09–16 Taipei', '2024-03-12'),
    'INR': ('XBOM', 210, 540, '09–14:30 Mumbai', '2024-03-12'),
    'IDR': ('XIDX', 60, 540, '08–16 Jakarta', '2024-03-12'),
    'MYR': ('XKLS', 0, 540, '08–17 Kuala Lumpur', '2024-03-12'),
    'PHP': ('XPHS', 60, 480, '09–16 Manila', '2024-03-12'),
}
INDICATIVE = [*LOCAL, 'BRL', 'THB']
# Independent Asian snapshots are useful when assessing Yahoo's assigned
# date, even though their cuts differ from NY. Keep each benchmark separate.
ASIA_LABEL_CHECK = {
    'KRW': ('onshore', 'BOK ECOS regular close'),
    'TWD': ('onshore', 'CBC 16 Taipei and matching TAIFEX extension'),
    'INR': ('onshore', 'RBI DBIE interbank close'),
    'MYR': ('onshore', 'BNM 17 Kuala Lumpur'),
    'IDR': ('regional', 'CBC 16 Taipei (regional)'),
    'PHP': ('regional', 'CBC 16 Taipei (regional)'),
}
CODES = [*DIRECT, *LOCAL, 'BRL']
OHLC = ['open', 'high', 'low', 'close']
HOUR = pd.Timedelta(hours=1)
FX = ROOT / 'fx'
# Isolated records before sustained hourly histories in these two feeds.
FIRST = {'CNH': '2014-04-22', 'ZAR': '2004-11-16'}
# The publicly documented formula is expressed here in USD/XXX orientation.
FORMULA = 'https://github.com/EA31337/EA31337-classes/issues/725#issuecomment-1794887155'
WEIGHTS = {'EUR': .576, 'JPY': .136, 'GBP': .119, 'CAD': .091, 'SEK': .042, 'CHF': .036}
SCALE = 50.14348112


def native(code):
    return code + 'USD' if code in INVERSE else 'USD' + code


def ticker(code):
    return (native(code) if code in INVERSE else code) + '=X'


def orient(frame, code):
    """Switch native AUDUSD etc. to units per dollar, including both bounds."""
    if code not in INVERSE:
        return frame
    return (1 / frame.rename(columns={'high': 'low', 'low': 'high'}))[OHLC]


def chart(symbol):
    """Pre-storage tests from hybrid.duka_guard. Never take a zero-volume hour."""
    rows = [row for page in dukascopy(symbol) for row in page]
    with duka_guard.capture():
        valid = duka_guard.chart(symbol, rows)
    data = pd.DataFrame(valid, columns=['stamp', *OHLC, 'volume'])
    data.index = pd.to_datetime(data.pop('stamp'), unit='ms', utc=True)
    if data.empty or data.index.has_duplicates:
        raise ValueError('Empty or duplicate Dukascopy bars for ' + symbol)
    return data[OHLC].sort_index().astype(float)


def triangulate(direct, routes):
    """Recover point marks only. A candle high/low is never a ratio of extrema.

    C23's three agreeing routes, 15bp around the median, 50bp disagreement
    before overriding a present direct mark. Compare open only with simultaneous
    opens, and close only with closes. No dependence on a later price.
    """
    if set(routes) != {'EUR', 'GBP', 'AUD'}:
        raise ValueError('Three distinct currency routes required')
    result = direct.copy()
    counts = {}
    for field in ('open', 'close'):
        panel = pd.DataFrame({s: r[field] for s, r in routes.items()}).dropna()
        middle = panel.median(axis=1)
        agree = panel.div(middle, axis=0).sub(1).abs().le(.0015).all(axis=1)
        original = result[field].reindex(panel.index)
        repair = agree & (original.isna() | (original / middle - 1).abs().gt(.005))
        idx = repair.index[repair]
        result = result.reindex(result.index.union(idx))
        result.loc[idx, field] = panel.loc[idx, 'EUR']
        result.loc[idx, ['high', 'low']] = np.nan
        counts[field] = len(idx)
    return result.sort_index(), counts


def basket(frames):
    """Six synchronized legs. No averaging across missing constituents."""
    if set(frames) != set(WEIGHTS):
        raise ValueError('Incomplete DXY basket')
    fields = {}
    for field in ('open', 'close'):
        inputs = pd.DataFrame({key: frames[key][field] for key in WEIGHTS}).dropna()
        fields[field] = SCALE * np.exp(np.log(inputs).dot(pd.Series(WEIGHTS)))
    return pd.DataFrame(fields).reindex(columns=OHLC).sort_index()


def fx_days(start, end=NY_CUT):
    idx = pd.bdate_range(start, end)
    return idx[~fx_closed(idx)]


def cut(frame, field, tz, hour, minute=0, width=60):
    """A chart stamp names the interval *start*. Use a closing print from
    the preceding finished interval or the first print in the opening interval.
    DST conversions operate on UTC instants, never on fixed offsets.
    """
    if field not in ('open', 'close'):
        raise ValueError(field)
    delta = pd.Timedelta(minutes=width if field == 'close' else 0)
    wall = (frame.index + delta).tz_convert(tz).tz_localize(None)
    take = (wall.hour == hour) & (wall.minute == minute) & (wall.second == 0)
    return pd.Series(frame[field].to_numpy()[take], index=wall[take].normalize())


def daily(frame, dates):
    """24 hourly intervals in each NY roll. No candle bounds across holes."""
    wall = frame.index.tz_convert(NY).tz_localize(None)
    sessions = (wall + pd.Timedelta(hours=7)).normalize()
    grouped = frame.groupby(sessions)
    days = grouped.agg(high=('high', 'max'), low=('low', 'min'),
                       active=('close', 'count')).reindex(dates)
    opening, closing = wall.hour == 17, wall.hour == 16
    days['open'] = pd.Series(frame.open.to_numpy()[opening], index=sessions[opening])
    days['close'] = pd.Series(frame.close.to_numpy()[closing], index=sessions[closing])
    complete = grouped[OHLC].count().eq(24).all(axis=1).reindex(dates, fill_value=False)
    days.loc[~complete, ['high', 'low']] = np.nan
    return days[[*OHLC, 'active']]


def window(frame, dates, start, end, width=60):
    """Same-UTC-day intervals. Do not move a missing open to the next hour."""
    if not 0 <= start < end < 1440 or start % width or end % width:
        raise ValueError('Wrong clock resolution')
    stamp = frame.index
    mins = stamp.hour * 60 + stamp.minute
    x = frame.loc[(mins >= start) & (mins < end)]
    groups = x.groupby(x.index.tz_localize(None).normalize())
    days = groups.agg(high=('high', 'max'), low=('low', 'min')).reindex(dates)
    days['open'] = cut(x, 'open', 'UTC', *divmod(start, 60), width)
    days['close'] = cut(x, 'close', 'UTC', *divmod(end, 60), width)
    complete = groups[OHLC].count().eq((end - start) // width).all(axis=1)
    days.loc[~complete.reindex(dates, fill_value=False), ['high', 'low']] = np.nan
    return days[OHLC]


def west(frame, dates):
    # Consumers must choose only marks after the source has finished. The
    # London open can precede the Asian close, especially in summer.
    return pd.DataFrame({
        'open': cut(frame, 'open', 'Europe/London', 8),
        'late': cut(frame, 'open', 'Europe/London', 10),
        'later': cut(frame, 'open', 'Europe/London', 11),
        'eight': cut(frame, 'open', NY, 8),
        'nine': cut(frame, 'open', NY, 9),
        'ny': cut(frame, 'open', NY, 10),
        'close': cut(frame, 'close', NY, 17),
        'sgt': cut(frame, 'close', 'Asia/Singapore', 17),
    }).reindex(dates)


def checked_yahoo(code, doc, unit):
    meta = doc['meta']
    pair = native(code)
    name = pair[:3] + '/' + pair[3:]
    if (meta['instrumentType'] != 'CURRENCY' or meta.get('dataGranularity') != unit
            or name not in (meta.get('shortName'), meta.get('longName'))
            or meta.get('currency') not in ('', None, pair[3:])):
        raise ValueError('Yahoo instrument or interval mismatch: ' + code)
    index = pd.to_datetime(doc['timestamp'], unit='s', utc=True)
    bars = pd.DataFrame(doc['indicators']['quote'][0], index=index)[OHLC].astype(float)
    if bars.index.has_duplicates or not bars.index.is_monotonic_increasing:
        raise ValueError('Ambiguous Yahoo chart')
    return orient(bars, code)


def indicative(code, half=False):
    if half:
        url = ('https://query1.finance.yahoo.com/v8/finance/chart/' + quote(ticker(code), safe='')
               + '?interval=30m&range=60d')
        doc = json.loads(get(url))['chart']['result'][0]
    else:
        doc = yahoo(ticker(code), hourly=True)
    bars = checked_yahoo(code, doc, '30m' if half else '1h')
    # Vendor FX volume is absent. C23 drops frozen quotes and malformed bars.
    good = ((bars.index == bars.index.floor('30min' if half else 'h'))
            & bars.low.gt(0) & bars.high.gt(bars.low)
            & bars.close.between(bars.low, bars.high) & bars.open.between(bars.low, bars.high))
    return bars.loc[good].loc[:AS_OF]


def local(code, hours):
    exchange, left, right, label, first = LOCAL[code]
    cal = xc.get_calendar(exchange, start='2024-01-01', end='2026-12-31')
    dates = cal.sessions_in_range(first, AS_OF)
    dates = dates[dates.weekday < 5]
    if code == 'INR':
        # An hourly 03:00 UTC candle straddles 09:00 IST. It cannot price the
        # open. Keep prior 14:30 IST closes for the pre-open rolling history.
        frame = window(indicative(code, half=True), dates, left, right, 30)
        frame['close'] = frame.close.combine_first(cut(hours, 'close', 'UTC', 9))
    else:
        frame = window(hours, dates, left, right)
        if code == 'KRW':
            # On special late-opening exchange days the ordinary 09:00
            # local-hour proxy may precede the cash market. Keep only its close.
            late = cal.schedule.open.reindex(dates).dt.hour.ne(0)
            frame.loc[late, ['open', 'high', 'low']] = np.nan
    return save(code, frame, 'Yahoo ' + ticker(code) + (' 30m/1h' if code == 'INR' else ' 1h'),
                label + ', ' + exchange + ' sessions',
                'Local-hour sensitivity only. Venue and onshore status unverified. '
                'High and low require every interval active. Missing opens stay blank.', 'local')


def vendor_reference(code):
    """Unshifted London-date labels, inventory only. No implied FX cut."""
    doc = yahoo(ticker(code))
    zone = doc['meta']['exchangeTimezoneName']
    raw = checked_yahoo(code, doc, '1d')
    raw.index = raw.index.tz_convert(zone).tz_localize(None).normalize()
    raw = raw.loc[~raw.index.duplicated(keep=False) & (raw.index.weekday < 5)]
    raw = raw.loc[raw.close.gt(0)].sort_index().loc[:NY_CUT]
    good = (raw.low.gt(0) & raw.high.gt(raw.low) & raw.open.between(raw.low, raw.high)
            & raw.close.between(raw.low, raw.high))
    raw.loc[~good, ['open', 'high', 'low']] = np.nan
    return save(code, raw, 'Yahoo ' + ticker(code) + ' 1d', zone + ' label, cut unknown',
                'Unshifted vendor archive only. Invalid or flat ranges blank. Excluded from '
                'NY counts, Asian opens, returns, regressions and payoffs.', 'reference')


def fixes():
    """C23 H.10 and same-publication ECB crosses. For validation and inventory
    only, never a 17:00 New York mark, a local open, or a primary input.
    """
    result = {}
    with ZipFile(BytesIO(get(H10, timeout=90))) as archive, archive.open('H10_data.xml') as body:
        for _, node in ET.iterparse(body):
            if not node.tag.endswith('}Series'):
                continue
            name = node.get('SERIES_NAME', '')
            if name.startswith(('RXI_N.B.', 'RXI$US_N.B.')):
                ccy = node.get('CURRENCY')
                cells = {o.get('TIME_PERIOD'): float(o.get('OBS_VALUE')) for o in node
                         if o.tag.endswith('}Obs') and o.get('OBS_STATUS') == 'A'}
                series = pd.Series(cells, dtype=float).rename(index=pd.Timestamp).sort_index()
                result[ccy] = (1 / series if name.startswith('RXI$US') else series)
            node.clear()
    url = ECB + '?startPeriod=2000-01-01&endPeriod=' + NY_CUT + '&format=csvdata'
    raw = pd.read_csv(BytesIO(get(url, timeout=90)), parse_dates=['TIME_PERIOD'],
                      usecols=['KEY', 'TIME_PERIOD', 'CURRENCY', 'OBS_VALUE'])
    if not raw.KEY.eq('EXR.D.' + raw.CURRENCY + '.EUR.SP00.A').all():
        raise ValueError('ECB units or frequency mismatch')
    fix = raw.pivot(index='TIME_PERIOD', columns='CURRENCY', values='OBS_VALUE')
    for code in ('IDR', 'PHP'):
        result[code] = (fix[code] / fix.USD).dropna().sort_index()
    return {k: v.loc['2000-01-01':NY_CUT] for k, v in result.items()}


def store(code, frame, source, note):
    dates = fx_days(frame.index.min().date())
    if code != 'THB':
        yield save(code, daily(frame, dates), source, '17 New York',
                   note + ' NY range requires 24 complete hours.')
    if code in ASIAN:
        yield save(code, window(frame, dates, 0, 540), source, '08–17 Singapore',
                   note + ' Missing 08 opens stay blank. Range requires all nine hours.', 'asia')
    if code in ('AUD', 'DXY'):
        yield save(code, west(frame, dates), source,
                   '08/10/11 London, 08/09/10/17 New York, 17 Singapore', note, 'west')


def store_cross(symbol, frame):
    """Archive direct cross candles before using point marks in a triangle."""
    data = frame.loc['2000-01-01':AS_OF]
    days = fx_days(data.index.min().date())
    note = (f'{symbol[3:]} units per {symbol[:3]}. Direct validation leg only. '
            'No USD triangulation in these prices. NY range requires 24 complete hours.')
    return save(symbol, daily(data, days), 'Dukascopy BID 1h ' + symbol,
                '17 New York', note, 'crosscheck')


def prepare():
    """Acquisition and normalization, without any return or outcome calculation."""
    FX.mkdir(parents=True, exist_ok=True)
    legs = {}
    records = []
    for code in DIRECT:
        symbol = native(code)
        frame = orient(chart(symbol), code)
        note = 'USD/' + code + (' inverted from native.' if code in INVERSE else '.')
        if code in ('JPY', 'CNH', 'NZD'):
            routes = {}
            for s in ('EUR', 'GBP', 'AUD'):
                cross = chart(s + code)
                records.append(store_cross(s + code, cross))
                routes[s] = cross[['open', 'close']] * legs[s][['open', 'close']]
            frame, repairs = triangulate(frame, routes)
            note += (f" Three-route confirmation on {repairs['open']} hourly opens and "
                     f"{repairs['close']} closes. No synthetic extremes.")
        frame = frame.loc[FIRST.get(code, '2000-01-01'):AS_OF]
        legs[code] = frame
        records.extend(store(code, frame, 'Dukascopy BID 1h ' + symbol, note))
    records.extend(store('DXY', basket({k: legs[k] for k in WEIGHTS}),
                         'Dukascopy BID 1h six-leg DXY',
                         'Synchronous spot replication, no official index high/low. ' + FORMULA))
    refs = fixes()
    for code in INDICATIVE:
        hours = indicative(code)
        records.append(vendor_reference(code))
        dates = fx_days('2024-03-12')
        records.append(save(code, daily(hours, dates), 'Yahoo ' + ticker(code) + ' 1h',
                            '17 New York', 'Indicative, venue unknown. No stale carry. '
                            'NY close needs active final hour. Range needs all 24.'))
        if code in LOCAL:
            records.append(local(code, hours))
        ecb = code in ('IDR', 'PHP')
        records.append(save(code, refs[code].to_frame('close'),
                            'ECB EXR cross' if ecb else 'Federal Reserve H.10',
                            'ECB reference fixing' if ecb else '12 New York',
                            'Reference only, no event tests.', 'fix'))
    for r in records:
        print(r['market'], r['kind'], r['first'], r['last'], r['rows'], r['opens'],
              r['closes'], r['ohlc'], flush=True)


def label_test(left, right, start, end):
    """Compare only identical complete support across three candidate labels.
    Every difference spans adjacent weekdays. No shifting across the split.
    """
    days = pd.bdate_range(start, end)
    a = np.log(left.reindex(days)).diff()
    b = np.log(right.reindex(days)).diff()
    common = pd.DataFrame({'vendor': a, **{k: b.shift(-k) for k in (-1, 0, 1)}}).dropna()
    n = len(common)
    row = {'n': n, 'first': str(common.index[0].date()) if n else '',
           'last': str(common.index[-1].date()) if n else ''}
    for k, name in ((-1, 'previous'), (0, 'same'), (1, 'next')):
        y, ref = common['vendor'], common[k]
        row['corr_' + name] = y.corr(ref) if n >= 3 and y.std() > 0 and ref.std() > 0 else np.nan
        row['median_abs_bp_' + name] = (y - ref).abs().median() * 10000 if n else np.nan
    return row


def audit():
    """Descriptive clock diagnostic only. The Yahoo daily FX series never
    enter the study, with or without a label shift.
    """
    refs = fixes()
    rows = []
    for code in [*CODES, 'DXY']:
        name = 'DX-Y.NYB' if code == 'DXY' else ticker(code)
        doc = yahoo(name)
        meta = doc['meta']
        if code == 'DXY':
            if meta['instrumentType'] != 'INDEX' or meta['dataGranularity'] != '1d':
                raise ValueError('Index mismatch')
            raw = pd.Series(doc['indicators']['quote'][0]['close'],
                            index=pd.to_datetime(doc['timestamp'], unit='s', utc=True))
        else:
            raw = checked_yahoo(code, doc, '1d').close
        raw.index = raw.index.tz_convert(meta['exchangeTimezoneName']).tz_localize(None).normalize()
        raw = raw.loc[~raw.index.duplicated(keep=False) & raw.gt(0)].sort_index()
        base = {}
        if code not in INDICATIVE:
            base['Dukascopy NY17' if code != 'DXY' else '6-leg DXY NY17'] = read(code).close
        if code in refs:
            base['ECB EXR cross' if code in ('IDR', 'PHP') else 'Fed H.10 noon NY'] = refs[code]
        if code in ASIA_LABEL_CHECK:
            kind, title = ASIA_LABEL_CHECK[code]
            base[title] = read(code, kind).close
        for refname, ref in base.items():
            for start, end in (('2000-01-01', '2018-12-31'), ('2019-01-01', NY_CUT)):
                check = label_test(raw, ref, start, end)
                rows.append(dict(market=code, yahoo=name, zone=meta['exchangeTimezoneName'],
                                 benchmark=refname, period=start[:4] + '-' + end[:4], **check))
    pd.DataFrame(rows).to_csv(FX / 'fx_shift.csv', index=False, float_format='%.6g')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', action='store_true', help='Only after the design freeze')
    if parser.parse_args().audit:
        audit()
    else:
        prepare()
