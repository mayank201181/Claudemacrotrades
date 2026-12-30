"""Quote units, selected by convention before accessing the study bars."""
FIGURES = {
    'EURUSD': .01, 'USDJPY': 1, 'GBPUSD': .01, 'USDCHF': .01, 'AUDUSD': .01,
    'NZDUSD': .01, 'USDCAD': .01, 'USDSEK': .1, 'USDNOK': .1, 'USDCNH': .1,
    'USDKRW': 10, 'USDINR': 1, 'USDIDR': 100, 'USDTHB': 1, 'USDSGD': .01,
    'USDTWD': 1, 'USDMYR': .1, 'USDPHP': 1, 'USDBRL': .1, 'USDMXN': .1,
    'USDZAR': .1, 'EURJPY': 1, 'AUDJPY': 1, 'EURCHF': .01, 'EURGBP': .01,
    'EURNOK': .1, 'EURSEK': .1, 'XAUUSD': 100, 'BRENT': 5,
}
MANAGED = 'USDCNH USDINR USDIDR USDMYR USDSGD USDTWD USDKRW USDPHP USDTHB'.split()
FX = list(FIGURES)[:-2]
