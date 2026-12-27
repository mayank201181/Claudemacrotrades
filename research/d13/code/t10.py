"""Federal Malaysian coalition and premiership events. All quote moves in MYR per base."""
from __future__ import annotations
import json
import io
import numpy as np
import pandas as pd

from common import ROOT, CUT, CACHE, get, audit, yahoo
from clocks import ecb, usd_cross, minutes, EXR, PINS
from states import conditions, nearest, panel
from daily import analyze, paths
from event_stats import save, summarize
from t10_events import news, latest

OUT=ROOT/'data'
WORK=ROOT/'.cache/t10'
WORK.mkdir(exist_ok=True,parents=True)
MGS=('https://raw.githubusercontent.com/ainnajwajasri-maker/mgs-yield-dashboard/'
     'eaf95055c3f872c4a201412abce48fc1e965d127/ASSIGNMENT%20II%20BSMS%202386.xlsx')
H=(0,1,2)
KEYS=['d0','d1','d2']


def local_rates():
    raw = get(MGS,'my_ASSIGNMENT II BSMS 2386.xlsx')
    q = pd.read_excel(io.BytesIO(raw),sheet_name='RAW DATA')
    # Calendar of days present in the full benchmark sheet, including no-trade rows.
    idx = pd.DatetimeIndex(q.date.unique()).sort_values()
    p = q[q.instrument.eq('mgs') & q.tenure.eq('10y')].set_index('date').sort_index()
    assert p.index.is_unique
    ok = p.volume.gt(0) & p.close.between(p.low,p.high) & p.low.gt(0)
    y = p.close.where(ok).reindex(idx).loc[:CUT]
    audit('MGS 10y',y,MGS,'Malaysia benchmark date','my_mgs',
          'Positive volume, close inside range. Stale, no December withdrawal response.')
    return y


def fx():
    table=ecb().loc[:CUT]
    myr,sgd=usd_cross('MYR'),usd_cross('SGD')
    w=['JPY','GBP','AUD','NZD','CAD','CHF','SEK','NOK']
    g10=table[w].div(table.USD,axis=0)
    g10['EUR']=1/table.USD
    broad=np.exp(np.log(g10).mean(axis=1,skipna=False))
    audit('USD vs G10 ex US',broad,EXR,'ECB reference date','my_usb','geometric mean, equal weights')
    # Take a completed dealer mark near the ECB reference clock, never that evening's NY close.
    t=table.index.tz_localize('Europe/Berlin')+pd.Timedelta(hours=14)
    archive=WORK/'cnh_1400.csv'
    if archive.exists():
        early=pd.read_csv(archive,parse_dates=['time'],index_col='time').close
    else:
        m=minutes('USDCNH','2011-01-01')
        early=m.close.reindex(t.tz_convert('UTC')).rename_axis('time')
        early.to_csv(archive)
    early.index=pd.to_datetime(early.index,utc=True)
    late=yahoo('CNH=X','1h')
    hr=late.close.copy()
    hr.index=hr.index+pd.Timedelta(hours=1)
    c = early.reindex(t).where(t < pd.Timestamp('2026-10-01',tz='Europe/Berlin'),hr.reindex(t))
    c.index=table.index
    c=c.where(c.index>='2011-01-01')
    cu='https://codeload.github.com/bunqii/OANDA_USDCNH_USDCNH/zip/'+PINS['USDCNH']+' then '+late.attrs['url']
    audit('USDCNH 14:00 CET/CEST',c.loc['2011':],cu,'14:00 Berlin on ECB dates','my_cnh','Yahoo 13:00–14:00 Berlin bars from Oct 2026')
    results={'USDMYR':myr,'SGDMYR':myr/sgd,'CNHMYR':(myr/c).loc['2011':],
             'MYR vs region':(myr/(sgd*c)**.5).loc['2011':],'MYR vs G10':myr/broad,
             'USDSGD':sgd,'USDCNH':c.loc['2011':],'USD G10':broad}
    for i,(key,v) in enumerate(results.items()):
        audit(key+' (MY study)',v,EXR+(' and '+cu if key in ('CNHMYR','MYR vs region','USDCNH') else ''),
              'ECB date, offshore CNH at 14:00 Berlin','my_fx_'+str(i),'rising MYR cross = weaker MYR')
    return results


def matching_marks(events, asset, alt=False):
    use=events.copy()
    when=use.kl_date if asset in ('KLCI','MGS 10y') else use.fx_date
    use['date']=when+pd.to_timedelta(use.alternative_shift_days if alt else 0,unit='D')
    return use[['id','date','group','report','core','kind']]


