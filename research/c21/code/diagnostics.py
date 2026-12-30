"""Conditional evidence, never extra forecast rules.

All estimates use FF first minus the FF poll, except where a documented first
is recovered in events.py. Descriptive subsets carry no new significance tests.
"""
import numpy as np
import pandas as pd
from design import RULES,LIVE,REGIONS,NY
from sources import D,T,save
from events import prior_month,survey

KEY=['release','period']
META=['period','time_utc','surprise','consensus','actual','year','month']


def counts(x):
    x=x.dropna()
    return dict(n=len(x),above=(x>0).sum(),below=(x<0).sum(),exact=(x==0).sum(),
                median=x.median(),mean=x.mean(),mae=x.abs().mean())


def condition(e,walk):
    by=[]
    for release,g in e.groupby('release'):
        g=g.sort_values('period').copy()
        g=g.merge(pd.read_csv(T/'poll_range.csv')[KEY+['range','peers','flip']],on=KEY,how='left')
        for item in ['prior_surprise','prior_revision','poll_change','implied_change','range']:
            v=g[item]
            # Prior 60 observed absolute magnitudes, ties left in the smaller bin.
            m=v.dropna().abs().rolling(60,min_periods=6).median().reindex(g.index).ffill().shift()
            g[item+'_bin']=np.select([v>0,v<0,v==0],['positive','negative','zero'],'')
            g[item+'_size']=np.select([v.abs()>m,v.abs()<=m],['large','small'],'')
            g[item+'_prior_median']=m
        g['month_bin']=g.month.astype(str)
        by.append(g)
    x=pd.concat(by,ignore_index=True)
    save(x[KEY+['time_utc','actual','consensus','surprise','peers','range','flip','prior_surprise','prior_revision',
             'poll_change','implied_change']+[k for k in x if k.endswith(('_bin','_size','_median'))]],'context_dates')
    rows=[]
    y=x[x.surprise.notna()&x.year.ge(2010)]
    for k in [s for s in y if s.endswith(('_bin','_size'))]:
        for (release,name),g in y[y[k]!=''].groupby(['release',k]):
            for label,part in [('all',g),('2010-18',g[g.year<=2018]),('2019-26',g[g.year>=2019]),
                               ('ex2020_21',g[~g.year.isin([2020,2021])])]:
                if len(part):
                    rows.append(dict(release=release,variable=k,bin=name,part=label,**counts(part.surprise)))
    save(pd.DataFrame(rows),'context_summary')
    base=[]
    for (release,point,model),g in walk[walk.ready].groupby(['release','point','model']):
        for sign in [0,1,-1]:
            z=g[g.lean==sign]
            if len(z):
                base.append(dict(release=release,point=point,model=model,call=sign,**counts(z.surprise)))
    save(pd.DataFrame(base),'conditional_frequencies')


def adp(e,w):
    a=e[e.release=='ADP'][META[:-1]].drop(columns='year')
    b=e[e.release=='NFP'][META].copy()
    x=b.merge(a,on='period',suffixes=('_nfp','_adp'))
    x=x[(x.time_utc_adp<x.time_utc_nfp)&x.year.ge(2010)&x.surprise_nfp.notna()&x.surprise_adp.notna()].copy()
    x['regime']=np.where(x.period>='2022-08','new','old')
    g=w[(w.release=='NFP')&(w.model=='adp_only')&(w.point=='final')]
    x=x.merge(g[['period','lean','raw','rule_sd']],on='period',how='left',validate='1:1')
    x['same_sign']=x.surprise_nfp*x.surprise_adp>0
    x['gated_hit']=(x.lean*x.surprise_nfp>0)&x.lean.ne(0)
    save(x,'adp_pairs')
    rows=[]
    for name,z in [('full',x),('2010-18',x[x.year<=2018]),('2019-26',x[x.year>=2019]),
                   ('old',x[x.regime=='old']),('old_ex2020_21',x[(x.regime=='old')&~x.year.isin([2020,2021])]),
                   ('2020_21',x[x.year.isin([2020,2021])]),('new',x[x.regime=='new'])]:
        a,b=z.surprise_adp,z.surprise_nfp
        rows.append(dict(regime=name,n=len(z),start=z.time_utc_nfp.min(),end=z.time_utc_nfp.max(),
            same=(a*b>0).sum(),opposed=(a*b<0).sum(),flat=(a*b==0).sum(),adp_high=(a>0).sum(),
            both_high=((a>0)&(b>0)).sum(),adp_low=(a<0).sum(),both_low=((a<0)&(b<0)).sum(),
            nfp_high=(b>0).sum(),nfp_low=(b<0).sum(),pearson=a.corr(b),spearman=a.rank().corr(b.rank()),
            median_nfp_high=b[a>0].median(),median_nfp_low=b[a<0].median(),
            gated=(z.lean!=0).sum(),gated_hit=z.gated_hit.sum(),
            raw_same_on_gated=z.loc[z.lean!=0,'same_sign'].sum()))
    save(pd.DataFrame(rows),'adp_link')


