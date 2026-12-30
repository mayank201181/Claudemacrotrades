"""Use only frozen dated cases. Count consecutive closes, with distinct HK and FX clocks."""
import pandas as pd
import numpy as np
from common import state,nearest,FIELDS,END,AUDIT
from t10_scan import summarize
from t12_marks import all_data,FX,COT,START,OUT,C,HK

HOR={0:'D0',1:'+1',2:'+2',5:'+5 not caused by the event'}
UNIT=lambda a:'pips' if a in FX else 'bp'
LEVEL=lambda a:'spot' if a in FX else 'percent'
SCALE=lambda a:10000 if a in FX and 'JPY' not in a else 100


def shifts(x,asset,data):
    grid=x.index
    # A current HIBOR fixing may know a prior SOFR, never its same-date NY fixing.
    visible=asset.replace('effective','known')
    us=asset in FX and asset!='USDJPY_noon'
    st=state(data[visible],COT.get(asset),early=not us,yield_asset=asset not in FX)
    b=st.shift(1)
    # For effective overnight benchmarks published next session, the prior
    # session's close can only see the previous available effective day.
    delayed=asset in ['FedFunds','SORA','ESTR','SONIA','AONIA']
    if delayed:
        fields=['w5','w21','ma50','ma200','rv']
        b[fields]=st[fields].shift(2)
    b['state_source']=visible
    b['state_through']=grid.to_series().shift(2 if delayed else 1)
    b['pre']=grid.to_series().shift()
    b['pre_price']=x.shift()
    b['date']=grid
    b['asset']=asset
    b['unit']=UNIT(asset)
    b['levels']=LEVEL(asset)
    for h in HOR:
        complete=x.rolling(h+2).count().shift(-h).eq(h+2)
        b['end'+str(h)]=grid.to_series().shift(-h)
        b['level'+str(h)]=x.shift(-h)
        b['r'+str(h)]=((x.shift(-h)-x.shift())*SCALE(asset)).where(complete).round(5)
        if h:
            ok=x.rolling(h+1).count().shift(-h).eq(h+1)
            b['post'+str(h)]=((x.shift(-h)-x)*SCALE(asset)).where(ok).round(5)
    # Retention = a nonzero D0 move keeps at least half its magnitude and sign on
    # every intervening close. A zero D0 is a valid failure when observed.
    for h in [1,2]:
        r=b['r0']
        held=r.ne(0)
        further=held.copy()
        sign=held.copy()
        steps=held.copy()
        for j in range(1,h+1):
            held &= np.sign(r)*b['r'+str(j)]>=.5*r.abs()
            further &= np.sign(r)*b['post'+str(j)]>0
            sign &= np.sign(r)*b['r'+str(j)]>0
            steps &= np.sign(r)*(b['r'+str(j)]-b['r'+str(j-1)])>0
        b['sign'+str(h)]=sign.astype(float).where(b['r'+str(h)].notna() & r.ne(0))
        b['steps'+str(h)]=steps.astype(float).where(b['r'+str(h)].notna() & r.ne(0))
        b['further'+str(h)]=further.astype(float).where(b['r'+str(h)].notna() & r.ne(0))
        b['held'+str(h)]=held.astype(float).where(b['r'+str(h)].notna())
    b['quarter_end']=grid.to_series().shift(-1).dt.to_period('Q').ne(grid.to_period('Q')) & (grid<END)
    return b.loc['1982-01-01' if asset in ('FedFunds','USDJPY_noon') else START:]


def turns(b,x,asset):
    out=[]
    for h,window in HOR.items():
        end=b['end'+str(h)]
        for startkey in (['pre','date'] if h else ['pre']):
            start=b[startkey]
            test=start.notna()&end.notna()&end.dt.year.ne(start.dt.year)
            for date in b.index[test]:
                lo=start.loc[date]
                hi=end.loc[date]
                cut=x.index[x.index.searchsorted(pd.Timestamp(lo.year,12,31),side='right')-1]
                def delta(l,r):
                    part=x.loc[l:r]
                    if part.notna().all():
                        return (part.iloc[-1]-part.iloc[0])*SCALE(asset)
                    return np.nan
                out.append(dict(asset=asset,id=b.loc[date,'id'],d0=date,unit=UNIT(asset),
                           window=window,start_rule=startkey,start=lo,turn=cut,end=hi,
                           first=delta(lo,cut),second=delta(cut,hi)))
    return out


