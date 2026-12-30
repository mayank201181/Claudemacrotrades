"""Descriptive checks. No changes to the calls, cutoffs or hypotheses."""
from __future__ import annotations

import numpy as np
import pandas as pd

from design import C, T, ZONE, save


def full_drift(y, group, stats, table):
    """Cover old inputs without extending any *post*-release horizon."""
    f=pd.read_csv(table('full_drift'))
    for field in ['last_input_utc','start','end']:
        f[field]=pd.to_datetime(f[field],utc=True,format='mixed')
    fields=['release','period','asset','source','last_input_utc']
    assert not f.duplicated(fields).any()
    assert (f.start<f.end).all()
    assert (f.start[f.kind=='bar']==f.last_input_utc[f.kind=='bar']).all()
    assert (f.start[f.kind=='daily']>=f.last_input_utc[f.kind=='daily']).all()
    f=f.rename(columns=dict(start='from_utc',end='until_utc',change='full_drift'))
    active=y[(y.lean!=0)&y.last_input_utc.notna()]
    data=active.merge(f,on=fields,how='left',validate='many_to_one')
    assert (data.until_utc.isna() | (data.until_utc==data.start)).all()
    data['directional']=data.full_drift*data.lean*data.polarity
    data['hours']=(data.until_utc-data.from_utc).dt.total_seconds()/3600
    rows=[]
    for key,g in data.groupby(group+['model']):
        row=dict(zip(group+['model'],key))
        row.update(calls_n=len(g),primary_n=g.pre.notna().sum(),daily_n=g.kind.eq('daily').sum(),
                   exact_n=g.kind.eq('bar').sum(),prior_bar_n=g.kind.eq('prior bar').sum())
        row.update(stats(g.directional,'drift'))
        usable=g.dropna(subset=['directional'])
        row['median_hours']=usable.hours.median() if len(usable) else np.nan
        for name,subset in [('aligned',usable.directional>0),('other',usable.directional<=0)]:
            z=usable.loc[subset]
            row.update(stats(z.oriented,name))
            for side,keep in [('right',z.outcome>0),('wrong',z.outcome<0)]:
                row.update(stats(z.oriented[keep],name+'_'+side))
        assert row['drift_n']==row['daily_n']+row['exact_n']+row['prior_bar_n']
        assert row['drift_n']==row['aligned_n']+row['other_n']
        rows.append(row)
    save(pd.DataFrame(rows),table('full_pre'))


def periods(d,group,table):
    """Use the independently refitted engine runs for the period comparisons."""
    marks=['release','period','time_utc']
    forecasts=pd.read_csv(T/'panel.csv')
    f=forecasts[forecasts.benchmark.eq('consensus')&forecasts.surprise.notna()&
                forecasts.year.ge(2010)].copy()
    assert not f.loc[f.run.eq('ex2020_21'),'year'].isin([2020,2021]).any()
    f.time_utc=pd.to_datetime(f.time_utc,utc=True,format='mixed')
    assert not f.duplicated(marks+['run','model']).any()
    data=d[marks+group[1:]+['change','ordinary','polarity','sign']].merge(
        f[marks+['run','model','year','lean']],on=marks,how='inner')
    data['era']=np.where(data.year<=2018,'2010-18','2019-26')
    data['event_abs']=data.change.abs()
    data['control_abs']=data.ordinary.abs()
    signed=(data.change*data.polarity*data.lean).where(data.lean.ne(0))
    side=data.sign*data.lean
    data['right']=signed.where(side>0)
    data['wrong']=signed.where(side<0)
    data['exact']=signed.where(side==0)
    agg=dict(releases=('change','size'),typical_abs=('event_abs','median'),
             controls=('ordinary','count'),control_abs=('control_abs','median'),
             right=('right','count'),right_med=('right','median'),wrong=('wrong','count'),
             wrong_med=('wrong','median'),exact=('exact','count'),exact_med=('exact','median'))
    fields=group+['model','run']
    half=data.groupby(fields+['era']).agg(**agg).reset_index()
    full=data.groupby(fields).agg(**agg).reset_index().assign(era='full')
    out=pd.concat([half,full],ignore_index=True).sort_values(fields+['era'])
    save(out,table('periods'))


