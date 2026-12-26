"""Supplemental public daily yield bars. Never use these opens in session tests.

Run with --cache before freezing, then without flags after rates.py writes
the official calendars and independent levels outside Git. The vendor
CSV files give a date but do not certify the hour of any of the four marks.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO

import numpy as np
import pandas as pd

from public import BARS, get, read, save
from rates import OHLC, OUT, yield_check

DE = ('https://api.github.com/repos/TahaAghlotat29/EGB_swap_spreads/contents/{}'
      '?ref=9a26076ccb87ba5b89ecba670d41ddf8b89bacf7')
JP = ('https://api.github.com/repos/detsubh/tail-risk-intercon/contents/'
      'Japan%2010-Year%20Bond%20Yield%20Historical%20Data.csv?ref=837c4324202d56de2c185bc655ef9ac1747eeac7')
UK = ('https://api.github.com/repos/maltamiranomontero/DSM-bocd/contents/data/bond/'
      'United%20Kingdom%2010-Year%20Bond%20Yield%20Historical%20Data.csv?ref=9d05117bc8c6e971c836ee1df0c49e2d2950862b')
AU = ('https://api.github.com/repos/conquerv0/PortfolioAgent/contents/data/Government%20Bond%20Yield%20Data/'
      'Australia%2010-Year%20Bond%20Yield%20Historical%20Data.csv?ref=bd5433a6e403572a9f457c5306a1f809c5c7bfac')
GERMAN_SOURCE = 'Investing.com via TahaAghlotat29/EGB_swap_spreads 9a26076'
SOURCES = {
    'DE2Y': (DE.format('data/raw/investing/yields/DE_2Y.csv'),
             '0ab2e71e0742f45eda76b1423ccc0daa85a88fad0605d2cbe4e02080758006c7', GERMAN_SOURCE),
    'DE10Y': (DE.format('data/raw/investing/yields/DE_10Y.csv'),
              '482e8a78fd1d29dfe7735ba61862a1019854daa09913fa3946126bf8fea794c7', GERMAN_SOURCE),
    'JP10Y': (JP, '0565be6b7fa63406f906c51797adf42875b052ff8a2fe2131bf7b039631f407f',
              'detsubh/tail-risk-intercon 837c432, Japan 10-Year Bond Yield, upstream vendor unspecified'),
    'UK10Y': (UK, 'be2b2b087a0b656a38b01f8faf9eb956902a690eba701c80af274b7d46093574',
              'maltamiranomontero/DSM-bocd 9d05117, UK 10-Year Bond Yield, upstream vendor unspecified'),
    # Deliberate rejection receipt. Fewer than 500 raw rows, before calendar filters.
    'AU10Y': (AU, 'f957bdc910262fe89dffebcdc5c61e284f741c0a93234dcaad3a8db7a040dc81',
              'conquerv0/PortfolioAgent bd5433a, Australia 10-Year Bond Yield, upstream vendor unspecified'),
}


def archive(url, digest):
    headers = {'Accept': 'application/vnd.github.raw+json'} if 'api.github.com' in url else None
    data = get(url, headers=headers, timeout=90)
    if sha256(data).hexdigest() != digest:
        raise ValueError('Changed yield archive')
    return data


def investing(data, dates, fmt='%m/%d/%Y'):
    """Vendor percentage yields on official local observation dates only."""
    x = pd.read_csv(BytesIO(data), encoding='utf-8-sig', na_values=['-', 'N/A'])
    x.index = pd.to_datetime(x.pop('Date'), format=fmt)
    if x.index.hasnans or x.index.has_duplicates:
        raise ValueError('Ambiguous yield date')
    x.columns = x.columns.str.lower()
    x = x.rename(columns={'price': 'close'})[OHLC].astype(float).sort_index()
    good = ((x.high > x.low) & x.open.between(x.low, x.high) & x.close.between(x.low, x.high)
            & np.isfinite(x).all(axis=1) & x.index.isin(dates))
    return (x.loc[good] * 100).round(6)


def identity(symbol, name, candidate, ref):
    """A failed optional check excludes only that archive. Keep its receipt."""
    checks = []
    try:
        yield_check(symbol + ' inventory', name, candidate, ref, 500, 6, checks)
    except ValueError:
        if len(checks) != 1 or checks[0]['passed']:
            raise
    return checks[0]


def run(cache=False):
    docs = archive(DE.format('README.md'), '06b21380138ffa89d77cac40e053534f05447ecd812289834f48c503f4b6889f')
    if b'Investing.com daily swap rates, benchmark yields' not in docs:
        raise ValueError('Unidentified German archive')
    checks = []
    try:
        for symbol, (url, digest, source) in SOURCES.items():
            data = archive(url, digest)
            if cache:
                continue
            local = read(symbol).close.dropna()
            fmt = '%b %d, %Y' if symbol == 'UK10Y' else '%m/%d/%Y'
            bars = investing(data, local.index, fmt)
            if symbol.startswith('DE'):
                ref, name = read(symbol, 'benchmark').close, 'Bundesbank BBSSY'
            else:
                ref = local
                name = {'JP10Y': 'MoF constant maturity', 'UK10Y': 'BoE par', 'AU10Y': 'RBA F2'}[symbol]
            check = identity(symbol, name, bars.close, ref)
            checks.append(dict(**check, archive=source, url=url, digest=digest))
            if not check['passed']:
                if any((BARS / 'inventory' / f'{symbol}.{ext}').exists() for ext in ('json', 'csv')):
                    raise ValueError('Stale inventory file for rejected archive ' + symbol)
                print(symbol, 'excluded from inventory, failed level or overlap check')
                continue
            rec = save(symbol, bars, source, 'Vendor date only',
                       'Yield in bp on official observation dates. No flat or invalid bars. '
                       'No certified session time. Excluded from analysis.', 'inventory')
            print(symbol, 'inventory', rec['first'], rec['last'], rec['ohlc'])
    finally:
        if checks:
            pd.DataFrame(checks).to_csv(OUT / 'inventory_checks.csv', index=False, float_format='%.8g')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', action='store_true', help='Acquisition only, before freeze')
    run(parser.parse_args().cache)
