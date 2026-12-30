"""Unthresholded diagnostic questions and exact denominators, kept separate from rule scores."""
from decimal import Decimal, ROUND_HALF_UP
import numpy as np
import pandas as pd

from calendar_data import save
from evidence import walk, regimes, call_dates
from replay import read
from transforms import agreement, rounding_class


def tenth(x):
    if pd.isna(x):
        return np.nan
    return float(Decimal(str(x)).quantize(Decimal('.1'),rounding=ROUND_HALF_UP))


def targets():
    x=read('targets')
    x=x.loc[x.time_utc.dt.year.ge(2010)&x.actual.notna()&x.consensus.notna()].copy()
    x['surprise']=(x.actual-x.consensus).round(10)
    x['year']=x.time_utc.dt.year
    x['month']=x.period.str[-2:].astype(int)
    return x


def precision(x):
    z=read('release_precision')[['release','period','unrounded']].copy()
    g=read('gdp_clock_audit')[['period','track_first']].rename(columns={'track_first':'unrounded'})
    z=pd.concat([z,g.assign(release='gdp')])
    a=x.merge(z,how='left',on=['release','period'],validate='one_to_one')
    a['true_gap']=(a.unrounded-a.consensus).round(10)
    a['bucket']=[rounding_class(i.actual,i.consensus,i.unrounded) for i in a.itertuples()]
    assert 'conflict' not in set(a.bucket)
    a['width_error']=(a.unrounded-a.actual).abs()
    save(a,'rounding_events')
    count=[]
    for k,g in a.groupby('release'):
        for part,h in regimes(g):
            b=h.bucket
            count.append(dict(release=k,part=part,n=len(h),missing=b.eq('missing').sum(),
                    off_poll=((h.surprise!=0)&h.unrounded.notna()).sum(),
                    **{v:b.eq(v).sum() for v in ['exact','within_half','boundary','other_tenth','larger']},
                    exact_nonzero=(b.eq('exact')&h.true_gap.abs().gt(1e-8)).sum(),
                    exact_hidden_0025=(b.eq('exact')&h.true_gap.abs().ge(.025)).sum(),
                    exact_hidden_above=(b.eq('exact')&h.true_gap.gt(1e-8)).sum(),
                    exact_hidden_below=(b.eq('exact')&h.true_gap.lt(-1e-8)).sum()))
    save(pd.DataFrame(count),'rounding_counts')
    return a


def seasonality(x):
    rows=[]
    for k,g in x[x.release.str.startswith('core')].groupby('release'):
        for part,h in regimes(g):
            choices=[('all',h),('Q1',h[h.month<=3]),('ex_Jan',h[h.month!=1]),('ex_Q1',h[h.month>3])]
            choices+=[(f'{m:02}',a) for m,a in h.groupby('month')]
            for name,a in choices:
                s=a.surprise
                rows.append(dict(release=k,part=part,reference=name,n=len(a),beats=(s>0).sum(),
                             misses=(s<0).sum(),exact=(s==0).sum(),beat_frequency=(s>0).mean(),
                             mean_surprise=s.mean(),median_surprise=s.median(),**call_dates(a),
                             dates=' '.join(f'{r.time_utc:%Y-%m-%d}({r.surprise:+.1f})' for r in a.itertuples())
                             if name in ('01','12','Q1') else ''))
    save(pd.DataFrame(rows),'seasonality')


