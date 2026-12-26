"""C26 dated government yields, fixed-income volatility and separate proxies.

Run with --cache for acquisition only, then with no flags after freezing.
Public data only. Levels and the audit inputs stay outside Git. Sources and
clock conventions build on C13 technical_prices, C23 source_segments and
sources, C19 markets_data and C20 markets_data. See frozen.md for gates.
"""
from __future__ import annotations

import argparse
from datetime import date
from hashlib import sha256
from io import BytesIO
import json

import exchange_calendars as xc
import numpy as np
import pandas as pd

from public import AS_OF, NY, NY_CUT, ROOT, dukascopy, get, read, save, yahoo
from analogs import rates as curves
from fx import cut

OUT = ROOT / 'rates'
OHLC = ['open', 'high', 'low', 'close']
TICKERS = {5: '^FVX', 10: '^TNX', 30: '^TYX'}
LONDON, TOKYO, BERLIN = 'Europe/London', 'Asia/Tokyo', 'Europe/Berlin'
GIT = 'https://raw.githubusercontent.com/'
CARVER = GIT + 'pst-group/pysystemtrade/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/'
TV = GIT + 'Seggov/seasonal-market-dashboard/58b54c115ee12efc48376831b5def3e272057baf/data/'
TVC = (GIT + 'ckamonkoson-cloud/Global_Market_Technical_Dashboard/'
       'acaba967dbdea6ee0a849a3cd9d739871b70c8bf/site/data/assets/')
BUBA = GIT + 'Botapi33/bondstats-global-yield-curve-database/d82d7355deb934ad7d852e1152b67fa180380913/'
BBSSY = ('https://api.github.com/repos/poctave/gas-bund-curve/contents/data/raw/'
         'bbk_bund_{}y_BBSSY.D.REN.EUR.A{}.A.csv?ref=51f2fe11001e19edb531f1ccfdde3f0b813bc9d6')
TU = ('https://api.github.com/repos/nl2992/MATH5360_Final_Project/contents/data/'
      'TU-5minHLV.csv?ref=51afcb113e2139577df1b1408463231b2e1e0eaf')
ZT = ('https://query1.finance.yahoo.com/v8/finance/chart/'
      'ZT%3DF?period1=1735689600&period2=1798243200&interval=1h')
BIS = 'https://www.bis.org/publications/'
FILES = {
    'de': (BUBA + 'data/markets/de.json', '71346c4d02c93bfbe7a1c486ee8d852dd7da7f3b2f7586c84b81188872db78cf'),
    'de_code': (BUBA + 'scripts/update-yield-curves.mjs', '5e6031c7ea47f1609a8bad65272306543b186b194d0874523077058804ff1e81'),
    'bb2': (BBSSY.format(2, '610.000000WT0202'), '3e476aef8605ee8d55120f273f511fdb602b7fc35245a1c4a6d525095cd8a6f5'),
    'bb10': (BBSSY.format(10, '630.000000WT1010'), '3cba29bf5e958ebad2d86a7007f6b2ea41c73f9d0964f02d558be21ab4f720f1'),
    'US10Y': (TV + 'US10Y_1h.csv', 'a9e9c072451a12306d2b239e1634aa445132884fc891fb730abd0b7fda35fd1f'),
    'tv_notes': (TV + 'FUENTES_DATOS.txt', '2f5d2e2f9bc6553d508b7f75e260b79206c361c94a9bae29e75b859275a9e55d'),
    'TVC2': (TVC + 'US02Y.json', 'e433b61b3b626595efef5a2bfd39c7973bc10c6631143eeceda628b4d263eb53'),
    'TVC10': (TVC + 'US10Y.json', '7a4071c36521ec573bd8d2b92c7c3cb4fa425ee26841c189c18bfd7f8441fd6a'),
    'bis22': (BIS + 'statistics-r-qt2212a-stats_0.xlsx', 'd9297858dea612567676f10627b2bf995e32d46fb05be8c88ee777464804d2ad'),
    'bis26': (BIS + 'statistics-qt2603a-data_1.xlsx', '0865f73eae1da6debb19736a0d8cd84e5ddbf06cc0edb1de1e4658273a170ee5'),
    'JGB': (CARVER + 'data/futures/multiple_prices_csv/JGB.csv', '2f12c32c5430ea740b56ab8379a57682626c3fb2f1a5ed05337d584a9548e9da'),
    'instruments': (CARVER + 'data/futures/csvconfig/instrumentconfig.csv', '33d4cecb6eacebf8400e23727036b28cfead50b7c74030f28487e0c119a5776b'),
    'ib_clock': (CARVER + 'sysbrokers/IB/client/ib_price_client.py', '402e20a126ff1929ad0821fd33e3d93f7065e760d69f457376f343a315ee123b'),
    'TU': (TU, '78c7ac1eafe94de6d14993a412488e2803f8a7e7289ffff22f80441da6076a7c'),
}


