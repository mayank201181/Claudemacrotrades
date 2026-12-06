"""Recompute the H.10 comparison using archived private inputs or approved live adapters."""
import argparse
import csv
import json
import random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from functools import partial
from pathlib import Path

import numpy as np

from hybrid import fx_bridge
from hybrid.fx_sources import H10, H10_EXTRA, archive

SEED = 20261206
ONE_DAY = timedelta(days=1)


def read_private(folder, symbol, start, end):
    official = json.loads((folder / 'official' / (symbol + '.json')).read_bytes())
    official = {d: value for d, value in official.items() if str(start) <= d <= str(end)}
    sides = ['Y'] if symbol in fx_bridge.YAHOO_PAIRS else ['BID', 'ASK']
    observed = {}
    for side in sides:
        result = {}
        files = sorted((folder / 'quotes').glob(f'{symbol}_{side}_*.json'))
        if not files:
            raise ValueError(f'Missing private inputs for {symbol} {side}')
        for file in files:
            payload = json.loads(file.read_bytes())
            if side == 'Y':
                rows = [r for r in payload['rows'] if r]
                frame = {
                    'meta': payload['meta'],
                    'timestamp': [r[0] / 1000 for r in rows],
                    'indicators': {'quote': [{
                        name: [r[i] for r in rows]
                        for i, name in enumerate(('open', 'high', 'low', 'close'), start=1)
                    }]},
                }
                quotes = fx_bridge.yahoo_open(symbol, frame, start, end)
            else:
                quotes = fx_bridge.duka_open(payload['rows'], start, end)
            result.update(quotes)
        observed[side] = result
    prices = observed['Y'] if sides == ['Y'] else fx_bridge.bid_ask(observed['BID'], observed['ASK'])
    minutes = {}
    if symbol in fx_bridge.YAHOO_PAIRS:
        files = sorted((folder / 'minute').glob(f'{symbol}_*.json'))
        if not files:
            raise ValueError(f'Missing recent noon minute evidence for {symbol}')
        for file in files:
            minutes.update(json.loads(file.read_bytes()))
    return official, prices, minutes


def read_live(symbol, start, end):
    if not fx_bridge.enabled(symbol):
        raise ValueError(f'Input permission is not configured for {symbol}')
    official = archive(symbol, start, end)
    fetch = fx_bridge.yahoo if symbol in fx_bridge.YAHOO_PAIRS else fx_bridge.dukascopy
    prices = {}
    since = start
    while since <= end:
        until = min(end, since + timedelta(days=145))
        prices.update(fetch(symbol, since, until))
        since = until + ONE_DAY
    minutes = {}
    if symbol in fx_bridge.YAHOO_PAIRS:
        # The final four weeks of the A55 comparison cover 9 Nov to 4 Dec.
        since = max(start, end - timedelta(days=end.weekday() + 21))
        while since <= end:
            until = min(end, since + timedelta(days=6))
            minutes.update(fx_bridge.yahoo(symbol, since, until, minute=True))
            since = until + ONE_DAY
    return official, prices, minutes


def compute(symbol, reader, start, end):
    official, prices, minutes = reader(symbol, start, end)
    if not official:
        raise ValueError(f'Missing official data for {symbol}')
    common = sorted(prices.keys() & official.keys())
    gaps = {d: 10_000 * abs(prices[d] / official[d] - 1) for d in common}
    median, p99 = np.quantile(list(gaps.values()), (.5, .99)) if gaps else (None, None)
    actual = gaps
    if symbol in fx_bridge.YAHOO_PAIRS:
        actual = {d: 10_000 * abs(minutes[d] / official[d] - 1) for d in common if d in minutes}
    return {
        'symbol': symbol,
        'official_n': len(official),
        'matched_n': len(common),
        'median_abs_spot_bp': round(median, 4) if median is not None else None,
        'p99_abs_spot_bp': round(p99, 4) if p99 is not None else None,
        'first_match': min(common, default=None),
        'last_match': max(common, default=None),
        'last_seen': max(prices, default=None),
    }, gaps, actual


def write_csv(file, data):
    with file.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, list(data[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(data)


def run(args):
    if args.start > args.end:
        raise ValueError('Start date follows end date')
    reader = partial(read_private, args.private) if args.private else read_live
    operation = partial(compute, reader=reader, start=args.start, end=args.end)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(operation, H10 | H10_EXTRA))
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / 'fx_summary.csv', [row for row, _, _ in results])
    report_sample([(row, hourly) for row, hourly, _ in results], 'hourly', args.output)
    report_sample([(row, confirmed) for row, _, confirmed in results], 'confirmed', args.output)


def report_sample(results, dataset, folder):
    by_day = defaultdict(list)
    for summary, gaps in results:
        for day, gap in gaps.items():
            by_day[day].append((summary['symbol'], gap))
    rng = random.Random(SEED)
    dates = rng.sample(sorted(by_day), 10)
    sample = []
    for day in dates:
        symbol, gap = rng.choice(sorted(by_day[day]))
        sample.append({'symbol': symbol, 'date': day, 'abs_gap_bp': gap})
    pooled = [gap for _, gaps in results for gap in gaps.values()]
    print(dataset, 'matched observations', len(pooled))
    print('Pooled median/P99 bp', np.quantile(pooled, (.5, .99)))
    print('Ten distinct dates median/P99 bp', np.quantile([r['abs_gap_bp'] for r in sample], (.5, .99)))
    write_csv(folder / f'fx_sample_{dataset}.csv', [dict(r, abs_gap_bp=round(r['abs_gap_bp'], 4)) for r in sample])
    coverage = []
    for meta, gaps in results:
        median, p99 = np.quantile(list(gaps.values()), (.5, .99)) if gaps else (None, None)
        coverage.append({
            'symbol': meta['symbol'], 'matched': len(gaps),
            'first_match': min(gaps, default=None), 'last_match': max(gaps, default=None),
            'median_abs_spot_bp': round(median, 4) if median is not None else None,
            'p99_abs_spot_bp': round(p99, 4) if p99 is not None else None,
        })
    write_csv(folder / f'fx_coverage_{dataset}.csv', coverage)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--private', type=Path, help='Read previously acquired official/ and quotes/ directories')
    mode.add_argument('--live', action='store_true', help='Use currently available licensed provider history')
    parser.add_argument('--start', type=date.fromisoformat, default=date(2024, 12, 5))
    parser.add_argument('--end', type=date.fromisoformat, default=date(2026, 12, 4))
    parser.add_argument('--output', type=Path, required=True, help='Folder for gap statistics and the ten checks')
    run(parser.parse_args())
