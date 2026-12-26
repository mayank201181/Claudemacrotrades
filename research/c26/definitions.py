"""Fixed scope, clocks, units and round-trip assumptions. One basis point = 1e-4."""
from __future__ import annotations

from io import StringIO
import math

import pandas as pd

from public import get

FX = 'EUR JPY GBP CHF AUD NZD CAD SEK NOK CNH KRW INR IDR THB SGD TWD MYR PHP BRL MXN ZAR'.split()
RATES = 'US2Y US5Y US10Y US30Y DE2Y DE10Y UK10Y JP10Y AU10Y'.split()
INDEX = 'SPX NDX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 NIFTY STI ASX200 JCI BOVESPA SOX'.split()
COMMODITY = 'BRENT WTI NATGAS TTF GOLD SILVER COPPER'.split()
UNIVERSE = FX + RATES + INDEX + COMMODITY + ['VIX', 'DXY']
NY_SOURCES = 'US2Y US10Y SPX SOX NDX DXY BRENT GOLD COPPER VIX'.split()
EAST = 'N225 TOPIX KOSPI TAIEX HSI CSI300 NIFTY ASX200 STI JPY KRW TWD CNH INR IDR THB SGD MYR PHP AUD JP10Y AU10Y'.split()
ASIA_SOURCES = 'N225 KOSPI HSI CNH JPY JP10Y'.split()
WEST = 'DE10Y US10Y SPX DXY AUD COPPER'.split()
CLASSES = {
    **dict.fromkeys(FX + ['DXY'], 'FX'), **dict.fromkeys(INDEX, 'equities'),
    **dict.fromkeys(RATES + ['JGB_F', 'BUND_F', 'US2_F'], 'rates'),
    **dict.fromkeys(COMMODITY, 'commodities'), 'VIX': 'volatility',
}
BANK = {
    **dict.fromkeys(['JP10Y', 'N225', 'TOPIX', 'JPY', 'JGB_F'], 'JP'),
    'KOSPI': 'KR', 'KRW': 'KR', 'TAIEX': 'TW', 'TWD': 'TW', 'HSI': 'HK',
    'CSI300': 'CN', 'CNH': 'CN', 'NIFTY': 'IN', 'INR': 'IN', 'IDR': 'ID',
    'STI': 'SG', 'SGD': 'SG', 'AUD': 'AU', 'ASX200': 'AU', 'AU10Y': 'AU',
    'THB': 'TH', 'MYR': 'MY', 'PHP': 'PH'
}
PROXY_RATE = {'JGB_F', 'BUND_F', 'US2_F'}
# Annual changes to this universe are not allowed in a dated replay.
EARLY_END = '2018-12-31'
GRID = pd.bdate_range('2000-01-03', '2026-12-25')
DRAWS = 2000
SEED = 20261226
STATES = ['all', 'vix_hi', 'vix_lo', 'move_hi', 'move_lo', 'corr_pos', 'corr_neg']
FLOOR = {**dict.fromkeys(FX, 5.), **dict.fromkeys('CNH KRW TWD INR IDR THB MYR PHP'.split(), 10.),
         **dict.fromkeys(RATES, .5), 'DXY': 5., 'VIX': 20.}


def floor(symbol):
    return FLOOR.get(symbol, 5.)


# Modelled floors. Direct proxies and analogues deliberately remain distinct.
# Order follows UNIVERSE. FX costs refer to underlying spot, not an NDF fixing.
FIXED = dict(zip(UNIVERSE + ['JGB_F', 'BUND_F', 'US2_F'], [
    2, 2, 3, 3, 3, 4, 3, 6, 6, 6, 12, 10, 20, 10, 4, 12, 15, 15, 12, 6, 12,
    .7, .5, .5, .6, .7, .5, .7, .8, .8,
    2, 3, 4, 4, 4, 4, 5, 6, 12, 10, 8, 10, 15, 10, 10, 6, 18, 15, 8,
    8, 8, 12, 20, 5, 10, 10, 100, 4, 4, 3, 3
], strict=True))
CARVER = ('https://raw.githubusercontent.com/robcarver17/reports/'
          '7ec0e3598dcb89d045ccdbcaad73734541370c95/Costs_report')
MARKERS = dict(zip(UNIVERSE + ['JGB_F', 'BUND_F', 'US2_F'], (
    'EUR JPY GBP CHF AUD NZD CAD SEK NOK AUD KRWUSD INR INR INR AUD KRWUSD INR INR MXP MXP ZAR '
    'US2 US5 US10 US30 SHATZ BUND GILT JGB US10 '
    'SP500 NASDAQ RUSSELL EUROSTX DAX FTSE100 NIKKEI TOPIX KOSPI MSCITAIWAN HANG HANGENT CHINAA-CON MSCIEMASIA MSCIASIA SPI200 MSCIEMASIA BOVESPA NASDAQ '
    'BRENT-LAST CRUDE_W GAS_US GAS_US GOLD SILVER COPPER VIX DX JGB BUND US2').split(), strict=True))
ANALOGUES = set('CNH IDR THB SGD TWD MYR PHP BRL AU10Y TAIEX CSI300 NIFTY STI JCI SOX TTF'.split())
# Auxiliary OHLC tapes validate USD legs. They are never extra outcome tests.
for _base in ['EUR','GBP','AUD']:
    for _quote in ['JPY','CNH','NZD']:
        _pair = _base + _quote
        FIXED[_pair] = FIXED[_base] + FIXED[_quote]
        MARKERS[_pair] = MARKERS[_base]
        ANALOGUES.add(_pair)
        CLASSES[_pair] = 'FX'
DURATION = dict(zip(RATES, [1.8, 4.5, 8., 16., 1.8, 8., 8., 9., 8.], strict=True))


def cost_table():
    """Freeze conservative budgets. The Dec 2026 report is a uniform stress, not a past signal."""
    text = get(CARVER).decode()
    if 'Costs report produced on 25/12/2026' not in text:
        raise ValueError('Unexpected transaction cost edition')
    section = text.split('SR costs (using stored slippage)')[1].split('percentage_cost')[1]
    numbers = {}
    for row in StringIO(section):
        if row.startswith('====='):
            break
        a = row.split()
        if len(a) == 4:
            numbers[a[0].rstrip('*')] = float(a[1]) * 1e4
    out = []
    for name, cash in FIXED.items():
        ref = MARKERS[name]
        proxy = numbers[ref]
        # Two one-way costs and a 25% allowance, rounded up. Yields are in yield bp.
        budget = math.ceil(2.5 * proxy / DURATION.get(name, 1.) * 10 - 1e-9) / 10
        out.append(dict(market=name, asset=CLASSES[name], units='yield bp' if name in RATES else 'price bp',
                        assumption=cash, reference=ref, analogous=name in ANALOGUES, one_way_price_bp=round(proxy, 4),
                        assumed_duration=DURATION.get(name), round_trip=max(budget, cash),
                        normal_floor=floor(name), source=CARVER, source_date='2026-12-25'))
    return pd.DataFrame(out).set_index('market')
