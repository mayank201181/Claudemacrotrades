"""D14b #1. Run from research/d14b after staging D14 and downloading inputs."""
import re
from zipfile import ZipFile
import numpy as np
import pandas as pd

from sale_inputs import C,D
from sale_chance import chance, SPLITS
from sale_tu import tu_paths,latest
from sale_plot import draw

CUT = pd.Timestamp('2026-12-25')


def save(frame,name):
    frame.to_csv('tables/1_'+name+'.csv',index=False,float_format='%.9g')


def series():
    # H.15 is the source of FRED DGS2. Do not convert ND or a weekend into a zero.
    raw=ZipFile(C/'h15.zip').read('H15_data.xml').decode()
    old={}
    for n in [2,3,5,10]:
        data=raw.split(f'SERIES_NAME="RIFLGFCY{n:02d}_N.B"',1)[1].split('</kf:Series>',1)[0]
        obs={pd.Timestamp(d):float(v) for v,d in re.findall(r'OBS_STATUS="A" OBS_VALUE="([.0-9]+)" TIME_PERIOD="([0-9-]+)"',data)}
        old[f'{n}y']=pd.Series(obs)
    h15=pd.DataFrame(old).sort_index().loc['1976-06-01':]
    fred=pd.read_csv('.cache/archive/DGS2.csv',index_col='observation_date',parse_dates=True,na_values=['.']).DGS2.dropna()
    overlap=h15['2y'].to_frame('h15').join(fred).dropna()
    print('FRED DGS2 vs H15 compared, disagreements',len(overlap),overlap.h15.ne(overlap.DGS2).sum())
    h15['2y']=fred.combine_first(h15['2y'])
    recent=[]
    # Match D14 markets.treasury, including explicit missing marks.
    for f in sorted(C.glob('par-yield-curve-rates-*.csv')):
        x=pd.read_csv(f)
        x.columns=x.columns.str.lower()
        x.index=pd.to_datetime(x.date,format='%m/%d/%Y')
        recent.append(x[[f'{n} yr' for n in [2,3,5,7,10]]].rename(columns=lambda s:s.replace(' yr','y')))
    modern=pd.concat(recent,verify_integrity=True).sort_index().loc[:CUT]
    check=modern['2y'].to_frame('treasury').join(h15['2y'].rename('h15')).dropna()
    print('H15 vs Treasury overlap, disagreements',len(check),check.treasury.ne(check.h15).sum())
    early=modern.index.year<2003
    modern.loc[early,'2y']=fred.reindex(modern.index[early]).combine_first(modern.loc[early,'2y'])
    return pd.concat([h15.loc[:'1989'].dropna(subset=['2y']),modern],verify_integrity=True)


def panel(y):
    dates=y.index.to_series()
    p=pd.DataFrame(dict(date=dates,pre=dates.shift(),prior_pct=y.shift(),close_pct=y,month_start=dates.shift(22),
                        month=(100*y.diff(21).shift()).round(7).where(y.shift().rolling(22).count().eq(22)),
                        week=(100*y.diff(5).shift()).round(7),vol20_bp=100*y.diff().shift().rolling(20).std()))
    for k in [0,1,2]:
        future=dates.shift(-k)
        valid=y.shift().rolling(k+2).count().shift(-k-1).eq(k+2)
        valid &= dates.diff().dt.days.rolling(k+1).max().shift(-k).le(12)
        p[f'd{k}']=((y.shift(-k)-y.shift())*100).round(7).where(valid)
        p[f'd{k}_date']=future
        cross=(future.dt.year!=p.pre.dt.year)&p[f'd{k}'].notna()
        end=dates.groupby(dates.dt.year).max()
        turn=p.pre.dt.year.map(end)
        p[f'd{k}_turn']=turn.where(cross)
        p[f'd{k}_dec']=((turn.map(y)-y.shift())*100).round(7).where(cross)
        p[f'd{k}_jan']=p[f'd{k}']-p[f'd{k}_dec']
    end=dates.groupby(dates.dt.year).max()
    turn=p.month_start.dt.year.map(end)
    p['month_turn']=turn.where(p.month_start.dt.year.ne(p.pre.dt.year)&p.month.notna())
    p['month_dec']=((p.month_turn.map(y)-y.shift(22))*100).round(7)
    p['month_jan']=p.month-p.month_dec
    for k in [50,200]:
        ma=y.shift().rolling(k).mean()
        p[f'ma{k}']=(y.shift()>ma).astype(float).where(ma.notna())-.5
    p['rv']=p.vol20_bp/p.vol20_bp.shift().rolling(252).median()
    p['week_id']=dates.dt.to_period('W-SUN').dt.start_time
    return p.reset_index(drop=True)


