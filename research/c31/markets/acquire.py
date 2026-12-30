"""Fetch C31 market inputs only. Run from the repository root with -m.

The only inputs are public prices and main plus pinned C28 feed readers.
The compact route skips nonlocal markets, all diagnostics and the flow file.
No OHLC or raw payload is written inside the repository.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import holidays
import numpy as np
import pandas as pd

from .benchmarks import rates, recent_china
from .cash import core_rates, extend_index, local_index
from .fx import currency
from .instruments import (BULLION, COLUMNS, CORE, EXTRA_FX, FULL, FX, OHLC, RATES,
                          VENUES)
from .pinned import ROOT, readers

HERE = Path(__file__).resolve().parent
DEFAULT = Path('/workspace/scratch/c31')


def mark_home(symbol, dates):
    """Local *equity* calendar. Leave real offshore quotes on local holidays."""
    if symbol not in VENUES:
        return pd.Series('', index=dates)
    closed = set(holidays.financial_holidays(VENUES[symbol], years=set(dates.year)))
    if symbol == 'USDTWD':
        from asiaflows.build import CASH_CLOSURES
        closed.update(pd.Timestamp(t).date() for t in CASH_CLOSURES['twse'])
    return pd.Series([int(day.date() in closed) for day in dates], index=dates)


def normalise(symbol, x):
    x = x.copy()
    if 'segment' in x:
        x = x.rename(columns={'segment': 'source'})
    if 'stale' not in x:
        x['stale'] = 0
    if 'front' not in x:
        x['front'] = x.close
    if 'fresh_clock' not in x:
        x['fresh_clock'] = x.clock
    x['home_closed'] = mark_home(symbol, x.index)
    x = x[COLUMNS + (['available'] if 'available' in x else [])]
    validate(symbol, x)
    return x


def validate(symbol, x):
    if 'available' in x:
        available = pd.to_datetime(x.available, format='%Y-%m-%d', errors='raise')
        if available.isna().any() or (available < x.index).any():
            raise ValueError(f'Invalid availability dates for {symbol}')
    if (x.empty or not x.index.is_unique or not x.index.is_monotonic_increasing
            or x.index.hasnans or (x.index.weekday >= 5).any()
            or x.index.min() < pd.Timestamp('2000-01-01')
            or x.index.max() > pd.Timestamp('2026-12-25')
            or x[['clock', 'source']].isna().any().any()
            or not np.isfinite(x[['close', 'front']]).all().all()
            or not x.stale.isin([0, 1]).all()):
        raise ValueError(f'Invalid observations in {symbol}')
    if not x.high.isna().equals(x.low.isna()):
        raise ValueError(f'Unpaired range in {symbol}')
    z = x.loc[x.high.notna()]
    if not (np.isfinite(z[OHLC]).all(axis=1) & z.high.ge(z.low)
            & z.close.between(z.low, z.high) & z.open.between(z.low, z.high)).all():
        raise ValueError(f'Invalid daily bounds in {symbol}')
    if symbol in FX + EXTRA_FX:
        if not (x.close.gt(0).all() and x.index.max() <= pd.Timestamp('2026-12-24')):
            raise ValueError(f'Bad currency level or date in {symbol}')
        if not x.clock.str.fullmatch(r'NY17|NY(?:0[1-9]|1[0-6])_last|LON00_proxy').all():
            raise ValueError(f'Missing FX terminal clock for {symbol}')


def save(symbol, frame, panel):
    x = normalise(symbol, frame)
    path = panel / (symbol + '.csv')
    tmp = path.with_suffix('.partial')
    x.to_csv(tmp, index_label='date', date_format='%Y-%m-%d', float_format='%.15g')
    again = pd.read_csv(tmp, index_col='date', parse_dates=['date'])
    validate(symbol, again)
    np.testing.assert_allclose(again[OHLC + ['front']], x[OHLC + ['front']],
                               rtol=1e-12, atol=1e-12, equal_nan=True)
    digest = sha256(tmp.read_bytes()).hexdigest()
    tmp.replace(path)
    print(f'{symbol:<9} {x.index[0].date()} to {x.index[-1].date()}', flush=True)
    return digest


def acquire(work, core=False, publish=False, verify=False):
    work = Path(work).resolve()
    if work == ROOT or ROOT in work.parents:
        raise ValueError('Use --work outside the checkout')
    if core and publish:
        raise ValueError('The compact route cannot replace full ledgers')
    if verify and publish:
        raise ValueError('Verify the prior edition separately from publishing')
    audit = publish or (verify and not core)
    keys = CORE if core else FULL
    panel = work / 'panel'
    panel.mkdir(parents=True, exist_ok=True)
    r = readers(work)
    s, of = r.other_sources, r.other_fetch
    records, checks, rolls, inventory, terms, refs = {}, [], [], [], [], defaultdict(set)
    for ticker in keys:
        if ticker in FX + EXTRA_FX + BULLION:
            records[ticker] = save(ticker, currency(ticker, r, audit), panel)
        elif ticker == 'CSI300':
            records[ticker] = save(ticker, recent_china(r, checks), panel)
        elif ticker in {'NIFTY', 'TOPIX', 'SX5E'}:
            records[ticker] = save(ticker, extend_index(ticker, r, checks, audit), panel)
        elif ticker in {'PSEI', 'KOSDAQ', 'VNINDEX'}:
            records[ticker] = save(ticker, local_index(ticker, r, checks, audit), panel)

    def nonfx(ticker, spec):
        if ticker in RATES:
            records[ticker] = save(ticker, rates(ticker, spec[0], r, checks, audit), panel)
            return
        s.write_market(ticker, spec, of.BARS, rolls, inventory, refs, terms)
        prices = pd.read_csv(of.BARS / (ticker + '.csv'), index_col='date', parse_dates=['date'])
        records[ticker] = save(ticker, prices, panel)

    if core:
        for ticker, spec in core_rates(r, lambda *_args, **_kwargs: None, checks):
            nonfx(ticker, spec)
    else:
        for ticker, *spec in s.rates_books(checks):
            nonfx(ticker, spec)
    for ticker in keys:
        if ticker not in records:
            nonfx(ticker, s.exchange(ticker, checks))
    if set(records) != set(keys):
        raise ValueError('Incomplete panel')
    if audit:
        from .quality import publish_ledgers
        publish_ledgers(r, panel, records, rolls, checks, inventory, verify=verify)
    if verify:
        from .verify import verify as check_files
        check_files(work, core)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=DEFAULT,
                        help='External directory for panel/ and markets/cache/')
    parser.add_argument('--core', action='store_true', help='Tab markets only, excluding separate local 10Y feeds')
    parser.add_argument('--publish', action='store_true', help='After freeze, update the price-free quality ledgers')
    parser.add_argument('--verify', action='store_true', help='Compare the rebuilt files to the committed fingerprints')
    args = parser.parse_args()
    acquire(args.work, args.core, args.publish, args.verify)


if __name__ == '__main__':
    main()