def archive(key):
    url, digest = FILES[key]
    headers = {'Accept': 'application/vnd.github.raw+json'} if 'api.github.com' in url else None
    raw = get(url, headers=headers, timeout=120)
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Changed static archive ' + key)
    return raw


def warm():
    """Cache only. No comparisons, calendar cuts, moves, betas or outcomes."""
    for key in FILES:
        archive(key)
    for url in (curves.FED, curves.MOF + 'historical/jgbcme_all.csv', curves.MOF + 'jgbcme.csv',
                curves.AU_ARCHIVE, curves.RBA + 'f2-data.csv', *curves.BOE_FILES, ZT):
        get(url, timeout=120)
    for period in ('1990-2023', 2024, 2025, 2026):
        get(curves.TREASURY + f'par-yield-curve-rates-{period}.csv')
    for ticker in (*TICKERS.values(), '^MOVE'):
        yahoo(ticker)
    for _ in dukascopy('BUND.TR/EUR'):
        pass


def chart(doc, ticker, interval='1d'):
    meta = doc['meta']
    kind = 'FUTURE' if ticker.endswith('=F') else 'INDEX'
    if (meta['symbol'] != ticker or meta['instrumentType'] != kind
            or meta['dataGranularity'] not in ({'60m', '1h'} if interval == '1h' else {interval})):
        raise ValueError('Wrong chart identity ' + ticker)
    idx = pd.to_datetime(doc['timestamp'], unit='s', utc=True).tz_convert(NY)
    if idx.has_duplicates or not idx.is_monotonic_increasing:
        raise ValueError('Ambiguous chart clock ' + ticker)
    return pd.DataFrame(doc['indicators']['quote'][0], index=idx, dtype=float).loc[:NY_CUT]


def cash(doc, ticker):
    """Cboe yield indices in bp. Yahoo labels are exchange opens, not UTC days."""
    x = chart(doc, ticker)[OHLC]
    if doc['meta']['exchangeName'] != 'CGI' or ticker not in TICKERS.values():
        raise ValueError('Expected a Cboe Treasury yield index')
    labels = x.index.hour * 60 + x.index.minute
    if not np.isin(labels, [500, 630]).all():
        raise ValueError('Unexpected regular/short Cboe session')
    x = (100 * x).round(3)
    x['short'] = labels == 630
    x.index = x.index.tz_localize(None).normalize()
    good = ((x.high > x.low) & (x.low > 0) & x.open.between(x.low, x.high)
            & x.close.between(x.low, x.high))
    return x.loc[good & (x.index.weekday < 5)].copy()


def yield_check(ticker, name, observed, reference, min_n, tolerance, checks):
    diff = (observed - reference).abs().dropna()
    passed = len(diff) >= min_n and diff.median() <= tolerance
    checks.append(dict(series=ticker, reference=name, n=len(diff), median_bp=diff.median(),
                       first=diff.index.min(), last=diff.index.max(), passed=passed))
    if not passed:
        raise ValueError(f'{ticker} failed the fixed {name} yield identity check')


def bis_move(key):
    """BIS Quarterly Review Dec 2022 graph 2.A and Mar 2026 graph 5.B."""
    sheet, col = {'bis22': ('Gr2_Overview', 2), 'bis26': ('Overview Graph\u00a05', 8)}[key]
    x = pd.read_excel(BytesIO(archive(key)), sheet_name=sheet, header=None)
    if x.iat[6, col] != 'MOVE index':
        raise ValueError('BIS label changed')
    data = x.iloc[9:, [col - 1, col]].dropna()
    dates = pd.to_datetime(data.iloc[:, 0], format='%d.%m.%Y' if key == 'bis26' else None)
    if dates.duplicated().any():
        raise ValueError('Duplicate MOVE date')
    return pd.Series(data.iloc[:, 1].to_numpy(float), index=pd.DatetimeIndex(dates))


