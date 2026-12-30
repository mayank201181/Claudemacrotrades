"""Measure revisions, never a difference between providers. Distinguish TE's two columns."""
from quotes import *
from study import *
from scipy.stats import fisher_exact


def audit(z,x):
    # Exact calendar time, most recent preceding TE snapshot within 24h. One per quote per day.
    key=['release','time_utc']
    stamps=x[key+['period']].drop_duplicates()
    a=z[(z.before)&(~z.ambiguous)&z.age_hours.le(336)].merge(stamps,on=key,how='inner',validate='m:1')
    a=a.sort_values('observed_utc')
    days=a.observed_utc.dt.strftime('%Y-%m-%d')
    v=a[a.provider.isin(['TV','MFB'])&a.consensus.notna()].copy()
    v['date']=days.reindex(v.index)
    v=v.drop_duplicates(key+['provider','date'],keep='last')
    te=a[a.provider.eq('TE')].drop_duplicates(key+['observed_utc'])
    te=te[key+['observed_utc','consensus','model','file']].rename(columns={
              'observed_utc':'te_seen','consensus':'te_poll','file':'te_file','model':'te_model'})
    j=pd.merge_asof(v,te,left_on='observed_utc',right_on='te_seen',by=key,tolerance=pd.Timedelta(hours=24))
    j=j[j.te_seen.notna()&(j.te_poll.notna()|j.te_model.notna())].copy()
    j['poll_available']=j.te_poll.notna()
    j['both_different']=j.te_poll.notna()&j.te_model.notna()&(j.te_poll!=j.te_model)
    j['matches_poll']=j.consensus.eq(j.te_poll)
    j['matches_model']=j.consensus.eq(j.te_model)
    j['hours_apart']=(j.observed_utc-j.te_seen).dt.total_seconds()/3600
    save('A_lineage',j[['provider','release','period','time_utc','observed_utc','te_seen','hours_apart','consensus',
                      'te_poll','te_model','poll_available','both_different','matches_poll','matches_model','file','te_file']])
    records=[]
    for r,g in [('five',j[j.release.isin(PRIMARY)]),*j.groupby('release')]:
        for prov in ['TV','MFB']:
            b=g[g.provider==prov]
            for mode,s in [('blank',b[~b.poll_available]),('distinct',b[b.both_different]),('equal_or_no_model',b[b.poll_available&~b.both_different])]:
                records.append(dict(release=r,provider=prov,te_poll=mode,days=len(s),events=len(s.drop_duplicates(key)),
                          match_consensus=s.matches_poll.sum(),match_model=s.matches_model.sum()))
    save('A_lineage_counts',records)


def live(z,x):
    out=[]
    for r in x[x.release.isin(LIVE_R)&((x.period=='2026-12')|((x.release=='JOLTS')&(x.period=='2026-11')))].itertuples():
        if r.release=='JOLTS' and r.period!='2026-11':
            continue
        g=z[z.release.eq(r.release)&z.time_utc.eq(r.time_utc)&z.before].sort_values('observed_utc')
        if r.release not in ('Dallas','es'):
            src='input/us_calendar_tradingview_20261226.csv'
            stamp='2026-12-26T03:45:00Z'
            if r.eu:
                src='input/nonus_calendar_tradingview_20261226.csv'
                stamp='2026-12-26T04:38:40Z'
            out.append(dict(release=r.release,time_utc=r.time_utc,source='TV26',stamp=stamp,
                             quote=r.consensus,classification='dated calendar, panel unverified' if pd.notna(r.consensus) else 'blank',
                             file=src))
        for prov in ('TV','MFB','TE','FF','FXS'):
            b=g[g.provider==prov]
            if b.empty:
                out.append(dict(release=r.release,time_utc=r.time_utc,source=prov,classification='no matching snapshot'))
                continue
            t=b.iloc[-1]
            cls={'MFB':'vendor composite, source unresolved','TV':'dated calendar, panel unverified',
                 'TE':'explicit consensus field','FF':'calendar expectation','FXS':'consensus field'}[prov]
            if pd.isna(t.consensus):
                cls='blank'
            out.append(dict(release=r.release,time_utc=r.time_utc,source=prov,stamp=t.observed_utc,quote=t.consensus,
                       classification=cls,file=t.file,label=t.label,model=t.model))
    save('A_current',out)


def intervals(z,x):
    events=x[x.actual.notna()&x.market_ok][['release','period','time_utc','actual','consensus','year','day']].rename(
                    columns={'actual':'print','consensus':'reference'})
    a=z[z.eligible&(z.age_hours<=336)].merge(events,on=['release','time_utc'],validate='m:1')
    a=a.sort_values('observed_utc')
    a=a[a.groupby(['release','provider','time_utc','observed_utc']).consensus.transform('nunique')==1]
    a=a.drop_duplicates(['release','provider','time_utc','observed_utc'])
    rows=[]
    for label,maxage in [('closer',14),('carry',7)]:
        for (rel,t,provider),b in a[a.age_hours<=24*maxage].groupby(['release','time_utc','provider']):
            if len(b)<2:
                continue
            first=b.iloc[0]
            last=b.iloc[-1]
            assert first.observed_utc<last.observed_utc<t
            moved=round(last.consensus-first.consensus,7)
            error=round(last['print']-last.consensus,7)
            earlier=round(first['print']-first.consensus,7)
            rows.append(dict(comparison=label,release=rel,period=first.period,year=int(first.year),day=first.day,
                time_utc=t,provider=provider,start=first.observed_utc,end=last.observed_utc,
                hours=(last.observed_utc-first.observed_utc).total_seconds()/3600,age_final=last.age_hours,
                first=first.consensus,final=last.consensus,actual=last['print'],archive=last.reference,
                revision=moved,final_error=error,early_error=earlier,improvement=round(abs(earlier)-abs(error),7),
                carry=round(float(np.sign(moved))*error,7),source1=first.file,source2=last.file))
    p=pd.DataFrame(rows).sort_values(['comparison','release','period','hours','end','provider'],
                                     ascending=[True,True,True,False,False,True])
    p['selected']=~p.duplicated(['comparison','release','period'])
    save('A_providers',p)
    return save('A_pairs',p[p.selected])


def scores(p,f):
    rows=[]
    for label in ('closer','carry'):
        t=p[p.comparison==label]
        for rel in ['five',*sorted(LIVE_R)]:
            a=t[t.release.isin(PRIMARY)] if rel=='five' else t[t.release==rel]
            for span,g in slices(a):
                changed=g[g.revision!=0]
                field='improvement' if label=='closer' else 'carry'
                err=changed[field]
                test=f.add('A',[rel,span,label],np.sign(err),changed.day,'up' if label=='carry' else 'both')
                rows.append(dict(release=rel,span=span,question=label,pairs=len(g),unchanged=(g.revision==0).sum(),
                        n=len(err),success=(err>0).sum(),fail=(err<0).sum(),tie=(err==0).sum(),
                        final_median_hours=g.age_final.median(),id=test))
    save('A_scores',rows)


def run(replay=False):
    if replay:
        z=read('A_snapshots')
        z.time_utc=utc(z.time_utc)
        z.observed_utc=utc(z.observed_utc)
        x=read('events')
        x.time_utc=utc(x.time_utc)
    else:
        z,x=collect()
    audit(z,x)
    live(z,x)
    p=intervals(z,x)
    f=Family('poll')
    scores(p,f)
    f.finish()


if __name__=='__main__':
    run()
