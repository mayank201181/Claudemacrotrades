from fetch import *
def alternatives():
    root='https://fred.stlouisfed.org/'
    al='https://alfred.stlouisfed.org/'
    fed='https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&series='
    return {'fredtable.txt':root+'data/DEXJPUS.txt','fredtable.html':root+'data/DEXJPUS',
    'fredseries.html':root+'series/DEXJPUS',
    'fredfull.csv':FRED+'DEXJPUS&cosd=1971-01-04&coed=2026-12-16',
    'alfred.csv':al+'graph/alfredgraph.csv?bgcolor=%23ebf3fb&id=DEXJPUS&vintage_date=2026-12-16',
    'fedddp.html':'https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H10',
    'fedh10.html':'https://www.federalreserve.gov/releases/h10/hist/dat00_ja.htm',
    'fedh10all.csv':'https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=csv&label=include&layout=seriescolumn',
    'fxYVIX.json':'https://query1.finance.yahoo.com/v8/finance/chart/%5EJYVIX?range=10y&interval=1d',
    'fxYVIXalt.json':'https://query1.finance.yahoo.com/v8/finance/chart/%5EVXYEN?range=10y&interval=1d',
    'fxYVOL.json':'https://query1.finance.yahoo.com/v8/finance/chart/%5EVXJYN?range=10y&interval=1d',
    'cboevxjyn.csv':CBOE+'VXJYN_History.csv','cboefxy.csv':CBOE+'VXFXY_History.csv',
    'dukaday.bi5':'https://datafeed.dukascopy.com/datafeed/USDJPY/2026/11/BID_candles_hour_1.bi5',
    'dukadaily.bi5':'https://datafeed.dukascopy.com/datafeed/USDJPY/1991/BID_candles_day_1.bi5'}
if __name__=='__main__':collect(alternatives(),4)
