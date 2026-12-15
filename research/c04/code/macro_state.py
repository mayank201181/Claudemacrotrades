"""Phase three. Compare one cut of the economy with historical month ends.

All match criteria live in this file. No subsequent asset return enters it.
Position in a release ledger, economic reference and market clock differ.
The all-month audit stores distances and missing-feature names, not price data.
"""
from __future__ import annotations
import gzip
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import numpy as np
import pandas as pd

from archives import serial,stamp,local,numbered,shiller,period_change
from monthly_paths import Monthly,fmt
from atlas import Context,table


# Each tuple is a risk block. No field can acquire extra weight by spelling a
# measure several ways. Alternative panels change coverage and economic meaning.
BROAD=dict(activity=('ip','us_cli','g7_cli'),prices=('cpi','delta_cpi'),labour=('jobless',),
           policy=('fed','delta_fed'),rates=('tips','slope'),credit=('paper',),
           fiscal=('fiscal',),valuation=('cape','eps'),external=('usd','oil'))
DESIGNS={
    'FULL':('Full macro state',BROAD),
    'RANK':('Same inputs, percentile gaps',BROAD),
    'CORPORATE':('Corporate spread and risk premium',dict(BROAD,credit=('paper','gz','ebp'))),
    'EX_VAL':('Without valuation or earnings',{k:v for k,v in BROAD.items() if k!='valuation'}),
    'RELEASE':('First-edition activity and prices',dict(activity=('vintage_ip','us_cli','g7_cli'),
           prices=('vintage_cpi','vintage_delta'),labour=('vintage_unemp',),
           policy=('fed','delta_fed'),rates=('tips','slope'),credit=('paper',),external=('usd','oil'))),
    'CYCLE':('Postwar cycle',dict(activity=('ip',),prices=('cpi','delta_cpi'),labour=('jobless',),
           policy=('effr','delta_effr'),rates=('real','front'),credit=('cp_rank',))),
    'INDUSTRY':('Production, prices and finance',dict(activity=('ip',),prices=('cpi','delta_cpi'),
           rates=('real',),credit=('cp_rank',),valuation=('cape','eps'))),
    'LONG':('Inflation and valuation',dict(prices=('cpi','delta_cpi'),rates=('real',),valuation=('cape','eps'))),
    'YIELDS':('Earnings yield and long rate',dict(rates=('long',),valuation=('ey',))),
}
# Historical coverage groups are defined by instrument availability, not market returns.
DESIGNS['EARLY']=('Before the production series',DESIGNS['LONG'][1])
DESIGNS['PRE_FEDFUNDS']=('Industry before effective funds',DESIGNS['INDUSTRY'][1])
SPACING=12
PRE=12
POST=6
COUNT=5


def tips(work,cutoff):
    path=work/'raw/macro/additional/raw/H15.zip'
    receipt=pd.read_csv(work/'core/sources_macro.csv').set_index('path')
    assert sha256(path.read_bytes()).hexdigest()==receipt.loc['raw/H15.zip','sha256']
    with ZipFile(path) as z,z.open('H15_data.xml') as source:
        for _,node in ET.iterparse(source):
            if not node.tag.endswith('}Series'):
                continue
            if node.get('SERIES_NAME')=='RIFLGFCY10_XII_N.B':
                assert node.get('FREQ')=='9' and node.get('UNIT_MULT')=='1'
                rec={i.get('TIME_PERIOD'):float(i.get('OBS_VALUE')) for i in node.findall('{*}Obs')
                        if i.get('OBS_STATUS')=='A'}
                s=pd.Series(rec).sort_index()
                s.index=pd.to_datetime(s.index)
                return Monthly.market('TIPS','10Y TIPS','%',s,cutoff)
            node.clear()
    raise ValueError('No daily H.15 TIPS data')


