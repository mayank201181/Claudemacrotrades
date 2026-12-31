"""D17 topic 5. Dates and indicators only, no future returns."""
import numpy as np
import pandas as pd
from common import AUDIT, D, END, daily, states
from scan_inputs import credit, dxy, fx, rates

C = D/'cases'
RULES = ('lt17','ltmed')
LINK = ('curve_up','vvix_down','hy_tighter','usdjpy_up','audjpy_up')
REG = ('spx_above50','dxy_below50','ten_below50','slope_positive','fed_not_raising')
H = ('5','10','21','63','30cal','21delay')
STAMP = ('peak_date','low_date','cycle','date','hy_low_date','hy_date','treasury_date')
FLAG = ('age','eligible','early0','cross_low','first_low','primary')

def write(frame,name):
    frame.to_csv(C/f't05_{name}.csv',index=False,date_format='%Y-%m-%d',float_format='%.8f')

def frame():
    # Include S&P history before the VIX for warm-up.
    hist = daily('^GSPC').loc['1987':].copy()
    assert hist.index.is_unique and hist.close.gt(0).all()
    x = hist[['open','close']].rename(columns={'close':'spx'})
    x['vix'] = daily('^VIX').close.round(2)
    x['med'] = x.vix.rolling(252).median().round(3)
    x['high252'] = x.spx.rolling(252).max()
    x['dd'] = 100*(x.spx/x.high252-1)
    x['sma50'] = x.spx.rolling(50).mean()
    x['sma200'] = x.spx.rolling(200).mean()
    for h in (5,21):
        x[f'prior{h}_pct'] = 100*(x.spx/x.spx.shift(h)-1)
    x = x.join(states(x.spx).rename(columns={'vix':'vix_prior'}))
    # Median split uses the actual two-decimal VIX and current decision close.
    x['vix_now'] = np.where(x.med.isna(),'unknown',np.where(x.vix>x.med,'high','low'))
    x['vix_prior'] = x.vix_now.shift(1,fill_value='unknown')
    x['date'] = x.index
    return x

def calendar_frame(x):
    """Alternative literal trailing 12 calendar months, right-closed."""
    y=x.copy()
    left=y.index.searchsorted(y.index-pd.DateOffset(years=1),side='right')
    full=np.where(y.index>=y.index[0]+pd.DateOffset(years=1))[0]
    full_med=np.where(y.index>=y.vix.first_valid_index()+pd.DateOffset(years=1))[0]
    c,v=y.spx.to_numpy(),y.vix.to_numpy()
    y['high252']=np.nan
    y['med']=np.nan
    y.loc[y.index[full],'high252']=[np.max(c[left[j]:j+1]) for j in full]
    y.loc[y.index[full_med],'med']=np.round([np.median(v[left[j]:j+1]) for j in full_med],3)
    y['dd']=100*(y.spx/y.high252-1)
    y['vix_now']=np.where(y.med.isna(),'unknown',np.where(y.vix>y.med,'high','low'))
    y['vix_prior']=y.vix_now.shift(1,fill_value='unknown')
    return y,left

def clock(x,left=None):
    """One running trough and cycle. Renew only on a strict lower close."""
    n=len(x)
    peak=np.full(n,-1,dtype=int)
    trough=np.full(n,-1,dtype=int)
    cycle=np.full(n,-1,dtype=int)
    spx=x.spx.to_numpy()
    m=x.high252.to_numpy()
    start=lo=-1
    for i in range(251,n):
        if not (spx[i]>0 and m[i]>0):
            start=lo=-1
            continue
        if lo<0 or spx[i]<spx[lo]:
            if spx[i]<=.9*m[i]:
                if start<0:
                    start=i
                lo=i
                a=i-251 if left is None else left[i]
                peak[i]=i-np.argmax(spx[a:i+1][::-1])
            else:
                lo=-1
        if lo>=0:
            peak[i]=peak[lo]
            trough[i]=lo
            cycle[i]=start
        if spx[i]>=m[i]:
            start=lo=-1
    for k,z in [('peak',peak),('low',trough),('cycle',cycle)]:
        x[k if k=='cycle' else k+'_date'] = pd.Series(x.index[z],index=x.index).where(z>=0)
    x['age'] = np.where(trough>=0,np.arange(n)-trough,np.nan)
    for field in ['spx','vix','med','dd']:
        x['low_'+field] = x[field].reindex(x.low_date).to_numpy()
    x['peak_spx'] = x.spx.reindex(x.peak_date).to_numpy()
    x['eligible'] = x.age.between(1,10)
    # VIX starts on 2 Jan 1990. No absent observations before the cut.
    x=x.loc['1990':].copy()
    assert x.vix.gt(0).all() and x.open.gt(0).all() and x.index[-1]==END
    return x

