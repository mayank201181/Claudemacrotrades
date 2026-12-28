"""Reproduce C45's three-country flag, plus direct tests of earlier national core releases."""
import itertools
from study import *
from market import add_stats,paired


def match_packet():
    x=read('events').query("release=='ea' & year>=2010 & actual==actual").copy()
    p=read('c45/tables/packets',True).query("release=='ea'").copy()
    d=x[['period','time_utc','day','year','surprise']].merge(p,on=['period','time_utc'],validate='1:1')
    d=d.merge(read('clocks')[['time_utc','usd_hour','eu']].query("eu"),on='time_utc',validate='1:1')
    d['era']=np.where(d.year>=2022,'from22','pre22')
    flags=d[d.unanimous3.eq(1)].copy()
    assert len(flags)==15
    for key in ['es','fr','de']:
        assert (utc(flags[key+'_utc'])<utc(flags.time_utc)).all()
        assert (flags[key+'_news']>0).all()
    out=[]
    for r in flags.itertuples():
        ordinary=d[d.unanimous3.eq(0)&d.era.eq(r.era)&d.day.lt(r.day)].copy()
        ordinary['same']=np.sign(ordinary.surprise)==np.sign(r.surprise)
        ordinary=ordinary.sort_values(['same','day'],ascending=False)
        assert len(ordinary)
        row=ordinary.iloc[0]
        out.append(dict(day=r.day,ordinary=row.day,ordinary_error=row.surprise,match_side=row.same,
                        ordinary_usd=row.usd_hour,lag_days=(pd.Timestamp(r.day)-pd.Timestamp(row.day)).days))
    return save('E2_pairs',flags.merge(pd.DataFrame(out),on='day'))


def second(f):
    m=pd.read_parquet(BASE/'market.parquet').query("release=='ea'")
    p=match_packet()
    horizons=['m60','close','next']
    a=m[['day','asset',*horizons,*['c_'+k for k in horizons]]]
    z=p.merge(a,on='day',how='left')
    z=z.merge(a[['day','asset',*horizons]].rename(columns={'day':'ordinary',**{h:'o_'+h for h in horizons}}),
              on=['ordinary','asset'],how='left',validate='m:1')
    z['clean']=z.usd_hour.isna()&z.ordinary_usd.isna()
    z['unit']=z.asset.map(lambda x:UNITS[x][0])
    z['cost']=z.asset.map(lambda x:UNITS[x][2])
    for h in horizons:
        z['fall_net_'+h]=-z[h]-z.cost
    save('E2_dates',z)
    stats=[]
    for asset,w in z.groupby('asset'):
        fx=asset.startswith('EUR')
        for definition,sub in [('original',w),('annual',w[w.all_annual==True])]:
            for screen,g in [('all_news',sub),('no_usd',sub[sub.clean])]:
                for span,b in [*slices(g),('pre22',g[g.era=='pre22']),('from22',g[g.era=='from22'])]:
                    for h in horizons:
                        raw=b[h].to_numpy()
                        ordinary=b['o_'+h].to_numpy()
                        control=b['c_'+h].to_numpy()
                        net=b['fall_net_'+h].to_numpy()
                        if not np.isfinite(raw).any():
                            continue
                        key=[asset,definition,screen,span,h]
                        # Reuse identifiers where the USD screen removes no observations at all.
                        kind='up' if fx else 'both'
                        v=-raw if fx else raw
                        ref=-ordinary if fx else ordinary
                        alt=-control if fx else control
                        tests={}
                        for field,val in [('gross',v),('release_pair',v-ref),('clock_pair',v-alt),
                                           ('fall_after_cost',net),('rise_after_cost',raw-b.cost.to_numpy())]:
                            if field=='rise_after_cost' and fx:
                                continue
                            if screen=='no_usd' and sub.clean.all():
                                continue
                            tests[field]=f.add('E2',key+[field],val,b.day,'up' if 'cost' in field else kind)
                        if screen=='no_usd' and sub.clean.all():
                            tests={'same_tests_as':'all_news'}
                        stats.append(dict(asset=asset,definition=definition,screen=screen,span=span,horizon=h,
                                unit=UNITS[asset][0],**add_stats(raw),falls=int((raw<0).sum()),
                                net_falls=int((net>0).sum()),net_mean=pd.Series(net).mean(),
                                **paired(raw,ordinary),**{'clock_'+k:v for k,v in paired(raw,control).items()},
                                **tests))
    save('E2_tests',stats)


