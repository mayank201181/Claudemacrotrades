"""Jointly rank archived and recent history for each currently observable instrument.
Pre-signal state ends one mark before formation. The forward path starts at formation.
"""
from t12 import *
from condition import market,prelegs
from states import conditions,nearest
from markets import treasury
def form():
    z=pd.read_csv(T/'12_paths.csv',parse_dates=['date'])
    curr=pd.read_csv(T/'12_current.csv',parse_dates=['date'])
    buckets=[];targets=[];turns=[]
    for asset,g in z.groupby('asset',sort=False):
        symbol=g.symbol.iloc[0]
        x,st,_=market(asset)
        pre=st.shift().copy()
        pre['state_date']=x.index.to_series().shift()
        old=g.join(pre,on='date')
        assert (old.state_date<old.date).all()
        buckets.append(old)
        active=curr[curr.asset==asset]
        if len(active):
            asof=active.date.iloc[0]
            t=st.loc[asof]
            targets.append(dict(as_of=asof,asset=asset,symbol=symbol,location=active.location.iloc[0],**t.to_dict()))
        for v,row in old[old.state_date.dt.month<=2].iterrows():
            for field,n in [('week',5),('month',21)]:
                record=dict(asset=asset,date=row.date)
                turns.extend(prelegs(record,row,x,field,row.state_date,n,'pct'))
                turns.extend(prelegs(record,row,treasury()['2y'],'y2w' if n==5 else 'y2m',row.yield_date,n,'bp'))
    df=pd.concat(buckets,ignore_index=True)
    write(df[['date','asset','state_date','week','month','ma50','ma200','rv','yield_date','y2w','y2m','net','change','pctile','published','position']],'pre')
    t=pd.DataFrame(targets)
    write(t,'active')
    write(pd.DataFrame(turns),'pre_turns')
    return df,t

def ranking(z,targets):
    sets=[]
    for _,t in targets.iterrows():
        g=z[z.symbol==t.symbol].set_index('date')
        assert g.index.is_unique and (g.index<t.as_of).all()
        for label,pool in [('December low',g[g.dec&g.low]),('other low',g[~g.dec&g.low]),('all December',g[g.dec])]:
            if len(pool)<1:continue
            result=nearest(pool,t,scale=g[g.dec] if label!="other low" else pool).reset_index()
            if len(result):
                result['rank']=np.arange(1,len(result)+1)
                result['set']=label
                result['as_of']=t.as_of
                sets.append(result)
    m=pd.concat(sets,ignore_index=True)
    write(m[['symbol','as_of','set','rank','asset','date','state_date','blocks','distance','week','month','ma50','ma200','rv','y2w','y2m','net','change','pctile','d5_date','d5','d20_date','d20']],'closest')
    print('targets',len(targets),'n neighbours',len(m))
def split(z):
    # Cut in the same way on both matched control sets.
    rows=[]
    for cls,g in masks(z):
        if cls not in ['all','equity','FX','bond','bond abroad','commodity','bitcoin','metals','non-equity']:continue
        for key,mask in conditions(g):
            b=g[mask]
            for h in (5,20):
                rows.append(summarize(b,cls,h,key))
    write(pd.DataFrame(rows),'pre_matches')
if __name__=='__main__':
    z,t=form();ranking(z,t);split(z)
