"""India budget measurements. Run python research/d13/code/t09.py."""
import numpy as np
import pandas as pd

from t09_inputs import history,calendar_events,DATA,WORK
from states import panel,nearest,conditions
from daily import paths
from t04_sources import treasury
from event_stats import save,summarize

RULES = {
    'd0':'Eve close to D0 close, 1 session',
    'd1':'Eve close to D+1 close, 2 sessions',
    'd2':'Eve close to D+2 close, 3 sessions',
    'next':'D0 close to D+1 close, 1 session',
    'second':'D+1 close to D+2 close, 1 session',
    'after':'D0 close to D+2 close, 2 sessions',
    'run':'First January close to eve close, variable sessions, not caused by the event'}
UNITS = {'USDINR':'pct','India10y':'bp','Nifty':'pct','IndiaVIX':'pct','VIX_points':'diff'}


def change(s,t,unit):
    if unit=='bp':
        return 100*(t-s)
    if unit=='diff':
        return t-s
    return 100*(t/s-1)


def prior(x,unit):
    a=panel(x)
    if unit=='bp':
        for key,n in [('week',5),('month',21)]:
            a[key]=(x.diff(n)*100).where(x.rolling(n+1).count()==n+1)
        rv=x.diff().rolling(20).std()
        a['rv']=rv/rv.shift().rolling(252).median().replace(0,np.nan)
    return a


def run_up(s,date,unit):
    """Index slots, never drop a missing close. Calendar day one can fall on a holiday."""
    a=s.index.searchsorted(pd.Timestamp(date.year,1,1))
    b=s.index.searchsorted(date)
    if a==b or a>=len(s) or s.index[a].month!=1:
        return dict(jan_start=pd.NaT,run_n=np.nan,run=np.nan,holes=np.nan)
    y=s.iloc[a:b]
    valid=y.notna().all() and y.index.to_series().diff().dt.days.max()<=12
    return dict(jan_start=y.index[0],run_n=len(y)-1,holes=y.isna().sum(),
                run=change(y.iloc[0],y.iloc[-1],unit) if valid else np.nan)


def same_calendar(s,dates,unit):
    """One observation per unique calendar anchor per year for the run-up comparison."""
    values={}
    for d in dates:
        for y in range(max(s.index.min().year,2005),2027):
            try:
                t=d.replace(year=y)
            except ValueError:
                t=pd.Timestamp(y,3,1)
            if t not in values:
                values[t]=run_up(s,t,unit)
    return pd.DataFrame.from_dict(values,orient='index').sort_index()


def state_legs(s,pre,asset):
    detail=[]
    for n in [5,21]:
        a=s.index.get_loc(pre)
        if a<n:
            continue
        legs=[(a-n,a,'single')]
        if s.index[a-n].year!=pre.year:
            t=s.index.searchsorted(pd.Timestamp(pre.year,1,1))-1
            legs=[(a-n,t,'to Dec close'),(t,a,'from Dec close')]
        for i,j,label in legs:
            y=s.iloc[i:j+1]
            unit='bp' if asset in ['India10y','US2y'] else 'pct'
            detail.append(dict(asset=asset,pre=pre,lookback=n,leg=label,start=y.index[0],end=y.index[-1],
                               sessions=j-i,unit=unit,move=change(y.iloc[0],y.iloc[-1],unit) if y.notna().all() else np.nan))
    return detail


def event_paths(s,asset,unit,calendar):
    # Each event has one mark per venue. The ECB reference and the G-sec close
    # can both be later calendar dates than a special weekend equity session.
    z=prior(s,unit)
    base=paths(s,(0,1,2),unit).join(z.shift())
    base['next']=base.d0.shift(-1)
    base['second']=base.d0.shift(-2)
    base['after']=base.d1.shift(-1)
    base=base.loc['2005':'2026'].copy()
    base.loc[base.d1_date.dt.year.ne(base.pre.dt.year),['d1','next']]=np.nan
    base.loc[base.d2_date.dt.year.ne(base.pre.dt.year),['d2','after','second']]=np.nan
    out=[]
    for dt,record in calendar.iterrows():
        row=record[['stage','election_year','total_net_INR_crore','equity_net_INR_crore','classification','gap_INR_trn']].to_dict()
        row.update(budget=dt,asset=asset,unit=unit)
        j=base.index.searchsorted(dt)
        if dt>=s.index[0] and j<len(base) and (base.index[j]-dt).days<=7:
            r=base.iloc[j]
            assert r.pre<dt<=r.d0_date and r.pre.year==r.d2_date.year
            row.update(r.to_dict())
            row.update(run_up(s,dt,unit))
        out.append(row)
    frame=pd.DataFrame(out).set_index('budget')
    return base,frame,z


def masks(ev):
    feb=ev.index.month==2
    m={'all':np.full(len(ev),True),'first budget of year':ev.stage.ne('post-election'),
       'election year':ev.election_year,'no election':~ev.election_year,
       'interim':ev.stage.eq('interim'),'post-election July':ev.stage.eq('post-election'),
       '1 Feb':feb & (ev.index.day==1),'pre-2017 first budget':(ev.index.year<2017)&ev.stage.ne('post-election'),
       'weekend budget':ev.index.dayofweek>=5,'weekday budget':ev.index.dayofweek<5,
       'FPI total in':ev.total_net_INR_crore>0,'FPI total out':ev.total_net_INR_crore<0,
       'FPI equity in':ev.equity_net_INR_crore>0,'FPI equity out':ev.equity_net_INR_crore<0,
       'borrowing above':ev.classification.eq('above'),'borrowing below':ev.classification.eq('below'),
       'borrowing unknown':ev.classification.eq('unknown')}
    return m


