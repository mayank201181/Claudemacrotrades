"""D14.4 event selection. No forward data or subsequent market legs used here."""
import numpy as np
import pandas as pd
from markets import price
from t04_verify import T,W,SIG,save

START='1995-01-01'
US=['^SOX','SMH_ADJ','SMH']
UNION=['fixed','p95','p90']
RULES={'fixed':['^SOX','SMH_ADJ'],'fixed_SOX':['^SOX'],'fixed_SMH':['SMH_ADJ'],
       'p95':['^SOX','SMH_ADJ'],'p90':['^SOX','SMH_ADJ']}
CONTROL={'opposite':['^SOX','SMH_ADJ'],'positive_gap':['^SOX','SMH_ADJ'],
         'opposite_SOX':['^SOX'],'opposite_SMH':['SMH_ADJ']}
def prices():
    x=pd.concat([price(k).rename(k) for k in ['^GSPC',*US]],axis=1).sort_index()
    assert x.index.is_unique and x.index.is_monotonic_increasing
    assert x.index[-1]==SIG and x.index.equals(price('^GSPC').index)
    for k in [*US,'^GSPC']:
        y=x[k].loc[x[k].first_valid_index():]
        assert y.notna().all() and y.gt(0).all()
        assert y.index.equals(price(k).index)
        assert y.index.to_series().diff().dt.days.max()<=7 and not y.resample('W').count().eq(0).any()
    return x

def panel(x):
    r=x.pct_change(5,fill_method=None)*100
    r['start']=x.index.to_series().shift(5)
    for k in US:
        delta=r['^GSPC']-r[k]
        r[k+'_lag']=delta
        for level in [90,95]:
            r[k+'_p'+str(level)]=delta.shift().rolling(252).quantile(level/100)
    return r

def triggers(p,group,keys):
    out=pd.Series('',index=p.index)
    for k in keys:
        ok=(p[k]<0)&(p['^GSPC']>0)
        if group.startswith('fixed'):
            ok=(p[k]<=-3)&(p['^GSPC']>=2)
        elif group=='positive_gap':
            ok=p[k+'_lag']>0
        elif group in ['p90','p95']:
            ok &= p[k+'_lag']>=p[k+'_'+group]
        out.loc[ok&out.eq('')]=k
    return out

def form():
    x=prices()
    p=panel(x)
    signals=[]
    for group,keys in {**RULES,**CONTROL,'fixed_raw':['SMH']}.items():
        k=triggers(p,group,keys)
        q=p.loc[k.ne('')].copy()
        q['group']=group
        q['chip']=k[k.ne('')]
        # An episode resets only after five entirely clear US-session closes.
        q['serial']=x.index.get_indexer(q.index)
        q['first']=q.serial.diff().fillna(100)>5
        q['first20']=q.serial.diff().fillna(100)>20
        q['episode']=q.index.where(q['first'])
        q['episode']=q.episode.ffill()
        q['date']=q.index
        q['chip5']=np.nan
        for key in keys:
            sel=q.chip.eq(key)
            q.loc[sel,'chip5']=q.loc[sel,key]
        q['gap_pp']=q['^GSPC']-q.chip5
        q['ratio_lag_pct']=100*((1+q['^GSPC']/100)/(1+q.chip5/100)-1)
        signals.append(q.loc[START:])
    a=pd.concat(signals).sort_values(['date','group'])
    b=a[a.group.isin(RULES)&a['first']]
    save(b[['date','group']],'events')
    save(a[~a.group.isin(CONTROL)],'signals')
    save(p.loc['2026-12-11':].rename_axis('date').reset_index(),'latest')
    a.to_csv(W/'frozen.csv',index=False)
    coverage=[]
    for y,sub in p.loc[START:].groupby(lambda t:t.year):
        z=a[a.date.dt.year.eq(y)]
        f=z[z['first']]
        coverage.append(dict(year=y,us_sessions=len(sub),sox_valid=sub['^SOX'].count(),
                       smh_valid=sub.SMH_ADJ.count(),sox_252=sub['^SOX_p95'].count(),
                       smh_252=sub.SMH_ADJ_p95.count(),
                       **{k:int(z.group.eq(k).sum()) for k in RULES},
                       **{k+'_episodes':int(f.group.eq(k).sum()) for k in RULES}))
    save(pd.DataFrame(coverage),'coverage')
    print(a.groupby('group').agg(n=('date','count'),first=('first','sum'),first20=('first20','sum')).to_string())
    print(a[a.date.gt('2026-12-09')&~a.group.isin(CONTROL)][['date','group','chip','first','episode','chip5','^GSPC','gap_pp']].to_string(index=False))
    print(b[b.group.eq('fixed')][['date','chip','chip5','^GSPC','gap_pp']].to_string(index=False))
    print(p.iloc[-1].to_string())
if __name__=='__main__':form()