def daily_run(prices,events):
    out,sts,targets,near=[],[],[],[]
    for asset,x in prices.items():
        u='bp' if asset=='MGS 10y' else 'pct'
        for alt in [False,True]:
            z=matching_marks(events,asset,alt)
            if alt:
                z=z[z.core]
            ev,ss,_,target,_=analyze(x,z,asset,horizons=H,unit=u,start='2008-01-01')
            ev['timing']='shifted' if alt else 'primary'
            out.append(ev)
            # Include only government breaks, PM departures and losses of majority in pooled statistics.
            # Other entries are dated context with their own outcomes.
            sample=ev[ev.core].copy()
            base=paths(x,H,u).join(panel(x).shift()).loc['2008':]
            for k in KEYS:
                win='prior mark to '+dict(d0='D0',d1='D0 +1',d2='D0 +2')[k]+(' (bp)' if u=='bp' else ' (%)')
                labels=[('core',pd.Series(True,index=sample.index))]
                if not alt:
                    labels.extend(list(conditions(sample)))
                    labels.extend([('group '+g,sample.group.eq(g)) for g in sample.group.unique()])
                for split,cond in labels:
                    r=summarize(sample.loc[cond],base,k,win,split,asset)
                    # Matched and unfiltered bases. Matched states exclude unknowns.
                    matched=dict(conditions(base)).get(split)
                    b=base.loc[matched,k].dropna() if matched is not None else base[k].dropna()
                    r.update(timing=ev.timing.iloc[0],matched_n=len(b),matched_above=int((b>0).sum()),
                             matched_median=b.median() if len(b) else None)
                    sts.append(r)
                    if split=='core' and asset=='USDMYR':
                        # Split tiny positive prints from economically larger moves.
                        for cutoff in (.1,.25):
                            extra=summarize(sample,base,k,win,'core > '+str(cutoff)+'%',asset,threshold=cutoff)
                            extra.update(timing=ev.timing.iloc[0],matched_n=extra['base_n'],
                                         matched_above=extra['base_above'],matched_median=extra['base_median'])
                            sts.append(extra)
            if alt:
                continue
            state=panel(x)
            target['stale_days']=(pd.Timestamp('2026-12-24')-target.index[0]).days
            targets.append(target)
            for typ,as_of in [('latest available',target.index[0]),('before 21 Dec',pd.Timestamp('2026-12-18'))]:
                if as_of>target.index[0]:
                    continue
                pool=sample[sample.d2.notna()&sample.d2_date.le(as_of)]
                tgt=state.loc[:as_of].iloc[-1]
                v=nearest(pool,tgt).copy()
                v['setup']=typ
                v['as_of']=tgt.name
                v['rank']=np.arange(1,len(v)+1)
                near.append(v)
    qs=pd.concat(out)
    assert not qs[[k+'_turn' for k in KEYS]].notna().any().any()
    save(qs,OUT/'t10_paths.csv',True)
    save(pd.DataFrame(sts),OUT/'t10_splits.csv')
    save(pd.concat(targets),OUT/'t10_state.csv',True)
    save(pd.concat(near),OUT/'t10_nearest.csv',True)
    return qs


def decompose(observations,prices):
    """Coincident move identity plus a 63-prior-observation beta sensitivity. Never project through missing dates."""
    frame=pd.DataFrame(prices)[['USDMYR','USDSGD','USDCNH','USD G10']].rename(columns={'USD G10':'broad'})
    fx=np.log(frame).diff()
    beta=fx.USDMYR.rolling(63).cov(fx.broad)/fx.broad.rolling(63).var()
    base=observations.loc[(observations.timing=='primary')&observations.asset.eq('USDMYR')]
    records=[]
    for row in base.itertuples():
        for k in KEYS:
            when=getattr(row,k+'_date')
            if pd.isna(when) or pd.isna(getattr(row,k)):
                continue
            f=frame.loc[row.pre:when]
            assert len(f)==int(k[1])+2
            logs=(100*np.log(f.iloc[-1]/f.iloc[0])).where(f.notna().all())
            assert abs(logs.USDMYR-100*np.log1p(getattr(row,k)/100))<1e-8
            reg=(logs.USDSGD+logs.USDCNH)*.5
            b=beta.loc[row.pre]
            records.append(dict(id=row.id,report=row.report,core=row.core,metric=k,pre=row.pre,end=when,
                         window='log % from previous ECB date to marked date, CNH at 14:00 Berlin',
                         **logs,regional=reg,ex_SGD=logs.USDMYR-logs.USDSGD,ex_CNH=logs.USDMYR-logs.USDCNH,
                         ex_region=logs.USDMYR-reg,ex_broad=logs.USDMYR-logs.broad,beta63=b,
                         beta_USD=b*logs.broad,ex_beta=logs.USDMYR-b*logs.broad))
    a=pd.DataFrame(records)
    save(a,OUT/'t10_decomposition.csv')
    print(a[a.core&(a.metric=='d2')][['id','pre','end','USDMYR','broad','ex_broad','regional','ex_region','beta63','ex_beta']].round(3).to_string(index=False))


def local_hour():
    grid=pd.bdate_range('2026-12-18','2026-12-24')
    out=pd.DataFrame(index=grid)
    for ccy in ['MYR','SGD','CNH']:
        y=yahoo(ccy+'=X','1h')
        z=y.close.tz_convert('Asia/Kuala_Lumpur')
        z=z[(z.index.hour==16)&(z.index.minute==0)]
        z.index=z.index.tz_localize(None).normalize()
        out['USD'+ccy]=z.reindex(grid)
        audit('USD'+ccy+' 17:00 MYT',z.loc[:'2026-12-24'],y.attrs['url'],'16:00–17:00 Kuala Lumpur',
              'my_h_'+ccy,'hourly screen, local close cross-check')
    change=100*np.log(out/out.iloc[0]).where(out.notna().cummin())
    out['USDMYR_logpct']=change.USDMYR
    out['region_logpct']=(change.USDSGD+change.USDCNH)*.5
    out['MYR_residual_logpct']=change.USDMYR-out.region_logpct
    out['window']='18 Dec 17:00 Kuala Lumpur to date 17:00, hourly screens'
    save(out.rename_axis('date'),OUT/'t10_local_hour.csv',True)
    print(out.iloc[:,:6].round(4).to_string())


def main():
    events=news()
    save(events,OUT/'t10_events.csv')
    save(latest(),OUT/'t10_updates.csv')
    p=fx()
    p.update({'KLCI':yahoo('^KLSE').close,'MGS 10y':local_rates()})
    obs=daily_run(p,events)
    decompose(obs,p)
    local_hour()


if __name__=='__main__':
    main()