def report(s,asset,unit,calendar):
    base,ev,z=event_paths(s,asset,unit,calendar)
    stats=[]
    for split,mask in masks(ev).items():
        q=ev.loc[mask]
        comp=same_calendar(s,q.index,unit) if len(q) else pd.DataFrame(columns=['run'])
        for field,window in RULES.items():
            b=comp if field=='run' else base
            data=summarize(q,b,field,window,split,asset)
            data['base_rule']='same calendar anchors' if field=='run' else 'all venue dates'
            stats.append(data)
    # The sign of very small reference-rate moves can depend on the fixing.
    if asset=='USDINR':
        for label,frame in [('all',ev),('election year',ev.loc[ev.election_year]),
                            ('no election',ev.loc[~ev.election_year])]:
            d=summarize(frame,base,'d2',RULES['d2'],label+' above 0.1%',asset,threshold=.1)
            d['base_rule']='all venue dates'
            stats.append(d)
    cond=dict(conditions(base))
    for label,mask in conditions(ev):
        for field,window in RULES.items():
            if field=='run':
                continue
            b=base.loc[cond[label]]
            data=summarize(ev.loc[mask],b,field,window,label,asset)
            data['base_rule']='all venue dates matching state'
            stats.append(data)
    # A calendar control for the February schedule. One anchor per year.
    markers={}
    for y in range(2005,2027):
        t=pd.Timestamp(y,2,1)
        if t<s.index[0]:
            continue
        k=base.index.searchsorted(t)
        if k>=len(base):
            continue
        r=base.iloc[k]
        markers[t]=dict(asset=asset,d0_date=r.d0_date,d0=r.d0,d1=r.d1,d2=r.d2,pre=r.pre,
                        **run_up(s,t,unit))
    feb=pd.DataFrame.from_dict(markers,orient='index')
    for field in ('run','d0','d1','d2'):
        for label,sub in [('Feb 1 before 2017',feb[feb.index.year<2017]),
                          ('Feb 1 since 2017',feb[feb.index.year>=2017])]:
            data=summarize(sub,feb,field,RULES[field],label,asset)
            data['base_rule']='all 1 February anchors'
            stats.append(data)
    # Latest close proxy, with no assumption of future borrowing, January flows or budget date.
    now=z.iloc[-1]
    valid=ev.loc[ev[['d0','d1','d2']].notna().all(axis=1)]
    similar=nearest(valid,now).copy()
    similar['as_of']=z.index[-1]
    similar['rank']=np.arange(1,len(similar)+1)
    target=now.to_dict()
    target.update(asset=asset,as_of=z.index[-1],level=s.iloc[-1])
    legs=[]
    for t in ev.pre.dropna().tolist()+[z.index[-1]]:
        legs.extend(state_legs(s,t,asset))
    return ev,pd.DataFrame(stats),similar,target,legs,feb


def output(paths_all):
    # Date the shock and each price explicitly, retain unknown outcomes.
    cols=['asset','unit','stage','election_year','total_net_INR_crore','equity_net_INR_crore','classification','gap_INR_trn','jan_start',
          'run_n','holes','run','pre','pre_px','d0_date','d0_px','d0','d1_date','d1_px','d1',
          'd2_date','d2_px','d2','next','second','after']
    save(paths_all[cols],DATA/'t09_paths.csv',True)
    flags=paths_all[['asset','pre','ma50','ma200','yield_date','rv']].copy()
    for k in ['week','month','y2w','y2m']:
        flags[k+'_sign']=np.sign(paths_all[k])
    save(flags,DATA/'t09_states.csv',True)


def main():
    market,flows=history()
    dates=calendar_events(flows)
    market['VIX_points']=market['IndiaVIX']
    results=[report(s,asset,UNITS[asset],dates) for asset,s in market.items()]
    frames,stats,near=[pd.concat([r[j] for r in results]) for j in range(3)]
    targets=pd.DataFrame([r[3] for r in results])
    targets=targets.drop(columns=['net','change','pctile'])
    legs=[row for r in results for row in r[4]]
    control=treasury()['2y']
    for day in sorted(set(frames.yield_date.dropna()).union(targets.yield_date.dropna())):
        legs.extend(state_legs(control,day,'US2y'))
    legs=pd.DataFrame(legs)
    output(frames)
    save(pd.concat([r[5] for r in results]).rename_axis("anchor"),DATA/"t09_february.csv",True)
    save(legs,DATA/'t09_formation.csv')
    save(stats,DATA/'t09_splits.csv')
    save(targets,DATA/'t09_today.csv')
    cols=['asset','as_of','rank','pre','distance','blocks','d0_date','d0','next','second','d1','d2','run','unit']
    save(near[cols],DATA/'t09_nearest.csv',True)
    alt=market['IndiaVIX'].copy()
    prec=pd.read_csv(WORK/'vix_precision.csv',index_col=0,parse_dates=True)
    alt.loc[prec.index]=prec.alternate
    control,check,_=event_paths(alt,'IndiaVIX','pct',dates)
    trial=check[['pre','pre_px','d0_date','d0_px','d0','d1','d2','run']]
    save(trial,DATA/'t09_vix_alternative.csv',True)
    verify=pd.DataFrame([summarize(check,control,k,RULES[k],'alternate VIX source','IndiaVIX')
                         for k in ['d0','d1','d2']])
    save(verify,DATA/'t09_vix_alternative_summary.csv')
    print(verify.to_string(index=False))
    print(targets.to_string(index=False))
    print(stats.loc[stats.split.eq('all'),['asset','metric','n','above','median','base_n','base_above','base_median']].round(3).to_string(index=False))
    return frames,stats,near,targets


if __name__=='__main__':
    main()