def setup():
    a=pd.read_csv(D/'09_marks.csv',parse_dates=['date','last_move_date','pre','d1_date'])
    s=pd.read_csv(D/'09_state_paths.csv',parse_dates=['anchor']).rename(columns={'anchor':'date'})
    a=a.merge(s[['asset','date',*[k for k in SPLITS if k in s]]],on=['asset','date'],validate='1:1')
    a['tu_selloff']=a.prior_tu-a.prebid_tu
    a['week_id']=a.date.dt.to_period('W-SUN').dt.start_time
    a['event_date']=a.date.where(a.date.dt.month.eq(12))
    a['days_fed']=(a.date-a.last_move_date).dt.days
    a['hiking_ytd']=a.last_move_bp.gt(0)&a.last_move_date.dt.year.eq(a.date.dt.year)
    cp=pd.read_csv('tables/1_coupon.csv',parse_dates=['date'])
    us=cp.loc[cp.country.eq('US') & cp.date.between('1980-01-01',CUT)].copy()
    us['week_id']=us.date.dt.to_period('W-SUN').dt.start_time
    us=us.drop_duplicates(['date','asset','cusip']).sort_values('date')
    curves=series()
    ps={asset:panel(curves[asset]) for asset in curves}
    front=ps['2y']
    groups=us.groupby('date').asset.apply(lambda x:' '.join(sorted(x)))
    front['sales']=front.date.map(groups).fillna('')
    front['count_week']=front.week_id.map(us.groupby('week_id').size()).fillna(0).astype(int)
    front['count_date']=front.date.map(us.groupby('date').size()).fillna(0).astype(int)
    dec=front[front.date.dt.month.eq(12) & front.date.dt.year.between(1980,2025)].copy()
    dec['after']=dec.date.dt.day.ge(26)
    dec['first']=dec.after & ~dec.where(dec.after).date.dt.year.duplicated()
    dec['no_coupon']=dec.sales.eq('')
    noc=dec.no_coupon & dec.after
    dec['first_free']=noc & ~dec.where(noc).date.dt.year.duplicated()
    save(dec,'december')
    l=[]
    for asset in ['2y','3y','5y','10y']:
        x=us[us.asset.eq(asset)].drop_duplicates('week_id')
        q=x.drop(columns=['week_id']).merge(ps[asset],on='date',how='left',validate='1:1')
        q['front_bp']=q.date.map(front.set_index('date').d0)
        q['holiday']=q.date.dt.month.eq(12)&q.date.dt.day.ge(26)
        l.append(q)
    allsales=pd.concat(l,ignore_index=True)
    save(allsales,'us_sales')
    fresh=allsales[allsales.asset.eq('2y')&allsales.date.dt.year.lt(2003)].copy()
    targets=a[a.asset.eq('2y')].copy()
    records=front.set_index('date').loc[targets.date]
    for k in ['d0','d1','month']:
        np.testing.assert_allclose(records[k],targets[k],equal_nan=True)
    for k in ['vol20_bp','count_week','count_date']:
        targets[k]=records[k].to_numpy()
    targets['original_term']=targets.date.map(us[us.asset.eq('2y')].drop_duplicates('date').set_index('date').original_term)
    targets['holiday']=targets.group.eq('festive')
    assert len(targets)==287 and targets.d0.gt(0).sum()==121
    assert targets.holiday.sum()==13 and targets[targets.holiday].d0.gt(0).sum()==11
    assert targets.month.gt(0).sum()==148 and targets[targets.month.gt(0)].d0.gt(0).sum()==69
    assert targets[targets.holiday&targets.month.gt(0)].d0.gt(0).sum()==9
    assert not targets.week_id.duplicated().any()
    save(targets,'d14_replay')
    assert targets.loc[targets.holiday,'month'].gt(0).sum()==9
    calendar=[]
    for asset,b in a.groupby('asset'):
        d=ps[asset]
        d=d[d.date.dt.month.eq(12)&d.date.dt.year.between(2003,2025)&d.d0.notna()].copy()
        d['asset']=asset
        holiday=b.loc[b.date.dt.month.eq(12)&b.date.dt.day.ge(24),'date']
        assert holiday.dt.year.is_unique
        d['event_date']=d.date.where(d.date.isin(holiday))
        calendar.append(d)
    return a,pd.concat(calendar),targets,dec,fresh,allsales,curves


