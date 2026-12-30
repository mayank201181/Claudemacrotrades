"""Reference-period and exact-time joins for C21. No numerical fitting here."""
from __future__ import annotations
import json
import numpy as np
import pandas as pd
from design import ROOT,NY,LIVE,ASOF,RULES,REGIONS,cutoff26
from events import archives,main_events,period,prior_month,stamp,survey,saturday
from sources import T,D,CACHE,save
import alfred

NAN=np.nan
AS=pd.Timestamp(ASOF)
NEW=pd.Timestamp('2027-01-09T00:00Z')


def lookup(a):
    first=a[~a['query'].str.startswith('final')].set_index(['series','vintage','period']).value.to_dict()
    revised=a[a['query'].str.startswith('final')].set_index(['series','period']).value.to_dict()
    return first,revised


def us_survey(x,f,rev):
    tab=x[x.release.isin(['NFP','AHE','U3']) & x.actual.notna()]
    rows=[]
    for p,g in tab.groupby('period'):
        day=g.time_utc.iloc[0].strftime('%Y-%m-%d')
        prior=prior_month(p)
        a=g.set_index('release').actual.to_dict()
        for vintage in ['first','revised']:
            def get(code,n=0):
                key=prior_month(p,n)+'-01'
                return (f.get((code,day,key),NAN) if vintage=='first' else rev.get((code,key),NAN))
            rate=100*get('UNEMPLOY')/get('CLF16OV')
            wage=100*(get('CES0500000003')/get('CES0500000003',1)-1)
            # For the audit replace the prior printed tenth with the rounding
            # of that same revised level, so large revisions cannot mimic edges.
            printed=a['U3'] if vintage=='first' else np.round(rate,1)
            shown=a['AHE'] if vintage=='first' else np.round(wage,1)
            rows.append(dict(period=p,time_utc=g.time_utc.iloc[0],vintage=vintage,
                unemployed_k=get('UNEMPLOY'),labor_force_k=get('CLF16OV'),unrounded=rate,
                rate_print=printed,rate_residual=rate-printed,rate_upper=printed+.05-rate,
                rate_lower=rate-printed+.05,lfpr=get('CIVPART'),
                participation_swing=round(get('CIVPART')-get('CIVPART',1),6),
                hours=get('AWHAETP'),wage=get('CES0500000003'),prior_wage=get('CES0500000003',1),
                unrounded_ahe=wage,ahe_print=shown,ahe_residual=wage-shown,
                gov_change=get('USGOVT')-get('USGOVT',1),
                nfp_change=get('PAYEMS')-get('PAYEMS',1),archive_nfp=a['NFP']))
    df=pd.DataFrame(rows)
    save(df,'prior_vintages')
    return df


def weekly(ff,tv,inv,f,rev):
    ic=ff[ff.release.eq('IC') & ff.consensus.notna()].copy()
    extra=tv[(tv.release=='IC') & (tv.time_utc>ic.time_utc.max()) &
             (tv.time_utc<NEW) & (tv.actual.notna() | (tv.time_utc>AS))].copy()
    ic=pd.concat([ic,extra[ic.columns]],ignore_index=True)
    cc=pd.concat([inv[inv.release.eq('CC')],tv.loc[tv.release.eq('CC'),ic.columns]],ignore_index=True)
    cc=cc[cc.actual.notna() | (cc.time_utc>AS)]
    cc['date']=cc.time_utc.dt.strftime('%Y-%m-%d')
    cc['order']=np.select([cc.source=='Investing-OM',cc.source=='TV'],[0,2],1)
    # Tied providers are the same Investing survey. Prefer the longer series
    # and use TV only for dates absent from the earlier calendar.
    cc=cc.sort_values(['order','source']).drop_duplicates('date').set_index('date')
    cm=pd.read_csv(CACHE/'c20first.csv')
    fixes={pd.Timestamp(r.release_utc):r.first_k for r in cm[cm.series=='us_claims'].itertuples()}
    out=[]
    for r in ic.itertuples():
        d=r.time_utc.strftime('%Y-%m-%d')
        wk=saturday(r.time_utc)
        a=fixes.get(r.time_utc,r.actual)
        src=f'{r.source}:{r.row}'+(' + C20 wire' if r.time_utc in fixes else '')
        out.append(['initial',wk.date(),r.time_utc,a,r.consensus,src,r.actual,NAN,NAN])
        cw=(wk-pd.Timedelta(days=7)).date()
        alf=f.get(('CCSA',d,str(cw)),NAN)/1000
        alt=rev.get(('CCSA',str(cw)),NAN)/1000
        actual,poll,name,arch,t=alf,NAN,'ALFRED CCSA',NAN,r.time_utc
        if d in cc.index:
            c=cc.loc[d]
            # A different time can only push the availability later.
            if abs((c.time_utc-r.time_utc).total_seconds())<=300:
                t=max(c.time_utc,r.time_utc)
                poll=c.consensus
                arch=c.actual
                if pd.isna(alf):
                    actual=arch
                name=('ALFRED + ' if pd.notna(alf) else '')+f'{c.source}:{c.row}'
        if pd.notna(actual) or t>AS:
            out.append(['continuing',cw,t,actual,poll,name,arch,alf,alt])
    df=pd.DataFrame(out,columns=['type','week','time_utc','actual','consensus','source','calendar','alfred','revised'])
    df['week']=pd.to_datetime(df.week)
    df['survey_week']=df.week.dt.day.between(12,18)
    df['news']=(df.actual-df.consensus).round(8)
    assert not df.duplicated(['type','week']).any()
    save(df,'weekly_claims')
    return df


