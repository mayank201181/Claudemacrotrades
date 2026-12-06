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
    sides = {}
    for side in ('BID','ASK') if symbol in fx_bridge.DUKASCOPY_PAIRS else ():
        files = sorted((folder / 'quotes').glob(f'{symbol}_{side}_*.json'))
        if not files:
            raise ValueError(f'Missing private inputs for {symbol} {side}')
        prices = {}
        for file in files:
            payload = json.loads(file.read_bytes())
            prices.update(fx_bridge.duka_open(payload['rows'], start, end))
        sides[side] = prices
    primary = fx_bridge.bid_ask(sides.get('BID',{}), sides.get('ASK',{}))
    hourly, minutes = {}, {}
    if official.keys() - primary.keys():
        for file in sorted((folder / 'quotes').glob(f'{symbol}_Y_*.json')):
            payload = json.loads(file.read_bytes())
            rows = [r for r in payload['rows'] if r]
            frame = dict(meta=payload['meta'], timestamp=[r[0]/1000 for r in rows], indicators={'quote':[{
                k:[r[i] for r in rows] for i,k in enumerate(('open','high','low','close'),1)}]})
            hourly.update(fx_bridge.yahoo_open(symbol, frame, start, end))
        for file in sorted((folder / 'minute').glob(f'{symbol}_*.json')):
            minutes.update(json.loads(file.read_bytes()))
    return official, primary, hourly, minutes


def read_live(symbol, start, end):
    official = archive(symbol, start, end)
    primary, hourly, minutes = {}, {}, {}
    if symbol in fx_bridge.DUKASCOPY_PAIRS:
        since = start
        while since <= end:
            until = min(end, since + timedelta(days=145))
            primary.update(fx_bridge.dukascopy(symbol, since, until))
            since = until + ONE_DAY
    missing = official.keys() - primary.keys()
    if missing:
        since = max(start, date.today() - timedelta(days=727))
        while since <= end:
            until = min(end, since + timedelta(days=145))
            if any(str(since) <= d <= str(until) for d in missing):
                hourly.update(fx_bridge.yahoo(symbol, since, until))
            since = until + ONE_DAY
        since = max(start, end - timedelta(days=end.weekday() + 21), date.today() - timedelta(days=27))
        while since <= end:
            until = min(end, since + timedelta(days=6))
            if any(str(since) <= d <= str(until) for d in missing & hourly.keys()):
                minutes.update(fx_bridge.yahoo(symbol, since, until, minute=True))
            since = until + ONE_DAY
    return official, primary, hourly, minutes


def compute(symbol, reader, start, end):
    official, primary, hourly, minutes = reader(symbol, start, end)
    if not official:
        raise ValueError(f'Missing official data for {symbol}')
    # Dict precedence matches the production flow for every individual date.
    prices = {**hourly, **primary}
    common = sorted(prices.keys() & official.keys())
    gaps = {d: 10_000 * abs(prices[d] / official[d] - 1) for d in common}
    median, p99 = np.quantile(list(gaps.values()), (.5, .99)) if gaps else (None, None)
    confirmed = {**{d:minutes[d] for d in hourly.keys() & minutes.keys()}, **primary}
    actual = {d:10_000 * abs(confirmed[d] / official[d] - 1) for d in confirmed.keys() & official.keys()}
    return {
        'symbol': symbol,
        'official_n': len(official),
        'matched_n': len(common),
        'matched_primary_n': len(primary.keys() & official.keys()),
        'matched_yahoo_minute_n': len(actual.keys() - primary.keys()),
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
