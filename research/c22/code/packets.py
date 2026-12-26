"""Attribution checks only. Same-time prices and claims never enter predictors."""
import csv
import pandas as pd
import numpy as np

from calendar_data import C, save, num
from replay import read
from evidence import walk


def collect():
    target=read('targets').query('release=="gdp" and actual==actual').copy()
    target['day']=target.time_utc.dt.strftime('%Y-%m-%d')
    clocks=target.set_index('day').time_utc.to_dict()
    rows=[]
    for ts,ccy,_,title,x,poll,_ in csv.reader((C/'ff.csv').open()):
        if ccy!='USD' or ts[:10] not in clocks:
            continue
        if title=='Advance GDP Price Index q/q' or (ts[:10]=='2025-12-23' and title=='Prelim GDP Price Index q/q'):
            tag='deflator'
            a,b=num(x),num(poll)
        elif title=='Unemployment Claims' and x.endswith('K') and poll.endswith('K'):
            tag='claims_k'
            a,b=num(x[:-1]),num(poll[:-1])
        else:
            continue
        t=clocks[ts[:10]]
        if pd.Timestamp(ts)!=t and not (tag=='deflator' and ts[:10]=='2020-04-29'):
            continue
        rows.append(dict(time_utc=t,ff_clock=ts,item=tag,source_label=title,actual=a,consensus=b,
                       surprise=round(a-b,10)))
    d=pd.DataFrame(rows)
    assert not d.duplicated(['item','time_utc']).any()
    save(d,'gdp_concurrent')
    return d


def median(x):
    return x.median() if x.notna().any() else np.nan


def attribution():
    q=read('gdp_concurrent').pivot(index='time_utc',columns='item',values='surprise')
    p=walk()
    x=p.query('release=="gdp" and model=="atlanta" and benchmark=="consensus" and run=="all" and surprise==surprise')
    a=x.merge(q,how='left',left_on='time_utc',right_index=True)
    b=read('release_packets')[['time_utc','pce_m']]
    a=a.merge(b,on='time_utc',validate='one_to_one')
    a['growth_side']=np.sign(a.surprise)
    a['result']=np.select([a.lean==0,a.lean*a.surprise>0,a.lean*a.surprise<0],['none','right','wrong'],default='exact')
    z=read('market_events')
    for k,m in [('TU',-1),('TY',-1),('DX',1),('USDJPY',1),('SP500',1)]:
        h=z[z.asset.eq(k)].set_index('time_utc')
        for window in ['m30','m60','eod']:
            a[k+'_'+window]=m*a.growth_side*a.time_utc.map(h[window])
    fields=['time_utc','period','surprise','lean','result','deflator','claims_k','pce_m']
    save(a[fields+[i for i in a if i.endswith(('_m30','_m60','_eod'))]],'gdp_attribution')
    out=[]
    for check,m in [('deflator',1),('claims_k',-1),('pce_m',1)]:
        contrast=a[check]*a.growth_side*m
        group=np.select([contrast.isna(),contrast>0,contrast<0],['missing','supports','opposes'],default='flat')
        for (k,h) in [('all',a[a.surprise.ne(0)]),('atlanta_right',a[a.result.eq('right')]),('atlanta_wrong',a[a.result.eq('wrong')])]:
            for cond in ['missing','supports','opposes','flat']:
                y=h[np.array(group)[h.index]==cond]
                if not len(y):
                    continue
                for asset in ['TU','TY','DX','USDJPY','SP500']:
                    v=y[asset+'_m30'].dropna()
                    out.append(dict(sample=k,field=check,condition=cond,asset=asset,n=len(v),aligned=(v>0).sum(),
                         median_30=median(v),median_60=median(y[asset+'_m60']),median_eod=median(y[asset+'_eod'])))
    save(pd.DataFrame(out),'gdp_packet_split')


if __name__=='__main__':
    collect()
    attribution()
