"""Build dated public daily tapes for C23, keeping all quotes outside Git.

    git fetch --depth=1 origin 42aca5a51022c8baa44376c2bfb3ae48fcd24445
    export C23_WORK=/absolute/scratch/outside/this/repo
    python research/c23/code/sources.py

The manifest records the final market IDs and a digest of each normalised
tape. Date, observation clock, range close, valid native high/low if any,
and the series used for moves are separate. No published price history,
synthetic candles or filled forward quotes.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from urllib.parse import quote
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd

from source_fetch import (AS_OF, BARS, DUKA, ECB, NY, OUT, RECEIPTS, REPO,
                          TECH, TICKERS, download, dukascopy, get, universe, yahoo)
from analogs import markets, rates, reference
import source_segments as segments
from hybrid import duka_guard, us_inflation
from technicals.feeds import FUTURES, fx_closed

DAY = pd.Timestamp(AS_OF)
COLUMNS = ['close', 'high', 'low', 'value', 'clock', 'segment']
YAHOO = 'https://query1.finance.yahoo.com/v8/finance/chart/'
RAW_FRONT = {'SILVER_FUT', 'GOLD_FUT', 'COPPER'}
METALS = {'XAUUSD', 'XAGUSD', 'SILVER_FUT', 'GOLD_FUT', 'COPPER', 'GLD', 'CPER'}
ENERGY = {'WTI', 'BRENT', 'NATGAS', 'USO'}
ASIA = set('N225 ASX200 KOSPI NIFTY TAIEX SET STI HSI HSCEI HSTECH CSI300 FTXIN9 JP10Y AU10Y'.split())
EUROPE = set('DAX FTSE SX5E DE2Y DE10Y EU2Y EU10Y UK10Y HUF5YIRS'.split())
RATES = set('US2Y US5Y US10Y US30Y US2Y10Y US2Y30Y US5Y30Y T10YIE DFII10'.split())
TITLES = {'SILVER_FUT': 'Silver futures', 'GOLD_FUT': 'Gold futures',
          'XAGUSD': 'Spot silver', 'XAUUSD': 'Spot gold', 'COPPER': 'Copper futures',
          'WTI': 'WTI futures', 'BRENT': 'Brent futures', 'NATGAS': 'Natural gas futures',
          'DXY': 'US dollar index', 'CPER': 'US Copper Index Fund', 'N225': 'Nikkei 225'}


def classify(symbol, item):
    t = item['instrumentType']
    session = 'ASIA' if symbol in ASIA else 'EUROPE' if symbol in EUROPE else 'US'
    if t in ('spot_fx', 'spot_metal'):
        session = 'FX'
    if t == 'spot_fx' or symbol == 'DXY':
        return 'FX', ('dollar' if symbol == 'DXY' or 'USD' in symbol else 'crosses'), session
    if t == 'volatility_index':
        return 'Volatility', 'volatility', session
    if item['group'] == 'Rates' and t != 'etf':
        return ('Curve' if t == 'curve_spread' else 'Rates',
                'rates_US' if symbol in RATES or symbol.startswith('USD') else 'rates_global', session)
    cls = 'Fund' if t == 'etf' else 'Commodity' if symbol in METALS | ENERGY else 'Equity'
    if symbol in METALS:
        group = 'metals'
    elif symbol in ENERGY:
        group = 'energy'
    elif symbol == 'TLT':
        group = 'rates_US'
    elif symbol in ASIA or symbol in 'ASHR EWH EWJ EWT EWY THD INDA EPHE MCHI KSA EIS'.split():
        group = 'equity_Asia'
    elif symbol in EUROPE or symbol == 'EPOL':
        group = 'equity_Europe'
    elif symbol in 'ARGT ECH EWW EWZ BOVESPA'.split():
        group = 'equity_Americas'
    elif symbol in 'ACWI EEM EFA VNQI ICLN GDX'.split():
        group = 'equity_global'
    else:
        group = 'equity_US'
    return cls, group, session


def empty():
    return pd.DataFrame(index=pd.DatetimeIndex([]), columns=COLUMNS, dtype=float)


def move_basis(symbol, x):
    """Owner correction dated 26 Dec 2026. Keep the original additive path for checks.

    Never discard the close-to-open move on a guessed metals switch date.
    The price of retaining it is the term spread at actual front switches.
    """
    if symbol in RAW_FRONT:
        x['value_adjusted'] = x.value
        x['value'] = x.close
    return x


def store(symbol, frame, source, notes, urls, *, issue=''):
    item = universe()[symbol]
    cls, group, session = classify(symbol, item)
    x = frame.reindex(columns=COLUMNS).copy()
    x = x.sort_index().loc[:DAY].dropna(subset=['close'])
    if len(x) and x.index[0] < segments.FLOOR:
        notes += f'. Earlier observations from {x.index[0].date()}, common study floor 1975'
        x = x.loc[segments.FLOOR:].copy()
    default = 'SpotNY' if symbol in ('XAGUSD', 'XAUUSD') else 'Yahoo' if symbol in TICKERS else 'Official'
    x['segment'] = x.segment.astype(object).fillna(default)
    if x.index.has_duplicates or x.index.hasnans or (x.index.weekday > 4).any():
        raise ValueError(f'Non-session or duplicate dates in {symbol}')
    x['clock'] = x.clock.astype(object).fillna(session)
    if not x.clock.isin(['US', 'FX', 'ASIA', 'EUROPE']).all():
        raise ValueError('Bad session')
    if not np.isfinite(x.close).all() or not np.isfinite(x.value).all():
        raise ValueError(f'Nonfinite levels in {symbol}')
    paired = x.high.notna() & x.low.notna()
    if (x.high.notna() != x.low.notna()).any() or (paired & (
            ~x.close.between(x.low, x.high) | x.low.ge(x.high))).any():
        raise ValueError(f'Invalid candle bounds in {symbol}')
    n = len(x)
    first = x.index[0].date().isoformat() if n else ''
    last = x.index[-1].date().isoformat() if n else ''
    if not issue and (n < 8 * 200 or x.index[-1] < x.index[0] + pd.DateOffset(years=8)):
        issue = 'Less than eight years or 1,600 observations'
    status = 'excluded' if issue else 'use'
    digest = ''
    basis = ''
    if status == 'use':
        x = move_basis(symbol, x)
        if symbol in RAW_FRONT:
            notes = 'Raw front for moves and volatility, including carry. Adjusted check only. ' + notes
        basis = segments.report(symbol, x, source)
        BARS.mkdir(parents=True, exist_ok=True)
        path = BARS / f'{symbol}.csv'
        tmp = path.with_suffix('.tmp')
        x.to_csv(tmp, index_label='date', float_format='%.12g', date_format='%Y-%m-%d')
        digest = sha256(tmp.read_bytes()).hexdigest()
        tmp.replace(path)
    out = dict(market=symbol, name=TITLES.get(symbol, item['name']), asset_class=cls, group=group,
               cross=int(group == 'crosses'), start=first, end=last, n=n, status=status,
               source=source, segments=basis, notes=' / '.join(t for t in (notes, issue) if t),
               session=x.clock.iloc[-1] if n else session, future=int(symbol in FUTURES), candles=int(paired.sum()),
               ny17=int(x.clock.eq('FX').sum()), unit='bp' if cls in ('Curve', 'Rates') else 'native',
               universe='Analogs' if item['group'] == 'Funds' else 'Technicals',
               tech_commit=TECH, as_of=AS_OF, retrieved_utc=receipt_date(), urls=' | '.join(urls),
               tape_sha256=digest)
    print(symbol, status, first, last, n, out['candles'], issue, flush=True)
    return out


def receipt_date():
    return max((row['utc'][:10] for row in RECEIPTS.values()), default='')


def session_bars(hours, symbol):
    """Close on the final actual 16:00–17:00 New York hour. Metal half-days
    may close earlier after 18+ active hours. Bracket only complete sessions.
    """
    if hours.empty:
        return empty()
    x = hours.sort_index().copy()
    x = x[~x.index.duplicated(keep='last')]
    local = x.index.tz_convert(NY).tz_localize(None)
    x['session'] = (local + pd.Timedelta(hours=7)).normalize()
    x['hour'] = local.hour
    x = x.loc[(x.session.dt.weekday < 5) & (x.session <= DAY)]
    g = x.groupby('session', sort=True)
    day = g.agg(close=('close', 'last'), high=('high', 'max'), low=('low', 'min'),
                last=('hour', 'last'), n=('hour', 'size'))
    metal = symbol in METALS
    short = metal & day['last'].between(12, 15) & day.n.ge(18)
    good = (day['last'].eq(16) | short) & ~fx_closed(day.index)
    day['clock'] = np.where(day['last'].eq(16), 'FX', 'US')
    candle = (day.n.ge(23 if metal else 24) | short) & day.high.gt(day.low)
    if not metal:
        # A lone two-percent intrahour wick in spot FX cannot set ATR.
        # Require a second observation nearby or discard both bounds.
        top = x[['open', 'close']].max(axis=1)
        bottom = x[['open', 'close']].min(axis=1)
        upper = (x.high > 1.02 * top) & (x.high > 1.0025 * x.high.shift())
        lower = (x.low < .98 * bottom) & (x.low < .9975 * x.low.shift())
        extreme = x.loc[upper | lower, 'session'].unique()
        candle &= ~day.index.isin(extreme)
    day.loc[~candle, ['high', 'low']] = np.nan
    return day.loc[good, ['close', 'high', 'low', 'clock']].copy()


def bid(symbol):
    rows = [r for page in dukascopy(symbol) for r in page]
    with duka_guard.capture():
        verified = duka_guard.chart(symbol, rows)
    if not verified:
        return empty()
    h = pd.DataFrame(verified, columns=['stamp', 'open', 'high', 'low', 'close', 'volume'])
    h.index = pd.to_datetime(h.pop('stamp'), unit='ms', utc=True)
    return session_bars(h, symbol)


def metal(symbol):
    x = bid(symbol)
    x['value'] = x.close
    count = int(x.clock.ne('FX').sum())
    return store(symbol, x, 'Dukascopy ' + symbol + ' hourly BID',
                 f'NY 17:00, except {count} shortened sessions ending 13:00–16:00 NY including 24 Dec 2026',
                 [duka_url(symbol)])


def duka_url(s):
    return DUKA + 'path=chart%2Fjson3&instrument=' + s[:3] + '%2F' + s[3:] + '&offer_side=BID&interval=1HOUR'


def exchange_frame(symbol):
    doc = yahoo(TICKERS[symbol])
    meta = doc['meta']
    if not doc.get('timestamp'):
        raise ValueError('No historical daily bars')
    if meta['dataGranularity'] != '1d':
        raise ValueError('Incorrect sampling interval')
    if symbol in FUTURES and (meta['instrumentType'] != 'FUTURE' or meta['exchangeTimezoneName'] != NY):
        raise ValueError('Wrong contract type or time zone')
    fund = universe()[symbol]['instrumentType'] == 'etf'
    if fund and (meta['instrumentType'] != 'ETF' or meta['currency'] != 'USD'):
        raise ValueError('Unverified fund identity')
    stamps = pd.to_datetime(doc['timestamp'], utc=True, unit='s')
    idx = stamps.tz_convert(meta['exchangeTimezoneName']).tz_localize(None).normalize()
    x = pd.DataFrame(doc['indicators']['quote'][0], index=idx).astype(float)
    x['value'] = doc['indicators']['adjclose'][0]['adjclose'] if fund else x.close
    x = x.sort_index(kind='stable').loc[:DAY].dropna(subset=['close', 'value'])
    x = x[~x.index.duplicated(keep='last') & (x.index.weekday < 5)]
    x = x.loc[markets._FLOORS.get('NKY' if symbol == 'N225' else symbol):].copy()
    if symbol != 'WTI':
        x = x.loc[(x.close > 0) & (x.value > 0)].copy()
    flat = x.high.eq(x.low)
    # A settlement can change without a trade in the nearby contract.
    # A repeated untraded flat bar contains no new information. A tied
    # auction on a valid candle, or an unchanged official fixing, does.
    stale = x.close.eq(x.close.shift()) & flat & x.volume.fillna(0).eq(0)
    if fund:
        stale |= flat & x.volume.eq(0)
    x = x.loc[~stale].copy()
    valid = x.high.gt(x.low) & x.close.between(x.low, x.high) & x.open.between(x.low, x.high)
    x.loc[~valid, ['high', 'low']] = np.nan
    return x, int(stale.sum())


def _read_curve(url):
    return BytesIO(get(url))


def _expiry_days(symbol, idx):
    """Expected last day of the outgoing leg, based on the exchange calendar.
    The adjusted path removes the switch-night gap outside EIA history.
    For metal futures this path is a comparison only.
    """
    if symbol in ('WTI', 'NATGAS'):
        return markets._rolls(symbol, idx)
    months = pd.period_range(idx[0], idx[-1], freq='M')
    # Planned holidays avoid inferring roll dates from price changes. For
    # Brent before the contract change, expiry preceded the delivery month
    # by 15 calendar days and one business day.
    import exchange_calendars as xc
    closed = xc.get_calendar('XNYS').regular_holidays.holidays(months[0].start_time,
                                                               months[-1].end_time)
    holidays = np.busdaycalendar(holidays=closed.to_numpy(dtype='datetime64[D]'))

    def previous(d, k=1):
        return pd.Timestamp(np.busday_offset(d.to_datetime64().astype('datetime64[D]'),
                                             -k, roll='forward', busdaycal=holidays))

    cutoffs = []
    for month in months:
        first = (month + 1).start_time
        if symbol == 'BRENT':
            if first < pd.Timestamp('2016-02-01'):
                anchor = first - pd.Timedelta(days=15)
                cutoffs.append(previous(previous(anchor + pd.Timedelta(days=1))))
            else:
                last = previous(first)
                if last.month == 12 and last.day == 31:
                    last = previous(last)
                cutoffs.append(last)
        elif symbol == 'GOLD_FUT' and first >= pd.Timestamp('2020-06-01'):
            # Yahoo GC volume switches from the delivery-month to the liquid
            # contract in May 2020. Estimate switches on the last session of
            # Jan, Mar, May, Jul, Nov (e.g. GCZ26 through 27 Nov, GCG27 on 30 Nov).
            if month.month in {1, 3, 5, 7, 11}:
                cutoffs.append(previous(first, 2))
        else:
            # SI/HG and early GC spell out nearby delivery months. First day
            # of the new leg is the second-last business day of each month.
            cutoffs.append(previous(first, 3))
    return pd.DatetimeIndex(cutoffs)


def adjusted(symbol, x):
    """Additive splice: retain intraday change on the incoming leg. When
    available, link on simultaneous F1/F2 settlements at the old expiry.
    Constant alignment to the final level is immaterial to all changes.
    """
    urls = []
    curve = None
    x['segment'] = 'Yahoo'
    if symbol in ('WTI', 'NATGAS'):
        class EIAStore:
            def get(self, key, url):
                urls.append(url)
                return get(url), url
        curve = markets._curve(EIAStore(), symbol).loc[:DAY]
        curve = curve.loc[curve.dropna().index[0]:]
        front = curve.f1.dropna()
        segments.compare(symbol, 'EIA', 'Yahoo', front, x.close)
        tolerance = .0051 if symbol == 'WTI' else .00051
        check = (front - x.close).abs().dropna()
        if len(check) < 1250 or check.tail(1250).le(tolerance).mean() < .90:
            raise ValueError('No common EIA and Yahoo front')
        x = x.reindex(front.index.union(x.index[x.index > front.index[-1]])).copy()
        # Do not combine candles from another contract with EIA settlements.
        missing = ~x.index.isin(check.index[check <= tolerance]) & (x.index <= front.index[-1])
        x.loc[missing, ['high', 'low']] = np.nan
        x.loc[front.index, 'close'] = front
        x.loc[front.index, 'segment'] = 'EIA'
        x.loc[~x.close.between(x.low, x.high), ['high', 'low']] = np.nan
    offsets = pd.Series(0., index=x.index)
    exact = near = estimated = 0
    paired = curve.dropna() if curve is not None else None
    for expiry in _expiry_days(symbol, x.index):
        i = x.index.searchsorted(expiry, side='right')
        if not 0 < i < len(x):
            continue
        prior = x.index[i - 1]
        if paired is not None and prior <= curve.index[-1]:
            pair = paired.index[paired.index.searchsorted(prior, side='right') - 1]
            if not 0 <= (expiry - pair).days <= 7:
                raise ValueError('Stale EIA pair')
            offsets.iat[i] = paired.loc[pair, 'f2'] - paired.loc[pair, 'f1']
            exact += int(pair == expiry)
            near += int(pair != expiry)
        elif np.isfinite(x.open.iat[i]) and x.open.iat[i] != 0:
            offsets.iat[i] = x.open.iat[i] - x.close.iat[i - 1]
            estimated += 1
        else:
            raise ValueError('Missing switch leg at ' + str(x.index[i].date()))
    x['value'] = x.close + offsets.sum() - offsets.cumsum()
    note = (f'Raw front range, additive back-adjustment at estimated expiry, {exact} same-day EIA F1/F2 links, {near} nearby pairs, '
            f'{estimated} open links omitting all switch-night moves. Residual roll risk')
    return x, note, urls


def exchange(symbol):
    ticker = TICKERS[symbol]
    url = YAHOO + quote(ticker, safe='')
    if symbol == 'MOVE':
        name = yahoo(ticker)['meta'].get('shortName', '')
        if 'iBoxx' not in name:
            raise ValueError('Recheck MOVE provider identity before replication')
        return store(symbol, empty(), 'Yahoo ^MOVE', '', [url],
                     issue='Publisher names Northern Trust iBoxx, conflicts with ICE MOVE')
    if symbol in {'CSI300', 'FTXIN9', 'HSTECH', 'SET'}:
        # Explicit daily dates gave HTTP 422 or no usable history. A max
        # request on the same provider confirms a snapshot for each ticker.
        probe = url.replace('query1.', 'query2.') + '?interval=1d&range=max'
        doc = json.loads(get(probe))['chart']['result'][0]
        if len(doc.get('timestamp', [])) > 1:
            raise ValueError('Recheck potential backfill for ' + symbol)
        why = 'Yahoo returns at most one snapshot'
        if symbol == 'CSI300':
            why += '. China Securities Index direct archive unavailable'
        if symbol == 'HSTECH':
            why += '. Live since 2020, pre-launch backfill excluded'
        return store(symbol, empty(), 'Yahoo ' + ticker, '', [url, probe], issue=why)
    x, count = exchange_frame(symbol)
    provenance = 'Yahoo ' + ticker
    urls = [url]
    if symbol in FUTURES:
        x, note, extra = adjusted(symbol, x)
        urls += extra
        if extra:
            provenance += ' and EIA NYMEX F1/F2'
        if symbol in segments.LONDON:
            x, lbma = segments.prepend_fix(symbol, x)
            urls.append(lbma)
            provenance = 'LBMA fixing then ' + provenance
            note = 'London fixing before 2000-08-30. ' + note
            if symbol == 'SILVER_FUT':
                note += '. Excluded 1983-02-05 (Saturday)'
    elif universe()[symbol]['instrumentType'] == 'etf':
        note = 'Split-adjusted close for range, distribution-adjusted for moves'
    else:
        note = {'DXY': 'Early vendor reconstruction', 'SPX': 'Includes predecessor history',
                'DAX': 'Performance index'}.get(symbol, 'Exchange close')
    floor = markets._FLOORS.get('NKY' if symbol == 'N225' else symbol)
    if floor:
        note += f'. Analogs identity / scale floor {floor}'
    if count:
        note += f'. {count} untraded flat marks removed'
    return store(symbol, x, provenance, note, urls)


def write(rows):
    table = pd.DataFrame(rows).sort_values('market')
    if table.market.duplicated().any():
        raise ValueError('Market duplicate')
    file = OUT / 'data_sources.csv'
    temp = file.with_suffix('.tmp')
    table.to_csv(temp, index=False)
    temp.replace(file)


def level(series):
    x = pd.Series(series, dtype=float).sort_index().dropna()
    x.index = pd.to_datetime(x.index)
    x = x.loc[x.index.weekday < 5].loc[:DAY]
    return pd.DataFrame({'close': x, 'value': x})


def rate_rows():
    """Exact dated maturities only. All level differences are in bp."""
    end = DAY.date()
    curve = {n: (s * 100).round(7) for n, s in rates._us(_read_curve, end).items()}
    # The source reader validates that the Fed H.15 series match Treasury
    # before joining. Preserve all available tenors before the 30Y pause.
    fed = rates._dated(pd.read_csv(_read_curve(rates.FED), skiprows=5, na_values=['ND']),
                       'Time Period', '%Y-%m-%d', {f'RIFLGFCY{n:02d}_N.B': n for n in rates.TENORS})
    fed = (fed * 100).round(7)
    url = [rates.FED, rates.TREASURY]
    pairs = [(0, 2), (0, 5), (0, 10), (0, 30), (2, 10), (2, 30), (5, 30)]
    for short, long in pairs:
        symbol = f'US{short}Y{long}Y' if short else f'US{long}Y'
        note = f'{long}Y less {short}Y, common dates, bp' if short else 'Constant maturity, bp'
        official = level(curve[long] - (curve[short] if short else 0))
        verify = fed[long] - (fed[short] if short else 0)
        official['segment'] = np.where(official.index.year < 1990, 'FedH15', 'Treasury')
        tag = 'Treasury'
        if long == 30:
            tag = 'Treasury1'
            note += '. 30Y suspension in 2002–06, separate segment after restart'
            before = (official.index.year >= 1990) & (official.index < '2006-02-09')
            official.loc[before, 'segment'] = tag
        segments.compare(symbol, 'FedH15', tag, verify, official.close.loc['1990':], bp=True)
        yield store(symbol, official, 'Treasury par + Fed H.15 before 1990', note, url)
    real = us_inflation.treasury(get, True, date(2003, 1, 1), end)[10]
    tips = level(real).assign(segment='Treasury')
    yield store('DFII10', tips, 'US Treasury real par curve', '10Y TIPS, bp', [rates.TREASURY])
    yield store('T10YIE', level(curve[10] - tips.close).assign(segment='Treasury'), 'US Treasury nominal and real par',
                'US 10Y nominal less real, common dates, bp', [rates.TREASURY])
    for cc, read, tenor, src, desc, links in [
        ('JP', rates._jp, 10, 'Japan MoF', '10Y JGB constant maturity on weekdays', [rates.MOF]),
        ('AU', rates._au, 10, 'RBA F2', 'FCMYGBAG10D, weekly release', [rates.AU_ARCHIVE, rates.RBA + 'f2-data.csv']),
        ('UK', rates._uk, 'par', 'Bank of England nominal spot curve',
         '10Y par from semiannual discounts, use 1Y for missing 6m node', rates.BOE_FILES),
    ]:
        values = read(_read_curve, end)[tenor] * 100
        yield store(cc + '10Y', level(values.round(8)), src, desc + ', bp', links)
    for tenor in (2, 10):
        path = 'YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_' + str(tenor) + 'Y'
        url = ECB + path + '?startPeriod=1960-01-01&endPeriod=' + AS_OF + '&format=csvdata'
        data = pd.read_csv(_read_curve(url), index_col='TIME_PERIOD')['OBS_VALUE']
        yield store(f'EU{tenor}Y', level((data * 100).round(7)), 'ECB AAA spot curve',
                    'Euro area zero-coupon yield, bp', [url])


def unavailable(symbol):
    """Use the actual instrument only. Do not proxy swaps with government yields."""
    if symbol.startswith('DE'):
        reason = 'Bundesbank unavailable in this environment. No matching daily ECB or Yahoo series'
        src = 'German government benchmark'
    elif symbol == 'HUF5YIRS':
        reason = 'MNB BIRS archive unavailable in this environment'
        src = 'MNB BIRS'
    else:
        reason = 'DTCC continuous archive since 2024-12-03 is under eight years. No earlier identical series'
        src = 'Technicals SDR'
    catalog = pd.read_csv(REPO / 'history' / 'publishers_reference.csv')
    links = catalog.loc[(catalog.id == symbol) & catalog.feed.isin(['bund', 'swap', 'sdr']), 'url']
    return store(symbol, empty(), src, '', links.to_list(), issue=reason)


def hourly(symbol):
    ticker = symbol + '=X'
    response = yahoo(ticker, True)
    if (response['meta']['instrumentType'] != 'CURRENCY'
            or response['meta']['dataGranularity'] not in ('1h', '60m')):
        raise ValueError('Expected FX hourly series')
    timestamps = pd.to_datetime(response['timestamp'], unit='s', utc=True)
    x = pd.DataFrame(response['indicators']['quote'][0], index=timestamps).astype(float)
    good = ((x.index == x.index.floor('h')) & x.low.gt(0) & x.high.gt(x.low)
            & x.close.between(x.low, x.high) & x.open.between(x.low, x.high))
    return session_bars(x.loc[good], symbol)


@lru_cache
def h10():
    """Fed H.10 business-day observations, units per USD except marked inverses."""
    out = {}
    with ZipFile(BytesIO(get(reference.H10))) as archive, archive.open('H10_data.xml') as body:
        for _, node in ET.iterparse(body):
            if not node.tag.endswith('}Series'):
                continue
            name = node.get('SERIES_NAME', '')
            if name.startswith(('RXI_N.B.', 'RXI$US_N.B.')):
                ccy = node.get('CURRENCY')
                cells = {o.get('TIME_PERIOD'): float(o.get('OBS_VALUE')) for o in node
                         if o.tag.endswith('}Obs') and o.get('OBS_STATUS') == 'A'}
                series = pd.Series(cells, dtype=float).rename(index=pd.Timestamp).sort_index().loc[:DAY]
                out[ccy] = (1 / series if name.startswith('RXI$US') else series)
            node.clear()
    out['USD'] = pd.Series(1., index=pd.DatetimeIndex(sorted(set().union(*(s.index for s in out.values())))))
    return out


@lru_cache
def ecb(ccy):
    url = ECB + f'EXR/D.{ccy}.EUR.SP00.A?format=csvdata'
    x = pd.read_csv(_read_curve(url), index_col='TIME_PERIOD')
    if x.index.has_duplicates or set(x.CURRENCY) != {ccy}:
        raise ValueError('Unexpected ECB reference observations')
    s = pd.to_numeric(x.OBS_VALUE).dropna().rename(index=pd.Timestamp).sort_index().loc[:DAY]
    return s, url


def fixes(symbol):
    """Keep a single fixing basis. Where multiple are needed join on an
    overlap day within 0.5%. No mismatched-clock currency divisions.
    """
    a, b = symbol[:3], symbol[3:]
    fed, links = h10(), []
    paths = []
    if a in fed and b in fed:
        x = (fed[b] / fed[a]).dropna()
        h = pd.DataFrame(dict(close=x, clock='US', src='Fed noon', segment='FedNoon'))
        paths.append(h)
        links.append(reference.H10)
    if symbol in ECB_PAIRS:
        q, url = ecb(b)
        links.append(url)
        if a == 'USD':
            p, url = ecb(a)
            q = (q / p).dropna()
            links.append(url)
        elif a != 'EUR':
            raise ValueError('Unspecified euro reference conversion')
        # The ECB BRL fixing on 11 Feb 2000 differs by >15% from the Fed
        # cross that date. Do not replace it with a different cut.
        if b == 'BRL' and paths:
            conflicts = (q / paths[0].close - 1).abs().dropna()
            q = q.drop(index=conflicts.index[conflicts > .15])
        paths.append(pd.DataFrame(dict(close=q, clock='EUROPE', src='ECB fix', segment='ECB')))
    if not paths:
        return empty(), links
    frame = paths[0]
    for recent in paths[1:]:
        frame = prefix(frame, recent, symbol)
    return frame, links


def prefix(earlier, newer, symbol):
    if newer.empty:
        return earlier
    if earlier.empty or earlier.index[0] >= newer.index[0]:
        return newer
    segments.compare(symbol, earlier.segment.iloc[-1], newer.segment.iloc[0], earlier.close, newer.close)
    gap = (earlier.close / newer.close - 1).abs().dropna().iloc[:60]
    match = gap.index[gap <= .005]
    if not len(match):
        raise ValueError('No common day within 0.5%')
    boundary = match[0]
    return pd.concat([earlier.loc[earlier.index < boundary], newer.loc[boundary:]])


ECB_PAIRS = set('USDBRL USDINR USDCNY USDMYR USDHUF USDIDR USDPHP EURBRL EURINR EURHUF EURKRW USDKRW'.split())
YH_PAIRS = set('USDKRW USDTWD EURKRW EURBRL USDTHB'.split())


def ny_legs(symbol, native):
    """Combine only simultaneous observed closes. Never combine daily extremes."""
    left, right = symbol[:3], symbol[3:]
    if symbol == 'USDHUF':
        return (native['EURHUF'].close / native['EURUSD'].close).dropna(), ['EURHUF', 'EURUSD']
    if 'USD' in symbol or symbol in YH_PAIRS:
        return pd.Series(dtype=float), []
    symbols = []
    legs = []
    for ccy in (left, right):
        sym = 'USD' + ccy if 'USD' + ccy in native else ccy + 'USD'
        symbols.append(sym)
        x = native[sym].close
        legs.append(x if sym.startswith('USD') else 1 / x)
    return (legs[1] / legs[0]).dropna(), symbols


def stable_history(x, symbol, fixings):
    reasons = []
    reference = x.close
    if 'USD' in symbol:
        reference = fixings.get(symbol.replace('USD', ''), reference)
    runs = reference.groupby(reference.ne(reference.shift()).cumsum()).transform('size')
    fixed = reference.index[runs.ge(60)]
    if len(fixed) and fixed[-1] >= x.index[0]:
        x = x.loc[x.index > fixed[-1]]
        reasons.append(f'60+ identical fixings, exclude through {fixed[-1].date()}')
    gaps = x.index.to_series().diff().dt.days
    if (gaps > 25).any():
        first = gaps.index[gaps > 25][-1]
        x = x.loc[first:]
        reasons.append(f'Restart after {gaps.loc[first]:.0f}-day gap')
    return x, reasons


def corroborate_dollars(native):
    """Only change a missing or inconsistent direct USD close when three
    distinct same-vendor, same-hour currency triangles independently agree.
    A real route nearest their median is retained, with no candle bounds.
    """
    repairs = {}
    legs = {s.replace('USD', ''): s for s in native if 'USD' in s and s not in YH_PAIRS}

    def quote_to_dollar(ccy):
        sym = legs[ccy]
        return native[sym].close if sym.endswith('USD') else 1 / native[sym].close

    fill = {}
    for ccy, symbol in sorted(legs.items()):
        direct = native[symbol].close
        if direct.empty:
            continue
        paths = {}
        for other in sorted(legs):
            if ccy + other in native:
                p = native[ccy + other].close
            elif other + ccy in native:
                p = 1 / native[other + ccy].close
            else:
                continue
            equivalent = p * quote_to_dollar(other)
            paths[other] = equivalent if symbol.endswith('USD') else 1 / equivalent
        if len(paths) < 3:
            continue
        panel = pd.DataFrame(paths).sort_index().loc[direct.index[0]:direct.index[-1]]
        median = panel.median(axis=1)
        anchor = direct.reindex(panel.index)
        dev = panel.div(median, axis=0).sub(1).abs()
        support = dev.le(.0015).sum(axis=1)
        keep = support.ge(3) & (anchor.isna() | (anchor / median - 1).abs().gt(.005))
        if keep.any():
            selected = dev.loc[keep].idxmin(axis=1)
            # Prefer the liquid EUR parity for the verified Jan 2026
            # CNH interruption when all three agree with it.
            if symbol == 'USDCNH' and 'EUR' in dev.columns:
                selected.loc[dev.loc[keep, 'EUR'].le(.0015)] = 'EUR'
            fill[symbol] = pd.Series({d: panel.loc[d, route] for d, route in selected.items()})
    for symbol, series in fill.items():
        x = native[symbol].reindex(native[symbol].index.union(series.index)).copy()
        x.loc[series.index, 'close'] = series
        x.loc[series.index, 'clock'] = 'FX'
        x.loc[series.index, ['high', 'low']] = np.nan
        native[symbol] = x
        repairs[symbol] = series.index
    return repairs


def fx_rows(native):
    repairs = corroborate_dollars(native)
    for s in sorted(YH_PAIRS):
        native[s] = hourly(s)
    for symbol, direct in sorted(native.items()):
        actual = direct.copy()
        yahoo_hourly = symbol in YH_PAIRS
        label = 'Yahoo hourly' if yahoo_hourly else 'Dukascopy BID'
        refs, urls = fixes(symbol)
        actual['src'] = label
        if symbol in repairs:
            actual.loc[repairs[symbol], 'src'] = 'NY corroborated'
        cross, symbols = ny_legs(symbol, native)
        if not cross.empty:
            gaps = (actual.close / cross - 1).abs().dropna()
            if len(gaps) > 30 and gaps.median() > .01:
                raise ValueError(f'{symbol} mismatched dollar legs')
            # Quarantine gross identity failures in a direct quote. Use only
            # real contemporaneous legs in its place.
            conflicts = gaps.index[gaps > .005]
            if symbol == 'EURHUF':
                # USDHUF itself can be built from EURHUF / EURUSD. Anchor
                # EURHUF to its longer direct NY series on disagreements
                # so the pair cannot simultaneously substitute each other.
                actual.loc[conflicts, ['high', 'low']] = np.nan
            else:
                actual = actual.drop(index=conflicts)
            additional = cross.loc[~cross.index.isin(actual.index)]
            if not additional.empty:
                complement = pd.DataFrame(dict(close=additional, clock='FX', src='NY cross'))
                actual = pd.concat([actual, complement]).sort_index() if len(actual) else complement
        if len(actual) and (DAY - actual.index[-1]).days > 7:
            # No fresh NY continuation. Retain the continuous reference cut.
            actual = empty()
        if len(actual):
            gaps = actual.index.to_series().diff().dt.days
            # Keep the pre-gap reference history rather than linking across
            # a dealer outage of weeks or years.
            if (gaps > 20).any():
                start = gaps.index[gaps > 20][-1]
                actual = actual.loc[start:]
        actual['segment'] = 'YahooNY' if yahoo_hourly else 'DukaNY'
        x = prefix(refs, actual, symbol)
        x = x.loc[~fx_closed(x.index)].copy()
        # Long flat runs are unsuitable for a 60-session scale. Check the
        # original dollar fixing too, since dividing two rounded euro rates
        # can introduce artificial noise into a pegged currency.
        x, trims = stable_history(x, symbol, h10())
        if symbol in ('EURHUF', 'USDHUF'):
            trims.append('EURHUF direct anchor on NY parity conflicts')
        if symbol.endswith('BRL'):
            trims.append('11 Feb 2000 quarantined, ECB versus H.10 discrepancy over 15%')
        if x.index[0] < segments.FLOOR:
            trims.append(f'Earlier observations from {x.index[0].date()}, common study floor 1975')
            x = x.loc[segments.FLOOR:].copy()
        if x.empty or (x.close <= 0).any() or x.index.to_series().diff().dt.days.max() > 25:
            raise ValueError(f'Unusable history for {symbol}')
        x['value'] = x.close
        labels = x.src.value_counts()
        clocks = []
        if label in labels:
            clocks.append(label + ' at NY 17:00')
            urls.append(YAHOO + quote(symbol + '=X', safe='') if yahoo_hourly else duka_url(symbol))
        if 'NY corroborated' in labels:
            clocks.append('Dukascopy NY 17:00 via confirmed triangles')
        if 'NY cross' in labels:
            clocks.append('NY 17:00 via ' + ' and '.join(symbols))
            for leg in symbols:
                urls.append(YAHOO + quote(leg + '=X', safe='') if leg in YH_PAIRS else duka_url(leg))
        if 'Fed noon' in labels:
            clocks.append('Fed H.10 noon NY')
        if 'ECB fix' in labels:
            clocks.append('ECB EXR')
        tally = trims.copy()
        for tag, count in labels.items():
            obs = x.index[x.src == tag]
            tally.append(f'{tag} {count} ({obs[0].date()} to {obs[-1].date()})')
        yield store(symbol, x, ' + '.join(clocks), ', '.join(tally), urls)


def build():
    segments.SEGMENTS.clear()
    segments.OVERLAP.clear()
    rows = list(rate_rows())
    segments.rate_ratios()
    for symbol in ('XAGUSD', 'XAUUSD'):
        rows.append(metal(symbol))
    for symbol in sorted(TICKERS):
        rows.append(exchange(symbol))
    native = {s: bid(s) for s, item in universe().items() if item['instrumentType'] == 'spot_fx'}
    rows.extend(fx_rows(native))
    for symbol in sorted(set(universe()) - {row['market'] for row in rows}):
        rows.append(unavailable(symbol))
    if {r['market'] for r in rows} != set(universe()):
        raise ValueError('Unmatched market')
    write(rows)
    segments.save()
    pd.DataFrame(list(RECEIPTS.values())).sort_values('url').to_csv(OUT / 'input_receipts.csv', index=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefetch', action='store_true', help='warm the public market cache concurrently')
    args = parser.parse_args()
    if args.prefetch:
        download()
    build()