def move_check(observed, reference):
    """The vendor name conflicts. Never accept Yahoo's ticker by itself."""
    gap = (observed - reference).abs().dropna()
    in_band = int((gap <= .11 + 1e-9).sum())
    return dict(n=len(gap), within_011=in_band, first=gap.index.min(), last=gap.index.max(),
                passed=len(gap) >= 100 and in_band >= .90 * len(gap))


def volatility(checks):
    x = chart(yahoo('^MOVE'), '^MOVE').close
    x.index = x.index.tz_localize(None).normalize()
    x = x[(x > 0) & (x.index.weekday < 5)].round(4)
    for key in ('bis22', 'bis26'):
        checks.append(dict(series='^MOVE', reference=FILES[key][0], **move_check(x, bis_move(key))))
    if not all(row['passed'] for row in checks[-2:]):
        raise ValueError('Yahoo ^MOVE failed corroboration. Do not use as ICE MOVE.')
    return save('MOVE', x.to_frame('close'), 'Yahoo ^MOVE corroborated on two BIS workbook windows',
                'NY dated close, enter states only on a later session',
                'Yahoo name says Northern Trust iBoxx. Level identity checked only on dates in '
                'the Dec 2022 and Mar 2026 BIS Quarterly Reviews. Close only throughout.')


def bp(x):
    x = x.dropna().sort_index()
    if x.index.has_duplicates or not np.isfinite(x).all():
        raise ValueError('Invalid official yield dates or units')
    return (x.loc[x.index.weekday < 5] * 100).round(7).rename('close').to_frame()


def daily_tvc(tenor, level, checks):
    """The source normalizes to dates. Its opens cannot isolate NY hours."""
    doc = json.loads(archive(f'TVC{tenor}'))
    ticker = f'US{tenor:02d}Y'
    if doc['id'] != ticker or doc['source'] != 'TVC:' + ticker or doc['intraday']:
        raise ValueError('Unexpected TVC yield or unfinished observation')
    bars = doc['bars']
    x = pd.DataFrame({f: bars[f[0]] for f in OHLC}, index=pd.to_datetime(bars['t']))
    x = (100 * x).round(3)
    good = (x.high > x.low) & (x.low > 0) & x.open.between(x.low, x.high) & x.close.between(x.low, x.high)
    x = x.loc[good & (x.index.weekday < 5)].loc[:NY_CUT]
    yield_check(doc['source'], 'US Treasury par', x.close, level.close, 500, 4, checks)
    return save(f'US{tenor}Y', x, doc['source'] + ' via ckamonkoson-cloud acaba96',
                'Vendor date only', 'OHLC inventory in bp, excluded from session analysis.', 'tvc')


def official(checks):
    """Dated observations only. Publication lags preclude same-day triggers."""
    end = date.fromisoformat(AS_OF)
    fetch = lambda url: BytesIO(get(url, timeout=120))
    gov = curves._us(fetch, end)
    for tenor in (2, 5, 10, 30):
        key = f'US{tenor}Y'
        level = bp(gov[tenor]).loc[:NY_CUT]
        yield save(key, level, 'US Treasury par curve, cross-checked against Fed H.15',
                   'Indicative bids near 15:30 NY, allow until 18:00 NY',
                   'Close only in bp. No cash open.' + (' 2002–06 publication gap.' if tenor == 30 else ''),
                   'daily' if tenor == 2 else 'par')
        if tenor in (2, 10):
            yield daily_tvc(tenor, level, checks)
        if tenor == 2:
            continue
        ticker = TICKERS[tenor]
        daily = cash(yahoo(ticker), ticker)
        yield_check(ticker, 'US Treasury par', daily.close, level.close, 3000, 3, checks)
        yield save(key, daily, 'Cboe via Yahoo ' + ticker,
                   '08:20–15:00 NY regular, 10:30–14:00 NY vendor short-day labels',
                   'Yield bp. Flat or invalid bars omitted. Index and par curve differ.')
        if tenor == 10:
            yield europe(daily, checks)

    jp = bp(curves._jp(fetch, end)[10])
    yield save('JP10Y', jp, 'Japan MoF constant-maturity JGB curve',
               '15:00 Tokyo, released 09:30 next Japan business day',
               'Close only in bp. Outcome only, no same-day signal.')
    yield save('AU10Y', bp(curves._au(fetch, end)[10]), 'RBA F2 FCMYGBAG10D',
               'Sydney closing assessment. Fridays 14:00 through two business days earlier.',
               'Weekly batch, reporting minute for the underlying assessment unspecified. Outcome only in bp.')
    yield save('UK10Y', bp(curves._uk(fetch, end)['par']), 'Bank of England nominal spot curve',
               'London close, normally released by noon next business day',
               '10Y par yield in bp from semiannual discounts. C23 uses 1Y if the 6m node is missing.')
    yield from germany()
    yield jgb_future(jp.index)


