"""Dated C22 inputs. No joins by release order or unbounded forward fills."""
from __future__ import annotations

import calendar
import json
from pathlib import Path

import numpy as np
import pandas as pd

from calendar_data import ASOF, C, T, U, save, targets
from design import RULES, NY
from nowcasts import cast_inputs, cleveland, day26, endofday, first_print_checks, gdp
from transforms import gas, movement
from vintages import indices

AIR="CUSR0000SETG01"
FOOD="CPIUFDSL"
GSA="CUSR0000SETB01"
GNSA="CUUR0000SETB01"
REG={"ny_paid":"PPCDISA066MSFRBNY","ny_received":"PRCDISA066MSFRBNY",
     "phl_paid":"PPCDFSA066MSFRBPHI","phl_received":"PRCDFSA066MSFRBPHI"}


def shift(p,n):
    return str(pd.Period(p,"M")+n)


def revised():
    result={}
    for district,path,fields in [('ny','empire_sa_diffusion.csv',['PPCDISA','PRCDISA']),
                                 ('phl','philly_mbos_diffusion.csv',['PPC','PRC'])]:
        raw=pd.read_csv(U/path,na_values=['ND','NA'])
        raw.index=pd.to_datetime(raw.iloc[:,0],format="%Y-%m-%d" if district=="ny" else "%b-%y").dt.to_period("M").astype(str)
        for name,col in zip(['paid','received'],fields):
            result[district+'_'+name]=raw[col].astype(float).to_dict()
    z=pd.read_csv(U/'zillow_rent_us.csv').iloc[0,5:].astype(float)
    z.index=z.index.str[:7]
    result["rent"]=z.pct_change(12,fill_method=None).mul(100).to_dict()
    return result


def wholesale():
    """Keep the original date-stamped snapshots and the longer retrospective path apart."""
    revised={}
    for row in pd.read_csv(C/'mannheim.csv').itertuples():
        revised[str(pd.Period(row.date,freq="M"))]=row.mannheim
    catalog=pd.read_csv(T/'sources.csv').set_index('file')
    files=catalog.url.to_dict()
    dated=[]
    for key in sorted(k for k in files if k.startswith('mann_')):
        stamp=pd.Timestamp(catalog.at[key,'commit_or_snapshot_utc'])
        m=pd.read_csv(C/key)
        m.index=pd.to_datetime(m.iloc[:,0],format='mixed').dt.to_period('M').astype(str)
        p=shift(stamp.strftime("%Y-%m"),-2)
        # The last month on file can cover M-1, or an older month on early CPI mornings.
        for q in [p,shift(p,1)]:
            prev=shift(q,-1)
            if q in m.index and prev in m.index:
                dated.append((q,stamp,float(m.loc[q,m.columns[1]]),float(m.loc[prev,m.columns[1]]),key))
    for name in sorted(k for k in files if k.startswith('mb_')):
        path=C/name
        obj=json.load(path.open())
        stamp=pd.Timestamp(catalog.at[path.name,'commit_or_snapshot_utc'])
        x=next(i for i in obj['indices'] if i.get('agency')=='Manheim')
        nums={}
        for y in [2025,2026]:
            m=x.get(str(y),x if y==2025 else {})
            for n,name in enumerate(calendar.month_name[1:],1):
                try:
                    nums[f"{y}-{n:02}"]=float(m[name.lower()])
                except (KeyError,TypeError,ValueError):
                    continue
        if path.name=='mb_2026-12-24.json':
            revised.update(nums)
        p=shift(stamp.strftime("%Y-%m"),-1)
        prev=shift(p,-1)
        # Guard against stale preliminary mid-month entries. Only take a
        # post-month source update. Missing update metadata means no first-series input.
        updated=x.get('releaseTimeISO') or x.get('lastUpdated')
        if not updated or pd.Timestamp(updated).strftime("%Y-%m") <= p:
            continue
        if p in nums and prev in nums and pd.Timestamp(updated)<=stamp:
            dated.append((p,stamp,nums[p],nums[prev],path.name))
    d=pd.DataFrame(dated,columns=['month','captured_utc','level','prior','file'])
    d['target_period']=d.month.map(lambda x:shift(x,1))
    d['mom']=100*(d.level/d.prior-1)
    d['url']=d.file.map(files)
    return d,revised


