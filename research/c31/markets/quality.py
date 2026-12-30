"""Price-free coverage and timing ledgers. Run only after the design is frozen."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from .benchmarks import FILES
from .cash import csv_archive, VND_FX
from .instruments import (EXTRA_FX, FULL, FUTURES, FX, MANAGED, OHLC, RATES,
                          SHARED, category)

HERE = Path(__file__).resolve().parent
COST_DOCS = {
    'AQR B1': 'https://www.aqr.com/-/media/AQR/Documents/Insights/Journal-Article/AQR-JPM-Fall-2017.pdf',
    'BIS': 'https://www.bis.org/publications/foreign-exchange-markets-asia-pacific.pdf',
    'Galati': ('https://www.bis.org/publications/working-paper-93-trading-volumes-volatility-and-'
               'spreads-foreign-exchange-markets-evidence-emerging-market-countries.pdf'),
}
CUT = pd.Timestamp('2026-12-25')


def observed_z(ticker, x):
    """The scale is entirely pre-session. Missing days never become zero moves."""
    start = x.source.ne(x.source.shift()) | x.index.to_series().diff().dt.days.gt(7)
    if ticker in RATES:
        change, floor, units = x.close.diff(), .25, 'bp'
    elif ticker in FUTURES:
        scale = x.front.abs().shift().clip(lower=1.)
        change, floor, units = 100 * x.close.diff() / scale, .05, '% prior absolute front'
    else:
        move = (100 * np.log(x.close)).diff()
        change = -move if ticker in FX + EXTRA_FX and ticker.startswith('USD') else move
        floor = .01 if ticker in FX and ticker not in MANAGED else .05
        units = 'log %'
    change = change.where(~start)
    before = 1.2533 * change.abs().rolling(21, min_periods=21).mean().shift()
    return change / before.clip(lower=floor), before.lt(floor), units, floor


def clock_fields(label):
    """Convert local reference to minutes from UTC midnight of each session label."""
    if label == 'LON00_proxy':
        zone, hour, minute = 'Europe/London', 0, 0
    elif label.startswith('NY'):
        zone, hour, minute = 'America/New_York', int(label[2:4]), 0
    else:
        wall, zone = label.split(' ')
        hour, minute = map(int, wall.split(':'))
    result = {'zone': zone, 'time_local': f'{hour:02}:{minute:02}'}
    for month, key in ((1, 'jan'), (7, 'jul')):
        d = pd.Timestamp(year=2026, month=month, day=15)
        t = d.replace(hour=hour, minute=minute).tz_localize(zone).tz_convert('UTC')
        mins = int((t.tz_localize(None) - d).total_seconds() / 60)
        result[key + '_minutes'] = mins
        result[key + '_utc'] = t.strftime('%H:%M')
        result[key + '_day_offset'] = mins // 1440
    return result


def metrics(symbol, x, digest):
    analysis = x.loc[x.clock.str.startswith('NY')] if symbol in FX + EXTRA_FX else x
    z, bound, units, floor = observed_z(symbol, analysis)
    late = analysis.index.year >= 2019
    full = x[OHLC].notna().all(axis=1)
    terminal = x.clock.eq('NY17')
    strict = terminal & x.stale.eq(0)
    return dict(
        market=symbol, shared=int(symbol in SHARED), asset=category(symbol),
        first=x.index[0].date(), last=x.index[-1].date(), lag_calendar_days=(CUT - x.index[-1]).days,
        closes=len(x), complete_ohlc=int(full.sum()),
        first_study=analysis.index[0].date(), study_closes=len(analysis),
        study_complete_ohlc=int(analysis[OHLC].dropna().shape[0]),
        terminal_hour=int(terminal.sum()), fresh_terminal=int(strict.sum()),
        earlier_cut=int(x.clock.str.endswith('_last').sum()),
        repeats=int(analysis.stale.sum()), london_proxy=int(x.clock.eq('LON00_proxy').sum()),
        no_active_quote=int(analysis.fresh_clock.isna().sum()),
        home_closed=analysis.home_closed.sum(min_count=1),
        floor=floor, unit=units, floor_binds=int(bound.sum()),
        n_z_early=z[~late].count(), big_early=int(z[~late].abs().ge(2).sum()),
        n_z_late=z[late].count(), big_late=int(z[late].abs().ge(2).sum()), sha256=digest)


def vnd_check(readers, vnd):
    """Separate VN dong archive. No ECB or H.10 daily series for this check."""
    ref = csv_archive(readers.other_fetch.get, VND_FX, '%Y-%m-%d')
    b, a = readers.fx_bars, readers.fx_sources
    raw = b.yahoo_raw('USDVND', False)
    hours = vnd.loc[vnd.source.eq('YahooH')]
    ix = pd.bdate_range(b.START, b.END)
    fields = {'Yahoo close': raw.close, 'Yahoo open': raw.open,
              'Yahoo HL midpoint': (raw.high + raw.low) / 2, 'Yahoo H1 last': hours.close}
    benchmark = np.log(ref.close.reindex(ix)).diff().clip(-.05, .05)
    for label, v in fields.items():
        series = np.log(v.reindex(ix).where(lambda x: x > 0)).diff().clip(-.05, .05)
        for period, mask in [('2000-09', ix.year < 2010), ('2010', ix.year == 2010),
                             ('2011-18', (ix.year > 2010) & (ix.year < 2019)), ('2019-26', ix.year >= 2019)]:
            row = a.corr_shift(series, benchmark, mask)
            if row['n_same'] >= 30:
                a.DIAGNOSTICS.append(dict(symbol='USDVND', field=label,
                                          reference='USD_VND public archive', period=period, **row))


def receipt_rows(readers):
    for url in COST_DOCS.values():
        body = readers.other_fetch.get(url)
        if not body.startswith(b'%PDF'):
            raise ValueError('Unexpected document for costs')
    for group, receipts in [('FX/spot', readers.fx_fetch.RECEIPTS), ('cash/futures', readers.other_fetch.RECEIPTS)]:
        for url, meta in sorted(receipts.items()):
            if meta.get('status', 200) != 200:
                raise ValueError('Non-success receipt')
            label = next((name for name, link in COST_DOCS.items() if url == link), group)
            yield dict(book=label, url=url, utc=meta.get('retrieved_utc') or meta['utc'], sha256=meta['sha256'])


def provenance(symbol, source, readers, vendor):
    if (symbol, source) in vendor:
        return vendor[symbol, source]
    if symbol in FILES:
        owner = FILES[symbol].split('/')[0]
        if source.startswith(owner + '_cash'):
            return 'Cash benchmark via ' + owner
    if symbol in RATES and (source.startswith('BBSIS_recent') or source.startswith('GJGB10')):
        return 'julesvntr BBSIS' if symbol == 'DE2Y' else 'GJGB10 via DarshitSarda'
    if symbol in RATES:
        return readers.other_sources.vendor(symbol, source)
    if source.startswith('YahooD'):
        return 'Yahoo daily London opening'
    if source == 'Yahoo':
        return 'Yahoo ' + readers.other_sources.TICKERS[symbol]
    names = {
        'DukaH': 'Dukascopy BID H1', 'DukaBI5': 'Dukascopy binary BID H1',
        'DukaCNH': 'Dukascopy BID H1', 'Yahoo_CNH_repair': 'Yahoo H1 verified by EUR and GBP cross routes',
        'HistData': 'HistData via scottmudge', 'OANDA': 'OANDA via bunqii',
        'YahooH': 'Yahoo FX H1', 'Yahoo_KOSDAQ': 'Yahoo ^KQ11',
        'Yahoo_H1_cash': 'Yahoo PSEI.PS' if symbol == 'PSEI' else 'Yahoo ^VNINDEX.VN',
        'VN_cash': 'VN Index via Nguyentandat29112005', 'PSE_cash': 'PSEi via alhtb',
        'PSE_early': 'PSEi via carlo01092', 'TOPIX_chart0': 'TOPIX via keroppa88',
        'NIFTY_early': 'Nifty 50 via fidamuneer', 'CSI_000300_cash': '000300 via zhangxuegel',
        'TPX_archive': 'TPX via DarshitSarda', 'SX5E_archive': 'SX5E via DarshitSarda',
        'CSI_Tencent': 'Tencent via sky910140', 'CSI_BaoStock': 'BaoStock via YellowPancake',
    }
    return names.get(source, source)


def write_ledgers(files, verify=False, directory=HERE):
    """Rebuilds may change wall-clock retrieval time. Everything else must agree."""
    payloads = {}
    for label, frame in files.items():
        if frame.empty or set(OHLC).intersection(frame.columns):
            raise ValueError(f'Unexpected audit content in {label}')
        path = directory / f'{label}.csv'
        payload = frame.to_csv(index=False, float_format='%.8g', lineterminator='\n').encode()
        if not verify:
            payloads[path] = payload
        elif label == 'sources':
            pd.testing.assert_frame_equal(pd.read_csv(path).drop(columns='utc'), frame.drop(columns='utc'))
        elif path.read_bytes() != payload:
            raise ValueError(f'Ledger mismatch in {label}')
    for path, payload in payloads.items():
        path.write_bytes(payload)


def publish_ledgers(readers, panel, digests, rolls, checks, inventory, *, verify=False):
    coverage, segments, stamps = [], [], []
    vendor = {(r['market'], r['segment']): r['vendor'] for r in inventory}
    for symbol in FULL:
        path = panel / f'{symbol}.csv'
        if sha256(path.read_bytes()).hexdigest() != digests[symbol]:
            raise ValueError(f'Changed market {symbol}')
        x = pd.read_csv(path, parse_dates=['date'], index_col='date', float_precision='round_trip')
        if symbol == 'USDVND':
            vnd_check(readers, x)
        coverage.append(metrics(symbol, x, digests[symbol]))
        first = x.source.ne(x.source.shift()) | x.index.to_series().diff().dt.days.gt(7)
        for block, part in x.groupby(first.cumsum(), sort=False):
            source = part.source.iloc[0]
            segments.append(dict(market=symbol, block=block, source=source,
                                 vendor=provenance(symbol, source, readers, vendor),
                                 first=part.index.min().date(), last=part.index.max().date(), n=len(part),
                                 complete_ohlc=part[OHLC].dropna().shape[0],
                                 max_step=int(part.index.to_series().diff().dt.days.fillna(0).max()),
                                 terminal_hour=part.clock.eq('NY17').sum(), repeats=part.stale.sum()))
        for label, part in x.groupby('clock'):
            stamps.append(dict(market=symbol, clock=label, n=len(part), **clock_fields(label)))
    times = pd.DataFrame(stamps).sort_values(['jan_minutes', 'market'])
    for month in ['jan', 'jul']:
        times[month + '_order'] = times[month + '_minutes'].rank(method='dense').astype(int)
    a = readers.fx_sources
    files = {'coverage': pd.DataFrame(coverage), 'segments': pd.DataFrame(segments), 'clocks': times,
             'rolls': pd.DataFrame(rolls), 'sources': pd.DataFrame(receipt_rows(readers)),
             'fx_dates': pd.DataFrame(a.DIAGNOSTICS), 'cash_dates': pd.DataFrame(checks),
             'fx_hour_checks': pd.DataFrame(a.ARCHIVE), 'fx_exceptions': pd.DataFrame(a.EVENTS)}
    write_ledgers(files, verify=verify)
