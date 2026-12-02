"""Observation-date market data. Prices and quotes stay missing on local holidays."""
from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit

import numpy as np
import pandas as pd


# These snapshots specify the reverse of the economically named ratio.
REVERSED_CROSSES = frozenset(
    'CADJPY CADCHF CHFJPY NOKJPY SEKJPY NOKSEK SGDJPY SGDCNH'.split()
)


def legacy_panel(prices: pd.DataFrame) -> pd.DataFrame:
    """Restore the public TypeScript operand order for eight inverted FX ratios."""
    output = prices.copy()
    present = sorted(REVERSED_CROSSES.intersection(output.columns))
    output[present] = 1 / output[present]
    return output


def provider(url: str) -> str:
    return urlsplit(url).hostname or ''


def parse_feed(raw: bytes, url: str) -> pd.Series:
    """Return unfilled daily values indexed by the publisher's local observation date."""
    host = provider(url)
    if 'yahoo.com' in host:
        result = json.loads(raw)['chart']['result'][0]
        quotes = result['indicators']['quote'][0]
        if not {'open', 'high', 'low', 'close'} <= quotes.keys():
            raise ValueError('OHLC fields absent')
        zone = result['meta']['exchangeTimezoneName']
        index = pd.to_datetime(result['timestamp'], unit='s', utc=True).tz_convert(zone)
        dates = index.tz_localize(None).normalize()
        values = quotes['close']
    elif 'ecb.europa.eu' in host:
        table = pd.read_csv(io.BytesIO(raw), usecols=['TIME_PERIOD', 'OBS_VALUE'])
        dates = pd.to_datetime(table.TIME_PERIOD)
        values = table.OBS_VALUE
    elif 'mof.go.jp' in host:
        table = pd.read_csv(io.BytesIO(raw), header=1, encoding='cp932', dtype=str)
        dates = pd.to_datetime(table['Date'], format='%Y/%m/%d', errors='coerce')
        values = table['10Y']
    else:
        table = pd.read_csv(io.BytesIO(raw), dtype=str)
        expected = 'DATE' if 'bankofengland' in host else 'observation_date'
        if table.columns[0] != expected or table.shape[1] != 2:
            raise ValueError(f'Unexpected header {table.columns.tolist()}')
        dates = pd.to_datetime(table.iloc[:, 0], format='%d %b %Y' if expected == 'DATE' else '%Y-%m-%d')
        values = table.iloc[:, 1]
    values = pd.to_numeric(np.asarray(values), errors='coerce')
    series = pd.Series(values, index=pd.DatetimeIndex(dates), dtype=float).dropna()
    series = series.loc[series.index.notna()].sort_index()
    # The vendor occasionally supplies a final timestamped quote on the same local date.
    return series[~series.index.duplicated(keep='last')]


def compose_panel(feeds: Mapping[str, pd.Series], catalog: pd.DataFrame) -> pd.DataFrame:
    """Compute named FX ratios and curve slopes only where both inputs observed."""
    panel = pd.concat(feeds, axis=1).sort_index()
    for code in ['TRY', 'IDR', 'PHP', 'HUF']:
        if 'ecb' + code in panel and 'ecbUSD' in panel:
            panel['USD' + code] = panel['ecb' + code] / panel['ecbUSD']
    if 'jp_latest' in panel:
        panel['JP10Y'] = panel['jp_latest'].combine_first(panel.get('JP10Y', pd.Series(dtype=float)))
    for row in catalog.itertuples():
        if not row.compute_method or row.leg1 not in panel or row.leg2 not in panel:
            continue
        left, right = panel[row.leg1], panel[row.leg2]
        if row.compute_method == 'multiply':
            result = left * right
        elif row.compute_method == 'divide':
            result = right / left if row.id in REVERSED_CROSSES else left / right
        elif row.compute_method == 'spread':
            result = left - right
        else:
            raise ValueError('Unknown compute method: ' + row.compute_method)
        panel[row.id] = result
    ids = [i for i in catalog.id if i in panel and panel[i].count() >= 2]
    return panel[ids].dropna(how='all').rename_axis('date')


def load_prices(path: str | Path = 'data/prices.csv') -> pd.DataFrame:
    return pd.read_csv(path, index_col='date', parse_dates=['date']).sort_index()