def add(rows,label,frame,field='d0',unit='bp'):
    x=frame[field].dropna()
    rows.append(dict(test=label,metric=field,unit=unit,up=int((x>0).sum()),n=len(x),flat=int(x.eq(0).sum()),
                     hit=x.gt(0).mean(),mean=x.mean(),median=x.median()))


def controls(targets,dec,fresh,allsales):
    holiday=targets[targets.holiday]
    pool=targets[targets.date.dt.month.ne(12)].copy()
    rows=[]
    for key,df in [('scan',targets),('before_2003',fresh),('all_years',pd.concat([fresh,targets],ignore_index=True))]:
        for name,mask in [('all',df.date.notna()),('up21',df.month.gt(0)),('down21',df.month.lt(0)),
                          ('original_2y',df.original_term.eq('2-Year'))]:
            b=df[mask]
            for label,z in [('base',b),('other',b[~b.holiday]),('holiday',b[b.holiday])]:
                add(rows,f'{key}_{name}_{label}',z)
    for start in [1980,2003]:
        z=dec[dec.date.dt.year.ge(start)]
        for key,mask in [('no_coupon',z.no_coupon&z.after),('first_no_coupon',z.no_coupon&z['first']),
                         ('first_free',z.first_free),('all_dec',z.date.notna()),('week_free',z.no_coupon&z.after&z.count_week.eq(0))]:
            h=z[mask]
            add(rows,f'{start}_{key}',h)
            add(rows,f'{start}_{key}_weekly',h.drop_duplicates('week_id'))
        for asset in ['3y','5y','10y']:
            z2=allsales[allsales.asset.eq(asset)&allsales.date.dt.year.ge(start)]
            any_two=allsales[allsales.asset.eq('2y')].week_id
            for name,x in [('base',z2),('holiday',z2[z2.holiday]),('no_2y_week',z2[z2.holiday&~z2.week_id.isin(any_two)])]:
                add(rows,f'{start}_{asset}_{name}',x)
                add(rows,f'{start}_{asset}_{name}_front',x,'front_bp')
    for key,z in [('other_month',pool),('holiday',holiday)]:
        # All 2y sales anchor a single week. Separate day and week clustering.
        end=(z.date+pd.offsets.MonthEnd(0)-z.date).dt.days.le(7)
        for name,mask in [('2plus_week',z.count_week.ge(2)),('two_week',z.count_week.eq(2)),
                          ('single_day',z.count_date.eq(1)),('double_day',z.count_date.ge(2)),
                          ('month_end',end),('month_end_double_week',end&z.count_week.ge(2)),
                          ('month_end_two_week',end&z.count_week.eq(2)),('month_end_double_day',end&z.count_date.ge(2))]:
            add(rows,key+'_'+name,z[mask])
    save(pd.DataFrame(rows),'comparisons')
    def features(g):
        return np.column_stack((g.month,np.log1p(g.days_fed),g.vol20_bp))
    scale=np.nanstd(features(pool),axis=0,ddof=1)
    pairs=[]
    for r in holiday.itertuples():
        p=pool[pool.month.gt(0).eq(r.month>0)].copy()
        p['distance']=np.sqrt(np.sum(((features(p)-[r.month,np.log1p(r.days_fed),r.vol20_bp])/scale)**2,axis=1))
        p=p.dropna(subset=['distance']).sort_values(['distance','date']).head(5)
        assert len(p)==5
        for rank,v in enumerate(p.itertuples(),1):
            pairs.append(dict(date=r.date,d0=r.d0,month=r.month,vol20_bp=r.vol20_bp,days_fed=r.days_fed,
                              rank=rank,match=v.date,match_d0=v.d0,match_month=v.month,match_vol20_bp=v.vol20_bp,
                              match_days_fed=v.days_fed,distance=v.distance))
    save(pd.DataFrame(pairs),'nearest')
    # One slot per control week in the main matched comparison, five per holiday date.
    from scipy.optimize import linear_sum_assignment
    pool=pool.dropna(subset=['days_fed','vol20_bp','month']).reset_index(drop=True)
    treatment=holiday.loc[holiday.index.repeat(5)].reset_index(drop=True)
    dist=np.linalg.norm((features(treatment)[:,None,:]-features(pool)[None,:,:])/scale,axis=2)
    dist[treatment.month.gt(0).to_numpy()[:,None]!=pool.month.gt(0).to_numpy()[None,:]]=np.inf
    left,right=linear_sum_assignment(dist)
    pairs=[]
    for i,j in zip(left,right):
        r=treatment.iloc[i]
        v=pool.iloc[j]
        pairs.append(dict(date=r.date,d0=r.d0,month=r.month,vol20_bp=r.vol20_bp,days_fed=r.days_fed,
                          match=v.date,match_d0=v.d0,match_month=v.month,match_vol20_bp=v.vol20_bp,
                          match_days_fed=v.days_fed,distance=dist[i,j]))
    matches=pd.DataFrame(pairs).sort_values(['date','distance','match'])
    matches['rank']=matches.groupby('date').cumcount()+1
    assert matches.match.is_unique and len(matches)==len(holiday)*5
    save(matches,'matches')


