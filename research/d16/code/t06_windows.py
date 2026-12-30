"""Price, same-sector and nearby-minus-next moves on common index sessions."""
from io import BytesIO
from zipfile import ZipFile
import pandas as pd
import numpy as np
import common as c
from t06_inputs import DIR,O
from t06_weights import MK,generic
from t06_calendar import GRID,calendar

FILES={'Brent(CO)':'BRN','Coffee(KC)':'KC','Copper':'HG','Corn(C)':'ZC','Crudeoil':'CL',
       'Gold':'GC','Heatingoil(HO)':'HO','Naturalgas':'NG','Silver(SI)':'SI',
       'Soybeans(S)':'ZS','Sugar(SB)':'SB','Wheat(W)':'ZW'}
EXTRA=pd.to_datetime(['2012-10-29','2012-10-30','2018-12-05','2025-01-09'])
DATES=GRID.union(EXTRA)
HIST=DATES[(DATES>='2008-01-02')&(DATES<='2026-02-27')]
CURRENT=GRID[(GRID>='2025-10-01')&(GRID<=c.END)]
CUTS={'w5':0,'w21':0,'ma50':0,'ma200':0,'rv':1,'y5':0,'y21':0}
LEGS=['lead_dec','lead_jan','lead10','roll5','lag10']


def prices():
    f=generic().reindex(HIST).drop(columns='CC')
    n=pd.DataFrame(index=HIST)
    ends=[]
    with ZipFile(DIR/'curve.zip') as z:
        for name,a in FILES.items():
            k,=[s for s in z.namelist() if s.endswith('/data/raw/'+name+'.csv')]
            raw=pd.read_csv(BytesIO(z.read(k)),usecols=[0,1,2])
            raw.columns=['date','first','second']
            raw.date=pd.to_datetime(raw.date,format='%d/%m/%Y',errors='coerce')
            raw=raw[raw.date.between(HIST[0],HIST[-1])].set_index('date')
            assert raw.index.is_unique
            f[a]=raw['first']
            n[a]=raw['second']
    for b,tape in [('nearby',f),('next',n)]:
        for a,x in tape.items():
            ends.append(dict(asset=a,leg=b,source='carry' if a in FILES.values() else 'Yahoo',
                             start=x.first_valid_index(),last_used=x.last_valid_index(),
                             blanks=int(x.isna().sum()),expected=len(x)))
    pd.DataFrame(ends).to_csv(O/'t06_coverage.csv',index=False)
    return f,n


def move(x,a,b,bp=False):
    if a not in x.index or b not in x.index: return np.nan
    part=x.loc[a:b]
    if len(part)==0 or part.isna().any(): return np.nan
    return 100*(part.iloc[-1]-part.iloc[0] if bp else part.iloc[-1]/part.iloc[0]-1)


def states(x,pre,prior_year):
    state=c.state(x,early=True).loc[pre].to_dict()
    y=c.y2()
    for tape,rate,prefix in [(x,False,'w'),(y,True,'y')]:
        last=tape.index[tape.index<pre][-1] if rate else pre
        turn=tape.index[tape.index.year==prior_year][-1]
        for k in [5,21]:
            j=tape.index.get_loc(last)
            start=tape.index[j-k]
            key=prefix+str(k)
            state[key+'_from']=start
            state[key+'_to']=last
            if start<turn<last:
                state[key+'_dec']=move(tape,start,turn,rate)
                state[key+'_jan']=move(tape,turn,last,rate)
    return state


