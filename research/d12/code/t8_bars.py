"""Cash SPX and 10y yield intraday closes keyed by bar open in America/New_York.

Public archives for D12 releases. Reconcile sessions, prices and clocks to
Yahoo ^GSPC separately. File digests cover the complete raw input, not outputs.
"""
from functools import lru_cache
import numpy as np
import pandas as pd
import common
from sources import fetch, NY

IB = 'https://raw.githubusercontent.com/birddograbbit/DecisionTree/2c0b8883213ae826f8ddf203568ff6b1cd292b44/data/raw/'
YF = 'https://raw.githubusercontent.com/Alexduanran/spx-0dte-archive/53495c43bb3c6df82a0ed0462b9ff0fa278f5fb6/features/'
FILES = [
    (IB + 'historical_data_INDEX_SPX_5_mins_201906-202207.csv',
     'dc57b5f83c6c197792aa85b8f33e5909a1a5d6d5e9253680693432617dae0c18'),
    (IB + 'historical_data_SPX_5_mins_202207-202507.csv',
     '528d633fc30a55401ee4506636faeb304d7fc5d13ca318c35260f233fdac0517'),
    (YF + 'intraday.csv', '0b5c68192fd080bf3617e8e70e9844ca8edf68365690ac1802dd02b75bc9a0c6'),
]


@lru_cache(None)
def spx():
    spot = common.yahoo('^GSPC')
    frames = []
    for url, digest in FILES:
        path = fetch('t8_' + url.rsplit('/', 1)[-1], url, digest)
        bars = pd.read_csv(path)
        if url.startswith(IB):
            bars.index = pd.to_datetime(bars.date, utc=True).dt.tz_convert(NY)
        else:
            bars.index = pd.to_datetime(bars.date + ' ' + bars.time).dt.tz_localize(NY)
        assert bars.index.is_unique and bars.index.is_monotonic_increasing
        dates = bars.index.tz_localize(None).normalize()
        assert spot.loc[dates.min():dates.max()].index.equals(dates.unique())
        # Check every bar against that NY session's bounds, not a CFD or ETF.
        price = bars.close
        assert price.notna().all()
        assert (price >= spot.low.reindex(dates).values - .05).all()
        assert (price <= spot.high.reindex(dates).values + .05).all()
        if url.startswith(IB):
            assert np.allclose(bars.open.groupby(dates).first(),
                               spot.open.reindex(dates.unique()), atol=.001, rtol=0)
        else:
            live = common.hourly('^GSPC', interval='5m', start='2026-10-29').close.dropna()
            both = live.index.intersection(price.index)
            assert len(both) >= 3000 and np.allclose(live[both],price[both],atol=.001,rtol=0)
            assert price.groupby(dates).count().reindex(common.CHECK, fill_value=0).tolist()==[79,79,43,0]
        frames.append(price.rename('close'))
    result = pd.concat(frames)
    assert result.index.is_unique and result.index.is_monotonic_increasing
    return result


YIELD = 'https://raw.githubusercontent.com/Seggov/seasonal-market-dashboard/58b54c115ee12efc48376831b5def3e272057baf/data/'


@lru_cache(None)
def us10y():
    """TradingView US10Y hourly closes in percent. Index is the bar OPEN in New York."""
    info = fetch('t8_FUENTES_DATOS.txt', YIELD+'FUENTES_DATOS.txt',
                 '2f5d2e2f9bc6553d508b7f75e260b79206c361c94a9bae29e75b859275a9e55d').read_text()
    assert 'US10Y son exportaciones OHLC de TradingView' in info
    path = fetch('t8_US10Y_1h.csv', YIELD+'US10Y_1h.csv',
                 'a9e9c072451a12306d2b239e1634aa445132884fc891fb730abd0b7fda35fd1f')
    bars = pd.read_csv(path, parse_dates=['timestamp_utc'], index_col='timestamp_utc').tz_convert(NY)
    assert bars.index.is_unique and bars.index.is_monotonic_increasing and len(bars)==42173
    assert (bars.index.minute==0).all() and bars.close.between(bars.low,bars.high).all()
    # A cash-market series need not equal the constant-maturity interpolation.
    marks = bars.close[bars.index.hour==14].copy()
    marks.index = marks.index.tz_localize(None).normalize()
    both = pd.concat([marks,common.us()['10y']],axis=1).dropna()
    assert len(both)==1913 and both.corr().iloc[0,1] > .9999
    assert (both.close-both['10y']).abs().max() < .08
    return bars.close.round(4)
