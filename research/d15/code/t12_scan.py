"""§12. D0 / +1 / +2 only. Equal status is never inferred from an overlapping name."""
from functools import lru_cache

import numpy as np
import pandas as pd

from common import D, END, state, nearest
from t12_get import TMP, BENCH
from t12_market import ledger, quotes, market, COUNTRY

# Industry judgement, fixed without consulting event returns. Everything else is adjacent exposure.
DIRECT = {
    'smartphones':'005930.KS 6758.T 2357.TW AAPL',
    'geodata':'035420.KS 9474.T GRMN',
    'lidar':'OUST',
    'chip tools':'8035.T LRCX 240810.KQ',
    'private capital':'BX',
    'vision':'6701.T 3454.TW MSI',
    'naval electronics':'6814.T',
    'construction':'000720.KS 1802.T 3703.TW FLR',
    'telecom':'030200.KS 9432.T 2412.TW VZ',
    'radar':'272210.KS 6503.T RTX',
    'financial data':'8697.T ICE',
    'chemical engineering':'028050.KS 1963.T 9933.TW FLR',
    'oil':'1605.T XOM',
    'finance':'',
    'optics':'7751.T 3008.TW COHR',
    'IT services':'018260.KS 6702.T 6214.TW ACN',
    'drug services':'1789.TW TMO CRL',
    'genomics':'038290.KQ 4195.TW AZTA',
    'memory':'000660.KS 005930.KS 2408.TW 2344.TW MU'
}
HORIZONS = ['D0','D1','D2']
FEATURES = {'w5':0,'w21':0,'ma50':0,'ma200':0,'rv':1,'y5':0,'y21':0,'pos':0,'pctile':50}


@lru_cache(None)
def market_panel(sym):
    code=market(sym)
    s=quotes(sym)[0]
    # Add one empty row to carry 28 Dec state into the pending, after-close observation.
    idx=s.index.append(pd.DatetimeIndex([END+pd.Timedelta(days=1)]))
    s=s.reindex(idx)
    q=state(s,early=(code!='XNYS')).shift()
    q['date']=q.index
    q['start']=q.date.shift()
    q['prior']=s.shift()
    for i,name in enumerate(HORIZONS):
        end=q.date.shift(-i)
        valid=s.rolling(i+2).count().shift(-i).eq(i+2) & end.dt.year.eq(q.start.dt.year)
        q[name]=((s.shift(-i)/s.shift()-1)*100).where(valid)
        q[name+'_date']=end.where(end<=END)
    return q.loc['2021':]


@lru_cache(None)
def ordinary(sym):
    x=market_panel(sym)
    vals={}
    for key in HORIZONS:
        a=x[key].dropna()
        vals[key+'_base_n']=len(a)
        vals[key+'_base_up']=int(a.gt(0).sum())
        vals[key+'_base_med']=a.median()
    return vals


def choose(sym,role,case,group,report,us,asia,industry):
    m=market_panel(sym)
    country=COUNTRY[market(sym)]
    first=pd.Timestamp(us if country=='US' else asia)
    row=m.loc[first:].iloc[0].to_dict()
    assert row['date']>=first
    row.update(ordinary(sym))
    row.update(symbol=sym,role=role,case=case,batch=group,report=report,
               country=country,industry=industry,pending=group=='C')
    return row


def sample(companies,extra=False):
    out=[]
    for wave in companies.itertuples():
        items=[(wave.ticker,'issuer'),(wave.second_line,'second listing'),(wave.affiliate_only,'affiliate')]
        rivals=DIRECT[wave.industry].split()
        items.extend((sym,'rival' if sym in rivals else 'adjacent') for sym in wave.peer_symbols.split())
        for sym,role in items:
            if sym:
                out.append(choose(sym,role,wave.case,wave.batch,wave.reported,wave.us_from,wave.asia_from,wave.industry))
    for wave in companies.drop_duplicates(['batch','reported']).itertuples():
        for sym in BENCH:
            out.append(choose(sym,'benchmark',wave.batch,wave.batch,wave.reported,wave.us_from,wave.asia_from,'broad'))
    df=pd.DataFrame(out)
    cols=['batch','case','report','industry','role','symbol','country','pending','start','date','prior',
          'D0','D1','D2','D0_date','D1_date','D2_date']
    df=df[cols+[c for c in df.columns if c not in cols]]
    assert df.loc[df.pending,HORIZONS].isna().all().all()
    assert not df.duplicated(['case','report','role','symbol']).any()
    assert df.loc[~df.pending,'D2_date'].dt.year.eq(df.loc[~df.pending,'start'].dt.year).all()
    return df


