import ctypes as ct
import numpy as np,pandas as pd
from pathlib import Path
A=Path('pack/a_out')
B=Path('out/b_small')
O=Path('out')
L=Path('pack/b_large')
P=Path('work')
lib=ct.CDLL(str(P/'states.so'))
frames=['D','W_last','W_now']
cols=[f+'_'+s for f in frames for s in ['trend','mom','vote','macd','rsi']]
def calc(df,b):
    x=np.ascontiguousarray(df[['day','high','low','close']].values,dtype='float64')
    z=np.empty((len(x),15))
    lib.build(len(x),ct.c_void_p(x.ctypes.data),ct.c_void_p(z.ctypes.data),ct.c_double(b))
    return z.astype('int16')
def age(a):
    s=np.sign(np.asarray(a))
    t=np.arange(len(a))
    return t-np.maximum.accumulate(t*np.r_[True,s[:-1]!=s[1:]])
def turns(a,q=3,warm=34):
    s=np.sign(np.asarray(a)).astype(int)
    r=np.zeros(len(a),dtype='int8')
    ix=np.flatnonzero(s)
    ii=ix[1:][s[ix[1:]]!=s[ix[:-1]]]
    for j in range(1,q+1):
        ii=ii[(ii>=q)&(s[ii-j]!=s[ii])]
    ready=warm+q
    for i in ii:
        if i>=ready:
            r[i]=s[i]; ready=i+5
    return r
def trend(c,a,b):
    return np.sign((c.rolling(a).mean()-c.rolling(b).mean()).round(11)).fillna(0)
def one(f,cost,doCheck):
    f=f.reset_index(drop=True)
    m=f.market[0]; group=f['class'][0]
    fx=group in ['dollar_pairs','crosses','asian_fx']
    b=.5 if fx else .25
    z=calc(f,b)
    f[cols]=z
    for k in doCheck: assert np.array_equal(calc(f.iloc[:k+1],b)[-1],z[k])
    f['fri']=f.day%7==6
    f['week']=f.day//7
    f['year']=f.date.dt.year
    f['month']=f.year*100+f.date.dt.month
    f['late']=f.year.ge(2019)
    f['fx']=fx
    f['real']=f.basis.eq('high_low')
    f['NY']=f.clock.str.contains('17:00 America/New_York')
    f['verified']=f.NY.rolling(1000).min()==1
    c=f.close
    sc=100 if group=='yields' else 1
    f['unit']=1.2533*c.diff().abs().shift().rolling(21).mean()*sc
    f['u']=f.unit/sc
    f['cost']=(1. if sc==100 else (c.abs()*float(cost.floor.split()[0])/1e4).clip(lower=2*cost.A33_quote_units))/f.unit
    f['D_long']=trend(c,20,100)
    f['D_proxy']=trend(c,25,175)
    f['side200']=np.sign(c-c.rolling(200).mean())
    f['vol_high']=(f.u>f.u.rolling(252).median()).astype(int).where(f.u.rolling(252).median().notna())
    f['dist']=(c-c.rolling(20).mean())*sc/f.unit
    f['rms']=np.sqrt((c*sc).diff().pow(2).shift().rolling(21).mean())
    f['rank']=f.rms.rolling(252).rank(pct=True)
    for a in frames:
        for k in ['trend','mom','vote']:
            name=a+'_'+k
            f[name+'_age']=age(f[name])
            f[name+'_sign']=np.sign(f[name])
    for k in ['mom','vote','rsi','macd']:
        f['turn_'+k]=turns(f['D_'+k],3,252 if k=='vote' else 34)
        if k in ['mom','vote']:
            for q in [2,5]:f['q'+str(q)+k]=turns(f['D_'+k],q,252 if k=='vote' else 34)
    # Weekly values are released on Friday or delayed to the first subsequent print
    end=np.flatnonzero(f.week.ne(f.week.shift(-1)))
    release=end+(~f.fri.values[end])
    k=np.searchsorted(release,np.arange(len(f)),side='right')-1
    # Friday display equals committed state. On holiday weeks, the final
    # provisional stochastic reading may round differently at a threshold.
    assert np.all(z[k>=0,5:7]==z[end[k[k>=0]],10:12])
    assert np.all(z[f.fri,5:10]==z[f.fri,10:])
    f['short']=np.isin(np.arange(len(f)),release[release>end])
    f['pub']=np.isin(np.arange(len(f)),release)
    w=c.iloc[end].reset_index(drop=True)
    stretch=((w-w.rolling(20).mean())/f.u.values[end]).rolling(52).rank()
    f['stretch']=np.where(k<0,np.nan,((stretch.values[k]-26.5)/51))
    price=c*sc
    for h in (5,20,60):
        f['move'+str(h)]=((price.shift(-h-1)-price.shift(-1))/f.unit).where(f.late==f.late.shift(-h-1))
        f['open'+str(h)]=((c.shift(-h-1)-f.open.shift(-1))/f.u).where((f.late==f.late.shift(-h-1))&f.real.shift(-1).eq(True))
        f['delay'+str(h)]=((price.shift(-h-4)-price.shift(-4))/f.unit).where(f.late==f.late.shift(-h-4))
    f['open_available']=f.real.shift(-1).eq(True)
    f['complete']=f.late==f.late.shift(-20)
    f['full']=f.real.rolling(20).min().shift(-21).eq(1)
    for suffix,high,low,base,delay in [('path',f.high,f.low,c,21),('intr',f.high,f.low,f.open,20),('mark',c,c,c,21)]:
        ok=f.late==f.late.shift(-delay)
        if suffix=='intr':ok&=f.open_available
        hi=high.rolling(20).max().shift(-delay).where(ok)
        lo=low.rolling(20).min().shift(-delay).where(ok)
        f[suffix+'_range']=(hi-lo)/f.u
        f[suffix+'_up']=(hi-base.shift(-1))/f.u
        f[suffix+'_dn']=(base.shift(-1)-lo)/f.u
    for a in ['W_last','W_now']:
        for name in ['mom','trend']:
            s=f[a+'_'+name+'_sign']
            for j,label in [(1,'up'),(-1,'dn')]:
                f[a+'_'+name+'_'+label]=pd.Series(np.where(s==j,np.arange(len(f)),np.nan)).bfill()-np.arange(len(f))
    return f