def release_map(f,dates,field='value',clock='available_utc',ref='reference',age_limit=5):
    """Select last eligible release, preserving an explicit missing reading."""
    f=f.copy()
    f['time']=pd.to_datetime(f[clock],utc=True,format='mixed')
    f=f.sort_values('time',kind='stable')
    idx=pd.DatetimeIndex(f.time).searchsorted(pd.DatetimeIndex(dates),side='right')-1
    z=f.iloc[idx.clip(min=0)]
    original=pd.Series(z[ref].astype(str).str[:10].to_numpy(),index=dates.index)
    values=pd.Series(z[field].to_numpy(float),index=dates.index)
    age=dates.index-original.map(serial)
    ok=(idx>=0)&(age>=0)&(age<=age_limit)
    return values.where(ok),original.where(ok),pd.Series(z.time.to_numpy(),index=dates.index).where(ok)


def trailing_rank(x,n=60):
    def rank(a):
        if len(a)<n+1 or not np.isfinite(a[-1]):
            return np.nan
        past=a[:-1][np.isfinite(a[:-1])]
        return 100*(np.sum(past<a[-1])+.5*np.sum(past==a[-1]))/len(past)
    return x.rolling(n+1,min_periods=n).apply(rank,raw=True)


def daily_state(source,cutoff,max_days):
    """Retain the actual prior close during a holiday at the start of a month.

    This affects only the current state. The market chart itself always ends
    at its last observed quote and never receives a carried market close.
    """
    x=source.values.copy()
    refs=pd.Series(source.dates,dtype=object)
    end=serial(cutoff)
    last=source.last
    if last is not None and last<end:
        age=(cutoff.date()-pd.Timestamp(refs.at[last]).date()).days
        if 0<=age<=max_days:
            x.at[end]=x.at[last]
            refs.at[end]=refs.at[last]
    return x,refs


