"""D15 §9. Run common.py, market.py, t09_inputs.py, t09_roster.py, then this file.
The event roster is checked before loading any market series. No sign estimates are fit.
"""
from hashlib import sha256
import json
import re
import holidays
from dateutil.easter import easter
import numpy as np
import pandas as pd

from common import state,nearest,y2,AUDIT
from market import ecb,broker,hours,REGION
from t09_inputs import W,D,END,sgs,broad
from t09_roster import roster


def save(frame,name):
    frame.to_csv(D/('t09_'+name+'.csv'),index=False,float_format='%.7g',date_format='%Y-%m-%d')


DAY=pd.Timedelta(days=1)
RATES=['SGS2','SG-US','SG-US early','US2 matched']
CORE=['SGS2','SG-US','Basket','USDSGD','USDSGD ECB']
NATIVE=pd.bdate_range('2009-01-01',END)
BASKET=['CNY','MYR','USD','EUR','JPY','KRW','GBP','IDR','CHF','THB','PHP','INR']
OUTCOMES=['D0','D1','D2','D1_day','D2_day']


def news():
    for key in ['mas_next','mps28']:
        x=json.loads((W/(key+'.json')).read_text())
        assert x['generated'][:10]<='2026-12-28'
        m,=x['events']
        assert m['date']=='2027-01-29' and 'no later than' in m['name'] and m['time'] is None
    assert '4380060_212_1' in (W/'press15_14时01分.txt').read_text()
    assert '4386085_212_1' in (W/'press23_14时56分.txt').read_text()
    stories=[]
    for key in ['early','mid21','mid16','mid12','mid10','sgs_now']:
        d=json.loads((W/(key+'.json')).read_text())
        for r in d['news']:
            if not re.search(r'\bMAS\b|[Ss]ingapore|[Ss]ingdollar',r['title']):continue
            if not re.search(r'\bpoll\b|survey|forecasters|hold|tighten|policy|slope|easing',r['title'],re.I):continue
            assert r['time'][:10]<='2026-12-28'
            stories.append(dict(file=key+'.json',date_utc=r['time'],publisher=r['source'],
                                title_sha256=sha256(r['title'].encode()).hexdigest()))
    z=pd.DataFrame(stories).drop_duplicates('title_sha256').sort_values('date_utc')
    save(z,'news')
    for path in (D/'.cache/common').glob('tff*.zip'):
        names=pd.read_csv(path,usecols=[0],encoding='latin-1').iloc[:,0]
        assert not names.str.contains(r'SINGAPORE|SGD|SING DOLLAR',case=False,regex=True).any()


def inputs():
    g=NATIVE
    local=holidays.SG(years=range(2009,2027))
    sg=g[~g.isin(pd.to_datetime(list(local)))]
    bond=sgs().loc['2009':]
    assert bond.index.equals(sg) and not bond.isna().any()
    u=y2().loc['2008':]
    assert not u.isna().any() and u.index.to_series().diff().max()<=4*DAY
    us=pd.DataFrame({'US2_dated':u.index,'US2':u}).reindex(sg,method='ffill',tolerance=4*DAY)
    old=pd.DataFrame({'early_dated':u.index,'early':u}).reindex(sg-DAY,method='ffill',tolerance=4*DAY).set_axis(sg)
    spread=bond-us.US2
    early=bond-old.early
    assert not spread.isna().any() and not early.isna().any()
    assert (us.US2_dated<=sg).all() and (old.early_dated<sg).all()
    recent=bond[bond>=bond.iloc[-1]].tail(3)
    assert recent.index.strftime('%Y-%m-%d').tolist()==['2025-05-19','2025-05-20','2026-12-28']
    assert np.allclose(recent,[2.13,2.08,2.08])
    print('Latest SGS and previous equal or higher',recent.to_dict())

    hols=pd.to_datetime([easter(y) for y in range(2009,2027)])
    eu=g[~g.strftime('%m-%d').isin(['01-01','05-01','12-25','12-26']) & ~g.isin(hols-2*DAY) & ~g.isin(hols+DAY)]
    fx=ecb().loc['2009':,BASKET+['SGD']]
    assert fx.loc[fx.index.difference(eu)].isna().all().all()
    fx=fx.reindex(eu)
    assert not fx.isna().any().any()
    matrix=pd.read_excel(W/'weightsb.xlsx',sheet_name='2005_2007',header=5,index_col=1)
    weights=pd.Series({k:float(matrix.loc['SG',REGION[k]]) for k in BASKET})
    assert 85<weights.sum()<86
    w=weights/weights.sum()
    recent=pd.read_excel(W/'weightsb.xlsx',sheet_name='2020_2022',header=5,index_col=1)
    alternate=pd.Series({k:float(recent.loc['SG',REGION[k]]) for k in BASKET})
    save(pd.DataFrame(dict(currency=w.index,BIS_2005_07=weights,normalised=w,
                      BIS_2020_22=alternate,alternative=alternate/alternate.sum())),'weights')
    # Each component is foreign currency per SGD. Positive basket return = stronger SGD.
    logfx=np.log(fx[BASKET].div(fx.SGD,axis=0))
    basket=100*np.exp((logfx-logfx.iloc[0])@w)
    modern=100*np.exp((logfx-logfx.iloc[0])@(alternate/alternate.sum()))
    bis=broad()
    bis=bis.reindex(g)
    assert bis.last_valid_index()==pd.Timestamp('2026-12-21') and not bis.loc[:'2026-12-21'].isna().any()

    ny=g[~g.strftime('%m-%d').isin(['01-01','12-25'])]
    nyold=broker('SGD').loc['2009':]
    tail=hours('SGD')
    marks=tail.mark.where(tail.age_h==0)
    overlaps=(marks/nyold-1).abs().dropna()
    assert len(overlaps)>=450 and overlaps.quantile(.95)<.002
    usd=pd.concat([nyold,marks.loc[nyold.index[-1]+DAY:END]]).reindex(ny)
    print('USDSGD overlap and blanks',len(overlaps),ny[usd.isna()].strftime('%F').tolist())

    tape={'SGS2':bond,'SG-US':spread,'SG-US early':early,'Basket':basket,
          'USDSGD':usd,'USDSGD ECB':fx.SGD,'BIS':bis,
          'US2 matched':us.US2,'Basket 2020-22':modern}
    check=pd.DataFrame(tape).join(u.rename('US2'),how='outer').join(fx.add_prefix('ECB_'))
    check=check.join(nyold.rename('OANDA ended')).join(marks.rename('Yahoo H1'))
    check=check.reindex(AUDIT).rename_axis('date').reset_index()
    save(check,'audit')
    print(check[['date','SGS2','SG-US','Basket','USDSGD','US2','BIS']].to_string(index=False))
    return tape,pd.concat([bond,us,old],axis=1)


