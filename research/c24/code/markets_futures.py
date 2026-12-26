"""C24 futures with dated legs or missing switch bridges. Raw candles only."""
from io import BytesIO

import numpy as np
import pandas as pd

from markets_io import (END, NY, PRICES, START, c18, check, daily_yahoo, fetch,
                        finish, github, session_frame, stamp, write)
from markets_cash import bell
from markets_rolls import FUTURES, planned_rolls
from analogs.markets import _curve, _SETTLE

TICKERS = {
    'BRENT': ('BZ=F', 'BZG27.NYM', 'GB'),
    'WTI': ('CL=F', 'CLG27.NYM', 'US'),
    'NATGAS': ('NG=F', 'NGF27.NYM', 'US'),
    'TTF': ('TTF=F', 'TTFF27.NYM', 'NL'),
    'GOLD': ('GC=F', 'GCG27.CMX', 'US'),
    'SILVER': ('SI=F', 'SIZ26.CMX', 'US'),
    'COPPER': ('HG=F', 'HGZ26.CMX', 'US'),
}
PST = ('https://raw.githubusercontent.com/pst-group/pysystemtrade/'
       'bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/')
ROLLS, AUDIT = [], []


def raw(ticker):
    """Check dated-delivery identity on original, unfiltered OHLCV."""
    y = fetch.yahoo(ticker)
    meta = y['meta']
    if (meta['instrumentType'] != 'FUTURE' or meta['exchangeTimezoneName'] != NY
            or meta['dataGranularity'] != '1d'):
        raise ValueError('Wrong exchange or interval for ' + ticker)
    when = pd.to_datetime(y['timestamp'], unit='s', utc=True)
    idx = when.tz_convert(NY).tz_localize(None).normalize()
    x = pd.DataFrame(y['indicators']['quote'][0], index=idx)
    return x.loc[~x.index.duplicated(keep='last')].sort_index().loc[START:END]


def recent(symbol, generic, dated, dates):
    """Validate the scheduled Dec-2026 front against the listed delivery."""
    x = raw(generic).reindex(dates[-65:])
    y = raw(dated).reindex(x.index)
    plan = planned_rolls(symbol)
    first = plan[plan <= END][-1]
    same = (x[PRICES+['volume']] - y[PRICES+['volume']]).abs().lt(.0001).all(axis=1)
    if not x.index[same].equals(x.loc[first:].index) or not same.any():
        raise ValueError('Front month switch contradicts ' + dated)
    prior = x.index[x.index.get_loc(first)-1]
    if not y.at[prior, 'close'] > 0:
        raise ValueError('No incoming settlement before ' + dated)
    AUDIT.append(dict(market=symbol, continuous=generic, dated=dated, expected_first=first.date(),
                      observed_first=x.index[same][0].date(), last=x.index[-1].date(), window=len(x),
                      matched_ohlcv=same.sum(), pair_as_of=prior.date()))
    return first, prior, y.at[prior, 'close']


def us_energy(symbol, x):
    class Store:
        def get(self, key, url):
            return fetch.get(url, timeout=120), url

    curve = _curve(Store(), symbol).loc[START:END]
    first = curve.f1.dropna()
    check(symbol, 'Yahoo front', 'EIA nearby', x.close, first, min_n=1250, limit=1)
    err = (x.close - first).abs().dropna()
    ok = err.le(.0051 if symbol == 'WTI' else .00051)
    if ok.tail(1250).mean() < .90:
        raise ValueError('Wrong nearby month in ' + symbol)
    # Use official settlement. Suppress an entire candle if its contract
    # cannot be corroborated within half a tick.
    early = x.reindex(first.index).copy()
    early.loc[~first.index.isin(ok.index[ok]), PRICES[:-1]] = np.nan
    early['close'] = first
    early['source'] = 'EIA F1 nearby settlement'
    return session_frame(pd.concat([early, x.loc[x.index > first.index[-1]]])), curve.dropna()


