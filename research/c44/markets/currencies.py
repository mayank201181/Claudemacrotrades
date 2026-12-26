"""17:00 New York sessions, independent label diagnostics and sparse FX coverage."""
from __future__ import annotations

from hashlib import sha256
import json
from urllib.parse import quote, urlencode

import numpy as np
import pandas as pd

from hybrid import duka_guard
from .readers import NY, OHLC, cached

# Active blocks documented by C28 and C31. Other earlier daily histories
# either close at another time or contain isolated placeholders.
PREFIX = {'USDNOK': '2003-08-04', 'USDSEK': '2003-08-04', 'USDSGD': '2004-11-16',
          'USDZAR': '2004-11-16', 'USDBRL': '2011-10-03'}
SPARSE = ('INR', 'IDR', 'MYR', 'PHP', 'BRL', 'TWD', 'KRW')


def prefix(root, symbol, fx, receipts, offline):
    # C28 chart. One backwards page covers the entire required block.
    end = '2026-12-25' if symbol == 'USDBRL' else '2005-07-01'
    cursor = int(pd.Timestamp(end, tz='UTC').timestamp()) * 1000
    url = 'https://freeserv.dukascopy.com/2.0/index.php?' + urlencode(dict(
        path='chart/json3', instrument='USD/' + symbol[3:], offer_side='BID',
        interval='1HOUR', time_direction='P', last_update=cursor, limit=30000,
        splits='true', stocks='true', jsonp='a45'))
    base = root / 'prefix' / 'raw' / 'fx' / 'freeserv.dukascopy.com'
    raw = cached(base, sha256(url.encode()).hexdigest(), url, receipts, offline,
                 Referer='https://freeserv.dukascopy.com/').strip()
    if not (raw.startswith(b'a45(') and raw.endswith(b');')):
        raise ValueError('Unexpected chart envelope')
    with duka_guard.capture():
        rows = duka_guard.chart(symbol, json.loads(raw[4:-2]))
    x = pd.DataFrame(rows, columns=['stamp', *OHLC, 'volume'])
    x.index = pd.to_datetime(x.pop('stamp'), unit='ms', utc=True)
    x = x.loc[x.high.gt(x.low), OHLC].sort_index()
    if x.index.has_duplicates or x.empty:
        raise ValueError('Missing or duplicate BID hours for ' + symbol)
    final = '2012-12-31' if symbol == 'USDBRL' else '2004-12-31'
    panel = fx._hour_days(x).loc[PREFIX[symbol]:final]
    if panel.empty or (panel.index[0] - pd.Timestamp(PREFIX[symbol])).days > 7:
        raise ValueError('Insufficient Dukascopy prefix for ' + symbol)
    return panel.assign(segment='Dukascopy')


def cross_hours(root, pair, fx, receipts, offline):
    folder = root / 'fx-cross'
    folder.mkdir(exist_ok=True)
    name = fx._vendor_file(pair, '1h')
    url = fx.YH + quote(fx._symbol(pair), safe='') + '?interval=1h&range=730d'
    if not offline and not (folder / name).exists():
        fx._get(folder, name, url)
    raw = (folder / name).read_bytes()
    row = json.loads((folder / (name + '.meta')).read_text())
    if (row['status'] != 200 or row['url'] != url or row['sha256'] != sha256(raw).hexdigest()
            or row['bytes'] != len(raw)):
        raise ValueError('Hourly cross receipt mismatch')
    receipts[url] = row
    return fx._hour_days(fx._yahoo(folder, pair, '1h')).close


def routes(cc):
    # The EUR/PHP archive was unavailable. Never relax the 3-route minimum.
    return ('GBP', 'AUD') if cc == 'PHP' else ('EUR', 'GBP', 'AUD')


def consistent_marks(paths):
    """C24 agreement rule. No high/low inference and no time substitution."""
    median = paths.median(axis=1)
    dist = paths.div(median, axis=0).sub(1).abs()
    valid = dist.le(.0015).sum(axis=1).ge(3)
    near = dist.loc[valid].idxmin(axis=1)
    return pd.Series({d: paths.at[d, col] for d, col in near.items()}, dtype=float)