def rule_frame(x,rule):
    a=x.copy()
    a['rule']=rule
    a['cut']=17. if rule=='lt17' else a.med
    a['low_cut']=17. if rule=='lt17' else a.low_med
    a['known']=a.cut.notna()
    a['below']=a.vix<a.cut
    def first(cond,key):
        return cond & cond.groupby(a[key]).cumsum().eq(1)
    trigger=a.below & a.eligible
    a['first_low']=first(trigger,'low_date')
    a['primary']=first(trigger,'cycle')
    a['cross_low']=first(trigger & a.low_vix.ge(a.low_cut),'cycle')
    a['early0']=first(a.below & a.age.between(0,10),'cycle')
    return a

def binary(s,yes):
    return pd.Series(np.where(s.notna(),np.where(yes,'yes','no'),'unknown'),index=s.index)

def changes(x,raw,name,scale):
    """Require the whole low-to-decision interval on the original input grid."""
    raw=raw.copy()
    assert raw.index.is_monotonic_increasing and raw.index.is_unique
    start=x.low_date if name!='hy' else x.hy_low_date
    end=x.date if name!='hy' else x.hy_date
    at_lo=pd.Series(raw.reindex(start).to_numpy(),index=x.index)
    latest=pd.Series(raw.reindex(end).to_numpy(),index=x.index)
    gaps=raw.isna().cumsum()
    n0=gaps.reindex(start).to_numpy()
    n1=gaps.reindex(end).to_numpy()
    z=(latest-at_lo)*scale if scale else 100*(latest/at_lo-1)
    x[name+'_change']=z.where(n1==n0)
    if name!='hy':
        x[name+'_low']=at_lo
        x[name]=latest
    return x[name+'_change']

def layers(x):
    y=x.copy()
    y['hy_date']=y.date.shift(2)
    y['hy_low_date']=y.hy_date.reindex(y.low_date).to_numpy()
    y['vix3m']=daily('^VIX3M').close.round(2)
    y['curve']=y.vix3m/y.vix
    y['curve_up']=binary(y.curve,y.curve>1)
    changes(y,y.curve,'curve',1)
    c=changes(y,daily('^VVIX').close.round(2),'vvix',1)
    y['vvix_down']=binary(c,c<0)
    c=changes(y,credit(),'hy',100)
    y['hy_tighter']=binary(c,c<0)
    yen=fx('USDJPY')
    for name,price in [('usdjpy',yen),('audjpy',yen*fx('AUDUSD'))]:
        c=changes(y,price,name,0)
        y[name+'_up']=binary(c,c>0)
    y['spx_above50']=binary(y.sma50,y.spx>y.sma50)
    dx=dxy()
    y['dxy']=dx
    y['dxy50']=dx.rolling(50).mean()
    y['dxy_below50']=binary(y.dxy50,y.dxy<y.dxy50)
    r=rates().copy()
    r['ten50']=r.Y10.rolling(50).mean()
    r['treasury_date']=r.index
    # Lag the Treasury benchmark one actual SIFMA day at minimum.
    lag=r.reindex(y.index-pd.Timedelta(days=1),method='ffill',tolerance=pd.Timedelta(days=6))
    lag.index=y.index
    y=y.join(lag)
    y['ten_below50']=binary(y.ten50,y.Y10<y.ten50)
    y['slope_positive']=binary(y.slope_bp,y.slope_bp>0)
    y['fed_not_raising']=binary(y.fed.where(y.fed!='unknown'),y.fed=='other')
    for label,fields in [('linked',LINK),('regime',REG)]:
        y[label+'_known']=y[list(fields)].ne('unknown').sum(axis=1)
        y[label+'_yes']=y[list(fields)].eq('yes').sum(axis=1)
        y[label]=binary(y[label+'_yes'].where(y[label+'_known']==5),y[label+'_yes']>=3)
    return y

def form():
    return layers(clock(frame()))

if __name__=='__main__':
    x=clock(frame())
    for rule in RULES:
        a=rule_frame(x,rule)
        print(rule,a[['first_low','primary','cross_low','early0','eligible']].sum().to_dict())
        print(a.loc[a.first_low,['peak_date','low_date','age','low_dd','low_vix','vix','cut','primary']].to_string())
