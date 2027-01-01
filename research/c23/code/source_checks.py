"""Audit C23 normalized bars and roll assumptions. Publish no quotes.

    python research/c23/code/source_checks.py [--check-contracts]

The optional dated contracts may disappear from the vendor after expiry.
The regional clock identifies the fixing basis. There is no time interpolation.
"""
from __future__ import annotations

import argparse
from hashlib import sha256

import numpy as np
import pandas as pd

from source_fetch import BARS, NY, OUT, RECEIPTS, TICKERS, universe, yahoo
from sources import COLUMNS, RAW_FRONT, DAY, _expiry_days, exchange_frame
from source_segments import FLOOR

DELIVERIES = {
    'WTI': 'CLG27.NYM', 'NATGAS': 'NGF27.NYM', 'BRENT': 'BZG27.NYM',
    'SILVER_FUT': 'SIZ26.CMX', 'COPPER': 'HGZ26.CMX', 'GOLD_FUT': 'GCG27.CMX',
}
# Thresholds only flag data for review. No return or age is conditioned on them.
REVIEW = {'FX': .065, 'Equity': .14, 'Volatility': .65, 'Fund': .18, 'Commodity': .22,
          'Rates': 35, 'Curve': 30}


def read(row):
    path = BARS / (row.market + '.csv')
    if sha256(path.read_bytes()).hexdigest() != row.tape_sha256:
        raise ValueError('Digest mismatch for ' + row.market)
    x = pd.read_csv(path, parse_dates=['date'], index_col='date')
    expected = COLUMNS + (['value_adjusted'] if row.market in RAW_FRONT else [])
    if row.market in RAW_FRONT and (not x.close.equals(x.value)
                                    or not np.isfinite(x.value_adjusted).all()):
        raise ValueError('Need both the raw front and the original check series for ' + row.market)
    if (list(x) != expected or not x.index.is_monotonic_increasing or not x.index.is_unique
            or not x.index.min() >= FLOOR or x.index.max() > DAY or (x.index.weekday > 4).any()
            or (len(x), x.high.count(), x.clock.eq('FX').sum()) != (row.n, row.candles, row.ny17)
            or (x.index[0], x.index[-1]) != (pd.Timestamp(row.start), pd.Timestamp(row.end))
            or x.index[0] + pd.DateOffset(years=8) > x.index[-1]):
        raise ValueError('Manifest or date mismatch for ' + row.market)
    paired = x.high.notna()
    if ((paired != x.low.notna()).any()
            or (paired & (~x.close.between(x.low, x.high) | (x.low >= x.high))).any()
            or not np.isfinite(x[['close', 'value']]).all().all()):
        raise ValueError('Invalid OHLC bounds or missing level for ' + row.market)
    if row.unit == 'native' and row.market != 'WTI' and (x[['low', 'close']] <= 0).any().any():
        raise ValueError('Unexpected sign for ' + row.market)
    if row.asset_class != 'Fund' and not row.future and not x.close.equals(x.value):
        raise ValueError('Unexpected return adjustment for ' + row.market)
    if (row.asset_class in ('Rates', 'Curve')) != (row.unit == 'bp'):
        raise ValueError('Invalid rate unit for ' + row.market)
    return x


def cross_parity(symbol, frames):
    """Compare three same-clock quotes. Some contain the same legs by construction."""
    legs = []
    x = frames[symbol]
    for currency in (symbol[:3], symbol[3:]):
        direct = 'USD' + currency
        inverse = currency + 'USD'
        y = frames[direct if direct in frames else inverse]
        rate = y.close if direct in frames else 1 / y.close
        same_cut = y.segment.reindex(x.index) == x.segment
        legs.append(rate.reindex(x.index).where(same_cut))
    return (x.close * legs[0] / legs[1] - 1).abs().dropna() * 10000


def review(x, asset_class, unit):
    """Diagnostic screens from trailing observations, never delete a row here."""
    diff = x.groupby('segment').close.diff()
    size = diff.abs()
    if unit != 'bp':
        size /= x.close.shift().abs()
    scale = diff.shift().rolling(60, min_periods=30).std()
    z = diff.abs() / scale.where(scale > 1e-8)
    threshold = REVIEW[asset_class]
    large = size.gt(threshold) | (z.gt(13) & size.gt(.16 * threshold))
    undo = ((diff * diff.shift() < 0) & size.shift().gt(threshold / 2) & z.shift().ge(4)
            & diff.abs().between(.7 * diff.shift().abs(), 1.3 * diff.shift().abs()))
    return int(large.sum()), int(undo.sum())