def gasoline(first,sel):
    """All scheduled Monday readings. Last Monday + four days is an upper bound."""
    retail=pd.read_excel(C/'eia.xls',sheet_name='Data 1',skiprows=2)
    retail.columns=['day','usd']
    # Separate current-file sensitivity to check the shorter dated burn-in.
    old=retail[retail.day.between('2005-01-01','2026-11-30')].copy()
    old=old.groupby(old.day.dt.to_period('M').astype(str)).agg(day=('day','max'),level=('usd','mean'))
    old['time_utc']=(old.day+pd.Timedelta(days=4)).map(endofday)
    old['raw']=100*old.level.pct_change(fill_method=None)
    save(old.rename_axis('period').reset_index(),'eia_history')
    from crosschecks import weekly
    retail=retail[retail.day.ge('2009-11-01')].copy()
    retail=retail.merge(weekly(),on='day',how='left',validate='one_to_one')
    retail['file_usd']=retail.usd
    assert retail.loc[retail.day<'2026-12-01','price'].notna().all()
    retail['usd']=retail.price.fillna(retail.file_usd)
    save(retail[retail.usd.ne(retail.file_usd)],'gas_revisions')
    assert retail.day.is_unique and retail.day.dt.dayofweek.eq(0).all()
    retail['period']=retail.day.dt.to_period('M').astype(str)
    dates=sel[sel.release=='core_m'].set_index("period").time_utc.to_dict()
    monthly={}
    rows=[]
    for p,g in retail.groupby('period'):
        expected=pd.date_range(p+'-01',pd.Period(p,'M').end_time,freq="W-MON")
        last=g.day.max()
        # Month-end publication buffer, increased when the archive is later.
        stamp=endofday(max(last+pd.Timedelta(days=4),g.vintage.max()))
        complete=g.day.sort_values().tolist()==list(expected) and g.usd.notna().all() and stamp<=ASOF
        curr=g.usd.mean()
        prior=monthly.get(shift(p,-1),np.nan)
        if complete:
            monthly[p]=curr
        raw=movement(curr,prior)
        a,b=shift(p,-12),shift(p,-13)
        v=str(dates[a].date()) if a in dates else ''
        def ratio(k):
            return first.get((k,v,a),np.nan)/first.get((k,v,b),np.nan)
        wedge=ratio(GSA)/ratio(GNSA)
        rows.append(dict(period=p,last_monday=str(last.date()),bound_utc=stamp,complete=complete,
                         n=len(g),scheduled=len(expected),average=curr,eia_current=g.file_usd.mean(),prior=prior,raw=raw,
                         seasonal_vintage=v,sa_over_nsa_growth=wedge,sa=gas(raw,wedge)))
    x=pd.DataFrame(rows)
    save(x,'gasoline')
    return x


def rental_snapshots(t):
    # A public snapshot published before this target can contain revisions known
    # by then. Never infer the original publication timestamp from the month.
    rows=[]
    catalog=pd.read_csv(T/'sources.csv').set_index('file')
    urls=catalog.url.to_dict()
    for i in [0,1,2,5,6]:
        name=f'zdata{i}.csv'
        stamp=pd.Timestamp(catalog.at[name,'commit_or_snapshot_utc'])
        z=pd.read_csv(C/name,nrows=1)
        assert z.RegionName.item()=='United States' and z.RegionType.item()=='country'
        y=z.iloc[0,5:].astype(float)
        y.index=y.index.str[:7]
        for r in t[t.release.eq('core_m')].itertuples():
            p=shift(r.period,-12)
            prev=shift(p,-12)
            if stamp>ASOF or stamp>=r.time_utc or p not in y or prev not in y:
                continue
            rows.append(dict(period=r.period,observed=p,file=name,stamp=stamp,last_column=y.index[-1],
                             value=y[p],prior=y[prev],yoy=movement(y[p],y[prev]),url=urls[name]))
    d=pd.DataFrame(rows).sort_values(['period','stamp'])
    d['used']=~d.duplicated('period',keep='last')
    save(d,'rent_snapshots')
    return d[d.used]


def plans():
    # Dated GitHub mirror of NSA net response counts, never substituted for
    # contemporaneous published SA plans. The vintage is retrospective.
    s=(C/'nfib_dash_full.html').read_text()
    x=json.JSONDecoder().raw_decode('[['+s.split('"NFIB_PRICE_PLAN":[[',1)[1])[0]
    assert len(x)==202 and x[-1][0]=='2026-10-01'
    return {d[:7]:float(value) for d,value in x}


