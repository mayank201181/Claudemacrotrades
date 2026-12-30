"""Determine first eligible venue close, collapse duplicates, compare with all venue days."""
from math import comb
import numpy as np
import pandas as pd

from common import state,nearest,FIELDS,END
from t10_prices import BOUND,prices,clocks
from t10_inputs import OUT

H={0:'D0',1:'+1',2:'+2',20:'+20 not caused by the event'}
SECTIONS=['all','fall','middle','high']
TARGET='E36'


def segment(dd):
    return np.select([dd<=-10,dd>=-2,dd.notna()],['fall','high','middle'],default='unknown')


def move(x,y,bond):
    return 100*(y-x if bond else y/x-1)


def summarize(sample,base):
    n=len(sample)
    hits=int((sample>0).sum())
    p=(base>0).mean()
    tail=np.nan
    if 0<n<10 and len(base):
        ran=range(hits,n+1) if hits>=p*n else range(hits+1)
        tail=sum(comb(n,j)*p**j*(1-p)**(n-j) for j in ran)
    return dict(n=n,up=hits,median=sample.median() if n else np.nan,
                all_n=len(base),all_up=int((base>0).sum()),all_median=base.median() if len(base) else np.nan,
                thin='THIN' if 0<n<10 else '',tail=tail,
                dates=' '.join(sample.index.strftime('%Y-%m-%d')))


