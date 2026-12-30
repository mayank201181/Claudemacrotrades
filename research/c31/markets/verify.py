"""Check local caches and normalized inputs against this edition, offline."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

from .acquire import DEFAULT, HERE, validate
from .instruments import CORE, FULL, FUTURES, OHLC


def receipt(raw, row):
    section = 'fx' if row.book == 'FX/spot' else 'other'
    key = raw / section / urlsplit(row.url).hostname / sha256(row.url.encode()).hexdigest()
    info = json.loads(key.with_suffix('.json').read_bytes())
    if (info['url'] != row.url or info.get('status', 200) != 200 or info['sha256'] != row.sha256
            or sha256(key.read_bytes()).hexdigest() != row.sha256):
        raise ValueError(f'Source edition mismatch {row.url}')


def check_links(x, links):
    """Changes in front minus linked close are allowed only on listed dates."""
    d = pd.DatetimeIndex(links.incoming)
    pos = x.index.get_indexer(d)
    if (d.has_duplicates or (pos <= 0).any()
            or not x.index[pos - 1].equals(pd.DatetimeIndex(links.outgoing))):
        raise ValueError('Roll date pair mismatch')
    adjustment = (x.front - x.close).diff().dropna()
    if adjustment.drop(d).abs().gt(1e-7).any():
        raise ValueError('Undeclared additive adjustment')
    gap_days = d[links.link.eq('opening gap')]
    if not np.allclose(x.open.loc[gap_days], x.close.shift().loc[gap_days], atol=1e-7, rtol=0):
        raise ValueError('Gap link mismatch')


def verify(work=DEFAULT, core=False):
    """The compact route verifies the analysis files. Full adds every raw input."""
    work = Path(work)
    coverage = pd.read_csv(HERE / 'coverage.csv', index_col='market')
    if coverage.index.has_duplicates or set(coverage.index) != set(FULL):
        raise ValueError('Missing market in coverage')
    segments = pd.read_csv(HERE / 'segments.csv')
    clocks = pd.read_csv(HERE / 'clocks.csv')
    rolls = pd.read_csv(HERE / 'rolls.csv', parse_dates=['outgoing', 'incoming'])
    keys = CORE if core else FULL
    for symbol in keys:
        path = work / 'panel' / f'{symbol}.csv'
        stored = coverage.loc[symbol]
        if sha256(path.read_bytes()).hexdigest() != stored.sha256:
            raise ValueError(f'Normalized input differs for {symbol}')
        frame = pd.read_csv(path, index_col='date', parse_dates=['date'], float_precision='round_trip')
        validate(symbol, frame)
        if len(frame) != stored.closes or len(frame[OHLC].dropna()) != stored.complete_ohlc:
            raise ValueError(f'Incomplete coverage for {symbol}')
        for ledger, key in [(segments, 'source'), (clocks, 'clock')]:
            listed = ledger.loc[ledger.market.eq(symbol)].groupby(key).n.sum()
            if not listed.equals(frame.groupby(key).size()):
                raise ValueError(f'Wrong {key} counts for {symbol}')
        if symbol in FUTURES:
            check_links(frame, rolls.loc[rolls.market.eq(symbol)])
    print(f'Verified {len(keys)} normalized market files.')
    if not core:
        rows = pd.read_csv(HERE / 'sources.csv')
        for row in rows.itertuples(index=False):
            receipt(work / 'markets' / 'cache' / 'raw', row)
        print(f'Verified {len(rows)} raw source fingerprints.')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--work', type=Path, default=DEFAULT)
    cli.add_argument('--core', action='store_true', help='Check the compact panel only')
    args = cli.parse_args()
    verify(args.work, args.core)