def build():
    t,sel=targets()
    first,latest=indices()
    cle,realised=cleveland()
    book,track=gdp()
    t,precision=first_print_checks(t,first,realised)
    now=cast_inputs(t,cle,book,track)
    rev=revised()
    dates={(r.release,r.period):r for r in sel.itertuples()}
    targets_by_period={(r.release,r.period):r.time_utc for r in t.itertuples()}
    rows=[]
    def add(series,p,ts,value,origin,poll=np.nan,*,kind='issue',observed=None,bound='timed',note=''):
        if pd.isna(value) or pd.isna(ts) or ts>ASOF or p>'2026-12':
            return
        assert ts.tzinfo is not None
        rows.append(dict(series=series,period=p,time_utc=ts,actual=float(value),consensus=poll,
                         source=origin,vintage=kind,observed_period=observed or p,clock=bound,note=note))

    for r in now.itertuples():
        add(r.series+('_day26' if r.stage=='day26' else ''),r.period,r.time_utc,r.nowcast,r.source,
            bound='end of NY day',note='last dated estimate through '+str(r.cutoff_utc))
    for r in sel.itertuples():
        if r.release in ('ism_m','ism_s'):
            add(r.release,r.period,r.time_utc,r.actual,r.source,r.consensus)
        if r.release=='import':
            add('import_l1',shift(r.period,1),r.time_utc,r.actual,r.source,r.consensus,observed=r.period)
        if r.release in ('core_m','ppi'):
            key='cpi_news' if r.release=='core_m' else 'ppi_news'
            # Core PCE target only. C20 also enforces its strict cutoff.
            add(key,r.period,r.time_utc,r.actual,r.source,r.consensus)
    for r in precision[precision.release.eq('core_m')].itertuples():
        p=shift(r.period,1)
        v=str(r.time_utc.date())
        q=shift(r.period,-1)
        for series,code in [('air_l1',AIR),('food_l1',FOOD),('unrounded_l1','CPILFESL')]:
            poll=r.consensus if series=='unrounded_l1' else np.nan
            value=movement(first.get((code,v,r.period),np.nan),first.get((code,v,q),np.nan))
            add(series,p,r.time_utc,value,'ALFRED issue '+code,poll,observed=r.period)
            value=movement(latest.loc[r.period,code],latest.loc[q,code])
            label=series+'_rev' if series!='unrounded_l1' else 'unrounded_rev_l1'
            add(label,p,r.time_utc,value,'ALFRED 24 Dec 2026 '+code,poll,kind='revised',
                observed=r.period,bound='original release only')
    for p in pd.period_range('2006-12','2026-12',freq='M').astype(str):
        for key,code in REG.items():
            x=dates.get((key.split('_')[0],p))
            if not x:
                continue
            day=str(x.time_utc.date())
            a=first.get((code,day,p))
            source='ALFRED issue '+code
            b=dates.get((key,p))
            if b and b.time_utc==x.time_utc:
                if a is None:
                    a=b.actual
                    source=b.source
                elif abs(a-b.actual)>.051:
                    raise ValueError((key,p,a,b.actual))
            add(key,p,x.time_utc,a,source)
            add(key+'_rev',p,x.time_utc,rev[key].get(p),'codex-inputs district SA',kind='revised',
                bound='original release only')
        past=shift(p,-12)
        # Conservative two-month buffer in the retrospective audit only.
        ts=endofday(pd.Period(shift(past,2),'M').end_time)
        add('rent_l12_rev',p,ts,rev['rent'].get(past),'Zillow US ZORI revised y/y',kind='revised',
            observed=past,bound='assumed +2 months, audit only')
    for r in gasoline(first,sel).itertuples():
        if r.complete:
            for name,val in [('gas_raw',r.raw),('gas_sa',r.sa)]:
                add(name,r.period,r.bound_utc,val,'EIA regular + ALFRED' if name=='gas_sa' else 'EIA regular',
                    bound='later of +4d NY EOD and ALFRED',note='weekly average, whole month')
    cars,history=wholesale()
    cars['before_target']=[r.captured_utc<targets_by_period.get(('core_m',r.target_period),pd.Timestamp.min.tz_localize('UTC'))
                           for r in cars.itertuples()]
    cars['used']=False
    for period,g in cars[cars.before_target].groupby('target_period'):
        ix=g.captured_utc.idxmax()
        cars.loc[ix,'used']=True
        r=cars.loc[ix]
        add('wholesale_l1',period,r.captured_utc,r.mom,r.file,observed=r.month,bound='dated public snapshot')
    save(cars,'wholesale_snapshots')
    for p,value in history.items():
        prior=history.get(shift(p,-1))
        q=shift(p,1)
        if prior and ('core_m',q) in targets_by_period:
            # Retrospective only. Never backdate an undated revision as a live quote.
            when=endofday(pd.Period(q,'M').end_time)
            when=min(when,ASOF) if q=='2026-12' else when
            add('wholesale_l1_rev',q,when,movement(value,prior),'Apricitas / Manheim' if p<'2025-01' else 'Manheim Dec file',
                observed=p,kind='revised',bound='assumed +1 month, audit only')
    for r in rental_snapshots(t).itertuples():
        add('rent_l12',r.period,r.stamp,r.yoy,r.file,observed=r.observed,bound='dated public snapshot',
            note='ZORI national NSA y/y, already public vintage')
    for p,value in plans().items():
        event=dates.get(('nfib',p))
        if event:
            add('nfib_plans_rev',p,event.time_utc,value,'NFIB NSA response counts Nov 2026 snapshot',
                kind='revised',bound='original release only',note='unadjusted net planning price increases')
    nf=T/'nfib.csv'
    if nf.exists():
        for r in pd.read_csv(nf).itertuples():
            x=dates.get(('nfib',r.period))
            if x and r.same_report:
                add('nfib_plans',r.period,x.time_utc,r.net,r.url,bound='NFIB issue',note='report cited, no headline substitution')
    f=pd.DataFrame(rows).sort_values(['series','period','time_utc']).reset_index(drop=True)
    assert not f.duplicated(['period','series']).any()
    save(f,'features')
    return t,f


if __name__=='__main__':
    t,f=build()
    print(f.groupby('series').actual.count().to_string())
