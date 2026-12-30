"""Dated shocks on local calendars, C12 pre-event splits and separate calendar-year legs."""
import numpy as np
import pandas as pd
from scipy.stats import binom

from common import END, state, nearest, tff
from t08_inputs import D, W, LOCAL, PCT, assemble, events, save

HORIZONS={'D0':0,'D1':1,'D2':2,'B20':20}
ATTR={'w5':0,'w21':0,'ma50':0,'ma200':0,'rv':1,'y5':0,'y21':0,'pos':0,'pctile':50}
KNOWN=['CN055','CN099','CN123','CN127','CN128','CN129','CN130']


def stats(x,b):
    a=x.dropna()
    v=b.dropna()
    n=len(a)
    h=int(a.lt(0).sum())
    base=int(v.lt(0).sum())
    p=base/len(v) if len(v) else np.nan
    tail=np.nan
    if 0<n<10:
        tail=binom.cdf(h,n,p) if h<=n*p else binom.sf(h-1,n,p)
    return dict(n=n,lower=h,lower_pct=100*h/n if n else np.nan,median=a.median() if n else np.nan,
                all_n=len(v),all_lower=base,all_lower_pct=p*100,all_median=v.median() if len(v) else np.nan,
                thin='THIN' if 0<n<10 else '',chance_pct=100*tail,
                dates=' '.join(a.index.strftime('%Y-%m-%d')) if 0<n<10 else '')


def change(y,a,b,size,relative):
    if a<0 or b>=len(y) or size[b+1]!=size[a]:
        return np.nan
    return 100*(y.iat[b]/y.iat[a]-1 if relative else y.iat[b]-y.iat[a])


def moves(x,k):
    """Strict endpoints and every intervening mark. Store cross-year legs separately."""
    ix=x.index
    s=ix.to_series()
    frame=pd.DataFrame({'date':ix,'prior':s.shift(),'close':x,'prev_close':x.shift()},index=ix)
    years=ix.year
    gaps=np.r_[0,x.isna().cumsum().values]
    relative=k in PCT
    turns=[]
    for win,h in HORIZONS.items():
        start=0 if h==20 else -1
        beg=x.shift(-start)
        end=x.shift(-h)
        complete=x.notna().rolling(h-start+1).sum().shift(-h).eq(h-start+1)
        leg=100*(end/beg-1 if relative else end-beg)
        first=s.shift(-start)
        last=s.shift(-h)
        same=first.dt.year==last.dt.year
        frame[win]=leg.where(complete & same)
        frame[win+'_end']=last
        for i in np.where(~same & complete & (years>=2015))[0]:
            a=i+start
            b=i+h
            m=ix.searchsorted(pd.Timestamp(years[a]+1,1,1))-1
            turns.append(dict(asset=k,day=ix[i],window=win,start=ix[a],dec_close=ix[m],end=ix[b],
                              dec=change(x,a,m,gaps,relative),jan=change(x,m,b,gaps,relative)))
    # Forward low-state horizons start on the low close, not the preceding close.
    for h,label in [(1,'tomorrow'),(2,'second')]:
        for i in np.where((years>=2015)&s.dt.year.ne(s.shift(-h).dt.year))[0]:
            if i+h>=len(x) or gaps[i+h+1]!=gaps[i]:
                continue
            m=ix.searchsorted(pd.Timestamp(years[i]+1,1,1))-1
            turns.append(dict(asset=k,day=ix[i],window=label,start=ix[i],dec_close=ix[m],end=ix[i+h],
                              dec=change(x,i,m,gaps,relative),jan=change(x,m,i+h,gaps,relative)))
    frame['tomorrow']=(100*(x.shift(-1)/x-1 if relative else x.shift(-1)-x)).where(
        s.dt.year.eq(s.shift(-1).dt.year))
    frame['second']=(100*(x.shift(-2)/x-1 if relative else x.shift(-2)-x)).where(
        s.dt.year.eq(s.shift(-2).dt.year)&x.shift(-1).notna())
    return frame,pd.DataFrame(turns)