def sides(y,group,table):
    """Pooled signed responses can conceal asymmetric tails by lean side."""
    keys=group+['model','lean']
    calls=y[y.lean!=0].copy()
    calls['right']=calls.oriented.where(calls.outcome>0)
    calls['wrong']=calls.oriented.where(calls.outcome<0)
    calls['tie']=calls.oriented.where(calls.outcome==0)
    calls['control']=calls.ordinary*calls.lean*calls.polarity
    measures=['right','wrong','tie','pre_signed','hour_signed','control']
    z=calls.groupby(keys)[measures].agg(['count','median','mean'])
    z.columns=[f'{k}_{v}' for k,v in z.columns]
    save(z.reset_index(),table('sides'))


def holiday(d, group, stats, table):
    """Local 24 December through 2 January as in the lean engine."""
    z=d[d.surprise.notna()].copy()
    mmdd=z.groupby('release').time_utc.transform(
        lambda times:times.dt.tz_convert(ZONE[times.name]).dt.strftime('%m-%d'))
    z['hol']=(mmdd>='12-24')|(mmdd<='01-02')
    rows=[]
    for key,g in z.groupby(group):
        row=dict(zip(group,key))
        for name,flag in [('window',g.hol),('rest',~g.hol)]:
            row.update(stats(g.change[flag],name))
            row.update(stats(g.ordinary[flag],name+'_control'))
        rows.append(row)
    save(pd.DataFrame(rows),table('holiday'))


def missing(e,d,table):
    """Denominators include abstentions, unverified clocks and uncovered eras."""
    m=pd.read_csv(table('coverage'))
    candidates=set()
    for source in m.itertuples():
        if source.minutes:
            horizons=([str(h)+'m' for h in [30,60] if h%source.minutes==0]
                      +(['close'] if pd.notna(source.day_clock) else []))
        else:
            horizons=[source.tag]
        for k in source.release.split():
            for horizon in horizons:
                candidates.add((k,source.asset,horizon))
    for k in ['th','id']:
        candidates.add((k,k.upper()+'2Y','daily'))
    rows=[]
    counts=d[d.surprise.notna()].groupby(['release','asset','horizon']).agg(
        kept=('change','size'),matched=('ordinary','count')).to_dict('index')
    for release,asset,horizon in sorted(candidates):
        z=e[(e.release==release)&e.consensus.notna()]
        valid=len(z) if horizon not in ('30m','60m','close') else z.market_ok.eq(1).sum()
        fields=(release,asset,horizon)
        row=counts.get(fields,dict(kept=0,matched=0))
        assert row['kept']<=valid
        rows.append(dict(release=release,asset=asset,horizon=horizon,polled=len(z),
                         missing_clock=len(z)-valid,missing_price=valid-row['kept'],**row))
    save(pd.DataFrame(rows),table('missing'))


