"""Parse public intraday downloads into a fixed panel for offline replay."""
from state_B import *
from hour_fetch import cache,FX
import json
COLS=['open','high','low','close']
NY='America/New_York'
FUT={'ES=F':('SPX','indices',.25),'NQ=F':('NDX','indices',.25),
     'NIY=F':('N225','indices',5.),'CL=F':('WTI','energy',.01)}
D=FX+['XAUUSD']
SYMBOLS=D+list(FUT)
def read_download(sym):
    entries=[]
    if sym in FUT:
        path=cache/(sym+'.json')
        data=json.loads(path.read_bytes())['chart']['result'][0]
        assert data['meta']['symbol']==sym
        d=pd.DataFrame(data['indicators']['quote'][0],index=pd.to_datetime(data['timestamp'],unit='s',utc=True))
        url='https://query1.finance.yahoo.com/v8/finance/chart/'+sym+'?interval=60m&range=730d'
        entries.append(dict(symbol=sym,url=url,n=len(d),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    else:
        rows=[]
        for path in sorted(cache.glob(sym+'_*.js'),reverse=True):
            buf=path.read_bytes()
            part=[row for row in json.loads(buf.strip()[4:-2]) if isinstance(row,list) and len(row)==6]
            rows.extend(part)
            url=('https://freeserv.dukascopy.com/2.0/index.php?path=chart%2Fjson3&instrument='+
                 sym[:3]+'%2F'+sym[3:]+'&offer_side=BID&interval=1HOUR&time_direction=P&last_update='+
                 path.stem.split('_')[-1]+'000&limit=30000&splits=true&stocks=true&jsonp=a45')
            entries.append(dict(symbol=sym,url=url,n=len(part),sha256=hashlib.sha256(buf).hexdigest()))
        d=pd.DataFrame(rows,columns=['stamp',*COLS,'volume'])
        d.index=pd.to_datetime(d.pop('stamp'),unit='ms',utc=True)
    assert len(d),sym
    d=d[~d.index.duplicated()].sort_index()
    d=d[(d.low>0)&(d.high>=d[['open','close']].max(axis=1))&(d.low<=d[['open','close']].min(axis=1))]
    d=d[(d.index.minute==0)&(d.index.second==0)&np.isfinite(d[COLS]).all(axis=1)]
    d=d[(d.volume>0)|((sym in FUT)&(d.high>d.low))]
    ny=d.index.tz_convert(NY).tz_localize(None)
    shift=ny+pd.Timedelta(hours=7)
    dates=shift.normalize()
    valid=(dates>='2000-01-01')&(dates<='2026-12-30')&(dates.day_of_week<5)
    valid&=~(((dates.month==1)&(dates.day==1))|((dates.month==12)&(dates.day==25)))
    if sym not in FX: valid&=ny.hour!=17
    d=d.loc[valid,COLS].copy()
    d.insert(0,'utc_start',d.index.as_unit('s').astype('int64'))
    d.insert(0,'symbol',sym)
    return entries,d
def prepare():
    import gzip
    (OUT/'panel').mkdir(exist_ok=True)
    sources=[]
    temp=WORK/'hourly.csv.gz'
    with gzip.GzipFile(filename='',mode='wb',compresslevel=4,mtime=0,fileobj=temp.open('wb')) as gz:
        for i,sym in enumerate(SYMBOLS):
            source,d=read_download(sym)
            sources+=source
            print(sym,len(d),d.index.min(),d.index.max(),flush=True)
            d.to_csv(gz,index=False,header=i==0)
    temp.replace(OUT/'panel/hourly.csv.gz')
    save('hour_sources.csv',sources)
if __name__=='__main__':prepare()
