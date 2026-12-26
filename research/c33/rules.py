"""C33 fixed catalogue, pre-data directions, clocks and diagnostics."""
from __future__ import annotations
from pathlib import Path
import os

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
WORK = Path(os.environ.get('C33_WORK', ROOT.parents[2] / 'scratch/c33_cache')).resolve()
if WORK.is_relative_to(ROOT.parents[1]):
    raise ValueError('Set C33_WORK outside the checkout')
DATA = WORK / 'public/research/c24'
STUDY = WORK / 'analysis'
SEED = 331227
DRAWS = 2000
SPLIT = '2019-01-01'
LAST = '2026-12-24'
CUTOFF = pd.Timestamp(LAST + ' 22:00:00Z')
NZ = 1.2533
MINUTE_NS = 60_000_000_000
DAY = 1440
HORIZONS = ('h1', 'close', 'next', 'd5', 'd20', 'late')
DAILY = HORIZONS[1:]
STATES = ('tired', 'extreme', 'positive_sb')
ROUND = ('same_kind', 'policy', 'either')
PERIODS = ('all', 'early', 'late')
KINDS = {
    1: ('oil_disruption', 'Oil supply attack or closure'),
    2: ('oil_relief', 'Ceasefire or returning oil supply'),
    3: ('hot_cpi', 'Hot US core CPI'),
    4: ('weak_jobs', 'Weak US payrolls'),
    5: ('hawkish', 'Hawkish central bank surprise'),
    6: ('dovish', 'Dovish central bank surprise'),
    7: ('fiscal', 'Fiscal pressure on long bonds'),
    8: ('chips', 'Adverse chip or AI company news'),
    9: ('china_restrictions', 'US tariffs or export controls on China'),
    10: ('china_truce', 'US–China trade truce or easing'),
    11: ('china_credit', 'Chinese stimulus, property or credit shock'),
    12: ('asia_fx', 'Asian FX intervention or rule change'),
}
CLASSES = {
    'FX': 'EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK USDCNH USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR USDPHP USDBRL USDMXN USDZAR',
    'rates': 'US2Y US5Y US10Y US30Y DE2Y DE10Y GB10Y JP10Y AU10Y',
    'equity': 'SPX NDX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 NIFTY STI ASX200 JCI IBOV',
    'energy': 'BRENT WTI NATGAS TTF',
    'metals': 'GOLD SILVER COPPER',
    'volatility': 'VIX',
}
ASSET = {m: c for c, words in CLASSES.items() for m in words.split()}
MARKETS = tuple(ASSET)
assert len(MARKETS) == 56
MAJOR_UP = {'EURUSD', 'GBPUSD', 'AUDUSD', 'NZDUSD'}
FX_SUPPORT = {'USDJPY', 'USDCHF'}
EXPORTERS = {'USDCAD', 'USDNOK', 'USDBRL', 'USDMXN'}
ASIA = set('USDJPY USDCNH USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR USDPHP'.split())
CBS = {'Fed':'USD', 'BoE':'GBP', 'BoJ':'JPY', 'ECB':'EUR'}
# The first three names are the declared fallback if early support is absent.
WATCH = {
    1: 'BRENT WTI USDNOK SPX VIX GOLD USDCAD',
    2: 'BRENT WTI SPX VIX GOLD USDNOK USDCAD',
    3: 'US2Y USDJPY EURUSD US10Y NDX SPX GOLD',
    4: 'US2Y USDJPY EURUSD US10Y SPX NDX GOLD',
    5: 'GBPUSD EURUSD USDJPY US2Y SPX GOLD GB10Y DE2Y',
    6: 'GBPUSD EURUSD USDJPY US2Y SPX GOLD GB10Y DE2Y',
    7: 'US30Y GB10Y JP10Y US10Y DE10Y SPX GOLD',
    8: 'NDX TAIEX KOSPI SPX N225 VIX',
    9: 'USDCNH AUDUSD HSI NDX SPX COPPER USDKRW',
    10: 'USDCNH AUDUSD HSI NDX SPX COPPER USDKRW',
    11: 'HSI AUDUSD COPPER CSI300 USDCNH HSCEI',
    12: 'USDJPY USDCNH USDKRW USDINR USDTWD USDMYR USDIDR',
}