def assemble(work,cutoff,mk):
    """Every available reference month. Interpolation never fills a gap."""
    core=work/'core'
    hist=work/'history'
    sh=shiller(work,cutoff)
    end=serial(cutoff)
    ii=pd.Index(range(int(sh.index.min()),end+1),name='month')
    dates=pd.Series(pd.to_datetime([stamp(i) for i in ii],utc=True)+pd.Timedelta(days=1,seconds=-1),index=ii)
    dates.iat[-1]=cutoff
    X=pd.DataFrame(index=ii)
    refs=pd.DataFrame(index=ii)
    releases=pd.DataFrame(index=ii)
    meta={}
    def add(k,title,unit,s,r,basis,avail=None):
        assert k not in X and s.index.is_unique
        X[k]=s
        refs[k]=r
        releases[k]=avail if avail is not None else ''
        meta[k]=(title,unit,basis)
    def lag(k,title,unit,x,delay,basis,source_end=None):
        # Exact calendar lag, never the previous non-missing row.
        s=x.reindex(ii-delay)
        s.index=ii
        r=pd.Series([stamp(i-delay) for i in ii],index=ii)
        # A new month can begin before publication. Only the current, still
        # partial month may move to a prior released reference. Internal holes
        # remain missing in both the historical panel and current reading.
        if x.dropna().size:
            # A reported level with an unavailable transform is a hole,
            # not evidence that the source has yet to release that month.
            last=x.last_valid_index() if source_end is None else source_end
            if last<end-delay and last>=end-delay-2:
                s.iat[-1]=x.at[last]
                r.iat[-1]=stamp(last)
        add(k,title,unit,s,r.where(s.notna()),basis)
    def event(k,title,unit,name,basis,field='value',age=5):
        x,r,a=release_map(pd.read_csv(core/'macro'/(name+'.csv')),dates,field,age_limit=age)
        add(k,title,unit,x,r,basis,a)
    def daily(k,title,unit,m,basis,tenor=0,factor=1):
        x,r=daily_state(m,cutoff,10 if k=='paper' else 7)
        x=x*factor
        if tenor:
            v=x.copy()
            x=period_change(v,tenor)
            # End against the same day of month when the query month is partial.
            # The series and date must come from the same Phase 1 tape.
            if end in v:
                from paths import bars
                raw=bars(core,m.code)
                anchor=pd.Timestamp(r.at[end])-pd.DateOffset(months=tenor)
                old=raw.loc[:anchor]
                x.at[end]=100*(v.at[end]-old.iloc[-1])/abs(old.iloc[-1]) if (
                    len(old) and (anchor-old.index[-1]).days<=7 and old.iloc[-1]) else np.nan
        add(k,title,unit,x,r,basis)
    def extra(k):
        path=hist/'macro_extra'/(k+'.csv')
        f=pd.read_csv(path,dtype={'date':str},float_precision='round_trip')
        return numbered(f.set_index('date').close)
    ip=local(hist,'INDPRO')
    lag('ip','Industrial output YoY','%',period_change(ip,12),2,'Federal Reserve revised production, two-month lag',
        ip.last_valid_index())
    event('us_cli','US CLI change, 3m','pts','growth_us','OECD first edition, C01 clock')
    event('g7_cli','G7 CLI change, 3m','pts','growth_global','OECD first edition, month-end bound')
    event('vintage_ip','US production change, 3m','%','ip','OECD first edition, month-end bound')
    event('vintage_unemp','Jobless rate vs 12m low','pp','unemp_gap','OECD first edition, month-end bound')
    event('vintage_cpi','First-edition CPI YoY','%','cpi_yoy','OECD first edition, month-end bound')
    event('vintage_delta','First-edition CPI change, 6m','pp','cpi_yoy','Inside the same OECD edition','delta_6m')
    # Keep the BLS missing month. Early historical observations are a separate
    # reconstruction. Do not calculate a rate using levels across that boundary.
    official=extra('CPI')
    series=sh['Consumer Price Index'].copy()
    border=official.index.min()
    y0=period_change(series,12)
    y1=period_change(official,12)
    cpi=pd.concat([y0.loc[y0.index<border],y1]).reindex(ii)
    change=cpi-cpi.shift(6)
    change.loc[border:border+17]=np.nan
    cpi_lag=cpi.shift()
    delta_lag=change.shift()
    cpi_ref=pd.Series([stamp(i-1) for i in ii],index=ii)
    c01=pd.read_csv(core/'macro/inflation.csv')
    # The extended C01 file can contain OECD first editions. Those changes
    # cannot be paired with the BLS index. Keep OECD inputs in RELEASE only.
    c01=c01.loc[c01.source.str.startswith('BLS NSA CPI-U',na=False)].copy()
    if c01.empty:
        raise ValueError('No dated BLS CPI-U ledger')
    last_dated=int(c01.reference.map(serial).max())
    # After the last dated release admit the BLS comparison only after a
    # full intervening month. The proxy governs eligibility and is never
    # reported as an observed publication time. Preserve internal holes.
    tail=range(last_dated+1,min(int(official.index.max()),end-2)+1)
    events=c01
    if tail:
        proxy=pd.DataFrame(dict(
            reference=[stamp(j) for j in tail],
            value=change.reindex(tail).to_numpy(),
            available_utc=[(pd.Timestamp(stamp(j+1),tz='UTC')+pd.Timedelta(days=1)).isoformat()
                           for j in tail]))
        events=pd.concat([c01,proxy],ignore_index=True)
    cm,cr,ca=release_map(events,dates,age_limit=3)
    # C01 records changes of headline inflation. In a corrected stretch of
    # the index, unwind the difference using the original six-month base.
    # The corrected observation immediately supersedes the archived print.
    vintage={}
    first_at={}
    for r in c01.loc[c01.status.eq('BLS_archive_first_print')].itertuples():
        j=serial(r.reference)
        vintage[j]=r.value+vintage.get(j-6,cpi.get(j-6,np.nan))
        first_at[pd.Timestamp(r.available_utc)]=vintage[j]
    first=ca.first_valid_index()
    for i in ii[ii>=first]:
        if pd.isna(cr.at[i]):
            cpi_lag.at[i]=delta_lag.at[i]=np.nan
            continue
        if serial(cr.at[i])>=border:
            j=serial(cr.at[i])
            cpi_lag.at[i]=first_at.get(ca.at[i],cpi.get(j,np.nan))
            delta_lag.at[i]=cm.at[i] if pd.notna(cpi_lag.at[i]) else np.nan
            cpi_ref.at[i]=stamp(j)
    cpi_basis='BLS NSA via FRED, earlier Shiller reconstruction. C01 release or one-month lag'
    change_basis='C01 NSA release ledger where available, otherwise one-month lag'
    if tail:
        ca=ca.where(cr.dropna().map(serial).reindex(ii)<=last_dated)
        timing=(f'One-month lag before the dated BLS ledger. Dated references through '
                f'{stamp(last_dated)[:7]}. Later BLS observations use one full intervening '
                'month as a timing proxy. No release time is asserted for those rows.')
        cpi_basis='BLS CPI-U NSA via FRED, earlier Shiller reconstruction. '+timing
        change_basis='Six-month change in the same CPI inflation series. '+timing
    add('cpi','CPI-U NSA YoY','%',cpi_lag,cpi_ref,cpi_basis,ca)
    add('delta_cpi','Change in CPI YoY, 6m','pp',delta_lag,cpi_ref,change_basis,ca)
    lag('jobless','Unemployment','%',local(hist,'UNRATE')/100,1,'BLS revised rate, one-month lag')
    fed=pd.read_csv(core/'policy.csv').query("bank=='Fed'").copy()
    fed['available_utc']=fed.date+'T00:00:00Z'
    eff,r,_=release_map(fed,dates,'rate',ref='date',age_limit=10000)
    add('fed','Fed target upper bound','%',eff,r,'Last effective target. Reference is last change')
    d=eff-eff.shift(6)
    ref_day=cutoff.tz_localize(None)-pd.DateOffset(months=6)
    d.iat[-1]=eff.iat[-1]-fed.loc[fed.date<=str(ref_day.date()),'rate'].iloc[-1]
    add('delta_fed','Fed change, 6m','pp',d,r,'Rate in force vs six months before')
    event('effr','Effective funds','%','funds','H.15 published monthly mean with one intervening month')
    # A late release can repeat the same reference in two adjacent states.
    # Compare the actual reference with the one six months earlier.
    known={}
    prior=pd.Series(np.nan,index=ii)
    for i,ref in refs.effr.dropna().items():
        j=serial(ref)
        known[j]=X.at[i,'effr']
        prior.at[i]=known.get(j-6,np.nan)
    add('delta_effr','Funds rate change, 6m','pp',X.effr-prior,refs.effr,'Six calendar months between lagged means')
    market_tips=tips(work,cutoff)
    daily('tips','US 10Y TIPS yield','%',market_tips,'H.15 last daily observation')
    daily('slope','US 10Y less 2Y','bp',mk['US2Y10Y'],'Same-date Treasury par yields')
    # Quoted bp should tie across numerically equivalent rate subtractions.
    X['slope']=X['slope'].round(9)
    event('front','US 10Y less 3M','pp','curve','H.15 published monthly averages, lagged')
    lag('long','Nominal long yield','%',sh['Long Interest Rate'],1,'Shiller, changes of instrument, one-month lag')
    add('real','Long yield less CPI','pp',X.long-X.cpi,refs.long,'Backward real-rate proxy, independently dated long rate less trailing inflation')
    daily('paper','AA financial CP less bill','bp',mk['CP_BILL'],'H.15 last shared daily 90d vs 3m observation')
    for key,source,label in [('gz','GZ_SPREAD','GZ corporate spread'),('ebp','EBP','Excess bond premium')]:
        lag(key,label,'bp',extra(source),1,'Federal Reserve monthly estimates, one-month lag, revised history')
    risk=extra('CP_GOV').reindex(ii)
    ranks=trailing_rank(risk)
    # Do not let the query reach over an internal blank or over a missing
    # rolling window by taking the last reported percentile in a stale regime.
    lag('cp_rank','Paper premium vs prior 5y','pctile',ranks,1,
        'CP less short government rate, past 60 months (at least 59 observed), current required',
        risk.last_valid_index())
    f=pd.read_csv(hist/'fiscal_vintages.csv')
    x,r,a=release_map(f,dates,'close','proxy_available_utc','reference_end',age_limit=4)
    add('fiscal','Federal deficit / GDP','%',x,r,'Revised trailing 12 months with Treasury release proxies, trailing 4q nominal GDP',a)
    lag('cape','CAPE','x',local(hist,'SHILLER_CAPE_M'),1,'Shiller, one-month lag. Current denominator can have fewer than 120 earnings')
    lag('eps','Earnings YoY','%',local(hist,'SHILLER_EYOY_M'),3,'Shiller nominal earnings, interpolated historically, three-month lag')
    lag('ey','Earnings yield','%',100*sh.Earnings/sh.SP500,3,'Shiller matched-month earnings / price, both lagged three months')
    daily('usd','DXY change, 6m','%',mk['DXY'],'Six calendar months to the close',6)
    daily('oil','WTI change, 6m','%',mk['WTI'],'Roll-adjusted continuous WTI over six months',6)
    # Allow invalid inputs to reduce the panel, never to change its dimensions.
    X=X.replace([np.inf,-np.inf],np.nan)
    assert np.isfinite(X.to_numpy()).any()
    return X,refs,releases,meta,dates