def crossings(cc, close):
    paths = {p: close(p + cc) / close(p + 'USD') for p in routes(cc)}
    paths['JPY'] = close('USDJPY') / close(cc + 'JPY')
    paths['SGD'] = close('USDSGD') * close('SGD' + cc)
    return consistent_marks(pd.DataFrame(paths))


def partial_bars(frame, hours):
    """Only an observed, fresh 16:00–17:00 hour can end a direct H1 candle."""
    wall = hours.index.tz_convert(NY).tz_localize(None)
    group = hours.groupby((wall + pd.Timedelta(hours=7)).normalize())
    day = group.agg(open=('open', 'first'), high=('high', 'max'), low=('low', 'min'),
                    close=('close', 'last'), n=('close', 'size'))
    suspect = ((hours.high > 1.02 * hours[['open', 'close']].max(axis=1)) |
               (hours.low < .98 * hours[['open', 'close']].min(axis=1)))
    bad = (wall[suspect] + pd.Timedelta(hours=7)).normalize()
    day = day.reindex(frame.index)
    add = (frame.high.isna() & day.n.ge(6) & day.close.eq(frame.close) &
           day.high.gt(day.low) & ~day.index.isin(bad))
    frame.loc[add, OHLC[:3]] = day.loc[add, OHLC[:3]]
    return frame.assign(partial=add)


def load_fx(root, r, receipts, offline):
    fx = r.fx
    if not offline:
        fx.fetch(root)
    receipts.update({d['url']: d for d in fx.receipts(root).to_dict('records')})
    cross_cache = {}

    def close(pair):
        if pair not in cross_cache:
            cross_cache[pair] = cross_hours(root, pair, fx, receipts, offline)
        return cross_cache[pair]

    out = {}
    for symbol in fx.PAIRS:
        spans = []
        for source, x in fx._parts(fx._root(root), symbol):
            if source == 'OANDA':
                x = x.loc['2005-01-01':]   # isolated prints before dense NY bars
            if x.empty:
                continue
            if symbol[3:] in SPARSE:
                raw = fx._yahoo(fx._root(root), symbol, '1h')
                hours = raw.loc[fx._valid(raw) & raw.high.gt(raw.low)]
                x = partial_bars(x.copy(), hours)
                extra = crossings(symbol[3:], close)
                additions = extra.loc[~extra.index.isin(x.index)]
                x = x.reindex(x.index.union(additions.index)).sort_index()
                x.loc[additions.index, 'close'] = additions
                x['cross'] = x.index.isin(additions.index)
            spans.append(x.assign(segment=source))
        if symbol in PREFIX:
            spans.insert(0, prefix(root, symbol, fx, receipts, offline))
        panel = pd.concat(spans, verify_integrity=True).sort_index()
        if not fx._calendar(panel.index).all():
            raise ValueError('Invalid FX session for ' + symbol)
        out[symbol] = panel
    return out


def clock_diagnostics(root, r, frames):
    """Label checks do not alter dates or admissions. Never shift a price to fit."""
    fx, cache = r.fx, r.fx._root(root)
    rows = []
    references = fx._reference(cache)
    for pair in fx.PAIRS:
        name, reference = (('OANDA NY 17', fx._broker(cache, pair).close.loc['2005':])
                           if pair in fx.BROKERS else references[pair])
        daily = fx._yahoo(cache, pair, '1d')
        series = {'daily close': daily.close, 'daily midpoint': (daily.high + daily.low) / 2}
        panel = frames[pair]
        series['H1 NY 17 including verified crosses'] = panel.loc[panel.segment.eq('Yahoo hourly'), 'close']
        for field, x in series.items():
            for label, start, end in [('through 2018', fx.START, '2018-12-31'),
                                      ('2019-2026', '2019-01-01', fx.END)]:
                if field.startswith('H1'):
                    if label == 'through 2018':
                        continue
                    # Overlap against OANDA requires pre-splice H1 values.
                    if pair in fx.BROKERS:
                        x = fx._hour_days(fx._yahoo(cache, pair, '1h')).close
                rows.append(dict(market=pair, yahoo=field, period=label, reference=name,
                                 **fx._alignment(x, reference, start, end)))
    return pd.DataFrame(rows)