def panels():
    clocks=calendar()
    assert len(clocks)==36
    f,n=prices()
    current=generic().reindex(CURRENT)
    proxy=pd.read_csv(O/'t06_farms.csv')
    prior=proxy[proxy.mark=='before lead'].set_index(['clock','year','asset']).counterfactual_lots
    actual=proxy[proxy.mark=='December'].set_index(['clock','year','asset']).observed_pct_oi
    est=pd.read_csv(O/'t06_annual.csv').set_index(['year','asset']).weight_only_pct_oi
    rows=[]
    for r in clocks.itertuples():
        a,b,d,e,g=r.lead_start,r.year_close,r.pre,pd.Timestamp(r.d4),r.lag_end
        horizons=dict(lead_dec=(a,b),lead_jan=(b,d),lead10=(a,d),roll5=(d,e),lag10=(e,g))
        spans={k:(u,v) for k,(u,v) in horizons.items() if v<=c.END}
        for sym in f:
            x=f[sym] if r.year<2027 else current[sym]
            day=d if r.year<2027 else c.END
            idx=(r.index,r.year,sym)
            row=dict(clock=r.index,year=r.year,asset=sym,sector=MK[sym]['group'],date=r.d0,pre=day,
                     ag_before_lead_lots=prior.get(idx),ag_observed_pct_oi=actual.get(idx),
                     model_oi_pct=est.get((r.year,sym)),**states(x,day,r.year-1))
            for h,(u,v) in spans.items():
                row[h]=move(x,u,v)
                if sym in n: row[h+'_next']=move(n[sym],u,v)
            if r.year==2027: row['partial_lead']=move(x,a,c.END)
            rows.append(row)
    p=pd.DataFrame(rows)
    for h in LEGS+['partial_lead']:
        peers=p.groupby(['clock','year','sector'])[h]
        count=peers.transform('size')-1
        peer_mean=(peers.transform('sum')-p[h])/count
        full=peers.transform('count')==count+1
        p[h+'_sector']=(p[h]-peer_mean).where(full&(count>0))
        if h in LEGS: p[h+'_curve']=p[h]-p[h+'_next']
    p.to_csv(O/'t06_windows.csv',index=False,float_format='%.7g')
    return p


def stats(x):
    z=x.dropna()
    return {'n':len(z),'up':int((z>0).sum()),'up_pct':100*(z>0).mean(),
            'median':z.median() if len(z) else np.nan}


def compare(p):
    rows=[]
    matches=[]
    for (clock,a),g in p.groupby(['clock','asset']):
        past=g[g.year<2027]
        current=g[g.year==2027].iloc[0]
        q=c.nearest(past,current)
        matches.append(q.assign(rank=range(1,len(q)+1)))
        for key,value in CUTS.items():
            for label,mask in [('above',past[key]>value),('at_or_below',past[key]<=value)]:
                for h in ['roll5','roll5_sector','roll5_curve','lag10','lag10_sector','lag10_curve']:
                    rows.append(dict(clock=clock,asset=a,variable=key,bucket=label,horizon=h,
                                     current=current[key],**stats(past.loc[mask,h]),
                                     **{'all_'+k:v for k,v in stats(past[h]).items()}))
    pd.DataFrame(rows).to_csv(O/'t06_splits.csv',index=False,float_format='%.6g')
    pd.concat(matches).to_csv(O/'t06_nearest.csv',index=False,float_format='%.7g')
    comparisons=[]
    p=p[p.year<2027]
    for (clock,a),g in list(p.groupby(['clock','asset']))+[((clock,'pool'),g) for clock,g in p.groupby('clock')]:
        for predictor in ['ag_before_lead_lots','model_oi_pct','ag_observed_pct_oi']:
            for side in [1,-1]:
                mask=g[predictor]*side>0
                for leg in LEGS:
                    for ext in ['','_sector','_curve']:
                        h=leg+ext
                        eligible=g[predictor].notna()
                        comparisons.append(dict(clock=clock,asset=a,condition=predictor,
                            side='buy' if side==1 else 'sell',horizon=h,
                            **stats(side*g.loc[mask,h]),
                            **{'base_'+k:v for k,v in stats(side*g.loc[eligible,h]).items()},
                            **{'all_'+k:v for k,v in stats(side*g[h]).items()}))
    pd.DataFrame(comparisons).to_csv(O/'t06_comparisons.csv',index=False,float_format='%.6g')


if __name__=='__main__':
    p=panels()
    compare(p)
    print(p.groupby('clock')[['roll5','roll5_sector','roll5_curve']].count())