def detail(e,w):
    f=pd.read_csv(D/'features.csv',parse_dates=['time_utc'])
    first=f[f.vintage.eq('first')].sort_values('time_utc').drop_duplicates(['target','period','series'],keep='last')
    x=first.pivot(index=['target','period'],columns='series',values='actual').reset_index().rename(columns={'target':'release'})
    x=e.merge(x,on=KEY,how='left',validate='1:1')
    firsts=pd.read_csv(T/'prior_vintages.csv').query("vintage=='first'").set_index('period')
    prior=x.period.map(prior_month)
    for k in ['rate_residual','rate_upper','rate_lower','participation_swing','hours','ahe_residual','gov_change']:
        x['prior_'+k]=prior.map(firsts[k])
    x['gov_print_outcome']=x.period.map(firsts.gov_change)
    weather=pd.read_csv(D/'external_events.csv').set_index('period')
    strikes=pd.read_csv(D/'strike_vintages.csv').set_index('period')
    for k in ['weather_n','gov_mentions']:
        x[k]=x.period.map(weather[k]).where(x.release=='NFP')
    for k in ['begun','large_closed','large_open','large_seen','full_closed']:
        x['strikes_'+k]=x.period.map(strikes[k]).where(x.release=='NFP')
    s=pd.read_csv(T/'weekly_claims.csv',parse_dates=['time_utc'])
    for code in ['initial','continuing']:
        h=s[(s.type==code)&s.survey_week].set_index('week')
        key=x.period.map(lambda t:str(survey(t).date()))
        eligible=key.map(h.time_utc)<x.time_utc
        for k in ['actual','news','revised']:
            if code=='initial' and k=='revised':
                continue
            x[code+'_week_'+k]=key.map(h[k]).where(eligible)
        prev=prior.map(lambda t:str(survey(t).date()))
        x[code+'_week_delta']=(key.map(h.actual)-prev.map(h.actual)).where(eligible)
    x['workdays']=-x.short_interval
    x['workweek_change']=prior.map(firsts.hours)-prior.map(prior_month).map(firsts.hours)
    x['wage_rounding']=x.prior_ahe_residual.where(x.prior_ahe_residual.abs()<=.0501)
    rev=pd.read_csv(D/'retrospective_surveys.csv',parse_dates=['ff_clock'])
    for label in ['gap','hiring']:
        h=rev[rev.series==label].set_index('period')
        j=x.period if label=='gap' else prior
        eligible=j.map(h.ff_clock)<x.time_utc
        x[label+'_audit']=j.map(h.value).where(eligible)
        x[label+'_source']=j.map(h.source).where(eligible)
        x[label+'_delta_audit']=(j.map(h.value)-j.map(prior_month).map(h.value)).where(eligible)
    x['region_count']=x.reindex(columns=REGIONS).count(axis=1)
    x['regional_mean']=x.reindex(columns=REGIONS).mean(axis=1)
    obs=x[(x.year>=2010)&x.surprise.notna()].copy()
    save(x[['release',*META,'prior_first','implied_change','prior_surprise','prior_revision']+
           list(x.columns[e.shape[1]:])],'component_dates')
    main=['prior_surprise','prior_revision','poll_change','implied_change']
    hiring=['initial_week_actual','initial_week_news','initial_week_delta','continuing_week_actual',
            'continuing_week_delta','continuing_week_news','continuing_week_revised','late_initial_news',
            'late_continuing_news','ism_m','ism_s','regional_mean',*REGIONS,'cuts','gap_audit','gap_delta_audit',
            'hiring_audit','hiring_delta_audit']
    fields={'NFP':hiring+['adp_news','jolts_news','weekly_adp','strikes_begun','strikes_large_closed',
            'strikes_large_seen','strikes_full_closed','weather_n','gov_mentions','prior_gov_change','gov_print_outcome'],
        'U3':['prior_rate_residual','prior_rate_upper','prior_participation_swing','continuing_week_actual',
              'continuing_week_news','continuing_week_delta','continuing_week_revised','late_insured_news',
              'gap_audit','gap_delta_audit'],
        'AHE':['workdays','fifteenth','prior_hours','workweek_change','wage_rounding','wage_tracker'],
        'ADP':hiring+['weekly_month'],'JOLTS':hiring+['payroll_news','adp_news']}
    res=[]
    for code,cols in fields.items():
        g=obs[obs.release==code]
        for k in main+cols:
            if k not in g or not g[k].notna().any():
                continue
            u=g[g[k].notna()]
            if 'audit' in k:
                kind='retrospective only'
            elif 'revised' in k:
                kind='revised only'
            elif 'outcome' in k:
                kind='co-released outcome only'
            else:
                kind='dated / predetermined'
            parts=[('all',u),('2010-18',u[u.year<=2018]),('2019-26',u[u.year>=2019]),
                   ('ex2020_21',u[~u.year.isin([2020,2021])])]
            if k.startswith('hiring'):
                parts.extend([('SBOIHIRE only',u[u.hiring_source.str.startswith('SBOI')]),
                              ('layout only',u[u.hiring_source.str.startswith('SBET')])])
            for part,b in parts:
                if not len(b):
                    continue
                a,y=b[k],b.surprise
                valid=a.nunique()>1 and y.nunique()>1
                rho=a.rank().corr(y.rank()) if valid else np.nan
                corr=a.corr(y) if valid else np.nan
                # For sparse positive proxies and surprise signs, compare
                # positive with nonpositive. Otherwise use a median split
                # only as a descriptive partition, never as a forecast.
                pos=(('news' in k or 'change' in k or 'delta' in k or 'round' in k or
                    'residual' in k or 'swing' in k or 'strikes' in k) or k in
                    ('weather_n','gov_mentions','gov_print_outcome','prior_gov_change','fifteenth',
                    'prior_surprise','prior_revision'))
                anchor=0 if pos else a.median()
                high=y[a>anchor]
                low=y[a<=anchor]
                res.append(dict(release=code,series=k,kind=kind,part=part,first=b.time_utc.min(),
                    last=b.time_utc.max(),n=len(b),pearson=corr,spearman=rho,cut=anchor,n_gt=len(high),
                    median_gt=high.median(),mean_gt=high.mean(),above_gt=(high>0).sum(),below_gt=(high<0).sum(),
                    n_le=len(low),median_le=low.median(),mean_le=low.mean(),above_le=(low>0).sum(),
                    below_le=(low<0).sum()))
    save(pd.DataFrame(res),'components')
    payroll=obs[obs.release=='NFP']
    save(payroll[META+['weather_n','gov_mentions','prior_gov_change','gov_print_outcome','strikes_begun',
         'strikes_large_closed','strikes_large_open','strikes_large_seen','strikes_full_closed']],'disruption_dates')
    subgroups(obs)
    matched_revisions(obs,w)