def pst(name):
    src = c18('BRENT_W.csv') if name == 'BRENT_W' else github(PST+name+'.csv')
    x = pd.read_csv(BytesIO(src), index_col=0, parse_dates=True)
    x = x.loc[(x.index == x.index.normalize() + pd.Timedelta(hours=23)) & (x.index.weekday < 5)].loc[START:END]
    x.index = x.index.normalize()
    if x.index.has_duplicates:
        raise ValueError('Ambiguous daily prices in ' + name)
    return x


def brent(x):
    """C18 nearby from contract IDs, before the archive moves further out."""
    d = pst('BRENT_W').loc[:'2011'].copy()
    for start, end, contract in [('2002-12-17', '2002-12-27', 20030200),
                                 ('2003-08-15', '2003-08-18', 20031000)]:
        window = d.loc[start:end]
        if window.empty or not window.PRICE_CONTRACT.eq(contract).all():
            raise ValueError('Unexpected Brent month')
        d.loc[start:end, ['CARRY', 'CARRY_CONTRACT']] = window[['PRICE', 'PRICE_CONTRACT']].to_numpy()
    if d.CARRY.isna().any():
        raise ValueError('Missing early Brent')
    early = pd.read_csv(BytesIO(c18('Brent05.csv')), index_col='Date')
    early.index = pd.to_datetime(early.index, format='%m/%d/%Y')
    early = early.rename(columns={'Price': 'Close'})
    early.columns = early.columns.str.lower()
    early = session_frame(early[PRICES])
    check('BRENT', 'C18 nearby', 'Brent05', d.CARRY, early.close, min_n=1500, limit=1)
    check('BRENT', 'C18 nearby', 'Yahoo BZ=F', d.CARRY, x.close, min_n=1000, limit=1)
    early = early.reindex(d.index)
    early.loc[~early.close.sub(d.CARRY).abs().le(.0051), PRICES[:-1]] = np.nan
    early['close'] = d.CARRY
    early['source'] = 'PST dated Brent and matched Brent05 candles'
    # Settlement labels, not a trading rule. The calendar predictor is separate.
    changes = d.CARRY_CONTRACT.ne(d.CARRY_CONTRACT.shift())
    changes.iloc[0] = False
    if not (d.CARRY_CONTRACT[changes] == d.PRICE_CONTRACT.shift()[changes]).all():
        raise ValueError('Missing incoming dated leg')
    pairs = d.PRICE.shift()[changes]
    return pd.concat([early, x.loc['2012':]]), pairs


def matching_metal(symbol, x, switches):
    """Use only a positive identification of BOTH contracts. The multiple
    price archive often holds a more distant contract, unsuitable for this.
    """
    d = pst(symbol)
    quotes = pd.concat([d[[f, f+'_CONTRACT']].set_axis(['price', 'code'], axis=1)
                        for f in ('CARRY', 'PRICE', 'FORWARD')]).dropna()
    s = quotes.groupby([quotes.index, 'code']).price
    if s.nunique().max() > 1:
        raise ValueError('Multiple prices for the same delivery')
    matrix = s.first().unstack()
    pairs = {}
    tested = 0
    for date in switches:
        prior = x.index[x.index.get_loc(date)-1]
        if prior not in matrix.index or date not in matrix.index:
            continue
        tested += 1
        before = matrix.loc[prior].dropna()
        after = matrix.loc[date].dropna()
        a = before.index[(before-x.at[prior, 'close']).abs().lt(.0001)]
        b = after.index[(after-x.at[date, 'close']).abs().lt(.0001)]
        if len(a) == len(b) == 1 and b[0] in before.index and b[0] > a[0]:
            pairs[date] = before[b[0]]
    if not tested:
        raise ValueError('No metal overlap')
    return pairs


