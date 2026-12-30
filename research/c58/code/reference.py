"""Summarise inherited out-of-sample calls. No refit, new headline test or model selection."""
from study import *

LABEL={'Dallas':'Dallas activity','es':'Spain CPI','Chicago':'Chicago PMI','fr':'France CPI',
    'de':'Germany CPI','M':'ISM manufacturing','S':'ISM services','JOLTS':'JOLTS openings',
    'ea':'Euro HICP','ec':'Euro core','ADP':'ADP','NFP':'Payrolls','U3':'Unemployment','AHE':'Hourly pay',
    'e_services':'Euro services'}
for sector in 'MS':
    for part in ['prices','orders','employment']:
        LABEL[sector+'_'+part]=sector+' '+{'prices':'prices paid','orders':'new orders','employment':'employment'}[part]
STATES=['state_'+k for k in ['Baden Wuerttemberg','Bavaria','Brandenburg','Hesse','Lower Saxony',
        'North Rhine Westphalia','Saxony']]
for k in STATES:
    LABEL[k]=k.split('_',1)[-1]
REFS={'M':'C19 ridge','S':'C19 ridge','NFP':'C21 news','ADP':'C21 claims','U3':'C21 rounding',
      'JOLTS':'C21 hiring','AHE':'C21 calendar','Dallas':'C20 level ↓','Chicago':'C20 late ↓',
      'es':'C45 base','fr':'C45 Spain','de':'C45 states','ea':'C45 three','ec':'C45 three',
      **{k:'commodities' if k=='M_prices' else 'district' for k in COMP}}


def history():
    rows=[]
    def take(k,rule,g,side='lean',stamp='time_utc',period='period'):
        b=g[g[side].isin([-1,1])&g.surprise.notna()].copy()
        if len(b):
            rows.append(pd.DataFrame(dict(release=k,reference=rule,time_utc=utc(b[stamp]),period=b[period],
                         call=b[side],surprise=b.surprise)))
    x=read('c19/tables/predictions',True).query("vintage=='first' and stage=='final' and model=='ridge'")
    for k in ('M','S'):
        take(k,REFS[k],x[x.target==k],'side','release_utc','month')
    x=read('c20/tables/walk',True).query("benchmark=='consensus'")
    for k,code,model in [('Chicago','us_chicago','late'),('Dallas','us_dallas','level')]:
        g=x[x.release.eq(code)&x.model.eq(model)]
        take(k,REFS[k],g[g.lean==-1])
        take(k,REFS[k].replace('↓','↑'),g[g.lean==1])
        take(k,'C20 east',x[x.release.eq(code)&x.model.eq('east')])
    x=read('c21/tables/walk',True).query("point=='final' and run=='all'")
    for k in JOBS:
        take(k,REFS[k],x[x.release.eq(k)&x.model.eq(REFS[k].split()[-1])])
    x=read('c45/tables/panel',True).query("reference and benchmark=='consensus' and run=='all'")
    for k in ['es','fr','de','ea','ec']:
        take(k,REFS[k],x[x.release.eq(k)])
    x=read('C_dates')
    for (k,rule),a in x.groupby(['release','rule']):
        take(k,rule,a,'vote')
    x=read('D1_wages')
    for poll in [.2,.3]:
        take('AHE',f'D1 at {poll}',x[x.short&x.consensus.eq(poll)].assign(lean=-1))
    a=pd.concat(rows,ignore_index=True)
    a['year']=a.time_utc.dt.year
    a=a[a.year.between(2010,2026)].copy()
    assert not a.duplicated(['release','reference','period']).any()
    a['verdict']=np.sign(a.surprise*a.call).map({1:'right',0:'tie',-1:'wrong'})
    m=read('market_events')
    m.time_utc=utc(m.time_utc)
    b=a.merge(m[['release','time_utc','period','asset','polarity','m60','c_m60','unit','surprise']],
              on=['release','time_utc','period'],how='left',suffixes=('','_market'))
    # Sep 2025 Dallas polls differ in C20 and C19. Score each archived
    # reference on its own original poll, use the C19 history in F.
    diff=b[(b.surprise-b.surprise_market).abs().gt(1e-5)]
    assert set(zip(diff.release,diff.period))=={('Dallas','2025-09')}
    assert np.sign(diff.surprise).equals(np.sign(diff.surprise_market))
    b['signed']=b.polarity*b.call*b.m60
    b['control']=b.polarity*b.call*b.c_m60
    save('reference_calls',a)
    out=[]
    for (k,ref),z in a.groupby(['release','reference']):
        q=b[b.release.eq(k)&b.reference.eq(ref)]
        for span,d in slices(z):
            for asset,s in q[q.year.isin(d.year)].groupby('asset'):
                row=dict(release=k,reference=ref,asset=asset,span=span,unit=UNITS[asset][0],
                         n=len(d),hits=int((d.verdict=='right').sum()),exact=int((d.verdict=='tie').sum()),
                         wrong=int((d.verdict=='wrong').sum()))
                cost=UNITS[asset][2]
                if cost is not None:
                    valid=s.signed.notna()
                    common=valid&s.control.notna()
                    row.update(cost=cost,hour_n=valid.sum(),gross=s.signed.mean(),
                        after_cost=s.signed.mean()-cost,profitable=(s.signed>cost).sum(),
                        paired_n=common.sum(),paired_after_cost=s.loc[common,'signed'].mean()-cost,
                        clock_after_cost=s.loc[common,'control'].mean()-cost)
                for field in ['right','tie','wrong']:
                    c=s[s.verdict.eq(field)]
                    row.update({field+'_n':c.signed.count(),field+'_med':c.signed.dropna().median(),
                            field+'_mean':c.signed.mean(),field+'_matched':c.dropna(subset=['signed','control']).shape[0],
                            field+'_ordinary_med':c.loc[c.signed.notna(),'control'].dropna().median()})
                out.append(row)
    save('reference_market',out)
    print(a.groupby(['release','reference']).verdict.value_counts().unstack().fillna(0))
    e=read('events')
    out=[]
    for k,x in e.groupby('release'):
        for span,d in slices(x[x.surprise.notna()]):
            v=d.surprise
            out.append(dict(release=k,span=span,n=len(d),beat=(v>0).sum(),miss=(v<0).sum(),exact=(v==0).sum(),
                            median_abs=v.abs().median(),mean_abs=v.abs().mean(),q75_abs=v.abs().quantile(.75),
                            median_miss=v[v<0].median(),median_beat=v[v>0].median()))
    save('expected_size',out)


