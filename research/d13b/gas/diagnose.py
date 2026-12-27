"""Matched controls, fragility surfaces, prior paths and current setup."""
import json
import numpy as np
import pandas as pd

from inputs import CACHE, BASE, common
from cases import move, years, delivery, reference, save, NAN


def matches(curve, events, cases):
    d, c = curve.index, curve.M1
    ordinary = reference(c)
    week = c.pct_change(5,fill_method=None).where(c.rolling(6).count()==6)*100
    rv = np.log(c).diff().rolling(20).std()*100*np.sqrt(252)
    feats = pd.DataFrame(dict(week=week,rv=rv)).shift()
    z = (feats-feats.mean())/feats.std()
    valid = ordinary.notna() & z.notna().all(axis=1)
    for dt in events.effective:
        i = d.searchsorted(dt)
        if i<len(d):
            valid.iloc[max(0,i-10):i+11]=False
    records, control_windows = [], []
    for ev in cases[cases.counted].itertuples():
        event = ev.d0
        if z.loc[event].isna().any():
            records.append(dict(event=ev.event,d0=event,reason='missing prior return or RV'))
            continue
        distance = ((z[valid & (d.month==event.month)]-z.loc[event])**2).sum(axis=1)**.5
        seen = []
        for date,loss in distance.sort_values(kind='stable').items():
            i = d.get_loc(date)
            if any(abs(i-other)<2 for other in seen):
                continue
            seen.append(i)
            # Week is D−6 to D−1, RV uses D−21 to D−1. Show the two
            # constituent legs whenever the feature crosses 31 December.
            for label, anchor in [('event',event),('control',date)]:
                t = d.get_loc(anchor)
                for width in (5,20):
                    for a,b,leg in years(d,t-width-1,t-1):
                        delta, r = move(c,a,b)
                        control_windows.append(dict(label=label,d0=anchor,width=width,
                            start=d[a],end=d[b],leg=leg,eur=delta,pct=r,**delivery(curve,a,b)))
            def displayed_week(day):
                t = d.get_loc(day)
                return feats.week[day] if d[t-6].year==d[t-1].year else NAN
            records.append(dict(event=ev.event,d0=event,event_week=displayed_week(event),
                event_rv=feats.rv[event],event_hit=ev.hit,event_pct=ev.D1_pct,rank=len(seen),
                control=date,control_week=displayed_week(date),control_rv=feats.rv[date],
                distance=loss,control_start=d[i-1],control_end=d[i+1],
                control_pct=ordinary[date],control_hit=int(ordinary[date]<0),
                **delivery(curve,i-1,i+1)))
            if len(seen)==5:
                break
        assert len(seen)==5
    data = pd.DataFrame(records)
    save(data,'matches')
    save(pd.DataFrame(control_windows).drop_duplicates(),'formation')
    ok = data.dropna(subset=['control_hit','event_hit'])
    assert (ok.d0.dt.month==ok.control.dt.month).all()
    cases_ok = ok.drop_duplicates('d0')
    matched = dict(match_n=len(cases_ok),event_hits=int(cases_ok.event_hit.sum()),
                   controls=len(ok),control_hits=int(ok.control_hit.sum()),
                   control_unique=ok.control.nunique(),matched=bool(ok.event_hit.mean()>ok.control_hit.mean()),
                   event_median=cases_ok.event_pct.median(),control_median=ok.control_pct.median(),
                   max_distance=ok.distance.max())
    return matched