def lows(x):
    # A 17-calendar-month closing low with an unbroken lookback. No state if the curve is incomplete.
    y=x.index
    a=y.searchsorted(y-pd.DateOffset(months=17))
    start=x.first_valid_index()+pd.DateOffset(months=17)
    sig=pd.Series(np.nan,index=y)
    for i,d in enumerate(y):
        if d>=start:
            q=x.iloc[a[i]:i+1]
            if not q.isna().any():
                sig.at[d]=float(x.iat[i]<=q.min())
    clear=sig.shift().rolling(20).sum().eq(0)
    return pd.DataFrame({'level':x,'low':sig,'start':sig.eq(1)&clear,'prior_low':sig.shift()})


def c12(x,k):
    p=state(x,'082744' if k=='USDCNH' else None,early=k in LOCAL,yield_asset=k not in PCT)
    if k=='USDCNH':
        # 082744 appears on just five isolated reporting dates and changes economic convention.
        released=tff('082744')
        pos=released.pos.reindex(p.index,method='ffill',tolerance=pd.Timedelta(days=10))
        p['pos']=pos
        p['pctile']=np.nan
    return p.shift()


def aligned(ev,idx,k):
    # Weekends or local holidays trigger the first actual session on or after the date.
    col='asia_day' if k in LOCAL else 'date'
    q=pd.DataFrame({'id':ev.id,'stamp':ev[col]})
    loc=idx.searchsorted(q.stamp)
    q['day']=[idx[i] if i<len(idx) and (idx[i]-dt).days<=12 else pd.NaT for i,dt in zip(loc,q.stamp)]
    return q