def search(X,refs,releases,meta,dates,context,reference_end=None):
    """One distance per complete row per fixed panel. More history means fewer fields."""
    target=X.index[-1]
    # Preserve one common eligible set for the two broad US equity series.
    # Never assume a new reference month exists just because the year rolled.
    last=target-1 if reference_end is None else min(target-1,reference_end)
    limit=last-PRE-POST
    chronology=pd.read_csv(Path(__file__).with_name('backdrop_calendar.csv'))
    cycle=chronology.loc[chronology.series.eq('USREC')].set_index('date').phase.sort_index()
    ledgers=[]
    chosen=[]
    detail=[]
    designs=[]
    feature_rows=[]
    for name,(label,blocks) in DESIGNS.items():
        columns=[k for cols in blocks.values() for k in cols]
        assert len(columns)==len(set(columns))
        a=X[columns]
        history=a.iloc[:-1]
        valid=history.notna().all(axis=1)
        era=pd.Series(True,index=history.index)
        if name=='EARLY':
            era=history.index<X.ip.first_valid_index()
        if name=='PRE_FEDFUNDS':
            era=history.index<X.effr.first_valid_index()
        complete=history.loc[valid & (history.index<limit)]
        pool=complete.loc[complete.index.isin(history.index[era])]
        missing_now=' '.join(a.columns[a.iloc[-1].isna()])
        width=(complete.quantile(.75)-complete.quantile(.25))/1.349
        fallback=complete.std(ddof=0)
        spread=width.where(width>1e-12,fallback)
        weight={k:1/(len(cols)*len(blocks)) for cols in blocks.values() for k in cols}
        group={k:g for g,cols in blocks.items() for k in cols}
        if (spread<=0).any() or spread.isna().any():
            if len(pool)>0:
                raise ValueError(f'No usable scale in {name}')
            missing_now=missing_now or 'No complete reference history'
        z=(history-a.iloc[-1])/spread
        if name=='RANK':
            # Midrank ECDFs in the identical FULL pool, including ties.
            for k in columns:
                sample=np.sort(pool[k].to_numpy())
                def mid(v):
                    return (np.searchsorted(sample,v,'left')+np.searchsorted(sample,v,'right'))/(2*len(sample))
                z[k]=pd.Series(mid(history[k])-mid(a[k].iloc[-1]),index=history.index).where(
                    history[k].notna() & pd.notna(a[k].iloc[-1]))
            spread[:]=np.nan
        contribution=z.pow(2)*pd.Series(weight)
        d=np.sqrt(contribution.sum(axis=1,skipna=False))
        ledger=pd.DataFrame(dict(panel=name,month=[stamp(i)[:7] for i in history.index],
              distance=d,complete=valid,in_era=era,prior_to_chart=(history.index<limit),
              missing=[' '.join(history.columns[q]) for q in history.isna().to_numpy()]),index=history.index)
        ledger['selected_rank']=pd.Series(pd.NA,index=history.index,dtype='Int64')
        out=[]
        for k in columns:
            value=a[k].iloc[-1]
            h=pool[k]
            pct=(100*((h<value).mean()+.5*(h==value).mean()) if pd.notna(value) else np.nan)
            feature_rows.append(dict(panel=name,feature=k,block=group[k],field=meta[k][0],
                unit=meta[k][1],observation=value,reference=refs[k].iloc[-1],available_utc=releases[k].iloc[-1],
                median=h.median(),percentile=pct,width=spread[k],weight=weight[k],method=meta[k][2]))
        if not missing_now:
            for j in d.reindex(pool.index).sort_values(kind='stable').index:
                if any(abs(j-y)<SPACING for y in out):
                    continue
                out.append(j)
                rank=len(out)
                ledger.at[j,'selected_rank']=rank
                c=contribution.loc[j].sort_values(ascending=False,kind='stable')
                tag=context.describe(stamp(j))
                if tag['recession']=='Unclassified' and cycle.index[0]<=stamp(j)<str(min(context.lookup).date()):
                    phase=cycle.loc[:stamp(j)].iloc[-1]
                    tag=dict(tag,fed='Before Fed proxy coverage',ecb='Pre-ECB',recession=phase,
                        backdrop='Before Fed proxy coverage | pre-ECB | US '+phase.lower())
                chosen.append(dict(panel=name,rank=rank,month=stamp(j)[:7],month_end=stamp(j),distance=d.at[j],
                                  worst=c.index[0],second=c.index[1],best=c.index[-1],
                                  **tag))
                for k in columns:
                    detail.append(dict(panel=name,rank=rank,month=stamp(j)[:7],feature=k,field=meta[k][0],
                        unit=meta[k][1],block=group[k],query=a[k].iloc[-1],historical=history.at[j,k],
                        historical_reference=refs.at[j,k],historical_availability_utc=releases.at[j,k],
                        difference=history.at[j,k]-a[k].iloc[-1],scaled_difference=z.at[j,k],
                        weight=weight[k],squared_contribution=contribution.at[j,k],
                        share_pct=100*contribution.at[j,k]/d.at[j]**2 if d.at[j]>0 else np.nan))
                if rank==COUNT:
                    break
        designs.append(dict(panel=name,label=label,fields=len(columns),blocks=len(blocks),
            first_complete=stamp(pool.index[0])[:7] if len(pool) else '',
            last_eligible=stamp(pool.index[-1])[:7] if len(pool) else '',calendar_months=len(history),
            comparable=len(pool),missing_months=int((~valid).sum()),overlap=int((valid&(history.index>=limit)).sum()),
            other_era=len(complete)-len(pool),selected=len(out),missing_today=missing_now,features=' '.join(columns)))
        ledgers.append(ledger)
    return tuple(pd.DataFrame(x) for x in (chosen,detail,designs,feature_rows))+(
        pd.concat(ledgers,ignore_index=True),)


def compute(work,out,cutoff,mk):
    out.mkdir(exist_ok=True,parents=True)
    ctx=Context(work/'core')
    X,refs,releases,meta,dates=assemble(work,cutoff,mk)
    reference_end=min(mk[k].last for k in ('SHILLER','SPX') if k in mk)
    picked,details,designs,current,all_months=search(X,refs,releases,meta,dates,ctx,reference_end)
    for f,data in [('months',picked),('differences',details),('panels',designs),('state_now',current)]:
        table(data,out/(f+'.csv'),'%.12g')
    (out/'search.csv.gz').write_bytes(gzip.compress(
        all_months.to_csv(index=False,lineterminator='\n',float_format='%.12g').encode(),mtime=0))
    table(pd.read_csv(work/'core/coverage_macro.csv'),out/'release_coverage.csv')
    table(pd.read_csv(work/'core/sources_macro.csv'),out/'release_sources.csv')
    return picked,details,designs,current,X,dates