def companion_dates(e,path):
    """List other high-impact FF releases from the same minute through +59m.

    FF supplies a partial news screen only. Joint euro CPI and Canadian
    employment components belong to the target packet. NFP stays visible.
    """
    columns=['stamp','ccy','impact','name','actual','consensus','previous']
    raw=pd.read_csv(C/'ff.csv',header=None,names=columns,keep_default_na=False)
    raw['stamp']=pd.to_datetime(raw.stamp,utc=True)
    last=raw.stamp.max()
    high=raw[raw.impact.eq('High Impact Expected')].sort_values('stamp')
    times=pd.DatetimeIndex(high.stamp)
    skip={
        'ea':['EUR CPI Flash Estimate y/y','EUR Core CPI Flash Estimate y/y'],
        'ec':['EUR CPI Flash Estimate y/y','EUR Core CPI Flash Estimate y/y'],
        'fr':['EUR French Prelim CPI m/m'],'de':['EUR German Prelim CPI m/m'],
        'ch':['CHF CPI m/m'],'jp':['JPY Average Cash Earnings y/y'],
        'au':['AUD CPI y/y','AUD Monthly CPI Indicator y/y'],
        'cn':['CNY RatingDog Manufacturing PMI','CNY Caixin Manufacturing PMI'],
        'es':['EUR Spanish Flash CPI y/y'],
        'ca':['CAD Employment Change','CAD Unemployment Rate'],
    }
    rows=[]
    for r in e[e.market_ok==1].itertuples():
        t=r.time_utc
        if t+pd.Timedelta(hours=1)>last:
            continue
        g=high.iloc[times.searchsorted(t):times.searchsorted(t+pd.Timedelta(hours=1))]
        for item in g.itertuples():
            label=item.ccy+' '+item.name
            if t==item.stamp and label in skip.get(r.release,[]):
                continue
            delta=(item.stamp-t).total_seconds()/60
            rows.append(dict(release=r.release,period=r.period,time_utc=t,minutes=delta,news=label))
    save(pd.DataFrame(rows),path)


def companions(d,group,stats,table):
    news=pd.read_csv(table('news'))
    n=news.groupby(['release','period']).minutes.min().rename('first_companion')
    x=d[d.surprise.notna()&d.horizon.isin(['30m','60m'])].copy()
    x=x.merge(n,on=['release','period'],how='left',validate='many_to_one')
    x['covered']=x.end<=pd.Timestamp('2026-12-04 15:00',tz='UTC')
    x['also']=(x.first_companion<x.horizon.str[:-1].astype(int))&x.covered
    rows=[]
    for key,g in x.groupby(group):
        row=dict(zip(group,key))
        z=g[g.covered]
        row.update(stats(z.change[z.also],'other_news'))
        row.update(stats(z.change[~z.also],'none_listed'))
        row.update(stats(z.ordinary[~z.also],'control'))
        row['outside_archive']=int((~g.covered).sum())
        rows.append(row)
    save(pd.DataFrame(rows),table('companions'))


def both_euro(d,group,stats,table):
    """One event per currency/asset/horizon even when both numbers print."""
    q=d[d.release.isin(['ea','ec'])&d.surprise.notna()].copy()
    h=q[q.release=='ea']
    core=q[q.release=='ec']
    focus=['period','time_utc','asset','horizon','source']
    b=h.merge(core[focus+['change','sign']],on=focus,suffixes=('','_core'),validate='one_to_one')
    assert np.allclose(b.change,b.change_core)
    b['packet']=np.select([
        (b.sign==0)&(b.sign_core==0),b.sign==0,b.sign_core==0,b.sign==b.sign_core],
        ['both exact','core only','headline only','same side'],default='opposite')
    b['direction']=b.sign.mask(b.sign==0,b.sign_core)
    fields=group[1:]+['packet']
    rows=[]
    for key,g in b.groupby(fields):
        row=dict(zip(fields,key))
        row.update(stats(g.change,'raw'))
        row.update(stats(g.ordinary,'control'))
        side=(g.direction*g.polarity).where(g.direction!=0)
        row.update(stats(g.change*side,'directional'))
        rows.append(row)
    save(pd.DataFrame(rows),table('euro_joint'))