def snapshot(x):
    s=x.groupby('market').tail(1).set_index('market').copy()
    s.date=s.date.dt.strftime('%Y-%m-%d')
    for a in frames[1:]:
        for k in ['mom','vote']:
            for j in ['mom','vote','trend']:
                d=s['D_'+k+'_sign']*s[a+'_'+j+'_sign']
                s[k+'_vs_'+a+'_'+j]=np.select([d>0,d<0],['WITH','AGAINST'],'TIED/NA')
    s['WITH_AGAINST']=s.mom_vs_W_last_trend
    old=pd.read_csv(A/'states_today.csv').set_index('market')
    s=s.loc[old.index,old.columns]
    s.to_csv(O/'states_C.csv',float_format='%.10g')
    delta=s.ne(old)
    delta['unit']=~np.isclose(s.unit,old.unit,atol=1e-10,rtol=1e-9)
    print('snapshot',delta.sum()[delta.sum()>0])
    mismatches=[(m,k,old.loc[m,k],s.loc[m,k]) for m in old.index for k in delta if delta.loc[m,k]]
    print(mismatches[:30])
    pd.DataFrame(mismatches,columns=['market','field','first','second']).to_csv(O/'snapshot_diff.csv',index=False)
def main():
    x=pd.read_csv(A/'panel/bars.csv.gz',parse_dates=['date'])
    x['day']=(x.date-pd.Timestamp('2000-01-01')).dt.days
    x['segment']=(x.market.ne(x.market.shift())|x.day.diff().gt(30)).cumsum()
    assert not x.duplicated(['market','day']).any() and (x.groupby('segment').day.diff().dropna()>0).all()
    cost=pd.read_csv(A/'costs.csv').fillna({'A33_quote_units':0}).set_index('segment')
    sample=np.random.default_rng(62025).choice(len(x),25,replace=False)
    y=pd.concat([one(f,cost.loc[i],np.flatnonzero(f.index.isin(sample))) for i,f in x.groupby('segment')],ignore_index=True)
    y.to_pickle(P/'data')
    snapshot(y)
    print(y.groupby('class')[['short','pub','turn_mom','turn_vote','NY','real']].agg(lambda x:np.count_nonzero(x)))
    print(y.cost.groupby(y.segment).median().sub(cost.median_cost_units).abs().nlargest())
if __name__=='__main__':main()