def germany():
    """C23's missing German maturities from pinned public Bundesbank mirrors."""
    raw = json.loads(archive('de'))
    if (raw['code'], raw['frequency'], raw['source']) != ('DE', 'daily', 'Deutsche Bundesbank SDMX Web Service'):
        raise ValueError('Bundesbank identity')
    if b'D.I.ZST.ZI.EUR.S1311.B.A604.' not in archive('de_code'):
        raise ValueError('Unverified Bundesbank fitted nodes')
    d = pd.DataFrame([r['curve'] for r in raw['history']], index=pd.to_datetime([r['date'] for r in raw['history']]))
    for tenor in (2, 10):
        key = f'DE{tenor}Y'
        yield save(key, bp(d[f'{tenor}Y']), 'Bundesbank BBSIS daily via Botapi33 d82d735',
                   'Frankfurt dated curve. No certified intraday timestamp.',
                   'Fitted German federal zero-coupon yield in bp. No tradable open.')
        quoted = pd.read_csv(BytesIO(archive(f'bb{tenor}')), skiprows=range(1, 9),
                             index_col=0, parse_dates=True, na_values='.')
        if not quoted.columns[0].endswith(f'WT{tenor:02d}{tenor:02d}.A'):
            raise ValueError('Wrong German benchmark')
        yield save(key, bp(quoted.iloc[:, 0]), 'Bundesbank BBSSY via poctave 51f2fe1',
                   'Frankfurt midday reference', 'Specific benchmark yield in bp, no session open.', 'benchmark')


def keep_sessions(bars, dates):
    """An absent candle on an otherwise open day is not a holiday.

    Retain exceptional observed sessions and restrict to the actual archive.
    Do not manufacture a session after the archive ends.
    """
    dates = dates[(dates >= bars.index.min()) & (dates <= bars.index.max())]
    return bars.reindex(bars.index.union(dates))


def europe(daily, checks):
    if b'US10Y es un rendimiento porcentual' not in archive('tv_notes'):
        raise ValueError('Yield archive units')
    h = pd.read_csv(BytesIO(archive('US10Y')), index_col='timestamp_utc', parse_dates=True)[OHLC]
    if (str(h.index.tz) != 'UTC' or h.index.has_duplicates or not h.index.is_monotonic_increasing
            or not h.index.equals(h.index.floor('h'))):
        raise ValueError('US10Y hourly clock')
    valid = (h.high > h.low) & (h.low > 0) & h.close.between(h.low, h.high) & h.open.between(h.low, h.high)
    h = (100 * h.loc[valid]).round(5)
    yield_check('US10Y 1h', '^TNX', cut(h, 'close', NY, 15), daily.close, 1000, 4, checks)
    frame = pd.DataFrame({'open': cut(h, 'open', LONDON, 8), 'late': cut(h, 'open', LONDON, 10), 'later': cut(h, 'open', LONDON, 11),
                          'close': cut(h, 'close', NY, 8)})
    frame = keep_sessions(frame[frame.index.weekday < 5], daily.index)
    return save('US10Y', frame, 'TradingView US10Y via Seggov 58b54c1',
                '08:00/10:00/11:00 London to 08:00 NY', 'Yield bp, UTC start-stamped hours.', 'europe')


def switch_window(idx, symbol):
    """Conservative exclusion masks, not inferred contract switches.

    The US 2Y continuous tape and Euro Bund CFD do not identify contracts.
    Never include a close-to-open jump in their session shocks or responses.
    """
    before, after = {'US2_F': (20, 7), 'BUND_F': (25, 10)}[symbol]
    return (((idx.month % 3 == 2) & (idx.day >= before))
            | ((idx.month % 3 == 0) & (idx.day <= after))).astype(int)