def sign(kind, market, entity='', polarity=1):
    """Expected direction of quoted instrument or yield, fixed without outcomes."""
    c = ASSET[market]
    if c == 'FX':
        # s = expectation for local currency vs USD before quote convention.
        local = market.replace('USD', '')
        if kind in (1, 2):
            s = 1 if market in EXPORTERS | {'USDCHF'} else -1
            if kind == 2:
                s *= -1
        elif kind in (3, 4):
            s = -1 if kind == 3 else 1
        elif kind in (5, 6):
            if entity not in CBS:
                raise ValueError('Unrecognised central bank ' + entity)
            s = 1 if local == CBS[entity] else -1
            if kind == 6:
                s *= -1
        elif kind in (7, 8, 9, 10, 11):
            s = 1 if market in FX_SUPPORT else -1
            if kind in (10, 11):
                s *= -1
        else:
            s = 1 if market in ASIA or market in MAJOR_UP else -1
        direction = s if market in MAJOR_UP else -s
    elif c == 'rates':
        direction = 1 if kind in (1, 3, 5, 7, 10, 11, 12) else -1
    elif c in ('equity', 'volatility'):
        direction = 1 if kind in (2, 6, 10, 11, 12) else -1
        if c == 'volatility':
            direction *= -1
    elif c == 'energy':
        direction = 1 if kind in (1, 6, 10, 11, 12) else -1
    elif market == 'COPPER':
        direction = 1 if kind in (2, 6, 10, 11, 12) else -1
    else:
        direction = 1 if kind in (1, 4, 6, 7, 8, 9, 11, 12) else -1
    return int(direction * polarity)


def minutes(x):
    return pd.DatetimeIndex(pd.to_datetime(x, utc=True, format='mixed')).as_unit('ns').asi8 // MINUTE_NS


def dates(n):
    return pd.to_datetime(n, unit='m', utc=True).strftime('%Y-%m-%d')


def event_frame(path=ROOT / 'events.csv'):
    a = pd.read_csv(path, keep_default_na=False)
    if a.duplicated(['date','kind']).any() or not a.groupby('kind').size().reindex(KINDS, fill_value=0).ge(15).all():
        raise ValueError('Check kind coverage and duplicate dates')
    if not a.kind.isin(KINDS).all() or not a.polarity.isin([-1, 1]).all():
        raise ValueError('Unexpected kind or polarity')
    if not (a.scheduled.isin(['yes','no']).all() and a.precision.isin(['minute','hour','date','retrospective']).all()):
        raise ValueError('Unexpected scheduling or time precision')
    if not a.source.str.startswith('https://').all() or a[['description','expectedness','evidence']].eq('').any().any():
        raise ValueError('Missing public evidence')
    a['t'] = minutes(a.date + ' ' + a.time_utc)
    a['year'] = a.date.str[:4].astype(int)
    if not a.date.between('2005-01-01', LAST).all():
        raise ValueError('Out-of-scope date')
    a['id'] = a.kind.map(lambda x: f'{x:02}') + '-' + a.date
    return a.sort_values(['kind','t']).reset_index(drop=True)


def shifts(events, draws=DRAWS, seed=SEED):
    """Common nonzero weekly rotations, independent by era. Row zero = unshifted."""
    # Pad the final partial week and drop the extra days at sampling time.
    dates0 = events.t.to_numpy()
    mat = np.broadcast_to(dates0, (1+draws, len(events))).copy()
    rng = np.random.default_rng(seed)
    eras = [('2005-01-01', SPLIT), (SPLIT, '2026-12-25')]
    weekly = []
    for start, end in eras:
        a, b = minutes([start, end])
        weeks = int(np.ceil((b-a)/(7*DAY)))
        weekly.append((a, b, weeks))
    stride = weekly[1][2] - 9
    sample = rng.choice((weekly[0][2]-9) * stride, size=draws, replace=False)
    offsets = np.column_stack([sample//stride+5, sample%stride+5])
    for i, (a, b, weeks) in enumerate(weekly):
        take = (dates0 >= a) & (dates0 < b)
        mat[1:,take] = a + (dates0[take]-a + (7*DAY)*offsets[:,i,None]) % (weeks*7*DAY)
    return mat, offsets


def write_csv(df, name):
    # Keep the public move ledger precise enough to audit the two-normal-day boundary.
    digits = '%.12g' if name == 'moves.csv' else '%.7g'
    df.to_csv(ROOT / name, index=False, float_format=digits, lineterminator='\n')