def check_series():
    table = pd.read_csv(OUT / 'data_sources.csv')
    if not table.market.is_unique or set(table.market) != set(universe()):
        raise ValueError('Market inventory mismatch')
    active = table.loc[table.status == 'use']
    frames = {row.market: read(row) for row in active.itertuples()}
    segments = pd.read_csv(OUT / 'source_segments.csv').groupby('market', sort=False)
    result = []
    for row in active.itertuples():
        x = frames[row.market]
        labels = x.segment.ne(x.segment.shift())
        group = x.groupby('segment', sort=False)
        receipt = segments.get_group(row.market).set_index('segment')
        if (x.segment[labels].duplicated().any() or not receipt.n.equals(group.size())
                or not receipt.candles.equals(group.high.count())):
            raise ValueError('Segment mismatch for ' + row.market)
        gap = x.index.to_series().diff().dt.days
        if (gap.gt(25) & ~labels).any():
            raise ValueError('Unlabelled long interruption for ' + row.market)
        top = pd.concat([x.close, x.close.shift()], axis=1).max(axis=1)
        bottom = pd.concat([x.close, x.close.shift()], axis=1).min(axis=1)
        excess = (x.high - top).clip(lower=0) + (bottom - x.low).clip(lower=0)
        wick = 100 * excess.where(~labels) / ((x.close + x.close.shift()).abs() / 2)
        recent = wick.tail(252).dropna()
        large, reversal = review(x, row.asset_class, row.unit)
        stats = dict(market=row.market, n=len(x), start=row.start, end=row.end,
                     segments=int(labels.sum()), max_gap_days=int(gap.max()),
                     ties=int(x.close.eq(x.close.shift()).sum()), candles_252=x.high.tail(252).count(),
                     jumps_to_review=large, reversals_to_review=reversal,
                     largest_wick_pct_252=round(recent.max(), 5) if len(recent) else None,
                     largest_wick_date_252=recent.idxmax().date() if len(recent) else None)
        if row.cross:
            check = cross_parity(row.market, frames)
            if len(check):
                stats.update(three_leg_dates=len(check), parity_gap_gt_50bp=int(check.gt(50).sum()),
                             max_parity_gap_bp=round(check.max(), 4))
        result.append(stats)
    for name, short, long in [('US2Y10Y', 'US2Y', 'US10Y'), ('US2Y30Y', 'US2Y', 'US30Y'),
                              ('US5Y30Y', 'US5Y', 'US30Y'), ('T10YIE', 'DFII10', 'US10Y')]:
        expected = (frames[long].close - frames[short].close).dropna()
        actual = frames[name].close
        if not actual.index.equals(expected.index) or not np.allclose(actual, expected, atol=1e-7, rtol=0):
            raise ValueError('Mismatched bp curve in ' + name)
    audit = pd.DataFrame(result)
    for key in ('three_leg_dates', 'parity_gap_gt_50bp'):
        audit[key] = audit[key].astype('Int64')
    audit.to_csv(OUT / 'source_quality.csv', index=False)
    print(f'Passed {len(audit)} markets, {audit.n.sum()} observations and four arithmetic curve identities.')


def check_contracts():
    """Cross-check the latest inferred switch date independently of the adjustment."""
    output = []
    for symbol, dated in sorted(DELIVERIES.items()):
        generic, _ = exchange_frame(symbol)
        cutoffs = _expiry_days(symbol, generic.index)
        outgoing = cutoffs[cutoffs < generic.index[-1]][-1]
        expected = generic.index[generic.index.searchsorted(outgoing, side='right')]
        contract = yahoo(dated)
        meta = contract['meta']
        if meta['instrumentType'] != 'FUTURE' or meta['exchangeTimezoneName'] != NY:
            raise ValueError('Unexpected contract type or exchange clock')
        dates = pd.to_datetime(contract['timestamp'], unit='s', utc=True).tz_convert(NY)
        y = pd.DataFrame(contract['indicators']['quote'][0], index=dates.tz_localize(None).normalize())
        y = y[~y.index.duplicated(keep='last')].sort_index()
        # Both open and close must agree on every observed generic session
        # of the incoming leg, starting on the inferred switch session.
        recent = generic.tail(65)[['open', 'close']]
        same = (recent - y.reindex(recent.index)[['open', 'close']]).abs().lt(.0001).all(axis=1)
        observed = same.index[same]
        if not len(observed) or not observed.equals(recent.index[recent.index >= expected]):
            raise ValueError('Roll schedule contradicts dated contract for ' + symbol)
        # Compare the original vendor fields before removing incomplete
        # candles. Generic ticker metadata may already reflect a later leg.
        raw = yahoo(TICKERS[symbol])
        idx = pd.to_datetime(raw['timestamp'], unit='s', utc=True).tz_convert(NY)
        daily = pd.DataFrame(raw['indicators']['quote'][0], index=idx.tz_localize(None).normalize())
        daily = daily[~daily.index.duplicated(keep='last')].loc[observed]
        cols = ['open', 'high', 'low', 'close', 'volume']
        matches = (daily[cols] - y.loc[observed, cols]).abs().lt(.0001).all(axis=1)
        if not matches.all():
            raise ValueError('Daily candle differs from the dated contract')
        header = raw['meta']
        stamp = pd.to_datetime(header['regularMarketTime'], unit='s', utc=True).tz_convert(NY)
        difference = 10000 * (header['regularMarketPrice'] / daily.close.iat[-1] - 1)
        encoded = '/' + dated + '?'
        receipt, = (record for url, record in RECEIPTS.items() if encoded in url)
        output.append(dict(market=symbol, continuous=TICKERS[symbol], dated=dated,
                           expected_first=expected.date(), observed_first=observed[0].date(),
                           last=observed[-1].date(), matching_sessions=len(observed),
                           matched_ohlcv=int(matches.sum()), header_time_ny=stamp.isoformat(),
                           header_name=header['shortName'], dated_name=meta['shortName'],
                           header_gap_bp=round(difference, 3) if stamp.date() == DAY.date() else None,
                           **receipt))
    pd.DataFrame(output).to_csv(OUT / 'roll_checks.csv', index=False)
    print('Last six estimated futures switches verified against dated Yahoo contracts.')


if __name__ == '__main__':
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument('--check-contracts', action='store_true')
    args = options.parse_args()
    check_series()
    if args.check_contracts:
        check_contracts()
