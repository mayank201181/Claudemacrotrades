"""Published market segments, same-date basis checks and ranges for rate proxies."""
from hashlib import sha256
from io import BytesIO
from urllib.parse import quote

import numpy as np
import pandas as pd

from source_fetch import AS_OF, BARS, OUT, get, yahoo

FLOOR = pd.Timestamp('1975-01-01')
LBMA_REV = 'a6ba656e060e0b3a7fb3176d52de5a8bfe7b9c74'
LBMA = ('https://raw.githubusercontent.com/unbalancedparentheses/forex-centuries/'
        + LBMA_REV + '/data/sources/lbma/lbma_{}_daily.csv')
LONDON = {
    'GOLD_FUT': ('gold', 'gold_pm_usd', '86057834bd6fca539749f150a42255e28c4cf0fac2935b265b1c13e826fb24d9'),
    'SILVER_FUT': ('silver', 'silver_usd', '1d961e11f3cb7b07cbf9e8331998683521d7a575f6b93d2e4e0a8de414d2c2ef'),
}
EXPLAIN = {
    'LBMA': 'London USD fixing, gold PM or silver noon',
    'Yahoo': 'Yahoo exchange daily close',
    'EIA': 'EIA NYMEX F1 settlement',
    'FedNoon': 'Federal Reserve H.10 noon New York fixing',
    'ECB': 'ECB euro reference fixing',
    'DukaNY': 'Dukascopy BID at 17:00 New York, direct or synchronous legs',
    'YahooNY': 'Yahoo observed hour ending at 17:00 New York',
    'Treasury': 'US Treasury par curve',
    'Treasury1': 'US Treasury par curve before 30Y suspension',
    'FedH15': 'Federal Reserve H.15 constant maturity',
    'SpotNY': 'Dukascopy hourly spot BID, including identified short days',
}
SEGMENTS = []
OVERLAP = {}


def compare(symbol, earlier, newer, a, b, *, bp=False):
    """Absolute same-day differences. No returns, calendar leads or lags."""
    diff = ((b - a) if bp else (b / a - 1) * 100).abs().replace([np.inf, -np.inf], np.nan).dropna()
    if diff.empty:
        raise ValueError('No overlap between ' + earlier + ' and ' + newer)
    OVERLAP[(symbol, earlier, newer)] = dict(
        overlap_n=len(diff), overlap_start=diff.index.min().date(), overlap_end=diff.index.max().date(),
        gap_unit='bp' if bp else 'pct', median_gap=round(diff.median(), 6),
        mean_gap=round(diff.mean(), 6), p95_gap=round(diff.quantile(.95), 6))


def prepend_fix(symbol, frame):
    metal, col, digest = LONDON[symbol]
    url = LBMA.format(metal)
    raw = get(url)
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Different LBMA archive')
    fix = pd.read_csv(BytesIO(raw), index_col='date', parse_dates=['date'])[col].sort_index().dropna()
    weekend = list(fix.index[fix.index.weekday >= 5].strftime('%Y-%m-%d'))
    expected = ['1983-02-05'] if metal == 'silver' else []
    if weekend != expected or fix.index.has_duplicates:
        raise ValueError('Unexpected LBMA calendar')
    fix = fix.loc[fix.index.weekday < 5]
    compare(symbol, 'LBMA', 'Yahoo', fix, frame.close)
    if OVERLAP[symbol, 'LBMA', 'Yahoo']['median_gap'] > 2 or (fix <= 0).any():
        raise ValueError('Check London fixing units')
    first = frame.index.min()
    if first != pd.Timestamp('2000-08-30'):
        raise ValueError('Unexpected first futures close')
    fix = fix.loc[fix.index < first]
    london = pd.DataFrame(dict(close=fix, value=fix, segment='LBMA', clock='EUROPE'))
    return pd.concat([london, frame]), url


def report(symbol, x, source):
    """One record per continuous supplier and fixing basis in the study."""
    order = x.segment[x.segment.ne(x.segment.shift())]
    if order.duplicated().any() or x.segment.isna().any():
        raise ValueError('Repeated or missing basis in ' + symbol)
    previous = ''
    chunks = []
    for tag, frame in x.groupby('segment', sort=False):
        start, end = frame.index.min().date(), frame.index.max().date()
        chunks.append(f'{tag} {start}..{end}')
        gap = OVERLAP.get((symbol, previous, tag), {})
        if previous and not gap and previous != 'Treasury1':
            raise ValueError(f'Unchecked join {symbol} {previous} {tag}')
        SEGMENTS.append(dict(market=symbol, segment=tag, start=start, end=end, n=len(frame),
                             candles=frame.high.notna().sum(),
                             basis=EXPLAIN.get(tag, source), compared_with=previous if gap else '', **gap))
        previous = tag
    return ' | '.join(chunks)


def save():
    table = pd.DataFrame(SEGMENTS).sort_values(['market', 'start'])
    table['overlap_n'] = table.overlap_n.astype('Int64')
    table.to_csv(OUT / 'source_segments.csv', index=False)


def rate_ratios():
    """Calibrate a class multiple from independent US yield-index candles.

    Leave the actual Treasury tape untouched. Do not construct highs on a
    spread from extrema on two different legs or at two different times.
    """
    result = []
    for tenor, ticker in [(5, '^FVX'), (10, '^TNX'), (30, '^TYX')]:
        doc = yahoo(ticker)
        meta = doc['meta']
        if meta['instrumentType'] != 'INDEX' or meta['dataGranularity'] != '1d':
            raise ValueError('Expected a daily yield index')
        stamps = pd.to_datetime(doc['timestamp'], unit='s', utc=True)
        idx = stamps.tz_convert(meta['exchangeTimezoneName']).tz_localize(None).normalize()
        x = pd.DataFrame(doc['indicators']['quote'][0], index=idx).sort_index()
        x = x.loc[(x.index.weekday < 5) & ~x.index.duplicated(keep='last')].dropna(subset=['close'])
        x = x.loc[:AS_OF]
        good = x.high.gt(x.low) & x.close.between(x.low, x.high) & x.open.between(x.low, x.high)
        prev = x.close.shift()
        tr = pd.concat([x.high - x.low, (x.high - prev).abs(), (x.low - prev).abs()], axis=1).max(axis=1)
        ratio = tr.where(good & prev.notna()).rolling(14).mean() / x.close.diff().abs().rolling(14).mean()
        ratio = ratio.replace([np.inf, -np.inf], np.nan).dropna().loc['2006':]
        symbol = f'US{tenor}Y'
        official = pd.read_csv(BARS / f'{symbol}.csv', index_col='date', parse_dates=['date'])
        delta = (100 * x.close - official.close).abs().dropna().loc['2006':]
        if len(ratio) < 3000 or len(delta) < 3000 or delta.median() > 2:
            raise ValueError('Yield-index verification failed')
        result.append(dict(market=symbol, source='Yahoo ' + ticker, start=ratio.index[0].date(),
                           end=ratio.index[-1].date(), ratio=round(ratio.median(), 8), n=len(ratio),
                           notes='Class calibration only, 14 valid ranges, same index mean absolute change',
                           overlap_n=len(delta), median_gap_bp=round(delta.median(), 4),
                           p95_gap_bp=round(delta.quantile(.95), 4),
                           url='https://query1.finance.yahoo.com/v8/finance/chart/' + quote(ticker, safe='')))
    pd.DataFrame(result).to_csv(OUT / 'rates_atr.csv', index=False)