def main():
    notices=pd.read_csv(OUT/'t10_notices.csv',parse_dates=['reported_bj'])
    assert len(notices)==51 and notices.id.is_unique and notices.category.eq('core').sum()==32
    data=prices()
    cn=data['CSI300']
    ctimes=clocks('CSI300',cn.index)
    drawdown=100*(cn/cn.rolling(252).max()-1)
    hr=pd.Timedelta(hours=1)
    evt=[]; reactions=[]; years=[]; near=[]; targets=[]
    notes=notices.copy()
    notes['cn_prior']=cn.index[ctimes.searchsorted(notes.reported_bj)-1]
    notes['drawdown']=notes.cn_prior.map(drawdown)
    notes['segment']=segment(notes.drawdown)
    notes.to_csv(OUT/'t10_dates.csv',index=False,float_format='%.5f')
    for asset,x in data.items():
        grid=x.index
        stamp=clocks(asset,grid)
        bond=asset=='CGB10'
        unit='bp' if bond else 'pct'
        st=state(x,early=asset!='USDCNH',yield_asset=bond)
        b=st.shift(1)
        b['pre']=grid.to_series().shift()
        b['pre_price']=x.shift()
        b['date']=grid
        b['prior_dd']=pd.Series(drawdown.values,index=ctimes).reindex(stamp,method='ffill').shift().values
        b['segment']=segment(b.prior_dd)
        b['change1']=move(x.shift(),x,bond)
        for h in H:
            complete=x.rolling(h+2).count().shift(-h).eq(h+2)
            b['end'+str(h)]=grid.to_series().shift(-h)
            b['r'+str(h)]=move(x.shift(),x.shift(-h),bond).where(complete)
        b=b.loc[BOUND:]
        for h,window in H.items():
            col=b['end'+str(h)]
            crosses=col.notna() & col.dt.year.ne(b.pre.dt.year)
            for row in b.loc[crosses].to_dict('records'):
                start=row['pre']
                end=row['end'+str(h)]
                cut=grid[grid.searchsorted(pd.Timestamp(start.year,12,31),side='right')-1]
                v=x.loc[start:cut]
                z=x.loc[cut:end]
                years.append(dict(asset=asset,unit=unit,method='all days',ids='',window=window,
                                  start=start,turn=cut,end=end,
                                  first=move(v.iloc[0],v.iloc[-1],bond) if v.notna().all() else np.nan,
                                  second=move(z.iloc[0],z.iloc[-1],bond) if z.notna().all() else np.nan))
        for method in ['core','same_date','all_notices']:
            rules=notes.copy()
            if method!='all_notices':
                rules=rules.loc[rules.category.eq('core')].copy()
            if method=='same_date':
                mask=rules.timing.isin(['date only','recap'])
                rules.loc[mask,'reported_bj']=rules.loc[mask,'reported_bj'].dt.normalize()+8*hr
                rules['cn_prior']=cn.index[ctimes.searchsorted(rules.reported_bj)-1]
                rules['drawdown']=rules.cn_prior.map(drawdown)
                rules['segment']=segment(rules.drawdown)
            rules['j']=stamp.searchsorted(rules.reported_bj,side='right')
            rows=[]
            for j,g in rules.groupby('j'):
                d0=grid[j] if j<len(grid) else pd.NaT
                first=g.iloc[0]
                rec=dict(asset=asset,unit=unit,method=method,ids=' '.join(g.id),anchor=first.reported_bj,
                         drawdown=first.drawdown,segment=first.segment)
                if j==len(grid):
                    rec.update(dict(date=d0,pre=grid[-1],pre_price=x.iloc[-1],**st.iloc[-1].to_dict()))
                else:
                    rec={**b.loc[d0].to_dict(),**rec}
                rows.append(rec)
                if method=='core' and TARGET in g.id.to_list():
                    targets.append(rec)
                for h,window in H.items():
                    start=rec['pre']
                    end=rec.get('end'+str(h))
                    if pd.notna(end) and start.year!=end.year:
                        cut=grid[grid.searchsorted(pd.Timestamp(start.year,12,31),side='right')-1]
                        v=x.loc[start:cut]
                        z=x.loc[cut:end]
                        years.append(dict(asset=asset,unit=unit,method=method,ids=rec['ids'],window=window,
                                          start=start,turn=cut,end=end,
                                          first=move(v.iloc[0],v.iloc[-1],bond) if v.notna().all() else np.nan,
                                          second=move(z.iloc[0],z.iloc[-1],bond) if z.notna().all() else np.nan))
            e=pd.DataFrame(rows)
            evt.extend(rows)
            e=e.loc[e.date.notna()].set_index('date',drop=False)
            if method=='core':
                t=targets[-1]
                pool=e.loc[~e.ids.str.contains(TARGET)].reset_index(drop=True)
                fresh=nearest(pool,pd.Series(t))
                near.extend(fresh.to_dict('records'))
            groups={'all':(e,b)}
            if method=='core':
                for label in SECTIONS[1:]:
                    groups[label]=(e.loc[e.segment==label],b.loc[b.segment==label])
                for field in FIELDS[:7]:
                    barrier=int(field=='rv')
                    for tag,fun in [('above',lambda x:x>barrier),('below',lambda x:x<barrier),
                                    ('equal',lambda x:x==barrier),('unknown',lambda x:x.isna())]:
                        lhs,rhs=fun(e[field]),fun(b[field])
                        if lhs.any() or tag in ('above','below'):
                            groups[field+' '+tag]=(e.loc[lhs],b.loc[rhs])
                # Space out observations for D0 to +2 and D0 to +20.
                for side,test in [('low',lambda x:x<1),('high',lambda x:x>1)]:
                    groups['fall and '+side+' rv']=(e.loc[e.segment.eq('fall')&test(e.rv)],
                                                     b.loc[b.segment.eq('fall')&test(b.rv)])
                for span in (2,3,21):
                    keep=[]; prev=-100
                    for dt in e.index:
                        i=grid.get_loc(dt)
                        if i>=prev+span:
                            keep.append(dt)
                            prev=i
                    groups[f'first in {span} sessions']=(e.loc[keep],b)
                    if span==2:
                        valid=e.loc[keep]
                        for side,test in [('low',lambda x:x<1),('high',lambda x:x>1)]:
                            groups[f'first in 2 sessions {side} rv']=(valid.loc[test(valid.rv)],b.loc[test(b.rv)])
            for key,(sample,base) in groups.items():
                for h,window in H.items():
                    col='r'+str(h)
                    s=sample[col].dropna()
                    a=base[col].dropna()
                    reactions.append(dict(asset=asset,unit=unit,method=method,split=key,window=window,
                                          **summarize(s,a),excluded=' '.join(sample.index[sample[col].isna()].strftime('%Y-%m-%d'))))
    for tag,list_ in [('windows',evt),('turn',years),('stats',reactions),('nearest',near),('target',targets)]:
        frame=pd.DataFrame(list_).rename(columns={'r20':H[20]})
        frame.to_csv(OUT/f't10_{tag}.csv',index=False,float_format='%.6f')


if __name__=='__main__':
    main()