def subgroups(x):
    u=x[x.release=='U3'].dropna(subset=['prior_rate_residual','implied_change'])
    r=u.prior_rate_residual
    a=x[x.release=='AHE']
    n=x[x.release=='NFP']
    sets=[]
    def add(code,category,label,sample):
        for segment,g in [('all',sample),('2010-18',sample[sample.year<=2018]),('2019-26',sample[sample.year>=2019]),
                          ('ex2020_21',sample[~sample.year.isin([2020,2021])])]:
            if len(g):
                sets.append(dict(release=code,category=category,group=label,part=segment,**counts(g.surprise),
                         dates='|'.join(g.time_utc.dt.strftime('%Y-%m-%d')) if len(g)<=30 else ''))
    for j,m in [('all',r.notna()),('upper_half',r>0),('lower_half',r<0),('upper_quarter',r>=.025),
                ('lower_quarter',r<=-.025)]:
        for label,q in [('all',r.notna()),('flat',u.implied_change==0),('higher',u.implied_change>0),
                        ('lower',u.implied_change<0),('up_one_tenth',u.implied_change==.1)]:
            add('U3','rounding',j+'_'+label,u[m&q])
    for d in [20,25]:
        for fi in [0,1]:
            add('AHE','calendar',f'{d}d_15th_{fi}',a[(a.workdays==d)&(a.fifteenth==fi)])
    for k in ['weather_n','gov_mentions','strikes_begun','strikes_large_closed','strikes_large_seen']:
        for label,cond in [('observed',n[k]>0),('absent',n[k]==0)]:
            add('NFP','disruptions',k+'_'+label,n[cond])
    for name,cond in [('initial_low',n.initial_week_news<0),('continuing_low',n.continuing_week_news<0),
                      ('both_low',(n.initial_week_news<0)&(n.continuing_week_news<0)),
                      ('both_high',(n.initial_week_news>0)&(n.continuing_week_news>0))]:
        add('NFP','claims',name,n[cond])
    save(pd.DataFrame(sets),'conditional_cases')


