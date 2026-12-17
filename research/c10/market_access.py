"""Download the underlying Fed H.10 series and verify hourly file layout."""
from fetch import *
FED='https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip'
DUKA='https://datafeed.dukascopy.com/datafeed/USDJPY/'
def dukas(y,m,side='BID'):
    return f'{DUKA}{y}/{m-1:02d}/{side}_candles_hour_1.bi5'
def market_access():
    return {'h10.zip':FED, 'duka2026.bi5':DUKA+'2026/BID_candles_day_1.bi5',
    'duka1m.bi5':DUKA+'2026/11/16/BID_candles_min_1.bi5',
    'dukaNY.bi5':DUKA+'2026/11/16/21h_ticks.bi5',
    'duka_alt.bi5':'https://freeserv.dukascopy.com/2.0/index.php?path=chart/json3&instrument=USD/JPY&offer_side=BID&interval=1HOUR&splits=true&stocks=true&jsonp=',
    **{f'USDJPY_{y}{m:02d}_BID.bi5':dukas(y,m) for y,m in [(2026,11),(2026,12),(2024,5),(2003,1),(1997,10),(1991,4)]}}
if __name__=='__main__':collect(market_access(),5)