def switch_dates(symbol, idx, brent_pairs):
    """Match planned dates to the first quoted session. Early Brent uses
    the actual dated contract transition. Neither method inspects returns.
    """
    plan = planned_rolls(symbol)
    dates = {}
    if symbol == 'BRENT':
        near = plan.get_indexer(brent_pairs.index, method='nearest', tolerance=pd.Timedelta(days=7))
        if (near < 0).any():
            raise ValueError('Unexpected Brent contract roll')
        dates = dict(zip(brent_pairs.index, plan[near]))
        plan = plan[plan.year >= 2012]
    for day in plan[(plan > idx[0]) & (plan <= idx[-1])]:
        first = idx[idx.searchsorted(day)]
        if first in dates or (first-day).days > 7:
            raise ValueError('Bad roll calendar')
        dates[first] = day
    return dates


def links(symbol, x, latest, curve=None, brent_pairs=None):
    """Store adjustments on the incoming date only. Undefined where no
    simultaneous legs exist, never inferred from the opening gap.
    """
    dates = switch_dates(symbol, x.index, brent_pairs)
    matches = {}
    if symbol in ('SILVER', 'GOLD', 'COPPER'):
        matches = matching_metal(symbol, x, dates)
    x['roll'] = 0
    x['prev_adjust'] = 0.
    x['break'] = False
    for date, planned in dates.items():
        prior = x.index[x.index.get_loc(date)-1]
        old = x.at[prior, 'close']
        method, incoming = 'omitted bridge', None
        if date == latest[0]:
            if prior != latest[1]:
                raise ValueError('Missing prior settlement')
            method, incoming = 'Yahoo dated pair', latest[2]
        elif curve is not None and prior in curve.index:
            if abs(old-curve.at[prior, 'f1']) > 1e-7:
                raise ValueError('EIA front mismatch')
            method, incoming = 'EIA F1/F2', curve.at[prior, 'f2']
        elif brent_pairs is not None and date in brent_pairs.index:
            method, incoming = 'PST Brent dated pair', brent_pairs[date]
        elif date in matches:
            method, incoming = 'PST metals dated pair', matches[date]
        x.at[date, 'roll'] = 1
        if incoming is None:
            # Level features must not jump across an unknown spread either.
            # The segment break makes the return missing (never zero).
            x.at[date, 'break'] = True
            x.at[date, 'prev_adjust'] = x.at[date, 'close'] - old
        elif np.isfinite(incoming):
            x.at[date, 'prev_adjust'] = incoming-old
        else:
            raise ValueError('Missing paired settlement')
        ROLLS.append(dict(market=symbol, planned=planned.date(), date=date.date(), prior=prior.date(),
                          paired_as_of=prior.date() if incoming is not None else '', method=method))
    return x


def settle(symbol, x):
    if symbol == 'TTF':
        zone = 'Europe/London'
        early = bell('XLON', x.index, zone, '16:30').lt('16:00')
        cut = np.where(early, '12:30', '16:30')
    else:
        zone = NY
        minute = _SETTLE['SILVER_FUT' if symbol == 'SILVER' else symbol]
        early = bell('XNYS', x.index, NY, '16:00').lt('16:00')
        cut = np.where(early, '12:30', f'{minute//60:02d}:{minute%60:02d}')
    return stamp(x, x.source, zone, cut)


def futures():
    for symbol in FUTURES:
        ticker, dated, country = TICKERS[symbol]
        x = daily_yahoo(ticker, 'FUTURE', negative_ok=symbol == 'WTI')
        x['source'] = 'Yahoo ' + ticker
        latest = recent(symbol, ticker, dated, x.index)
        curve = brent_pairs = None
        if symbol in ('WTI', 'NATGAS'):
            x, curve = us_energy(symbol, x)
        elif symbol == 'BRENT':
            x, brent_pairs = brent(x)
        x = settle(symbol, links(symbol, x, latest, curve, brent_pairs))
        finish(symbol, 'commodity', country, x, ' / '.join(x.source.unique()))
    write('roll_days', pd.DataFrame(ROLLS))
    write('roll_checks', pd.DataFrame(AUDIT))