def employment_parts(ff,tv,inv):
    # Use the FF headline clock to date a tagged component, never an archived
    # 17:00 SGT month-start placeholder. Omit conflicting months.
    parts=[]
    for code in ['ism_m','ism_s']:
        lead=ff[ff.release=='headline_'+code[-1]].copy()
        lead['period']=[period('headline',t) for t in lead.time_utc]
        dates=lead.set_index('period').time_utc.to_dict()
        alternatives=pd.concat([inv[inv.release==code],tv[tv.release==code]],ignore_index=True)
        alternatives=alternatives[alternatives.actual.notna()].copy()
        alternatives['order']=np.select([alternatives.source=='Investing-OM',alternatives.source=='TV'],[0,2],1)
        for r in alternatives.sort_values(['order','time_utc']).itertuples():
            t=r.time_utc
            p=period(code,t)
            if p not in dates:
                continue
            anchor=dates[p]
            place=(t.day==1 and t.hour==9 and t.minute==0)
            if not place and abs((anchor-t).total_seconds())>3600:
                continue
            # Timestamp bound for a placeholder is that month's independently
            # recorded ISM release, never earlier than the ordinary 10 am clock.
            regular=anchor.tz_convert(NY).replace(hour=10,minute=0).tz_convert('UTC')
            parts.append(dict(series=code,period=p,time_utc=max(t,anchor,regular),
                 actual=r.actual,consensus=r.consensus,source=f'{r.source}:{r.row} + FF headline',
                 header_time=anchor,archive_time=t,clock='headline' if place else 'exact'))
    # Recover the ISM publisher's original values from the contemporary
    # release headlines. These override backfilled month-start placeholders.
    # The wire archive mixes wall time and UTC, hence the FF headline clock.
    ss=ff[ff.release=='headline_s'].set_index(ff[ff.release=='headline_s'].time_utc.dt.strftime('%Y%m%d'))
    wire=[]
    for r in pd.read_csv(D/'wire_employment.csv',dtype={'day':str}).itertuples():
        t=ss.loc[r.day].time_utc
        time=max(t,t.tz_convert(NY).replace(hour=10,minute=0).tz_convert('UTC'))
        wire.append(dict(series='ism_s',period=period('ism_s',t),time_utc=time,actual=r.employment,
                         consensus=NAN,source='ISM via Reuters '+r.day+' + FF clock',header_time=t,
                         archive_time=t,clock='headline'))
    old=pd.DataFrame(parts).drop_duplicates(['series','period'])
    compare=old.merge(pd.DataFrame(wire),on=['series','period'],suffixes=('_calendar','_wire'))
    save(compare,'ism_wire_checks')
    save(old[old.archive_time.dt.hour.eq(9)],'ism_placeholders')
    z=pd.concat([pd.DataFrame(wire),old[old.archive_time.dt.hour.ne(9)]])
    z=z.drop_duplicates(['series','period']).sort_values(['series','period'])
    save(z,'ism_employment')
    return z