def matched_revisions(obs,w):
    keys=['release','period','point']
    a=w[w.model.str.endswith('_revised')].copy()
    a['model']=a.model.str.replace('_revised','')
    b=a.merge(w,on=keys+['model'],suffixes=('_rev','_first'),validate='1:1')
    paired=[]
    for (release,model,point),g in b.groupby(['release','model','point']):
        for part,h in [('all',g),('2010-18',g[g.year_first<=2018]),('2019-26',g[g.year_first>=2019]),
                        ('ex2020_21',g[~g.year_first.isin([2020,2021])])]:
            joint=h[h.ready_rev&h.ready_first]
            for k,f in [('both_eligible',joint),('both_call',joint[(joint.lean_rev!=0)&(joint.lean_first!=0)])]:
                y=f.surprise_first
                paired.append(dict(release=release,model=model,point=point,part=part,match=k,overlap=len(f),
                          changes=(f.lean_rev!=f.lean_first).sum(),rev_n=(f.lean_rev!=0).sum(),
                          rev_hit=(f.lean_rev*y>0).sum(),first_n=(f.lean_first!=0).sum(),
                          first_hit=(f.lean_first*y>0).sum(),base=y.abs().mean(),
                          rev_mae=(y-f.correction_rev).abs().mean(),first_mae=(y-f.correction_first).abs().mean()))
    save(pd.DataFrame(paired),'vintage_pairs')
    w=w[(w.point=='final')&~w.model.str.endswith('_revised')]
    rows=[]
    for var,rel,mod in [('gap','NFP','demand'),('gap','U3','slack'),('hiring','NFP','demand')]:
        y=obs[(obs.release==rel)&obs[var+'_audit'].notna()]
        for src,z in y.groupby(var+'_source'):
            a=z.merge(w[w.model==mod][KEY+['ready','lean','correction']],on=KEY)
            s=a.surprise
            v=a[var+'_audit']
            rows.append(dict(release=rel,series=var,source=src,matched_months=len(a),
                audit_rank_corr=s.rank().corr(v.rank()),first_only_rule=mod,first_eligible=a.ready.sum(),
                first_calls=(a.lean!=0).sum(),first_hits=(s*a.lean>0).sum(),
                first_mae=(s-a.correction).abs().mean(),benchmark=s.abs().mean()))
    save(pd.DataFrame(rows),'retrospective_pairs')


