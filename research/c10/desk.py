"""Desk benchmark. Keep its calendar assumptions separate from certified model rows."""
from data import *
def replicate():
    ops=operations()
    dates=pd.DatetimeIndex(ops.loc[ops.side.eq('buy'),'date'].unique()).sort_values()
    cut=boundaries()[1]
    rows=[]
    for name,prices in [('Yahoo',yahoo().close),('H10',h10()),('NY',bars(ops).close)]:
        idx=prices.index
        events=prices.index.isin(dates)
        y=pd.Series(events.astype(int),index=idx).rolling(5).max().shift(-5)
        for strict in [False,True]:
            p=trailing(prices,dates.intersection(idx),strict=strict)
            for edge,mask in [('complete',y.notna()),('certified',idx.to_series().shift(-5)<=cut),('quiet_tail',np.ones(len(idx),bool))]:
                eligible=(idx.year>=2022)&mask&p.regime.eq(1)
                near=p.near.eq(1)
                for scale in [1,np.sqrt(5)]:
                    fast=(p.move5_pct>=2)|(p.move5_sd>=1.5*scale)
                    counts={}
                    for k,v in [('all',True),('near',near),('near_fast',near&fast),('near_slow',near&~fast),('fast_far',~near&fast)]:
                        z=eligible&v
                        counts[k+'_n']=int(z.sum())
                        counts[k+'_hits']=int(y[z].sum())
                    ep=events&(pd.Series(events.astype(int),index=idx).shift(1).rolling(20).sum()==0)&(idx.year>=2022)
                    positions=np.flatnonzero(ep)
                    bj=idx.searchsorted(read('boj.csv').index)
                    rows.append(dict(feed=name,strict_prior=strict,end_rule=edge,sd_multiplier=scale,**counts,
                        episodes=len(positions),boj_episodes=int((abs(positions[:,None]-bj)<=2).any(axis=1).sum()),inference='descriptive only, n = episodes'))
    out=pd.DataFrame(rows)
    out.to_csv(ROOT/'desk.csv',index=False)
    print(out[out.end_rule.eq('complete')].to_string(index=False))
if __name__=='__main__':replicate()