def dated_features(x,ff,tv,inv,a):
    f,rev=lookup(a)
    b=us_survey(x,f,rev)
    claims=weekly(ff,tv,inv,f,rev)
    parts=employment_parts(ff,tv,inv)
    reg=pd.read_csv(CACHE/'reg.csv')
    reg=reg[reg.key.str.endswith('.employment') & reg.actual.notna()].copy()
    reg['utc']=stamp(reg.utc)
    reg['series']=reg.target+'_'+reg.key.str.split('.').str[0]
    reg=reg[reg.series.isin(REGIONS)&reg.utc.notna()]
    cuts=ff[ff.release=='cuts'].copy()
    cuts['period']=[period('cuts',t) for t in cuts.time_utc]
    cuts=cuts[~cuts.period.duplicated(keep=False)]
    # C20 recovers the wire prints when TV has already replaced the prior week.
    w=ff[ff.release=='weekly'][['time_utc','actual','source']].copy()
    cm=pd.read_csv(CACHE/'c20first.csv')
    add=cm[cm.series=='adp_week']
    w=pd.concat([w,pd.DataFrame(dict(time_utc=stamp(add.release_utc),actual=add.first_k,source='C20 wire'))])
    save(w,'weekly_adp')
    aux=pd.read_csv(D/'qualitative_inputs.csv') if (D/'qualitative_inputs.csv').exists() else pd.DataFrame(
        columns=['series','period','time_utc','actual','source'])
    events={(r.release,r.period):r for r in x.itertuples()}
    bmap={(r.period,r.vintage):r for r in b.itertuples()}
    claim_map={(r.type,r.week):r for r in claims.itertuples()}
    claim_news=claims[claims.news.notna()].sort_values('time_utc')
    regmap={p:list(g.itertuples()) for p,g in reg.groupby('month')}
    ismmap={p:list(g.itertuples()) for p,g in parts.groupby('period')}
    cutmap={r.period:r for r in cuts.itertuples()}
    cols=['target','period','series','time_utc','actual','consensus','source','reference','clock','vintage']
    output=[]
    excluded=[]
    for z in x.itertuples():
        p=z.period
        q=prior_month(p)
        sw=survey(p)
        code=z.release
        live=p==LIVE[code]
        def emit(name,t,value,src,ref,clock='exact',vintage='first'):
            if pd.isna(value):
                return
            t=pd.Timestamp(t)
            if t>=z.time_utc or t>AS:
                excluded.append([code,p,name,t,z.time_utc,'same or later' if t>=z.time_utc else 'not yet public'])
                return
            output.append([code,p,name,t,value,NAN,src,str(ref),clock,vintage])
        def news(series,k,ref):
            hit=events.get((k,ref))
            if hit is not None:
                emit(series,hit.time_utc,hit.surprise,hit.source+':'+str(hit.row),ref)
        if code in ('NFP','ADP','JOLTS','U3'):
            for form in ('initial','continuing'):
                rec=claim_map.get((form,sw))
                if rec is not None:
                    if code!='U3':
                        emit(form+'_news',rec.time_utc,-rec.news,rec.source,sw.date())
                    if code=='U3' and form=='continuing':
                        emit('insured_news',rec.time_utc,rec.news,rec.source,sw.date())
                        old=claim_map.get((form,survey(q)))
                        if old is not None:
                            emit('insured_change',rec.time_utc,rec.actual-old.actual,rec.source+' minus '+old.source,sw.date())
                            emit('insured_change_revised',rec.time_utc,rec.revised-old.revised,'ALFRED final CCSA',
                                 sw.date(),vintage='revised')
            if code!='JOLTS':
                limit=pd.Period(p,'M').end_time+pd.Timedelta(days=21)
                batch=claim_news[(claim_news.week>sw)&(claim_news.week<=limit)&
                         (claim_news.time_utc<z.time_utc)]
                for c in batch.itertuples():
                    if code=='U3':
                        if c.type=='continuing':
                            emit('late_insured_news',c.time_utc,c.news,c.source,c.week.date())
                    else:
                        emit('late_'+c.type+'_news',c.time_utc,-c.news,c.source,c.week.date())
        if code in ('NFP','ADP','JOLTS'):
            if code in ('NFP','JOLTS'):
                news('adp_news','ADP',p)
            if code=='NFP':
                news('jolts_news','JOLTS',q)
            if code=='JOLTS':
                news('payroll_news','NFP',p)
            for r in ismmap.get(p,[]):
                emit(r.series,r.time_utc,r.actual,r.source,p,r.clock)
            for r in regmap.get(p,[]):
                suffix='' if r.vintage=='first' else '_revised'
                emit(r.series+suffix,r.utc,r.actual,r.source,p,r.clock,r.vintage)
            c=cutmap.get(p)
            if c:
                emit('cuts',c.time_utc,-c.actual,'FF:'+str(c.row),p)
            if code!='JOLTS':
                limit=min(AS,z.time_utc)
                for r in w[(w.time_utc<z.time_utc)&(w.time_utc>=limit-pd.Timedelta(days=35))].itertuples():
                    if code=='NFP':
                        emit('weekly_adp',r.time_utc,r.actual,r.source,r.time_utc.date())
                    if code=='ADP':
                        emit('weekly_month',r.time_utc,r.actual*4,r.source,r.time_utc.date())
        if code=='AHE':
            # Calendar quantities are known before the first day of the month.
            t=pd.Timestamp(p+'-01',tz='UTC')-pd.Timedelta(days=1)
            emit('short_interval',t,-5*(sw-survey(q)).days/7,'Sun to Sat week of 12th',p,'calendar')
            emit('fifteenth',t,int(sw.day>=15),'15th in reference week',p,'calendar')
            old=events.get(('AHE',q))
            if old is not None:
                emit('prior_wage_miss',old.time_utc,-old.surprise,old.source+':'+str(old.row),q)
            d=p+'-24'
            time=pd.Timestamp(d+' 23:59:59',tz=NY).tz_convert('UTC')
            wgt=f.get(('FRBATLWGTUMHWGO',d,q+'-01'),NAN)
            emit('wage_tracker',time,wgt,'ALFRED Atlanta as of day 24',q,'bound')
            if pd.notna(wgt):
                emit('wage_tracker_revised',time,rev.get(('FRBATLWGTUMHWGO',q+'-01'),NAN),
                     'ALFRED Atlanta final',q,'bound','revised')
        for v,suffix in [('first',''),('revised','_revised')]:
            r=bmap.get((q,v))
            if r is None:
                continue
            src='ALFRED '+v+' '+q
            if code=='U3':
                if abs(r.rate_residual)<=.0501:
                    emit('unrounded'+suffix,r.time_utc,r.unrounded,src,q,vintage=v)
                    emit('rounding_bp'+suffix,r.time_utc,r.rate_residual/.05,src,q,vintage=v)
                emit('participation_reversal'+suffix,r.time_utc,-r.participation_swing,src,q,vintage=v)
            if code=='AHE':
                emit('short_hours'+suffix,r.time_utc,-r.hours,src,q,vintage=v)
                if abs(r.ahe_residual)<=.0501:
                    emit('prior_wage_roundup'+suffix,r.time_utc,-r.ahe_residual,src,q,vintage=v)
        for r in aux.itertuples():
            if r.period!=(p if r.series=='labor_gap' else q):
                continue
            if r.series=='labor_gap' and code=='U3':
                emit('inverse_gap',r.time_utc,-r.actual,r.source,r.period)
            if r.series in {k for rule in RULES[code] for k in rule.inputs}:
                emit(r.series,r.time_utc,r.actual,r.source,r.period)
    df=pd.DataFrame(output,columns=cols)
    assert not df.duplicated(['target','period','series','time_utc']).any()
    save(pd.DataFrame(excluded,columns=['target','period','series','input_utc','target_utc','reason']),'timing_exclusions')
    return df.sort_values(['target','period','time_utc','series']).reset_index(drop=True)


def build():
    ff,tv,inv=archives()
    x=pd.read_csv(D/'events.csv',parse_dates=['time_utc'])
    a=alfred.verify()
    df=dated_features(x,ff,tv,inv,a)
    save(df,'features',D)
    print(df.groupby(['target','vintage']).size())
    print(df[(df.period==df.target.map(LIVE))&(df.vintage=='first')].groupby(['target','series']).actual.last())
    return x,df


if __name__=='__main__':
    build()