def move(s,i,j,is_rate):
    y=s.iloc[i:j+1]
    if len(y)!=j-i+1 or y.isna().any():return np.nan
    return round(100*((y.iloc[-1]-y.iloc[0]) if is_rate else (y.iloc[-1]/y.iloc[0]-1)),8)


def year_legs(out,date,name,window,s,i,j,is_rate):
    a,b=s.index[i],s.index[j]
    if a.year>=b.year:return
    k=s.index.searchsorted(pd.Timestamp(a.year,12,31),side='right')-1
    out.append(dict(event=date,asset=name,window=window,start=a,december=s.index[k],end=b,
                    leg1=move(s,i,k,is_rate),leg2=move(s,k,j,is_rate),whole=move(s,i,j,is_rate)))


def analyse(d,tape,us):
    events,legs,now,similar,spread_rows=[],[],[],[],[]
    for name,s in tape.items():
        rates=name in RATES
        x=state(s,early=name in ['SGS2','SG-US early','Basket','Basket 2020-22','USDSGD ECB'],yield_asset=rates)
        t=s.index
        for day,row in list(d.iterrows())+[(None,pd.Series(dict(stance='pending',off_cycle=False)))]:
            j=t.get_loc(day)-1 if day is not None else len(s)-1
            assert day is None or t[j]<day==t[j+1]
            rec=dict(date=day,asset=name,stance=row.stance,off_cycle=row.off_cycle,start=t[j-20],prior=t[j],
                     start_level=s.iloc[j-20],prior_level=s.iloc[j],pre20=move(s,j-20,j,rates))
            rec.update(x.iloc[j].to_dict())
            for n in (5,20,21):
                year_legs(legs,day,name,f'asset{n}',s,j-n,j,rates)
            # US rate changes for pre-state use the common C12 information clock.
            u=y2()
            lag=int(name in ['SGS2','SG-US early','Basket','Basket 2020-22','USDSGD ECB'])
            l=u.index.searchsorted(t[j]-lag*DAY,side='right')-1
            for n in [5,21]:
                year_legs(legs,day,name,f'US2_{n}',u,l-n,l,True)
                assert abs(rec['y'+str(n)]-move(u,l-n,l,True))<1e-5
            if name=='SG-US':
                pts=[t[j-20],t[j]]
                if pts[0].year<pts[-1].year:
                    pts.insert(1,t[t.searchsorted(pd.Timestamp(pts[0].year,12,31),side='right')-1])
                for v in pts:spread_rows.append(dict(event=day,SG_dated=v,**us.loc[v].to_dict()))
            if day is None:
                now.append(rec)
                continue
            for n in range(3):
                k=j+n+1
                rec[f'end{n}']=t[k]
                rec[f'D{n}']=move(s,j,k,rates)
                if n:rec[f'D{n}_day']=move(s,k-1,k,rates)
                assert t[k].year==t[j].year
            events.append(rec)
        hist=pd.DataFrame([r for r in events if r['asset']==name])
        if name in CORE:
            q=nearest(hist,pd.Series(now[-1])).reset_index(drop=True)
            q.insert(0,'rank',range(1,len(q)+1))
            similar.append(q)
    frame=pd.DataFrame(events)
    assert frame[OUTCOMES+['pre20']].notna().all().all()
    assert not frame[frame.asset.isin(CORE) & (frame.asset!='USDSGD')][['w5','w21','ma50','ma200','y5','y21']].isna().any().any()
    save(frame,'events')
    save(pd.DataFrame(spread_rows),'spread_dates')
    save(pd.DataFrame(now),'current')
    save(pd.concat(similar),'nearest')
    turn=pd.DataFrame(legs)
    bp=turn.asset.isin(RATES) | turn.window.str.startswith('US2')
    total=turn.leg1+turn.leg2
    total.loc[~bp]+=turn.leg1[~bp]*turn.leg2[~bp]/100
    assert np.allclose(total,turn.whole,atol=5e-7,equal_nan=True)
    save(turn,'turn')
    print(pd.DataFrame(now).loc[:,['asset','start','prior','prior_level','pre20','w5','w21','ma50','ma200','rv','y5','y21']].to_string(index=False))
    return frame


