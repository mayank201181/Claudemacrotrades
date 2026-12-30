"""Split prior 5- and 21-session changes at the calendar boundary.

The variable is measured only on its source clock. These legs are formation
data. The post-event reactions retain their own horizon-specific split files.
"""
import numpy as np
import pandas as pd

from common import ROOT, CACHE, yahoo
from clocks import usd_cross, nyclose
from t04_sources import treasury
from t01 import ASIA, SYMS
from t02_markets import assets
from t07 import series, ASSETS
from t10 import fx, local_rates
from event_stats import save

D=ROOT/'data'
P=ROOT/'detail'
Y=treasury()['2y']


def feeds():
    qs=[]
    for asset,symbol in SYMS.items():
        x=yahoo(symbol).close.round(2)
        if asset=='Brent':
            old=pd.read_csv(CACHE/'Brent_Oil_Futures_Historical_Data.csv',
                            parse_dates=['Date'],date_format='%m/%d/%Y').set_index('Date').sort_index()
            x=pd.concat([old.Price.loc[:'2011'],x.loc['2012':]])
        qs.append((asset,x))
    for a,ticker in ASIA.items():
        qs.append((a,usd_cross(a[3:]) if ticker.endswith('=X') else yahoo(ticker).close))
    yield 1,dict(qs),[P/'t01_oil.csv',P/'t01_asia.csv']
    prices={k:x for k,_,x in assets()}
    yield 2,prices,[D/('t02_'+n+'paths.csv') for n in ['', 'timing_', 'expanded_', 'expanded_delayed_']]
    yield 3,{'CSI 300':prices['CSI 300'],'HSCEI':yahoo('^HSCE').close,
             'USDCNH':nyclose('USDCNH')},[D/'t03_paths.csv',D/'t03_timing_paths.csv']
    yield 7,{k:series(k) for k in ASSETS},[P/'t07_marks.csv']
    yield 8,{},[D/'t08_states.csv']
    # India records both asset and US 2y legs directly in t09_formation.csv.
    yield 10,{**fx(),'MGS 10y':local_rates(),'KLCI':yahoo('^KLSE').close},[D/'t10_paths.csv']


def split(x,dt,h,original,record,unit='%',prior=False):
    if pd.isna(dt) or pd.isna(original):
        return
    stamp=pd.Timestamp(dt)
    if stamp.month>2:
        return
    end=x.index.searchsorted(stamp,'right')-1
    if end<h or (not prior and x.index[end]!=stamp):
        raise ValueError((record,stamp))
    if x.index[end].year==x.index[end-h].year:
        return
    path=x.iloc[end-h:end+1]
    if path.isna().any():
        raise ValueError(('crossed missing mark',record,stamp))
    cut=path.index.searchsorted(pd.Timestamp(x.index[end].year,1,1))-1
    def ret(i,j):
        a,b=path.iloc[i],path.iloc[j]
        return 100*(b-a if unit=='bp' else b/a-1)
    assert np.isclose(ret(0,-1),original,atol=1e-5,rtol=1e-6),(record,ret(0,-1),original)
    for label,i,j in [('to Dec close',0,cut),('from Dec close',cut,h)]:
        yield dict(**record,lookback=h,leg=label,start=path.index[i],end=path.index[j],
                   sessions=j-i,unit=unit,move=ret(i,j),start_mark=path.iloc[i],end_mark=path.iloc[j])


def main():
    out=[]
    for t,marks,files in feeds():
        for p in files:
            q=pd.read_csv(p)
            if t==8:q['pre']=q.preclose
            for j,row in q.iterrows():
                rec=dict(topic=t,file=p.name,data_row=j+1,asset=row.asset)
                if pd.isna(row.pre) or int(row.pre[5:7])>2:
                    continue
                for h,field,yfield in [(5,'week','y2w'),(21,'month','y2m')]:
                    if t!=8:
                        out.extend(split(marks[row.asset],row.pre,h,row[field],dict(**rec,field=field)))
                    out.extend(split(Y,row.yield_date,h,row[yfield],dict(**rec,field=yfield),'bp'))
                if t==3:
                    for asset,field in [('CSI 300','csi300_month'),('HSCEI','hscei_month')]:
                        out.extend(split(marks[asset],row.pre,21,row[field],dict(**rec,field=field),prior=True))
    final=pd.DataFrame(out)
    assert (final.groupby(['file','data_row','field']).size()==2).all()
    save(final,D/'pre_event_turns.csv')
    print(final.groupby('topic').size())


if __name__=='__main__':
    main()
