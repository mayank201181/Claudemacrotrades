"""Post-freeze descriptive cells added to the SAME multiplicity adjustment.

No extra forecasting rule. Use both tails of all diagnostic distributions,
including the current rounding cell, regardless of outcomes. Keep the original
forecast signs, training panel, gates, shuffle seed and benchmark unchanged.
"""
import numpy as np
import pandas as pd
from design import placebo
from events import prior_month, survey
from sources import D,T


def extra(p):
    out=[]
    dates=[]
    # A common full-year donor pool. The conditions below describe inputs
    # and calendar states. They cannot be substituted for a silent rule.
    w=p[(p.point=='final')&(p.run=='all')&p.year.ge(2010)&p.surprise.notna()]
    for code in ['U3','AHE','NFP','ADP','JOLTS']:
        x=w[(w.release==code)&(w.model=='unbiased')].sort_values('time_utc').reset_index(drop=True)
        tests={'December':x.season==12,'January':x.season==1}
        if code=='U3':
            prior=pd.read_csv(T/'prior_vintages.csv')
            r=x.period.map(prior_month).map(prior[prior.vintage=='first'].set_index('period').rate_residual)
            for tag,keep in [('all',r.notna()),('upper',r>0),('lower',r<0),
                             ('top_quarter',r>=.025),('bottom_quarter',r<=-.025)]:
                for q,mask in [('up_0.1',x.implied_change==.1),('flat',x.implied_change==0),
                               ('down_0.1',x.implied_change==-.1)]:
                    tests[tag+'_'+q]=keep&mask
        if code=='AHE':
            sw=x.period.map(survey)
            days=(sw-x.period.map(prior_month).map(survey)).dt.days*5/7
            for d in (20,25):
                for inside in (True,False):
                    group=str(d)+'d_15th_'+str(int(inside))
                    cell=(days==d)&((sw.dt.day>=15)==inside)
                    tests[group]=cell
                    tests[group+'_December']=cell&x.season.eq(12)
                    tests[group+'_poll_0.3']=cell&x.consensus.eq(.3)
                    tests[group+'_December_poll_0.3']=cell&x.season.eq(12)&x.consensus.eq(.3)
        if code=='NFP':
            a=pd.read_csv(D/'external_events.csv').set_index('period')
            t=pd.read_csv(D/'strike_vintages.csv').set_index('period')
            for var,src in [('weather_n',a),('gov_mentions',a),('large_seen',t),('large_closed',t),('begun',t)]:
                tests[var]=x.period.map(src[var])>0
            adp=p[(p.point=='final')&(p.run=='all')&(p.release=='ADP')&(p.model=='unbiased')].set_index('period')
            earlier=x.period.map(adp.time_utc)<x.time_utc
            for k,keep in [('new',x.period>='2022-08'),('legacy',x.period<'2022-08')]:
                for sign,label in [(1,'above'),(-1,'below')]:
                    tests['adp_'+k+'_'+label]=keep&earlier&(x.period.map(adp.surprise)*sign>0)
            data=pd.read_csv(D/'features.csv')
            for sign,what in [(1,'low'),(-1,'high')]:
                a=(data[(data.target=='NFP')&data.series.isin(['initial_news','continuing_news'])]
                   .pivot(index='period',columns='series',values='actual'))
                tests['both_claims_'+what]=(x.period.map(a.initial_news)*sign>0)&(x.period.map(a.continuing_news)*sign>0)
        sels={k:z.astype(int) for k,z in tests.items() if z.sum()>=3}
        for word,sign in [('above',1),('below',-1),('no_above',1),('no_below',-1)]:
            check=x.copy()
            raw=x.surprise*sign
            check['surprise']=np.where(raw<=0,1,-1) if word.startswith('no_') else np.where(raw>0,1,-1)
            ps=placebo(check,sels)
            for (name,keep),prob in zip(sels.items(),ps):
                lab=dict(release=code,point='context',run='all',model='condition',case=name+'_'+word)
                hit=check.surprise>0
                out.append({**lab,'n':int(keep.sum()),'hits':int((hit&keep.eq(1)).sum()),'p_shuffle':prob})
                if keep.sum()<=30:
                    for j in x.index[keep.eq(1)]:
                        r=x.loc[j]
                        dates.append({**lab,'period':r.period,'time_utc':r.time_utc,'direction':word,
                                     'actual':r.actual,'consensus':r.consensus,'surprise':r.surprise,
                                     'right':int(hit.loc[j])})
    return out,dates


def price_cells():
    # A diagnostic chance check only. Shuffle each instrument's signed
    # response across BLS days within the same year, conditioning on fixed
    # package indicators. Both sides of every 3–10 event revision cell.
    from packets import split_table,strata
    from design import engine,DRAWS,SEED
    x=split_table()
    out,dates=[],[]
    for col in ['TU_m30','TY_m30','TU_m60','TY_m60','CMT2_close','CMT10_close']:
        a=x[x[col].notna()].reset_index(drop=True)
        a['surprise']=a[col]
        tests={}
        for part,name,keep in strata(a):
            if 3<=keep.sum()<=10:
                for label,sign in [('NFP',1),('U3',-1)]:
                    tests[part+'_'+name+'_'+label]=np.sign(a.NFP).astype(int)*keep.astype(int)*sign
        if not tests:
            continue
        ps=engine._permutation(a,tests,DRAWS,SEED+250)
        for (case,v),p in zip(tests.items(),ps):
            lab=dict(release='NFP',point='market',run='all',model=col,case=case)
            hit=v*a[col]>0
            out.append({**lab,'n':v.ne(0).sum(),'hits':hit.sum(),'p_shuffle':p})
            for j in a.index[v.ne(0)]:
                t=a.loc[j]
                dates.append({**lab,'period':t.period,'time_utc':t.time_utc,'direction':case.split('_')[-1],
                    'actual':t[col],'consensus':0,'surprise':t[col],'right':int(hit.loc[j])})
    return out,dates