def study():
    ev=events()
    x=assemble()
    low=lows(x['CGB30'])
    assert low.at[END,'low']==1 and low.at[END,'prior_low']==0
    save(low.rename_axis('date').reset_index(),'low')
    summaries=[]
    splits=[]
    analog=[]
    targets=[]
    paths=[]
    turns=[]
    low_rows=[]
    low_paths=[]
    for k,v in x.items():
        m,t=moves(v,k)
        p=c12(v,k)
        index=m.index
        # Align all reported events and retain each for review even where several hit one session.
        a=aligned(ev,index,k)
        line=a.merge(m.reset_index(drop=True),left_on='day',right_on='date',how='left',validate='many_to_one')
        line['asset']=k
        paths.append(line.drop(columns='date'))
        early=set(a.loc[ev['first'],'day'].dropna())
        evdate=index.isin(early)
        all_cases=index.isin(a.day)
        register=index.isin(a.loc[ev.register,'day'])
        repeated=index.isin(a.loc[ev.core,'day'])
        all_first=index.isin(a.loc[ev.core & ev['first'] & ev.owner.eq('local'),'day'])
        central=index.isin(a.loc[ev.core & ev['first'] & ev.owner.eq('central'),'day'])
        bank_day=low.index.searchsorted(index,side='left')-1
        prior_low=low.low.reindex(low.index[np.maximum(bank_day,0)]).set_axis(index)
        pool=(index>=pd.Timestamp('2015-01-01'))
        pool_old=pool & (index<=pd.Timestamp('2021-06-21'))
        bands=[('first',evdate,pool),('all core',repeated,pool),('all ledger',all_cases,pool),
               ('registered',register,pool_old),('registered first',evdate&register,pool_old),
               ('central first',central,pool),('local first',all_first,pool),
               ('first after low',evdate & prior_low.eq(1),pool & prior_low.eq(1)),
               ('first otherwise',evdate & prior_low.eq(0),pool & prior_low.eq(0))]
        for label,ind,base in bands:
            for w in HORIZONS:
                summaries.append(dict(asset=k,condition=label,window=w,**stats(m.loc[base & ind,w],m.loc[base,w])))
        for label,ind,base in [('first, 2y up',evdate,pool),('all ledger, 2y up',all_cases,pool),
                               ('registered first, 2y up',evdate & register,pool_old)]:
            ok=base & p.y5.gt(0)
            for w in HORIZONS:
                summaries.append(dict(asset=k,condition=label,window=w,**stats(m.loc[ok&ind,w],m.loc[ok,w])))
        for field,threshold in ATTR.items():
            for side,ind in [('above',p[field].gt(threshold)),('at_or_below',p[field].le(threshold))]:
                base=pool & ind
                for w in HORIZONS:
                    splits.append(dict(asset=k,field=field,side=side,window=w,
                                       **stats(m.loc[base&evdate,w],m.loc[base,w])))
        targets.append(dict(asset=k,pre=m.at[END,'prior'],**p.loc[END].to_dict()))
        ix=evdate & (index<END) & m.D0.notna() & m.D2.notna()
        h=p.loc[ix].rename_axis(None).copy()
        h['date']=h.index
        target=m.at[END,'prior']
        mode='C12'
        near=nearest(h,p.loc[END])
        if not len(near) and k=='FR007':
            mode='stale, last known fixing'
            target=v.last_valid_index()
            near=nearest(h,p.loc[index[index.get_loc(target)+1]])
        if not len(near) and k=='Copper':
            # No 3-block match is possible given the holiday gaps. Keep the ordinary
            # rules intact, then show the reduced 5-day price and US rates comparison.
            mode='partial, two blocks only'
            q=h.dropna(subset=['w5','y5','y21']).copy()
            w=((q.w5-p.at[END,'w5'])/h.w5.std())**2
            rates=sum(((q[f]-p.at[END,f])/h[f].std())**2 for f in ['y5','y21'])/2
            q['distance']=np.sqrt((w+rates)/2)
            q['blocks']=2
            near=q.sort_values('distance').head(5)
        for rank,(day,r) in enumerate(near.iterrows(),1):
            analog.append(dict(asset=k,rank=rank,mode=mode,target=target,**r.to_dict(),**m.loc[day,['prior','D0','D1','D2','B20']].to_dict(),
                               ids=' '.join(a.loc[a.day.eq(day),'id'])))
        # The low is known at D0 close, so this layer uses strictly forward moves from that close.
        common=low.reindex(index)
        for label,ind,base in [('any 17m low',common.low.eq(1),common.low.notna()),
                               ('fresh after 20',common.start.eq(True),common.low.notna()),
                               ('first on low',evdate & common.low.eq(1),common.low.eq(1))]:
            for w in ('tomorrow','second','B20'):
                low_rows.append(dict(asset=k,condition=label,window=w,
                                     **stats(m.loc[base&ind,w],m.loc[base,w])))
        look=common.low.eq(1)
        sample=m.loc[look,['date','tomorrow','second','B20']].copy()
        sample['asset']=k
        sample['fresh']=common.start.loc[look]
        sample['first']=evdate[look]
        low_paths.append(sample)
        t['first']=t.day.isin(early)
        t['ids']=t.day.map(a.groupby('day').id.agg(' '.join))
        t['low']=t.day.map(low.low)
        turns.append(t)
    save(pd.DataFrame(summaries),'summary')
    save(pd.DataFrame(splits),'pre')
    save(pd.DataFrame(analog),'nearest')
    save(pd.DataFrame(targets),'target')
    save(pd.concat(paths),'paths')
    save(pd.DataFrame(low_rows),'low_summary')
    save(pd.concat(low_paths),'low_paths')
    year=pd.concat(turns)
    save(year[year.ids.notna()|year.low.eq(1)],'turns')
    return ev,x


def final_three(x):
    """Current background window crosses the turn after three mainland sessions."""
    y=x['CGB30']
    sig=lows(y)
    ix=y.index
    gaps=np.r_[0,y.isna().cumsum().values]
    cases=[]
    for yr in range(2016,2026):
        cut=ix.searchsorted(pd.Timestamp(yr+1,1,1))-1
        start=cut-3
        stop=cut+17
        cases.append(dict(start=ix[start],dec_close=ix[cut],end=ix[stop],
                          low=sig.low.iat[start],dec=change(y,start,cut,gaps,False),
                          jan=change(y,cut,stop,gaps,False)))
    q=pd.DataFrame(cases).set_index('start')
    save(q.reset_index(),'turn30')
    summary=[]
    for name,h in [('dec',3),('jan',17)]:
        bench=100*(y.shift(-h)-y)
        valid=y.notna().rolling(h+1).sum().shift(-h).eq(h+1)
        same=ix.to_series().dt.year.eq(ix.to_series().shift(-h).dt.year)
        # Ordinary h-session changes. The historical January legs always start at the
        # final December close, split explicitly with the prior December leg.
        summary.append(dict(window=name,**stats(q[name],bench[valid&same])))
    save(pd.DataFrame(summary),'turn30_summary')


if __name__=='__main__':
    _,x=study()
    final_three(x)
