"""Indicative FX spread audit. Costs are chosen independently of this table.

Run --fetch-only to cache the raw pre-2019 ASK charts. Default mode, only
after the freeze, pairs BID and ASK by instrument and interval timestamp.
The two sides can differ in tick time within an hour. This is a spread
diagnostic on observed bars, not an assumption about available liquidity.
"""
from __future__ import annotations

import argparse
import json
from urllib.parse import urlencode

import numpy as np
import pandas as pd

from public import DUKA, get
from definitions import cost_table
from hybrid import duka_guard
from fx import DIRECT, FIRST, FX, OHLC, WEIGHTS, chart, cut, fx_days, native

END = pd.Timestamp('2019-01-01', tz='UTC')
MARKS = {'open': 8, 'close': 17}


def ask(symbol):
    """C23 chart loader with fixed ASK cursor. No post-2018 observations."""
    cursor = int(END.timestamp()) * 1000
    bars = []
    for _ in range(48):
        query = dict(path='chart/json3', instrument=symbol[:3] + '/' + symbol[3:],
                     offer_side='ASK', interval='1HOUR', time_direction='P',
                     last_update=cursor, limit=30000, splits='true', stocks='true', jsonp='a45')
        raw = get(DUKA + urlencode(query), headers={'Referer': 'https://freeserv.dukascopy.com/'}).strip()
        if raw[:4] != b'a45(' or not raw.endswith(b');'):
            raise ValueError('Unexpected historical ASK response')
        rows = [r for r in (json.loads(raw[4:-2]) or []) if isinstance(r, list) and len(r) == 6]
        if not rows:
            break
        earliest = min(r[0] for r in rows)
        if earliest >= cursor:
            raise ValueError('Non-decreasing ASK cursor')
        bars.extend(rows)
        cursor = earliest - 1000
    with duka_guard.capture():
        valid = duka_guard.chart(symbol, bars)
    frame = pd.DataFrame(valid, columns=['stamp', *OHLC, 'volume'])
    frame.index = pd.to_datetime(frame.pop('stamp'), unit='ms', utc=True)
    if frame.index.has_duplicates:
        raise ValueError('Ambiguous ASK timestamp')
    return frame.loc[frame.index < END, OHLC].sort_index().astype(float)


def paired_spreads(bids, asks, dates):
    """One half-spread per side. A log spread is invariant to FX quotation.

    Apply hybrid.fx_bridge's positive, uncrossed, sub-1% pairing rule. Count
    missing observations separately from crossed or extreme pairs.
    No repaired, carried, triangulated or single-side marks enter.
    """
    out = pd.DataFrame(index=dates)
    excluded = {}
    for field, hour in MARKS.items():
        bid = cut(bids, field, 'Asia/Singapore', hour).reindex(dates)
        offer = cut(asks, field, 'Asia/Singapore', hour).reindex(dates)
        both = bid.notna() & offer.notna()
        valid = (bid > 0) & (offer >= bid) & (offer < bid * 1.01)
        excluded[field + '_missing'] = int((~both).sum())
        excluded[field + '_rejected'] = int((both & ~valid).sum())
        out[field] = 10000 * np.log(offer.where(valid) / bid.where(valid))
    return out.dropna(), excluded


def summarize(code, frame, excluded):
    # Some chart endpoints ignore the requested side. Identical BID and
    # ASK across every paired mark are not evidence of a zero spread.
    n = len(frame)
    valid = n > 0 and frame.gt(0).any().any()
    dates = frame.index
    if not valid:
        frame = frame.iloc[0:0]
    rt = (frame.open + frame.close) / 2
    return dict(market=code, pairs_checked=n, status='observed' if valid else
                ('identical sides, no estimate' if n else 'no overlap'), first=dates.min().date() if n else '',
                last=dates.max().date() if n else '', n=len(frame),
                sg08_median_full_bp=frame.open.median(),
                sg17_median_full_bp=frame.close.median(),
                rt_median_bp=rt.median(), rt_p90_bp=rt.quantile(.90),
                rt_p95_bp=rt.quantile(.95), **excluded)


def main(fetch_only=False):
    FX.mkdir(parents=True, exist_ok=True)
    rows, legs = [], {}
    for code in DIRECT:
        sym = native(code)
        offers = ask(sym)
        if fetch_only:
            print('Pre-2019 ASK', sym, len(offers), flush=True)
            continue
        bids = chart(sym)
        bids = bids.loc[bids.index < END]
        dates = fx_days(max(bids.index[0].date(), pd.Timestamp(FIRST.get(code, '2000-01-01')).date()),
                        '2018-12-31')
        frame, excluded = paired_spreads(bids, offers, dates)
        rows.append(summarize(code, frame, excluded))
        if code in WEIGHTS:
            legs[code] = frame
    if fetch_only:
        return
    # The DXY line is a weighted replication cost, not a two-sided index quote.
    basket = sum(legs[k] * w for k, w in WEIGHTS.items()).dropna()
    rows.append(summarize('DXY_6legs', basket, {}))
    out = pd.DataFrame(rows)
    costs = cost_table().round_trip.to_dict()
    out['frozen_rt_bp'] = [costs['DXY' if code == 'DXY_6legs' else code] for code in out.market]
    out['budget_minus_p90_bp'] = out.frozen_rt_bp - out.rt_p90_bp
    for c in out.filter(regex='_(missing|rejected)$'):
        out[c] = out[c].astype('Int64')
    out.to_csv(FX / 'fx_spread.csv', index=False, float_format='%.6g')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch-only', action='store_true')
    main(parser.parse_args().fetch_only)