def fragility(curve, cases):
    d, c = curve.index, curve.M1
    primary = cases[cases.counted]
    adv = cases[(cases.group=='advance') & (cases.asset=='TTF')]
    stage = cases[(cases.group=='policy') & (cases.asset=='TTF')]
    samples = {
        'all13':adv, 'linked':primary,
        'only remove Jun 1':adv[adv.effective!=pd.Timestamp('2022-06-01')],
        'without 2022':adv[adv.effective.dt.year!=2022],
        'all13 + EU':pd.concat([adv,stage]),'linked + EU':pd.concat([primary,stage]),
        'without 2022 + EU':pd.concat([adv[adv.effective.dt.year!=2022],stage])
    }
    table,details = [], []
    for name, sample in samples.items():
        for start in (1,5,10):
            for h in range(6):
                q = []
                for row in sample.itertuples():
                    t = d.get_loc(row.d0)
                    i,j = t-start,t+h
                    x,p = move(c,i,j)
                    fixed = delivery(curve,i,j)
                    if pd.notna(x):
                        q.append(dict(change=x,pct=p,down=int(x<0),**fixed))
                    for a,b,leg in years(d,i,j):
                        change,r = move(c,a,b)
                        details.append(dict(sample=name,event=row.event,effective=row.effective,
                            start_rule=-start,end_rule=h,start=d[a],end=d[b],leg=leg,change=change,
                            pct=r,**delivery(curve,a,b)))
                f = pd.DataFrame(q)
                table.append(dict(sample=name,start=-start,end=h,n=len(q),hits=int(f.down.sum()),
                    median_pct=f.pct.median(),median_eur=f.change.median(),
                    fixed_hits=int((f.fixed_change<0).sum()),fixed_n=f.fixed_change.count(),
                    fixed_pct=f.fixed_pct.median(),median_roll=f['roll'].median(),
                    scope='reaction' if start==1 and h<=2 else 'background'))
    save(table,'fragility')
    save(details,'fragility_legs')
    return pd.DataFrame(table)


def now(curve, frames, cases):
    tape = pd.read_csv(CACHE/'december.csv',parse_dates=['close'],index_col='close')
    monthly = pd.DataFrame({sym:frames[sym].close for sym in
                        ['TTFF27.NYM','TTFG27.NYM','TTFH27.NYM','TTFK27.NYM','TTF=F']})
    m = monthly.loc['2026-11-30':'2026-12-24']
    assert m.index.equals(pd.bdate_range('2026-11-30','2026-12-24'))
    assert m.notna().all().all() and np.allclose(m.loc[tape.index],tape[m.columns])
    j = m['TTFF27.NYM']
    storage = pd.read_csv(common.CACHE/'storage_raw.csv',index_col='day',parse_dates=True)
    assert storage.countries.eq(18).all() and np.allclose(storage.full_pct,
        storage.storage_twh/storage.capacity_twh*100)
    latest = storage.index[-1]
    prior = storage.loc[[latest.replace(year=latest.year-i) for i in range(1,6)]]
    last = m.index[-1]
    today = dict(as_of=str(last.date()),january=j[last],february=m.loc[last,'TTFG27.NYM'],
                 mar_may=m.loc[last,'TTFH27.NYM']-m.loc[last,'TTFK27.NYM'],
                 jan_feb=j[last]-m.loc[last,'TTFG27.NYM'],
                 winter_summer=curve.WS.dropna().iloc[-1],
                 strips_as_of=str(curve.WS.last_valid_index().date()),
                 storage_day=str(latest.date()),storage_pct=storage.full_pct[latest],
                 storage_twh=storage.storage_twh[latest],prior_five=prior.full_pct.mean())
    rows = []
    d, c = curve.index,curve.M1
    for start in ('2026-11-30','2026-12-01'):
        n = len(j.loc[start:])-1
        q = []
        for row in cases[(cases.asset=='TTF') & (cases.group.isin(['advance','policy']))].itertuples():
            end = d.get_loc(row.d0)-1
            i = end-n
            x,p = move(c,i,end)
            if row.counted and pd.notna(x):
                q.append((x,p))
            for a,b,leg in years(d,i,end):
                delta,r = move(c,a,b)
                rows.append(dict(event=row.event,effective=row.effective,counted=row.counted,
                    sessions=n,start=d[a],end=d[b],leg=leg,eur=delta,pct=r,**delivery(curve,a,b)))
        arr = np.asarray(q)
        pct = 100*(j[last]/j[start]-1)
        rows.append(dict(event='Jan 2027 at latest close',effective=pd.Timestamp('2027-01-01'),
            counted=False,sessions=n,start=pd.Timestamp(start),end=last,leg='same year',
            eur=j[last]-j[start],pct=pct,roll=0,fixed_pct=pct,fixed_change=j[last]-j[start],
            delivery='2027-01',front_chain_pct=100*(m.loc[last,'TTF=F']/m.loc[start,'TTF=F']-1),
            front_chain_roll=j[start]-m.loc[start,'TTF=F']))
        today[start]=dict(sessions=n,start_jan=j[start],jan_change=j[last]-j[start],
                        pct=pct,archive_n=len(q),archive_med_pct=np.median(arr[:,1]) if len(q) else None,
                        archive_med_eur=np.median(arr[:,0]) if len(q) else None,
                        as_low=int((arr[:,1]<=pct).sum()) if len(q) else 0)
    save(rows,'runup')
    (BASE/'today.json').write_text(json.dumps(today,indent=2)+'\n')