def groups(e,b,domestic):
    yield 'all',e,b
    if domestic:
        yield 'past only',e.loc[e.id.ne('H6')],b
        yield 'daily file only',e.loc[e.id.isin(['H1','H2','H3','H4'])],b
        for group,rule in [('quarter end',lambda x:x.quarter_end),('other than quarter end',lambda x:~x.quarter_end),('D0 up',lambda x:x.r0.gt(0)),('D0 down',lambda x:x.r0.lt(0))]:
            yield group,e.loc[rule(e)],b.loc[rule(b)]
        for side,test in [('December',lambda x:x.index.month==12),('other',lambda x:x.index.month!=12)]:
            yield side,e.loc[test(e)],b.loc[test(b)]
    else:
        yield 'dated bank payment cases',e.loc[e.id.isin(['A1','A6','A9'])],b
    for field in FIELDS:
        if field in ('pctile','pos') and e[field].isna().all() and b[field].isna().all():
            continue
        cut={'rv':1.,'pctile':50.}.get(field,0.)
        for label,test in [('above',lambda x:x>cut),('below',lambda x:x<cut),
                           ('equal',lambda x:x==cut),('unknown',lambda x:x.isna())]:
            mask=test(e[field])
            if mask.any() or label in ('above','below'):
                yield field+' '+label,e.loc[mask],b.loc[test(b[field])]


def stats(asset,e,b,domestic):
    rows=[]
    for label,z,y in groups(e,b,domestic):
        for h,window in HOR.items():
            for outcome in ['r']+(['post'] if h else [])+(['held'] if h in (1,2) and label in ('all','past only') else [])+(['further','sign','steps'] if domestic and h in (1,2) else []):
                col=outcome+str(h)
                sample=z[col].dropna()
                base=y[col].dropna()
                details=summarize(sample,base)
                rows.append(dict(asset=asset,unit='binary' if outcome in ('held','further','sign','steps') else UNIT(asset),split=label,
                                 start='date' if outcome=='post' else 'pre',window=window,
                                 metric={'held':'retained half','further':'beyond D0','sign':'cumulative sign','steps':'daily sign'}.get(outcome,'change'),**details,
                                 all_first=base.index.min(),all_last=base.index.max(),
                                 missing=' '.join(z.id[z[col].isna()])))
    return rows


def main():
    data=all_data()
    cases=pd.read_csv(OUT/'t12_hk.csv',parse_dates=['date'])
    ops=pd.read_csv(OUT/'t12_analogues.csv',parse_dates=['date'])
    frames=[]; close=[]; rows=[]; split=[]; wanted=[]
    for num,(asset,x) in enumerate(data.items()):
        domestic=num<10
        b=shifts(x,asset,data)
        src=cases if domestic else ops.loc[(ops.rate==asset)|(ops.fx==asset)]
        ix=b.index.searchsorted(src.date)
        assert len(src) and ix.max()<len(b)
        dates=b.index[ix]
        assert dates.is_unique
        assert (dates-src.date).dt.days.max()<=3
        b['id']=''
        b.loc[dates,'id']=src.id.to_list()
        e=b.loc[dates].copy()
        e['event_date']=src.date.to_list()
        frames.append(e)
        if domestic or len(e)>1:
            target=e.iloc[-1]
            pool=e.iloc[:-1].reset_index(drop=True)
            out=nearest(pool,target)
            out['target']=target.id
            out['rank']=np.arange(1,len(out)+1)
            close.append(out)
            wanted.append(dict(asset=asset,target=target.id,previous=len(pool),ranked=len(out),
                               last_price=target.pre_price,pre=target.pre,**target[FIELDS].to_dict()))
        rows.extend(stats(asset,e,b,domestic))
        split.extend(turns(b,x,asset))
    for name,frame in [('paths',pd.concat(frames)),('ranking',pd.concat(close)),('states',pd.DataFrame(wanted)),
                       ('stats',pd.DataFrame(rows)),('turn',pd.DataFrame(split))]:
        frame=frame.rename(columns={k:k+' not caused by the event' for k in ('r5','post5','level5','end5')})
        frame.to_csv(OUT/f't12_{name}.csv',index=False,float_format='%.7f')
    add=[]
    for asset in ['HKD window HK$m','USDHKD 1y forward points']:
        for dt in AUDIT:
            rec=cases.loc[cases.date.eq(dt)] if 'window' in asset else cases.iloc[:0]
            val=rec.hkd_m.iloc[0] if len(rec) else np.nan
            status='reported' if len(rec) else 'unavailable' if dt in HK else 'HK closed'
            add.append(dict(asset=asset,date=dt,value=val,status=status))
    f=OUT/'t12_audit.csv'
    pd.concat([pd.read_csv(f,parse_dates=['date']),pd.DataFrame(add)]).to_csv(f,index=False,float_format='%.7f')


if __name__=='__main__':
    main()
