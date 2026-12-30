"""Descriptive matched reference returns. No price joins before the t06_freeze ledger."""
import holidays
import pandas as pd
from common import D, AUDIT, END, state, nearest
from market import fx, bis, quotes, hours
from t06_freeze import admission, records

TMP=D/'.cache/t06'
NAMES={0:'D0',1:'D1',2:'D2',20:'D20'}
SPLITS={'w5':0,'w21':0,'ma50':0,'ma200':0,'y5':0,'y21':0,'rv':1,'pos':0,'pctile':50}


def country(code):
    x=fx(code)
    hi=records(x)
    # Primary state is the last 3 sessions and D0. The future-only screen is ex-post.
    past=hi.rolling(4).max().eq(1)
    upcoming=hi.shift(-3).rolling(3).max().eq(1)
    f=state(x,'095741' if code=='MXN' else None,early=True)
    f=f.shift()
    f['code']=code
    f['date']=f.index
    f['pre']=x.index.to_series().shift()
    f['prior_or_same']=past
    f['later_only']=upcoming & ~past
    f['start']=x.shift()
    f['source']=quotes(code).source
    for h,w in NAMES.items():
        last=f.date.shift(-h)
        # All matched windows use non-year-crossing paths. None of the five candidate paths crosses.
        complete=x.rolling(h+2).count().shift(-h).eq(h+2) & last.dt.year.eq(f.pre.dt.year)
        f[w]=((x.shift(-h)/x.shift()-1)*100).where(complete)
        f[w+'_end']=last.where(complete)
    return f.loc['1997':]


def run():
    q=admission()
    v=q[q.near].copy()
    assert len(v)==5 and v.primary.sum()==2
    events=[];splits=[];marks=[];near=[];base=[]
    policy=bis('CBPOL')
    for code,g in v.groupby('ccy'):
        f=country(code)
        p=policy[code]
        # The seven-day window uses the last published level before and the daily BIS effective series.
        for dt in AUDIT:
            price=quotes(code).reindex([dt]).iloc[0]
            marks.append(dict(ccy=code,date=dt,fx=price.mark,source=price.source,policy=p.get(dt),
                              policy_last=p.last_valid_index()))
        for row in g.itertuples():
            date=pd.Timestamp(row.session)
            r=f.loc[date].to_dict()
            members='prior_or_same' if r['prior_or_same'] else 'later_only'
            assert r[members]
            sample=f[f[members]]
            r.update(speaker=row.speaker,tier=row.tier,role=row.role,matched_on=members)
            calendar=holidays.country_holidays(code[:2])
            prev=date-pd.Timedelta(days=1)
            while prev.weekday()>=5 or prev in calendar:
                prev-=pd.Timedelta(days=1)
            window=p.loc[prev:date+pd.Timedelta(days=7)]
            required=pd.Index([d for d in window.index if d.weekday()<5 and d not in calendar])
            day=window.dropna()
            r['rate_coverage']=f'{required.isin(day.index).sum()}/{len(required)}'
            r['rate_prior_date']=prev
            r['rate_prior']=day.iloc[0]
            r['rate_last_date']=day.index[-1]
            r['rate_last']=day.iloc[-1]
            r['hike']=('yes' if day.diff().gt(0).any() else 'no' if required.isin(day.index).all() else 'unknown')
            r['sale']='yes 26 Jan' if code=='MXN' and date.year==2016 else 'unknown'
            for k in NAMES.values():
                observed=sample[k].dropna()
                hit=int(observed.lt(0).sum())
                r[k+'_n']=len(observed)
                r[k+'_base_fall']=hit
                r[k+'_median']=observed.median()
                r[k+'_chance_of_sign']=(observed.lt(0) if r[k]<0 else observed.ge(0)).mean()
                base.append(dict(date=date,ccy=code,horizon=k,observed_pct=r[k],base_n=len(observed),
                                 base_usd_down=hit,base_med_pct=observed.median(),base_med_abs_pct=observed.abs().median(),
                                 matched_on=members))
            events.append(r)
        if code=='IDR':
            # Provisional context as of 28 Dec, with pre-state through the preceding reference date.
            history=f[(f.prior_or_same)&(f.date<END)&f.D20.notna()].copy()
            target=f.loc[END]
            near=nearest(history,target)
            target.to_frame().T.to_csv(D/'t06_target.csv',index=False,float_format='%.5f')
    ev=pd.DataFrame(events).sort_values('date')
    nearest(ev,target).to_csv(D/'t06_ranked.csv',index=False,float_format='%.5f')
    ev.to_csv(D/'t06_cases.csv',index=False,float_format='%.5f')
    pd.DataFrame(base).to_csv(D/'t06_baselines.csv',index=False,float_format='%.5f')
    pd.DataFrame(marks).to_csv(D/'t06_marks.csv',index=False,float_format='%.5f')
    nn=pd.DataFrame(near)
    nn.to_csv(D/'t06_nearest.csv',index=False,float_format='%.5f')
    for scope,subset in [('Direct only',ev[ev.tier.eq('direct')]),('All sensitivity rows',ev)]:
        for key,bar in SPLITS.items():
            tests={f'>{bar}':subset[key].gt(bar),f'<={bar}':subset[key].le(bar),'unknown':subset[key].isna()}
            for label,take in tests.items():
                for w in NAMES.values():
                    a=subset.loc[take].dropna(subset=[w])
                    b=subset.dropna(subset=[w])
                    splits.append(dict(scope=scope,feature=key,side=label,horizon=w,n=len(a),
                                       usd_down=a[w].lt(0).sum(),median_pct=a[w].median(),
                                       all_n=len(b),all_usd_down=b[w].lt(0).sum(),all_median_pct=b[w].median(),
                                       dates=' '.join(a.date.dt.strftime('%Y-%m-%d'))))
    pd.DataFrame(splits).to_csv(D/'t06_splits.csv',index=False,float_format='%.5f')
    print(ev[['date','code','speaker','tier','matched_on','D0','D1','D2','D20','hike','rate_coverage','sale',
              'D2_n','D2_base_fall','D2_median','w5','w21','ma50','ma200','rv','y5','pos']].to_string(index=False))
    print(nn[['date','code','distance','D0','D1','D2','D20']].to_string(index=False))
    print('IDR',hours('IDR').loc[END],fx('IDR').loc[END])
    return ev,nn


if __name__=='__main__':
    run()