def matched_bund(table,stats):
    x=pd.read_csv(table('state_dates'))
    v=x[x.asset=='FGBL']
    proxy=x[x.asset=='Bund CFD']
    cols=['batch_60','national_60','batch_to_pre']
    p=v.merge(proxy[['period']+cols],on='period',suffixes=('','_proxy'),validate='one_to_one')
    p=p.dropna(subset=cols+[c+'_proxy' for c in cols])
    rows=[]
    for label,side in [('state_gap',p.state_side),('call',p.lean),('actual',np.sign(p.surprise))]:
        q=p[side.isin([-1,1])]
        pol=-side.loc[q.index]
        row=dict(sign=label,n=len(q))
        for col in cols:
            row.update(stats(q[col]*pol,col))
            row.update(stats(q[col+'_proxy']*pol,col+'_proxy'))
            row[col+'_corr']=q[col].corr(q[col+'_proxy']) if len(q)>=3 else np.nan
            row[col+'_median_gap_abs']=(q[col]-q[col+'_proxy']).abs().median() if len(q) else np.nan
        rows.append(row)
    save(pd.DataFrame(rows),table('bund_overlap'))


def timing(table,stats):
    """First-state vs batch timing changes around 2024. Keep dates paired."""
    x=pd.read_csv(table('state_dates'))
    x['delivery']=np.where(x.first_utc==x.batch_utc,'together','staged')
    rows=[]
    for (asset,delivery),g in x.groupby(['asset','delivery']):
        for m in [30,60]:
            cols=[f'batch_{m}',f'national_{m}','batch_to_pre']
            q=g[g.state_side.isin([-1,1])].dropna(subset=cols)
            if q.empty:
                continue
            side=q.state_side*np.where(q.unit.eq('price bp'),-1,1)
            row=dict(asset=asset,delivery=delivery,minutes=m,first_period=q.period.min(),
                     last_period=q.period.max(),unit=q.unit.iat[0])
            for col in [f'first_{m}']+cols:
                name=col.split('_')[0] if col!='batch_to_pre' else 'to_pre'
                row.update(stats(q[col]*side,name))
            row['state_larger_n']=int((q[cols[0]].abs()>q[cols[1]].abs()).sum())
            rows.append(row)
    save(pd.DataFrame(rows),table('state_timing'))


def schatz(d,table):
    """One dated entry per trigger. Keep the note and future in different units."""
    a=d[(d.release=='ea')&d.unanimous3.isin([-1,1])]
    idx=['period','time_utc']
    raw=a[idx+['unanimous3','all_annual','surprise']].drop_duplicates().set_index(idx)
    c=d[d.release=='ec'][idx+['surprise']].drop_duplicates().set_index(idx)
    raw['core_surprise']=c.surprise
    for asset,horizon,name in [('DE2Y','DE midday','schatz_yield_bp'),
                               ('DE2Y','DE curve','curve_yield_bp'),
                               ('DE2Y','daily','indicative_yield_bp'),
                               ('FGBS','30m','fgbs_30m_price_bp'),
                               ('FGBS','60m','fgbs_60m_price_bp'),
                               ('FGBS','close','fgbs_close_price_bp'),
                               ('FGBL','60m','fgbl_60m_price_bp'),
                               ('Bund CFD','60m','bund_cfd_60m_price_bp'),
                               ('EUR','60m','eur_60m_fx_bp'),
                               ('EUR peers','60m','eur_peers_60m_fx_bp')]:
        z=a[a.asset.eq(asset)&a.horizon.eq(horizon)].set_index(idx)
        raw[name]=z.change
        if name=='schatz_yield_bp':
            raw['prior_noon_utc']=z.start
            raw['noon_utc']=z.end
            raw['control_yield_bp']=z.ordinary
        if name=='fgbs_60m_price_bp':
            raw['fgbs_pre60_price_bp']=z.pre60
            raw['fgbs_control_price_bp']=z.ordinary
    save(raw.sort_index().reset_index(),table('schatz_dates'))


def extra(e,d,y,group,stats,table):
    full_drift(y,group,stats,table)
    sides(y,group,table)
    periods(d,group,table)
    holiday(d,group,stats,table)
    missing(e,d,table)
    companions(d,group,stats,table)
    both_euro(d,group,stats,table)
    matched_bund(table,stats)
    timing(table,stats)
    schatz(d,table)