def stats(z,prefix=''):
    x=z.dropna()
    return {prefix+k:v for k,v in dict(n=len(x),up=(x>0).sum(),flat=(x==0).sum(),down=(x<0).sum(),
            median=x.median(),median_abs=x.abs().median(),mean=x.mean()).items()}


def tables(frame):
    rows=[]
    states=[]
    predictions=[]
    off=frame.query('off_cycle').date.unique()
    for asset,obs in frame.groupby('asset',sort=False):
        for key,group in [('all',obs),*list(obs.groupby('stance')),('scheduled',obs[~obs.date.isin(off)]),
                          ('off_cycle',obs[obs.date.isin(off)]),('January',obs[obs.date.dt.month==1])]:
            for h in ['pre20']+OUTCOMES:
                rows.append(dict(asset=asset,split=key,window=h,**stats(group[h]),**stats(obs[h],'all_')))
            if key not in ['all','tighten','ease','unchanged'] or asset not in CORE:continue
            for field in ['w5','w21','ma50','ma200','rv','y5','y21']:
                threshold=int(field=='rv')
                vals=group[field].round(7)
                for label,mask in [('above',vals>threshold),('below',vals<threshold),('equal',vals==threshold),('unknown',vals.isna())]:
                    sub=group[mask]
                    if not len(sub):continue
                    for h in OUTCOMES:
                        states.append(dict(asset=asset,stance=key,field=field,side=label,threshold=threshold,window=h,
                          **stats(sub[h]),**stats(group[h],'action_'),**stats(obs[h],'all_')))
        if asset.startswith('USDSGD'):continue
        for which,obs0 in [('all',obs),('scheduled',obs[~obs.off_cycle]),('changes',obs.query('stance!="unchanged"')),
                           ('scheduled changes',obs[(~obs.off_cycle)&(obs.stance!='unchanged')])]:
            valid=obs0.dropna(subset=['pre20'])
            count=valid.stance.value_counts()
            signs=valid.stance.map({'tighten':1,'ease':-1,'unchanged':0})
            for threshold in [0,5 if asset in RATES else .25]:
                call=np.sign(valid.pre20).where(valid.pre20.abs()>threshold,0)
                for label,grp in [('any',valid),('up',valid[call==1]),('down',valid[call==-1]),('neutral',valid[call==0])]:
                    ans=grp.stance.value_counts()
                    match=signs.loc[grp.index]
                    signal=call.loc[grp.index]
                    predictions.append(dict(asset=asset,sample=which,neutral_band=threshold,sign=label,n=len(grp),
                      tighten=ans.get('tighten',0),ease=ans.get('ease',0),hold=ans.get('unchanged',0),
                      correct=(match==signal).sum(),inverse_correct=(match==-signal).sum(),
                      all_n=len(valid),all_tighten=count.get('tighten',0),all_ease=count.get('ease',0),
                      all_hold=count.get('unchanged',0),all_correct=(call==signs).sum(),
                      all_inverse_correct=(-call==signs).sum(),all_largest_class=count.max()))
    save(pd.DataFrame(rows),'tables')
    split=pd.DataFrame(states)
    blocks=split.groupby(['asset','stance','field','window'])
    assert (blocks.n.sum()==blocks.action_n.first()).all()
    assert (blocks.up.sum()==blocks.action_up.first()).all()
    save(split,'splits')
    save(pd.DataFrame(predictions),'direction')


if __name__=='__main__':
    d=roster()
    assert sha256((D/'t09_roster.csv').read_bytes()).hexdigest()=='970fddd4ea42caf87c2d3e33011aceb051351c770ef828877894b7c1cf0ba937'
    news()
    frame=analyse(d,*inputs())
    tables(frame)
    from t09_figures import render
    render(frame)
