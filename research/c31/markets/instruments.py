"""Fixed C31 measurement universe. All yield series use bp."""
from __future__ import annotations

FX = ('EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK USDCNH '
      'USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR USDPHP USDBRL USDMXN USDZAR').split()
EXTRA_FX = ['USDHKD', 'USDVND']
MANAGED = set('USDCNH USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR USDPHP USDHKD USDVND'.split())
EQUITIES = ('SPX NDX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 NIFTY '
            'STI ASX200 JCI BOVESPA').split()
ADDITIONAL = ['KOSDAQ', 'PSEI', 'VNINDEX', 'SOX']
RATES = 'US2Y US5Y US10Y US30Y DE2Y DE10Y UK10Y JP10Y AU10Y'.split()
FUTURES = 'BRENT WTI NATGAS TTF SILVER COPPER'.split()
BULLION = ['XAUUSD']
SHARED = FX + RATES + EQUITIES + FUTURES + BULLION + ['VIX']
FULL = SHARED + EXTRA_FX + ADDITIONAL
CORE_FX = 'USDJPY USDKRW USDINR USDTWD USDPHP USDHKD USDVND'.split()
CORE = CORE_FX + 'KOSPI KOSDAQ TAIEX HSI N225 NIFTY PSEI VNINDEX SPX JP10Y US10Y'.split()
VENUES = {'USDKRW': 'XKRX', 'USDINR': 'XNSE', 'USDTWD': 'XTAI', 'USDHKD': 'XHKG',
          'USDPHP': 'XPHS', 'USDVND': 'XSTC', 'USDJPY': 'XJPX'}
OHLC = ['open', 'high', 'low', 'close']
COLUMNS = [*OHLC, 'clock', 'source', 'front', 'stale', 'fresh_clock', 'home_closed']


def category(ticker):
    if ticker in FX + EXTRA_FX:
        return 'FX'
    if ticker in RATES:
        return 'yield'
    if ticker in EQUITIES + ADDITIONAL:
        return 'equity'
    if ticker in FUTURES + BULLION:
        return 'commodity'
    if ticker == 'VIX':
        return 'volatility'
    raise ValueError(ticker)
