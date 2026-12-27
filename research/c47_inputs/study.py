import json,os,numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore')
from types_ import T,CAND
PX='/tmp/w/px/'
S={'DXY':'DX-Y.NYB','USDJPY':'JPY=X','EURUSD':'EURUSD=X','GBPUSD':'GBPUSD=X','AUDUSD':'AUDUSD=X','NZDUSD':'NZDUSD=X','USDCAD':'CAD=X','USDCHF':'CHF=X','USDSEK':'SEK=X','USDNOK':'NOK=X',
'USDKRW':'KRW=X','USDCNH':'CNH=X','USDSGD':'SGD=X','USDINR':'INR=X','USDIDR':'IDR=X','USDPHP':'PHP=X','USDTHB':'THB=X','USDTWD':'TWD=X','USDMYR':'MYR=X',
'GOLD':'GC=F','COPPER':'HG=F','BRENT':'BZ=F','WTI':'CL=F','SPX':'^GSPC','NDX':'^NDX','RTY':'RTY=F','SX5E':'^STOXX50E','DAX':'^GDAXI','FTSE':'^FTSE','N225':'^N225','HSI':'^HSI','HSCEI':'^HSCE','SSEC':'000001.SS',
'ASX200':'^AXJO','NZ50':'^NZ50','TSX':'^GSPTSE','SMI':'^SSMI','OMX':'^OMX','KOSPI':'^KS11','KOSDAQ':'^KQ11','NIFTY':'^NSEI','JKSE':'^JKSE','PSEI':'PSEI.PS','SET':'^SET.BK','TAIEX':'^TWII','KLCI':'^KLSE','STI':'^STI','ZT':'ZT=F','ZN':'ZN=F'}
def q(sym,iv):
    r=json.load(open(PX+sym.replace('^','_')+f'_{iv}.json'))['chart']['result'][0]
    s=pd.Series(r['indicators']['quote'][0]['close'],index=pd.to_datetime(r['timestamp'],unit='s',utc=True),dtype=float).dropna()
    return s[~s.index.duplicated()].sort_index()
def clean(s,fx):
    p,n=s.shift(1),s.shift(-1); lim=.006 if fx else .03
    bad=((s/p-1).abs()>lim)&((s/n-1).abs()>lim)&((n/p-1).abs()<((s/p-1).abs()/3))
    return s[~bad]
def load(iv):
    o={}
    for k,v in S.items():
        s=q(v,iv); 
        for _ in range(2): s=clean(s,v.endswith('=X'))
        if iv=='60m': s.index=s.index+pd.Timedelta('1h')      # value known at the end of the bar
        o[k]=np.log(s)
    u={k[3:]:o[k] for k in o if k.startswith('USD')and len(k)==6}; u.update({k[:3]:-o[k] for k in o if k.endswith('USD')and len(k)==6}) # log units per USD
    u['USD']=None
    def cross(a,b):
        x=u[b]; y=u[a]; idx=x.index.union(y.index)
        d=pd.concat([x.reindex(idx).ffill(limit=3),y.reindex(idx).ffill(limit=3)],axis=1).dropna(); return d.iloc[:,0]-d.iloc[:,1]
    for cs in CAND.values():
        for c in cs:
            if c not in o and len(c)==6 and c[:3] in u and c[3:] in u: o[c]=cross(c[:3],c[3:])
    return o
YCLK={'US':21,'EU':11,'UK':16.5,'JP':6,'AU':6.5,'CA':21,'SE':15,'KR':7,'SG':9}
Y=pd.read_csv('/tmp/w/yields.csv',index_col=0,parse_dates=True)
def yields():
    o={}
    for c in Y.columns:
        s=Y[c].dropna(); s=s[s.index.weekday<5]; s.index=(s.index+pd.Timedelta(hours=YCLK[c[:2]])).tz_localize('UTC'); o[c]=s*100   # bp
    return o
def isy(m): return m[:2] in YCLK and m[2:] in('2Y','3Y','10Y')
def endt(t,h):
    e=t+pd.Timedelta(hours=h)
    # skip Fri 22:00 - Sun 22:00 UTC
    fri=t.normalize()+pd.Timedelta(days=(4-t.weekday())%7)+pd.Timedelta(hours=22)
    if t<fri<e: e+=pd.Timedelta(hours=48)
    return e
def mv(s,t,h,need=False):
    """move from last value at or before t0 to last value at or before t0+h trading hours"""
    i=s.index.searchsorted(t,side='right')-1
    e=endt(t,h); j=s.index.searchsorted(e,side='right')-1
    if i<0 or j<=i or (t-s.index[i])>pd.Timedelta(days=4) or e>s.index[-1]+pd.Timedelta(hours=2): return np.nan
    return s.iloc[j]-s.iloc[i]
def ymv(s,t):
    i=s.index.searchsorted(t-pd.Timedelta(minutes=5))-1; j=s.index.searchsorted(t+pd.Timedelta(minutes=20))
    if i<0 or j>=len(s) or (s.index[j]-s.index[i])>pd.Timedelta(days=5): return np.nan
    return s.iloc[j]-s.iloc[i]