def groups(x):
    g=x[x.role.eq('issuer')]
    yield 'Issuer',g
    yield 'Issuer ex Hesai',g[g.batch.ne('H')]
    yield '1260H issuer',g[~g.batch.isin(['X','L'])]
    yield 'Investment ban issuer',g[g.batch.isin(['X','L'])]
    peers=x[x.role.eq('rival')].drop_duplicates(['batch','symbol','date'])
    yield 'Rivals',peers
    yield 'Adjacent exposure',x[x.role.eq('adjacent')].drop_duplicates(['batch','symbol','date'])
    for country in ('KR','JP','TW','US'):
        yield 'Rivals '+country,peers[peers.country.eq(country)]
    for sym in BENCH:
        yield sym,x[x.symbol.eq(sym)]


def summary(x):
    aggregate=[]
    splits=[]
    neighbours=[]
    for name,full in groups(x):
        group=full[~full.pending].copy()
        current=full[full.pending]
        for _,r in current.iterrows():
            top=nearest(group,r)
            top['target']=r.symbol
            top['rank']=np.arange(len(top))+1
            top['sample']=name
            neighbours.append(top)
        # A ticker enters the all-date comparison once even if it appears in several waves.
        universes=[market_panel(s).iloc[:-1] for s in group.symbol.unique()]
        if not universes:
            continue
        pool=pd.concat(universes,ignore_index=True)
        for label in HORIZONS:
            a=group.dropna(subset=[label])
            raw=a[label]
            b=pool[label].dropna()
            up=int(raw.gt(0).sum())
            # Chance of at least this many advances assuming independent, symbol-specific frequencies.
            probs=np.array([1.])
            for p in a[label+'_base_up']/a[label+'_base_n']:
                probs=np.convolve(probs,[1-p,p])
            parent=dict(sample=name,horizon=label,n=len(a),up=up,median_pct=raw.median(),
                        base_up=int(b.gt(0).sum()),base_n=len(b),base_med_pct=b.median(),
                        waves=a.batch.nunique(),rough_chance_ge=probs[up:].sum(),
                        rough_chance_le=probs[:up+1].sum())
            aggregate.append(parent)
        for feature,cut in FEATURES.items():
            split=[(f'>{cut}',lambda s:s.gt(cut)),(f'<={cut}',lambda s:s.le(cut)),('unknown',lambda s:s.isna())]
            for side,test in split:
                cases=group[test(group[feature])]
                controls=pool[test(pool[feature])]
                for key in HORIZONS:
                    a=cases.dropna(subset=[key])
                    b=controls[key].dropna()
                    allcases=group[key].dropna()
                    splits.append(dict(sample=name,feature=feature,side=side,horizon=key,
                              n=len(a),up=int(a[key].gt(0).sum()),median_pct=a[key].median(),
                              base_n=len(b),base_up=int(b.gt(0).sum()),base_med_pct=b.median(),
                              all_n=len(allcases),all_up=int(allcases.gt(0).sum()),all_med_pct=allcases.median(),
                              rows=' '.join(i.batch+'/'+i.symbol for i in a.itertuples())))
    for target in (pd.DataFrame(aggregate),pd.DataFrame(splits)):
        assert (target.up<=target.n).all()
    pd.DataFrame(aggregate).to_csv(D/'t12_comparison.csv',index=False,float_format='%.6f')
    pd.DataFrame(splits).to_csv(D/'t12_splits.csv',index=False,float_format='%.6f')
    pd.concat(neighbours).to_csv(D/'t12_nearest.csv',index=False,float_format='%.6f')


def run():
    data=ledger()
    primary=sample(data)
    primary.to_csv(D/'t12_reactions.csv',index=False,float_format='%.6f')
    other=pd.read_csv(D/'t12_followups.csv')
    extra=other.merge(data.drop(columns=['reported','us_from','asia_from','evidence','report_type']),on='batch')
    follow=sample(extra,True)
    follow.to_csv(D/'t12_later_dates.csv',index=False,float_format='%.6f')
    summary(primary)
    print(primary.loc[primary.role.eq('issuer'),['case','batch','symbol','date','D0','D1','D2','w5','w21','ma200','rv']].round(3).to_string(index=False))
    print('unknowns',primary.loc[~primary.pending & primary.D2.isna(),['role','symbol','date','D0','D1','D2']])


if __name__=='__main__':
    run()