def fragility(targets,tu):
    rows=[]
    h=targets[targets.holiday]
    for cutoff in [24,25,26,27,28,29,30]:
        x=targets[targets.date.dt.month.eq(12)&targets.date.dt.day.ge(cutoff)]
        add(rows,'from_dec_'+str(cutoff),x)
    for k,mask in [('since_2009',h.date.dt.year.ge(2009)),('since_2015',h.date.dt.year.ge(2015)),
                   ('rising',h.month.gt(0)),('falling',h.month.lt(0)),('flat',h.month.eq(0)),
                   ('hiking_year',h.hiking_ytd),('last_decision_hike',h.raising),
                   ('original_2y',h.original_term.eq('2-Year')),('pre_2015',h.date.dt.year.lt(2015))]:
        add(rows,k,h[mask])
    for k in ['d0','d1','next_leg_bp']:
        add(rows,'cash_'+k,h,k)
    m=tu[tu.date.dt.year.ge(2003)]
    for k in ['prior_bid','prior_close','prior_next','bid_next','asia_close']:
        add(rows,'TU_'+k,m,k,'TU ticks')
    add(rows,'TU_verified_bid',m[m.verified_cut.eq(True)],'prior_bid','TU ticks')
    add(rows,'TU_inferred_bid',m[m.verified_cut.eq(False)],'prior_bid','TU ticks')
    add(rows,'TU_deadline_close',m,'bid_close','TU ticks')
    add(rows,'TU_verified_deadline_close',m[m.verified_cut.eq(True)],'bid_close','TU ticks')
    save(pd.DataFrame(rows),'fragility')


if __name__=='__main__':
    a,calendar,t,dec,fresh,other,curves=setup()
    events=pd.concat([x[x.holiday][['date','pre','d1_date','cut_et','d0','d1']] for x in [fresh,t]],ignore_index=True)
    events['published_time']=events.date.map(t.set_index('date').published_time).where(events.date.dt.year.ge(2003),events.cut_et.notna())
    paths=tu_paths(events,curves)
    save(paths,'paths')
    from sale_asia import proxy
    save(proxy(paths,curves.index),'asia')
    chance(a,calendar,[])
    controls(t,dec,fresh,other)
    fragility(t,paths)
    latest()
    draw(paths,t)
