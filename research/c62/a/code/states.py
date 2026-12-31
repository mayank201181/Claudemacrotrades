"""C62 state engine. No forward price changes are calculated in this module."""
from pathlib import Path
import numpy as np, pandas as pd
from technicals.indicators import evaluate
from provisional import pending

OUT=Path(__file__).resolve().parents[1]
FX=('dollar_pairs','asian_fx','crosses')
FRAMES=['D','W_last','W_now']
FIELDS=['trend','mom','vote','macd','rsi']
def read(file=OUT/'panel/bars.csv.gz'):
    bars=pd.read_csv(file,parse_dates=['date']).set_index('date')
    bars['segment']=bars.market.ne(bars.market.shift()).to_numpy()|(bars.index.to_series().diff().dt.days.to_numpy()>30)
    bars['segment']=bars.segment.cumsum()
    return bars

def desk(d,b):
    """BAND and compute from scripts/trendlabels/trendlabels.py. Preserve +/-2."""
    c,h,l=[d[i].to_numpy() for i in ('close','high','low')]
    p=np.r_[np.nan,c[:-1]]
    tr=np.maximum.reduce([h-l,abs(h-p),abs(l-p)])
    atr=pd.Series(tr).rolling(20).mean().to_numpy()
    m=d.close.rolling(5).mean().to_numpy()
    hi=d.high.rolling(5).max().shift().to_numpy()
    lo=d.low.rolling(5).min().shift().to_numpy()
    result=np.zeros(len(d),dtype=int)
    for i in range(34,len(d)):
        old=result[i-1]
        if c[i]<lo[i]: v=-2
        elif c[i]>hi[i]: v=2
        elif c[i]<m[i]-b*atr[i]: v=-1
        elif c[i]>m[i]+b*atr[i]: v=1
        elif old==-2 and c[i]>m[i]:v=-1
        elif old==2 and c[i]<m[i]:v=1
        else:v=old
        result[i]=v
    return result

def evaluated(d,tf,b):
    x,t=evaluate(d,tf)
    vote=sum(s.state.fillna(0).to_numpy() for s in t.values())
    vote[:252 if tf=='D' else 199]=np.nan
    trend=np.sign(np.round(x['sma5']-x['sma35'],11))
    mom=desk(d,b)
    a=np.column_stack([trend,mom,vote,np.sign(x['macd_hist']),np.sign(x['rsi14']-50)])
    a[:34]=np.nan
    return a,x,mom

def turn(v):
    """Opposite prior nonzero state, new side absent for three sessions, then refractory interval."""
    x=np.sign(v.astype(float))
    p=x.replace(0,np.nan).ffill().shift()
    mask=(x*p<0)&(x!=x.shift(1))&(x!=x.shift(2))&(x!=x.shift(3))&x.shift(3).notna()
    z=np.zeros(len(x),np.int8)
    last=-5
    for i in np.flatnonzero(mask):
        if i>=last+5:
            z[i]=x.iat[i];last=i
    return z

def age(x):
    s=np.sign(x)
    idx=np.arange(len(x))
    start=s.ne(s.shift()).to_numpy()
    return np.where(s.isna(),np.nan,idx-np.maximum.accumulate(start*idx))

def engine(d,diagnose=False):
    cls=d['class'].iat[0]
    scale=100 if cls=='yields' else 1
    b=.5 if cls in FX else .25
    daily,_,_=evaluated(d,'D',b)
    idx=d.index
    wk=idx.to_period('W-FRI')
    k=pd.factorize(wk)[0]
    ends=np.r_[np.flatnonzero(np.diff(k)),len(d)-1]
    w=d.groupby(k).agg(dict(open='first',high='max',low='min',close='last'))
    last,x,wm=evaluated(w,'W',b)
    now=pending(d,k,ends,w,x,wm,b)
    now[k<34]=np.nan
    # On Fridays the as-of bar is itself closed. Preserve reference floating point ties.
    fri=idx.day_of_week==4
    if diagnose:
        print('weekly reference differences',np.sum(~np.isclose(now[ends],last,equal_nan=True),axis=0))
    now[fri]=last[k[fri]]
    known=k-(~fri).astype(int)
    z=np.column_stack([daily,np.where((known>=0)[:,None],last[known],np.nan),now])
    s=pd.DataFrame(z,index=idx,columns=[f+'_'+a for f in FRAMES for a in FIELDS])
    c=d.close
    s['unit']=1.2533*scale*c.diff().abs().shift().rolling(21).mean()
    s['distance']=(c-c.rolling(20).mean())*scale/s.unit.where(s.unit>0)
    for n,m,name in [(20,100,'D_long'),(25,175,'D_proxy')]:
        s[name]=np.sign(np.round(c.rolling(n).mean()-c.rolling(m).mean(),11))
    s['side200']=np.sign(c-c.rolling(200).mean())
    s['vol_high']=(s.unit>s.unit.rolling(252).median()).astype(float).where(s.unit.rolling(252).count()==252)
    for f in FRAMES:
        for key in ['trend','mom','vote']:
            p=f+'_'+key
            s[p+'_age']=age(s[p])
    for key in FIELDS[1:]:
        s['turn_'+key]=turn(s['D_'+key])
    for key in ['mom','vote']:
        for f in FRAMES:
            s[f+'_'+key+'_sign']=np.sign(s[f+'_'+key])
    return s

def relation(a,b):return np.select([a*b>0,a*b<0],['WITH','AGAINST'],default='TIED/NA')
def build(bars,target=OUT):
    rows=[]
    for seg,d in bars.groupby('segment',sort=False):
        s=engine(d)
        rows.append(pd.concat([d[['market','class','segment','basis','clock']],s],axis=1))
    states=pd.concat(rows)
    today=states.groupby('market',sort=False).tail(1).copy()
    for f in FRAMES[1:]:
        for a in ['mom','vote']:
            for b in ['trend','mom','vote']:
                today[a+'_vs_'+f+'_'+b]=relation(today['D_'+a],today[f+'_'+b])
    today['WITH_AGAINST']=today.mom_vs_W_last_trend
    today.drop(columns=['segment','distance']).to_csv(target/'states_today.csv',float_format='%.10g')
    return states
if __name__=='__main__':
    build(read())