def national():
    quotes=read('A_snapshots')
    quotes=quotes[quotes.release.isin(['es_core','fr_core','de_core','es_services','fr_services','de_services','e_services'])].copy()
    quotes.time_utc=utc(quotes.time_utc)
    quotes.observed_utc=utc(quotes.observed_utc)
    quotes=quotes[quotes.actual.notna()&(quotes.observed_utc>=quotes.time_utc)&(quotes.observed_utc<=CUT)]
    # Validate a national reading against the independent flash clock, never a final publication.
    x=read('events')
    x.time_utc=utc(x.time_utc)
    quotes['country']=quotes.release.str.split('_').str[0].replace({'e':'ea'})
    quotes['archive_time']=quotes.time_utc
    # Some workbook sections repeat the preceding date header. Only accept the paired
    # flash with the identical first headline in the same file, a verified FF clock,
    # matching reference month and a git capture after the real announcement.
    head=read('A_snapshots')
    head=head[head.release.eq('es') & head.provider.eq('TE') & head.actual.notna()].copy()
    head.time_utc=utc(head.time_utc)
    for r in x[(x.release=='es')&x.actual.notna()].itertuples():
        stamp=r.time_utc-pd.Timedelta(days=1)
        if stamp.month!=r.time_utc.month:
            continue
        files=set(head.loc[(head.time_utc==stamp)&(head.actual==r.actual),'file'])
        valid=quotes.release.eq('es_core')&quotes.file.isin(files)&quotes.time_utc.eq(stamp)
        valid&=(quotes.observed_utc>=r.time_utc)&quotes.provider.eq('TE')
        quotes.loc[valid,'time_utc']=r.time_utc
    quotes=quotes.merge(x[x.release.isin(['es','fr','de','ea'])][['release','period','time_utc']].rename(
                         columns={'release':'country'}),on=['country','time_utc'],how='inner')
    quotes=quotes.sort_values('observed_utc')
    candidates=quotes.groupby(['release','period']).actual.transform('nunique')
    quotes['conflict']=candidates>1
    quotes['first_capture']=~quotes.duplicated(['release','period'])
    save('E1_sources',quotes)
    w=quotes[quotes.first_capture&~quotes.conflict].sort_values(['release','period']).copy()
    w['prev']=w.groupby('release').actual.shift().where(w.groupby('release').period.shift().eq(prior(w.period)))
    w['change']=(w.actual-w.prev).round(7)
    w['prev_observed']=w.groupby('release').observed_utc.shift()
    # The issuer clock is independently corroborated, still require a capture before the target.
    return w,x


def first(f):
    w,x=national()
    rows=[]
    for r in x[x.release.eq('ec')&x.year.between(2010,2026)&x.actual.notna()].itertuples():
        for kind in ['core','services']:
            a=w[(w.period==r.period)&(w.time_utc<r.time_utc)&(w.observed_utc<r.time_utc)&
                (w.prev_observed<r.time_utc)&w.change.notna()&w.release.str.endswith('_'+kind)]
            vote=np.sign(np.sign(a.change).sum()) if len(a) else np.nan
            for target in ['ec','e_services']:
                if target=='ec':
                    actual=r.actual
                    cons=r.consensus
                else:
                    serv=w[(w.period==r.period)&(w.release=='e_services')]
                    actual=serv.actual.iloc[0] if len(serv) else np.nan
                    cons=serv.consensus.iloc[0] if len(serv) else np.nan
                rows.append(dict(target=target,leader=kind,period=r.period,year=r.year,day=r.day,
                          release_utc=r.time_utc,last_capture=a.observed_utc.max(),countries='|'.join(a.country),
                          n=len(a),vote=vote,actual=actual,consensus=cons,error=round(actual-cons,7),
                          right=np.sign(actual-cons)*vote if vote else np.nan))
    b=save('E1_dates',rows)
    tests=[]
    for (target,lead),g in b.groupby(['target','leader']):
        for span,z in slices(g):
            test=f.add('E1',[target,lead,span],z.right,z.day)
            tests.append(dict(target=target,leader=lead,span=span,targets=z.actual.count(),polls=z.error.count(),
                         inputs=z.vote.count(),n=z.right.count(),correct=(z.right>0).sum(),flat=(z.right==0).sum(),id=test))
    save('E1_tests',tests)


def run():
    f=Family('euro')
    second(f)
    first(f)
    f.finish()


if __name__=='__main__':
    run()