def jgb_bars(hours, dates):
    """Carver's local wall clock is inferred from the 08:45 and 12:30 JST
    starts moving by one hour with UK DST. Exclude the notional 23:00 daily
    records. PRICE is the close of the IB bar labelled by its start. This
    yields a 09:00 to 15:00 sensitivity, not the opening trade or auction.
    """
    wall = hours.index
    hours = hours.loc[~((wall.hour == 23) & (wall.minute == 0))].copy()
    tokyo = hours.index.tz_localize(LONDON).tz_convert(TOKYO).tz_localize(None)
    hours.index = tokyo
    if tokyo.has_duplicates or not tokyo.is_monotonic_increasing:
        raise ValueError('Ambiguous Japanese futures clock')

    def at(hhmm):
        q = hours.at_time(hhmm).copy()
        q.index = q.index.normalize()
        return q

    first, last = at('08:45'), at('14:00')
    d = pd.DataFrame({'open': first.PRICE, 'close': last.PRICE, 'contract': last.PRICE_CONTRACT})
    d = d.loc[d.index.isin(dates)].dropna()
    d = d.loc[d.contract.eq(first.PRICE_CONTRACT.reindex(d.index)) & (d.open > 0) & (d.close > 0)].copy()
    d['roll'] = (d.contract.ne(d.contract.shift()) & d.contract.shift().notna()).astype(int)
    return d


def jgb_future(dates):
    cfg = pd.read_csv(BytesIO(archive('instruments')), index_col='Instrument')
    if ('10-Year Japanese Government Bond' not in cfg.at['JGB', 'Description']
            or b'astimezone(tz.tzlocal())' not in archive('ib_clock')):
        raise ValueError('Unexpected JGB futures contract or clock')
    hours = pd.read_csv(BytesIO(archive('JGB')), index_col='DATETIME', parse_dates=True)
    bars = keep_sessions(jgb_bars(hours, dates), dates)
    return save('JGB_F', bars, '10Y JGB future via pysystemtrade bbf5cf8',
                '09:00–15:00 Tokyo proxy, inferred UK-local clock',
                'Raw price. Same-contract intraday only. First 15 minutes omitted. '
                'Exclude overnight on flagged contract changes. Not the MoF yield.')


