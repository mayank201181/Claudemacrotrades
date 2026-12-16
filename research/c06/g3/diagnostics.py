"""Measure concentration and reference-risk sensitivity on the default public example only."""
from collections import Counter
import json
import numpy as np

from books import book,common,changes
from joint import scores

def sensitivity():
    symbols=['SPX','US10Y','DXY']
    d,q,bp=common(symbols)
    days=d.astype(int)
    width=120
    prices_per_unit=np.array([1.,-8.5/100,1.])
    def cov(i):
        tape=changes(q[i-60:i+1],bp)*prices_per_unit
        return np.cov(tape.T)*252
    original=cov(len(q)-1)
    sigma=np.sqrt(np.diag(original))
    units=1/sigma
    weight=units*10/(units@original@units)**.5
    risk=weight*(original@weight)/(weight@original@weight)
    costs=scores(q,np.array(bp),days,width,60,0,.5)
    winners=[]
    for j in np.argsort(costs,kind='stable'):
        if all(abs(i-j)>=60 for i in winners):winners.append(j)
        if len(winners)==5:break
    gaps=0
    for j in winners:
        event=cov(j)
        scale=sigma/np.sqrt(np.diag(event))
        proxy=weight*scale
        event_risk=np.sqrt(proxy@event@proxy)
        gaps+=int(abs(event_risk-10)>.01)
    return dict(reference_date=str(d[-1]),legs=len(symbols),all_long=True,reference_matches_target=bool(abs(np.sqrt(weight@original@weight)-10)<1e-10),
                equal_standalone_risk=bool(np.ptp(weight*sigma)<1e-10),equal_variance_shares=bool(np.ptp(risk)<1e-6),
                matched_covariances=len(winners),remaining_annual_vol_gaps_over_one_bp=gaps)

def repeated():
    out={}
    for symbol in ('SPX','DXY','US10Y','EURUSD','WTI','NKY','BASKET'):
        b=book(symbol)
        ix=[j for width in b['groups'].values() for method in width.values() for j,_,_ in method['60']['refs']]
        counts=Counter(ix)
        intervals=sorted((i,i+60) for i in counts)
        overlapping=sum(k<j for (_,j),(k,_) in zip(intervals,intervals[1:]))
        out[symbol]=dict(appearances=len(ix),distinct_endpoints=len(counts),max_repetition=max(counts.values()),
                         adjacent_overlapping_60_session_windows=overlapping)
    return out

if __name__=='__main__':
    print(json.dumps({'reference_risk':sensitivity(),'cross_view_repetition':repeated()},indent=2))
