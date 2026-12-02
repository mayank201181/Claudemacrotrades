"""Probe alternate Yahoo identifiers for missing histories and possible substitutes."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote
import json

import pandas as pd

from fetch_data import request

ROOT = Path(__file__).resolve().parents[1]
TICKERS = {
    'CSI300': ['399300.SZ', '^CSI300', '000300.SS'],
    'HSTECH': ['^HSTECH', 'HSTECH.HK'],
    'SET': ['^SET.BK', 'SET.BK'],
    'FTXIN9': ['^FTXIN9', 'XIN9.FGI'],
    'CSI300_proxy': ['510300.SS'], 'HSTECH_proxy': ['3032.HK'],
    'FTXIN9_proxy': ['2823.HK'], 'SET_proxy': ['THD'],
    'GOLD': ['XAUUSD=X'], 'SILVER': ['XAGUSD=X'],
}


def probe(case: tuple[str, str]) -> dict:
    asset, symbol = case
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/'
           + quote(symbol, safe='') + '?period1=1262304000&period2=1796169600&interval=1d')
    row = {'asset': asset, 'tested_symbol': symbol, 'url': url, 'status': 'FAIL', 'n': 0}
    try:
        result = json.loads(request(url))['chart']['result'][0]
        quotes = result['indicators']['quote'][0]['close']
        row.update(status='OK' if len(quotes) > 1 else 'SINGLE_OBSERVATION',
                   n=sum(x is not None for x in quotes), series_name=result['meta'].get('longName'),
                   first=pd.to_datetime(result['timestamp'][0],unit='s', utc=True).date(),
                   last=pd.to_datetime(result['timestamp'][-1],unit='s', utc=True).date())
    except Exception as exc:
        row['detail'] = str(exc)
    return row


if __name__ == '__main__':
    cases = [(asset, symbol) for asset, symbols in TICKERS.items() for symbol in symbols]
    with ThreadPoolExecutor(max_workers=8) as pool:
        pd.DataFrame(list(pool.map(probe, cases))).to_csv(ROOT/'alternative_feed_checks.csv', index=False)