def revisions():
    d=read('vintage_cells')
    d=d[d['query'].str.startswith('rev_')]
    rows=[]
    for (series,key),g in d.groupby(['series','query']):
        year=int(key[-4:])
        assert g.vintage.nunique()==2
        v=g.pivot(index='period',columns='vintage',values='value')
        annual=pd.period_range(f'{year-2}-12',f'{year-1}-12',freq='M').astype(str)
        v=100*v.reindex(annual).pct_change(fill_method=None)
        for period,r in v.iloc[1:].iterrows():
            jan,feb=r.iloc[0],r.iloc[1]
            rows.append(dict(release='core_m' if series=='CPILFESL' else 'headline_m',period=period,
                       reset=year,before_vintage=v.columns[0],after_vintage=v.columns[1],jan=jan,feb=feb,
                       delta=feb-jan,before=tenth(jan),after=tenth(feb)))
    a=pd.DataFrame(rows)
    first=read('release_precision')[['release','period','time_utc','actual','unrounded','consensus']]
    a=a.merge(first,how='left',on=['release','period'],validate='one_to_one')
    a['month']=a.period.str[-2:].astype(int)
    a['changed']=a.after.ne(a.before).where(a.delta.notna())
    a['first_side']=np.sign(a.actual-a.consensus)
    a['feb_side']=np.sign(a.after-a.consensus)
    save(a,'seasonal_revision_events')
    rows=[]
    for k,g in a[a.time_utc.dt.year.ge(2010)&a.delta.notna()].groupby('release'):
        for part,h in regimes(g.assign(year=g.time_utc.dt.year)):
            for m,b in [('all',h),('Q1',h[h.month<=3])]+[(f'{i:02}',z) for i,z in h.groupby('month')]:
                j=b[b.first_side.notna()]
                rows.append(dict(release=k,part=part,reference=m,n=len(b),mean=b.delta.mean(),
                            median=b.delta.median(),mean_abs=b.delta.abs().mean(),min=b.delta.min(),max=b.delta.max(),
                            increased=(b.after>b.before).sum(),decreased=(b.after<b.before).sum(),
                            paired=len(j),first_mismatch=j.before.ne(j.actual).sum(),
                            changed_survey_class=j.first_side.ne(j.feb_side).sum(),
                            opposite=(j.first_side*j.feb_side<0).sum(),
                            ties_created=((j.first_side!=0)&(j.feb_side==0)).sum(),
                            ties_lost=((j.first_side==0)&(j.feb_side!=0)).sum()))
    save(pd.DataFrame(rows),'seasonal_revisions')


def forecasts(a):
    v=read('dated_nowcasts').query('not live').drop(columns=['time_utc','source','live'])
    f=a.merge(v,on=['release','period'],validate='one_to_many')
    assert (f.time_utc==f.target_utc).all()
    f['gap']=f.nowcast-f.consensus
    f['print_error']=f.nowcast-f.actual
    f['poll_error']=f.consensus-f.actual
    f['raw_winner']=[agreement(r.nowcast,r.consensus,r.actual) for r in f.itertuples()]
    f['rounded_winner']=[agreement(tenth(r.nowcast),r.consensus,r.actual) for r in f.itertuples()]
    f['true_winner']=[agreement(r.nowcast,r.consensus,r.unrounded) if pd.notna(r.unrounded) else None for r in f.itertuples()]
    f['signal']=np.sign(f.gap.round(10))
    return f


def winner(x):
    return {'model':int(x.eq('nowcast').sum()),'poll':int(x.eq('poll').sum()),'tie':int(x.eq('equal').sum())}


def cleveland(f):
    a=f[f.release!='gdp'].copy()
    a['disagree']=a.gap.abs()>=.05-1e-10
    a['t_minus_one']=a.age_days.eq(1)
    save(a[['release','time_utc','period','year','stage','vintage','age_days','nowcast','consensus','gap','actual',
            'unrounded','disagree','t_minus_one','raw_winner','rounded_winner','true_winner']],'cleveland_events')
    rows=[]
    for (k,stage),g in a.groupby(['release','stage']):
        for name,x in [('as_available',g),('T-1',g[g.t_minus_one])]:
            if stage=='day26' and name=='T-1':
                continue
            for part,h in regimes(x,True):
                big=h[h.disagree]
                for side in ([0,-1,1] if name=='as_available' and stage=='final' and not part.isdigit() else [0]):
                    b=big if not side else big[big.signal==side]
                    rows.append(dict(release=k,stage=stage,clock=name,part=part,side=side,matched=len(h),
                              all_model_mae=h.print_error.abs().mean(),all_poll_mae=h.poll_error.abs().mean(),
                              n=len(b),**winner(b.raw_winner),**{'rounded_'+k:v for k,v in winner(b.rounded_winner).items()},
                              **{'true_'+k:v for k,v in winner(b.true_winner).items()},
                              model_bias=b.print_error.mean(),poll_bias=b.poll_error.mean(),
                              model_mae=b.print_error.abs().mean(),poll_mae=b.poll_error.abs().mean(),
                              right=(b.signal*b.surprise>0).sum(),wrong=(b.signal*b.surprise<0).sum(),
                              on_poll=b.surprise.eq(0).sum(),**call_dates(b)))
    save(pd.DataFrame(rows),'cleveland_winners')