def fresh(cases):
    voting = cases[cases.fresh & cases.hit.notna()]
    assert not voting.duplicated('effective').any()
    excess = (voting.hit-voting.base_rate).mean()
    return dict(fresh='agree' if excess>0 else 'reverse' if excess<0 else 'unresolved',
                fresh_n=len(voting),fresh_hits=int(voting.hit.sum()),fresh_base=voting.base_rate.mean(),
                fresh_excess=excess)


def path_summary(curve, cases):
    d,c = curve.index,curve.M1
    data = []
    for row in cases[cases.asset=='TTF'].itertuples():
        t = d.get_loc(row.d0)
        q = dict(event=row.event,effective=row.effective,counted=row.counted)
        for label,x,y in [('pre',-10,-1), ('hit',-1,1), ('rebound',1,10), ('net',-1,10)]:
            a,b = t+x,t+y
            change,pct=move(c,a,b)
            if d[a].year!=d[b].year and d[a+1].year==d[a].year:
                q[label+'_split']='see paths.csv'
            else:
                q[label+'_eur']=change
                q[label+'_pct']=pct
                q[label+'_roll']=delivery(curve,a,b)['roll']
        data.append(q)
    save(data,'response')


def strips(frames):
    """Build comparable hour-weighted strips. Collection date is not trade date."""
    def sheet(tab):
        raw = pd.read_excel(common.CACHE/'cvu.xlsx',sheet_name=tab)
        raw.columns = ['collected','delivery','expiry','close','source']
        raw = raw[raw.source.eq('CME via TradingView')].copy()
        raw['close'] = pd.to_numeric(raw['close'], errors='coerce')
        raw.collected = pd.to_datetime(raw.collected)
        return raw.pivot(index='collected',columns='delivery',values='close').sort_index()
    ttf, nbp = sheet('TTF'), sheet('NBP')
    refs = {'JAN 27':'TTFF27.NYM','FEB 27':'TTFG27.NYM','MAR 27':'TTFH27.NYM','MAY 27':'TTFK27.NYM'}
    latest = pd.Timestamp('2026-12-24')
    receipts = []
    for day, row in ttf.loc['2026-12-24':'2026-12-26'].iterrows():
        difference = max(abs(row[m]-frames[sym].close[latest]) for m,sym in refs.items())
        uk = nbp.at[day,'JAN 27'] if day in nbp.index else NAN
        receipts.append(dict(collected=day,reference=latest,jan_eur=row['JAN 27'],
                             max_abs_gap=difference,nbp_jan=uk,ukg=frames['UKG=F'].close[latest],
                             nbp=frames['NBP=F'].close[latest]))
    save(receipts,'strip_check')
    valid = [r for r in receipts if r['max_abs_gap']<=.01]
    if not valid:
        return
    day = valid[-1]['collected']
    records = []
    for label, start in [('summer','2027-04-01'),('winter','2027-10-01')]:
        dates = pd.date_range(start,periods=7,freq='MS',tz='Europe/Amsterdam')
        for low, high in zip(dates,dates[1:]):
            m = low.strftime('%b %y').upper()
            price = ttf.at[day,m]
            hours = (high-low).total_seconds()/3600
            records.append(dict(leg=label,collected=day,delivery=m,hours=hours,price=price))
    x = pd.DataFrame(records)
    assert x.price.notna().all()
    save(x,'seasonal')
    for label in ('winter','summer'):
        q = x[x.leg.eq(label)]
        print(label,np.average(q.price,weights=q.hours))


def storage_update():
    """EU aggregate from GIE. Use one series and one calendar date for all years."""
    raw = pd.read_parquet(common.CACHE/'gie_agsi.parquet')
    eu = raw[(raw.region=='EU') & raw.series_id.isin([
        'gie_storage_eu_full_pct','gie_storage_eu_gas_in_storage'])].copy()
    eu.period = pd.to_datetime(eu.period)
    q = eu.pivot(index='period',columns='series_id',values='value').sort_index().dropna()
    q = q.loc[:'2026-12-25']
    d = q.index[-1]
    x = q.loc[[d.replace(year=d.year-i) for i in range(6)]].copy()
    x.columns=['fill_pct','twh']
    x['prior5_fill']=x.fill_pct.iloc[1:].mean()
    x['gap_pp']=x.fill_pct-x.prior5_fill
    save(x.reset_index(),'storage')
