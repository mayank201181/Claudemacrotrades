"""Reconcile the component legs of cross-year price and 2y state changes.

Topics 2, 4, 6 and 7 already export their own turn ledgers. T5 starts the
reaction at the last December close. Here add the residual T1, T3 and T8
pre-event changes, including the zero leg when a lookback begins at year-end.
"""
import numpy as np
import pandas as pd

from common import DAY, fxclose, rate_cutoff, us
from sources import TABLES
from t1_inputs import panels


def add(rows, topic, frame, symbol, values, is_yield, control, lag):
    for row in frame.dropna(subset=['pre']).itertuples(index=False):
        date = pd.Timestamp(row.pre)
        for key, x, unit, bound in [
                ('', values, 'bp' if is_yield else '%', date),
                ('y2', control, 'bp', lag(date))]:
            j=x.index.searchsorted(bound, side='right')-1
            end=x.index[j]
            if not key:
                assert end==date
            for n,name in [(5,'w'),(21,'m')]:
                i=j-n
                start=x.index[i]
                if start.year==end.year:
                    continue
                k=x.index.searchsorted(pd.Timestamp(start.year,12,31),side='right')-1
                assert i<=k<j and x.iloc[i:j+1].notna().all()
                def delta(a,b):
                    return 100*(x.iloc[b]-x.iloc[a] if unit=='bp' else x.iloc[b]/x.iloc[a]-1)
                a,b=delta(i,k),delta(k,j)
                check=a+b if unit=='bp' else a+b+a*b/100
                assert np.isclose(check,getattr(row,key+name),atol=.00002,rtol=.000002), (
                    topic,row.event,symbol,key+name,check)
                rows.append((topic,row.event,symbol,key+name,unit,n,start,x.index[k],end,a,b))


def build():
    rows=[]
    markets,china2=panels()
    t1=pd.read_csv(TABLES/'t1_reactions.csv')
    for key,x in markets.items():
        add(rows,1,t1.loc[t1.asset==key],key,x,key.startswith('CGB'),
            china2,lambda t:t-int(key=='CSI300')*DAY)
    t3=pd.read_csv(TABLES/'t3_pre.csv').rename(columns={'day':'event','prior':'pre'})
    add(rows,3,t3,'USDTHB',fxclose('USDTHB'),False,us()['2y'],lambda t:t)
    t8=pd.read_csv(TABLES/'t8_states.csv').rename(columns={'release':'event','pre_date':'pre'})
    for key,x in us().items():
        add(rows,8,t8.loc[t8.asset==key],key,x,key in ('2y','10y'),us()['2y'],
            lambda t:rate_cutoff([t],key)[0])
    result=pd.DataFrame(rows,columns=['topic','event','asset','feature','unit','closes',
                            'start','last_by_dec31','pre_mark','to_dec31','from_dec31'])
    assert set(result.topic)=={1,3,8}
    result.to_csv(TABLES/'turn_states.csv',index=False,float_format='%.8f')
    print(result.groupby('topic').size())


if __name__=='__main__':
    build()