def proof():
    name='snap/hay_0f0c1ae538.json'
    te=json.load(open(M/name))
    tv=json.load(open(M/'tv_live.json'))
    mapping={'Dallas Fed Manufacturing Index':'Dallas','Chicago PMI':'Chicago','Non Farm Payrolls':'NFP',
         'JOLTs Job Openings':'JOLTS','ADP Employment Change':'ADP','Average Hourly Earnings MoM':'AHE',
         'Unemployment Rate':'U3'}
    for sector,full in [('M','Manufacturing'),('S','Services')]:
        for title,suff in [('PMI',''),('New Orders','_orders'),('Employment','_employment'),('Prices','_prices')]:
            mapping[f'ISM {full} {title}']=sector+suff
    current=read('A_current').pivot(index='release',columns='source',values='quote')
    times=read('A_current').drop_duplicates('release').set_index('release').time_utc
    data={}
    for sheet in te['sheets'].values():
        for r in sheet:
            name=r['Event']
            if r['CountryCode']!='US' or r['Date']<'2026-12-28' or name not in mapping:
                continue
            k=mapping[name]
            t=pd.to_datetime(r['Date']+' '+r['Time'],format='%Y-%m-%d %I:%M %p',utc=True)
            q=[a for a in tv['events'] if a['country']=='US' and a['title']==name and pd.Timestamp(a['date'])==pd.Timestamp(times[k])]
            tvrow=q[0] if len(q)==1 else {}
            data[k]=dict(release=k,event=name,release_utc=times[k],TE_event_utc=t,clock_matches=t==pd.Timestamp(times[k]),
                TE_capture=te['generatedAt'],TE_consensus=r['Consensus'],TE_forecast=r['Forecast'],
                TV26=current.at[k,'TV26'],TV28_stamp=pd.Timestamp(tv['fetched'],unit='s',tz='UTC'),
                TV28=tvrow.get('forecast'),TV28_raw=tvrow.get('forecastRaw'),TV_id=tvrow.get('id'),
                MFB28=current.at[k,'MFB'],FF28=current.at[k,'FF'],FXS=current.at[k,'FXS'])
    save('A_proof',list(data.values()))
    assert len(data)==len(mapping)


if __name__=='__main__':
    import sys
    history()
    if '--raw' in sys.argv:
        proof()