def intraday_chain(hours, days, zone_a, hour_a, zone_b, hour_b):
    """Chain complete hourly changes, leaving out all inter-hour jumps.

    This is needed for Bund switches at e.g. 16 Berlin within the day.
    The mask is calendar-only. Never infer a switch from a large change.
    """
    start = (days + pd.Timedelta(hours=hour_a)).tz_localize(zone_a).tz_convert('UTC')
    finish = (days + pd.Timedelta(hours=hour_b)).tz_localize(zone_b).tz_convert('UTC')
    size = ((finish - start) // pd.Timedelta(hours=1)).to_numpy()
    if not len(days) or not ((size > 0) & (size < 24)).all():
        raise ValueError('Bund clock')
    within = -1e4 * np.log(hours.close / hours.open)
    total = np.zeros(len(days))
    for i in range(size.max()):
        part = within.reindex(start + pd.Timedelta(hours=i)).to_numpy()
        total += np.where(size > i, part, 0.)
    return total


def bund_future():
    rows = [r for page in dukascopy('BUND.TR/EUR') for r in page]
    x = pd.DataFrame(rows, columns=['stamp', *OHLC, 'volume'], dtype=float)
    x.index = pd.to_datetime(x.pop('stamp').astype('int64'), unit='ms', utc=True)
    x = x.sort_index()
    if x.index.has_duplicates or not x.index.equals(x.index.floor('h')):
        raise ValueError('Bund CFD hourly clock')
    x = x.loc[(x.volume > 0) & (x.high > x.low) & (x.low > 0)
              & x.open.between(x.low, x.high) & x.close.between(x.low, x.high)]
    d = pd.DataFrame({'open': cut(x, 'open', LONDON, 8), 'late': cut(x, 'open', LONDON, 10), 'later': cut(x, 'open', LONDON, 11),
                      'ny': cut(x, 'open', NY, 9), 'close': cut(x, 'close', BERLIN, 22)})
    d = d.loc[d.index.weekday < 5].copy()
    calendar = xc.get_calendar('XETR',start='2000-01-01',end=AS_OF).sessions
    d = keep_sessions(d,calendar)
    d['roll'] = switch_window(d.index, 'BUND_F')
    scheduled = d.index[d['roll'].eq(1)]
    for tag, start in [('open', 8), ('late', 10), ('later', 11)]:
        d.loc[scheduled, tag+'_chain'] = intraday_chain(x, scheduled, LONDON, start, NY, 9)
    d.loc[scheduled, 'ny_chain'] = intraday_chain(x, scheduled, NY, 9, BERLIN, 22)
    return save('BUND_F', d, 'Dukascopy BUND.TR/EUR hourly BID',
                '08:00/10:00/11:00 London, 09:00 NY, 22:00 Frankfurt',
                'Euro Bund CFD price. Use intraday only. Exclude all inter-hour jumps on flagged quarterly dates.', 'west')


def tu_window(x, minutes, opening_minute=0):
    """Exact 08:00–15:00 NY endpoints (08:20 for the pit archive) with documented activity, no mark carried
    forward from a shortened session. Bounds require the full intraday grid.
    """
    if x.index.has_duplicates or not x.index.is_monotonic_increasing:
        raise ValueError('Unordered US2 future')
    local = x.index.tz_convert(NY)
    t = local.hour * 60 + local.minute
    valid = ((t >= 8 * 60 + opening_minute) & (t < 15 * 60) & (t % minutes == 0) & (local.second == 0)
             & x.open.between(x.low, x.high) & x.close.between(x.low, x.high)
             & (x.low > 0) & ((x.volume > 0) | (x.high > x.low)))
    h = x.loc[valid]
    grouped = h.groupby(h.index.tz_convert(NY).tz_localize(None).normalize())
    d = pd.DataFrame({'open': cut(h, 'open', NY, 8, opening_minute, width=minutes),
                      'close': cut(h, 'close', NY, 15, width=minutes)})
    complete = grouped.size().eq((420 - opening_minute) // minutes)
    d['high'] = grouped.high.max().where(complete)
    d['low'] = grouped.low.min().where(complete)
    return d.loc[d.index.weekday < 5].dropna(subset=['open', 'close'])


def tu_future():
    """Adapted from C19 futures()/after_april(). The 5m archive is
    end-stamped in Chicago. Yahoo hourly bars are start-stamped in UTC.
    Never span the two vendors with an overnight change.
    """
    old = pd.read_csv(BytesIO(archive('TU')))
    old.columns = old.columns.str.lower()
    old = old.loc[old.date.str[-4:] >= '2004'].copy()  # sparse, mostly inactive before 2004
    t = pd.to_datetime(old.pop('date') + ' ' + old.pop('time'), format='%m/%d/%Y %H:%M')
    old.index = pd.DatetimeIndex(t).tz_localize('America/Chicago') - pd.Timedelta(minutes=5)
    zt = chart(json.loads(get(ZT))['chart']['result'][0], 'ZT=F', '1h')
    # The pit file starts with the 07:25 CT close every day. No 08:00 NY
    # print exists. Use its actual 08:20 opening, also the Cboe yield start.
    if (old.index.hour * 60 + old.index.minute).min() != 440:
        raise ValueError('Unexpected historical pit opening')
    a = tu_window(old, 5, 20).loc[:'2026-04-10']
    b = tu_window(zt, 60).loc['2026-04-11':]
    if a.empty or b.empty or a.index[-1] != pd.Timestamp('2026-04-10'):
        raise ValueError('US2 future archive boundary')
    d = pd.concat([a, b], verify_integrity=True)
    d = keep_sessions(d,read('US2Y').index)
    d['roll'] = switch_window(d.index, 'US2_F')
    d.loc[b.index[0], 'roll'] = 1
    return save('US2_F', d, 'TU 5m via nl2992 51afcb1 through 10 Apr 2026, then Yahoo ZT=F 1h',
                '08:20–15:00 New York through 10 Apr 2026, then 08:00–15:00',
                'Two-year note futures price. Includes the 08:30 data window. Intraday only. '
                'Possible quarterly switches and the first Yahoo observation flagged. '
                'Par publication days without exact futures endpoints are holes.')


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    checks = []
    try:
        records = [volatility(checks), *official(checks), tu_future(), bund_future()]
    finally:
        pd.DataFrame(checks).to_csv(OUT / 'checks.csv', index=False, float_format='%.8g')
    for row in records:
        print(row['market'], row['kind'], row['first'], row['last'], row['rows'], row['opens'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', action='store_true', help='Acquisition only, before freeze')
    if parser.parse_args().cache:
        warm()
    else:
        run()