def resets(e):
    a=pd.read_csv(D/'alfred.csv')
    f=a[~a['query'].str.startswith('final')].set_index(['series','vintage','period']).value.to_dict()
    prev=pd.read_csv(T/'prior_vintages.csv').query("vintage=='first'").set_index('period')
    rows=[]
    for r in e[(e.release=='U3')&e.surprise.notna()&e.year.ge(2010)].itertuples():
        p=r.period
        q=prior_month(p)
        d=str(r.time_utc.date())
        def get(k,m):
            return f.get((k,d,m+'-01'),np.nan)
        before=prev.unrounded.get(q,np.nan)
        after=100*get('UNEMPLOY',q)/get('CLF16OV',q)
        prior_print=prev.rate_print.get(q,np.nan)
        rows.append(dict(period=p,time_utc=r.time_utc,month=r.month,consensus=r.consensus,first=r.actual,
            surprise=r.surprise,prior_print=prior_print,prior_exact=before,
            prior_exact_on_release=after,seasonal_revision_pp=after-before,
            published_tenth_shift=round(round(after,1)-prior_print,1),
            population_step_k=get('CNP16OV',p)-get('CNP16OV',q),
            labor_force_step_k=get('CLF16OV',p)-get('CLF16OV',q),
            unemployment_step_k=get('UNEMPLOY',p)-get('UNEMPLOY',q)))
    df=pd.DataFrame(rows)
    save(df,'annual_resets')
    out=[]
    for name,g in [('December',df[df.month==12]),('January',df[df.month==1]),
                   ('other',df[~df.month.isin([12,1])]),('February',df[df.month==2]),
                   ('March',df[df.month==3])]:
        out.append(dict(ref=name,**counts(g.surprise),revisions_measured=g.seasonal_revision_pp.count(),
            revisions_changed=(g.seasonal_revision_pp.abs()>1e-6).sum(),
            round_changed=(g.published_tenth_shift.abs()>0).sum(),
            revision_mean_abs=g.seasonal_revision_pp.abs().mean(),median_pop_change=g.population_step_k.median() if g.population_step_k.notna().any() else np.nan,
            min_step=g.population_step_k.min(),max_step=g.population_step_k.max()))
    save(pd.DataFrame(out),'annual_summary')


def ism_clocks(e):
    """Check even the ISM months without an archived employment component."""
    releases=pd.read_csv(D/'other_releases.csv',parse_dates=['time_utc'])
    used=pd.read_csv(T/'input_clocks.csv',parse_dates=['time_utc'])
    rows=[]
    for series,title in [('ism_m','ISM Manufacturing PMI'),('ism_s','ISM Services PMI')]:
        item=releases[releases.event==title].copy()
        item['period']=item.time_utc.dt.strftime('%Y-%m').map(prior_month)
        t=item.set_index('period').time_utc
        for code,rule in [('NFP','demand'),('ADP','business'),('JOLTS','vacancies')]:
            obs=e[(e.release==code)&e.surprise.notna()&(e.year>=2010)]
            a=obs[['period','time_utc']].copy()
            parts=used[(used.release==code)&(used.model==rule)&(used.series==series)].set_index('period')
            a['release']=code
            a['series']=series
            a['headline_utc']=a.period.map(t)
            a['minutes_before']=(a.time_utc-a.headline_utc).dt.total_seconds()/60
            a['component_utc']=a.period.map(parts.time_utc)
            a['component_value']=a.period.map(parts.actual)
            a['status']=np.select([a.headline_utc.isna(),a.minutes_before<=0,a.component_utc.isna()],
                                   ['missing clock','same or later','earlier but no verified component'],'earlier and used')
            assert a.component_utc.notna().eq(a.status.eq('earlier and used')).all()
            rows.append(a)
    save(pd.concat(rows,ignore_index=True),'ism_timing')


def run():
    e=pd.read_csv(D/'events.csv',parse_dates=['time_utc'])
    e['year']=e.time_utc.dt.year
    e['month']=e.period.str[-2:].astype(int)
    w=pd.read_csv(T/'walk.csv')
    w=w[w.surprise.notna()&w.run.eq('all')]
    ism_clocks(e)
    condition(e,w)
    adp(e,w)
    resets(e)
    detail(e,w)


if __name__=='__main__':
    run()
