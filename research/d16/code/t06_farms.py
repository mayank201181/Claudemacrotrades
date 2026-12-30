"""Supplement to missing old index weights. Fixed farm allocation from prior January.

A mechanical counterfactual, not index mandates. Use quoted nearby marks and
supplemental index traders' net lots. Relative drift is frozen *before* lead
returns for the anticipation comparison. Separately report ex post position changes.
"""
from functools import lru_cache
import pandas as pd
import numpy as np
from t06_inputs import DIR,O
from t06_calendar import calendar,GRID
from t06_weights import CIT,MK,generic
from common import END


@lru_cache(None)
def interests():
    out=[]
    codes={m.get('cftc',m.get('cot')):a for a,m in MK.items() if 'cftc' in m or 'cot' in m}
    for year in range(2009,2027):
        f='legacy09' if year==2009 else f'disagg{year}'
        raw=pd.read_csv(DIR/(f+'.zip'),encoding='latin-1',dtype=str,usecols=[2,3,7])
        raw.columns=['date','code','oi']
        raw['asset']=raw.code.str.strip().map(codes)
        raw['date']=pd.to_datetime(raw.date)
        raw['oi']=pd.to_numeric(raw.oi,errors='coerce')
        raw=raw[raw.asset.notna()&raw.date.dt.month.eq(12)&(raw.date<=pd.Timestamp(year,12,23))]
        latest=raw[raw.date==raw.date.max()]
        assert not latest.asset.duplicated().any()
        out.append(latest.assign(year=year+1))
    return pd.concat(out).rename(columns={'date':'date_oi','oi':'futures_oi'})


def run():
    clocks=calendar()
    farm=CIT.pivot(index='date',columns='sym',values='net')
    px=generic().reindex(columns=farm.columns)
    lots=pd.Series({a:MK[a]['unit']*MK[a]['size'] for a in farm.columns})
    rows=[]
    for year,sub in clocks.groupby('year'):
        start=min(pd.to_datetime(sub.d0))
        finish=max(pd.to_datetime(sub.d4))
        old=farm.loc[f'{year-1}-01'].index[-1]
        oldpx=px.loc[old]*lots
        oldnet=farm.loc[old]
        yearmark=min(sub.year_close.min(),END)
        before=farm.index[farm.index<start][-1] if year<2027 else pd.NaT
        after=farm.index[farm.index>=finish][0] if year<2027 else pd.NaT
        if year<2027:
            assert (start-before).days<=8 and (after-finish).days<=8
        for r in sub.itertuples():
            for tag,asof in [('before lead',r.lead_start),('December',yearmark)]:
                current=px.loc[asof]*lots
                usable=(oldpx>0)&(oldnet>0)&(current>0)
                oldvalue=(oldnet*oldpx).where(usable)
                nowvalue=(oldnet*current).where(usable)
                target=oldvalue/oldvalue.sum()
                drift=nowvalue/nowvalue.sum()
                delta=(target-drift)*nowvalue.sum()/current
                for a in farm.columns:
                    rows.append(dict(year=year,clock=r.index,asset=a,mark=tag,asof=asof,prior_Jan=old,
                                    markets=int(usable.sum()),prior_net=oldnet.get(a),prior_USD_lot=oldpx[a],
                                    current_USD_lot=current[a],target_pct=100*target[a],drifted_pct=100*drift[a],
                                    counterfactual_lots=delta[a],report_pre=before,report_post=after,
                                    observed_delta=farm.at[after,a]-farm.at[before,a] if year<2027 else np.nan))
    x=pd.DataFrame(rows)
    oi=interests()
    oi.to_csv(O/'t06_oi.csv',index=False)
    x=x.merge(oi,on=['year','asset'],how='left',validate='many_to_one')
    # Use OI scale for December only. No OI information enters the earlier sign.
    x['proxy_pct_oi']=100*x.counterfactual_lots.where(x.mark.eq('December'))/x.futures_oi
    x['observed_pct_oi']=100*x.observed_delta/x.futures_oi
    x.to_csv(O/'t06_farms.csv',index=False,float_format='%.8g')
    print(oi.groupby('year').size().to_dict())
    print(x.groupby(['clock','mark']).agg({'observed_delta':'count','counterfactual_lots':'count'}))
    return x


if __name__=='__main__':
    run()