def gdp(f):
    g=f[f.release.eq('gdp')].copy()
    g['paired']=g.duplicated(['period','stage'],keep=False)
    assert g[g.series=='new_york'].paired.all()
    g['raw_right']=g.surprise*g.signal>0
    save(g[['time_utc','period','year','series','stage','vintage','age_days','nowcast','gap','actual','consensus',
         'unrounded','print_error','poll_error','paired','raw_right','raw_winner']],'gdp_events')
    rows=[]
    for (name,stage),b in g.groupby(['series','stage']):
        for sample,h in [('own',b),('both',b[b.paired])]:
            for part,d in regimes(h,True):
                e,p=d.print_error,d.poll_error
                rows.append(dict(series=name,stage=stage,sample=sample,part=part,n=len(d),bias=e.mean(),
                              median_bias=e.median(),mae=e.abs().mean(),rmse=np.sqrt(e.pow(2).mean()),
                              poll_bias=p.mean(),poll_mae=p.abs().mean(),poll_rmse=np.sqrt(p.pow(2).mean()),
                              above_actual=(e>0).sum(),below_actual=(e<0).sum(),right=d.raw_right.sum(),
                              wrong=(d.surprise*d.signal<0).sum(),flat=d.signal.eq(0).sum(),exact=d.surprise.eq(0).sum(),
                              **winner(d.raw_winner),**call_dates(d)))
    save(pd.DataFrame(rows),'gdp_bias')


def pce_news(x):
    f=read('features')
    a=x[x.release.str.startswith('pce')].copy()
    a=a.rename(columns={'surprise':'pce_surprise'})
    for key in ['cpi','ppi']:
        d=f[f.series.eq(key+'_news')].set_index('period')
        a[key+'_time']=a.period.map(d.time_utc)
        a[key+'_news']=a.period.map((d.actual-d.consensus).round(10)).where(a[key+'_time']<a.time_utc)
    # Also report annual-to-annual and monthly-to-annual. The test in the
    # family and both frozen input rules use monthly CPI news throughout.
    c=x[x.release.eq('core_y')].set_index('period')
    a['cpi_y_news']=a.period.map(c.surprise).where(a.period.map(c.time_utc)<a.time_utc)
    a['both_out']=(a.cpi_time<a.time_utc)&(a.ppi_time<a.time_utc)
    a['both_surveyed']=a.cpi_news.notna()&a.ppi_news.notna()
    save(a,'pce_news_events')
    rows=[]
    for k,g in a.groupby('release'):
        for field in (['cpi_news','ppi_news','cpi_y_news'] if k=='pce_y' else ['cpi_news','ppi_news']):
            for label,d in [('available',g),('both_out',g[g.both_out]),('both_polled',g[g.both_surveyed])]:
                for part,h in regimes(d[d[field].notna()]):
                    for side in ['all','off_poll','above','below','exact']:
                        direction=np.sign(h[field])
                        mask={'all':direction.notna(),'off_poll':direction.ne(0),'above':direction.gt(0),
                              'below':direction.lt(0),'exact':direction.eq(0)}[side]
                        b=h[mask]
                        v=b.pce_surprise
                        rows.append(dict(release=k,input=field,sample=label,part=part,side=side,n=len(b),
                                    above=v.gt(0).sum(),below=v.lt(0).sum(),exact=v.eq(0).sum(),
                                    same=(v*b[field]>0).sum(),opposite=(v*b[field]<0).sum(),
                                    mean=v.mean(),mae=v.abs().mean(),**call_dates(b)))
    save(pd.DataFrame(rows),'pce_transfer')


def questions():
    x=targets()
    a=precision(x)
    seasonality(x)
    revisions()
    f=forecasts(a)
    cleveland(f)
    gdp(f)
    pce_news(x)


if __name__=='__main__':
    questions()
