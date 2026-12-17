"""Independent checks of all daily books from relative inputs. No output of underlying histories."""
from base64 import b64decode
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import sys
import numpy as np
from numba import njit

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from snapshot import get

INDEX=get('analogs','index.json')
META={a['symbol']:a for a in INDEX['universe']}
HORIZONS=(20,60,120,250)
def book(key):
    return get('analogs','assets/'+key+'.json')['data']

def dates(spec):
    a=np.frombuffer(b64decode(spec['gaps']),dtype='u1')
    increments=np.column_stack((a//16,a%16)).ravel()[:spec['count']-1].astype('i8')
    increments[increments==15]=spec['breaks']
    assert (increments>0).all()
    return np.datetime64(spec['start'],'D')+np.r_[0,np.cumsum(increments)]

@lru_cache(maxsize=50)
def values(symbol):
    b=book(symbol)
    h=b['history']
    x=np.frombuffer(b64decode(h['data']),dtype='<i4').astype(float)*h['step']
    d=dates(b['dates'])
    assert len(x)==len(d)==META[symbol]['n'] and x[-1]==0
    assert str(d[0])==META[symbol]['first'] and str(d[-1])==META[symbol]['last']
    if h['codec']=='log':
        x=np.exp(x)
        x[h.get('negative',[]) ]*=-1
        assert b['units']==['%']
    else:
        assert h['codec']=='bp' and b['units']==['bp']
    return d,x,b['units'][0]

def native(q,k,bp):
    out=q-q[k]
    for j,is_bp in enumerate(bp):
        if not is_bp:out[:,j]*=100/abs(q[k,j])
    return out

def changes(q,bp):
    diff=np.diff(q,axis=0)
    for j,is_bp in enumerate(bp):
        if not is_bp:diff[:,j]*=100/np.abs(q[:-1,j])
    return diff

def common(names):
    tapes=[values(s) for s in names]
    d=tapes[0][0]
    for t,_,_ in tapes[1:]:
        d=np.intersect1d(d,t)
    frame=np.column_stack([q[np.searchsorted(t,d)] for t,q,_ in tapes])
    return d,frame,[unit=='bp' for _,_,unit in tapes]

@njit
def warp(x,y):
    # Forward-time dynamic program with one band for all legs.
    n,k=x.shape
    r=min(max((n-1)//10,1),5)
    prev=np.full(n+1,np.inf)
    prev[0]=0.
    curr=np.full(n+1,np.inf)
    for t in range(n):
        low=max(t-r,0)
        high=min(t+r+1,n)
        curr[low]=np.inf
        if high<n:curr[high+1]=np.inf
        for j in range(low,high):
            loss=0.
            for leg in range(k):
                loss+=(x[t,leg]-y[j,leg])**2
            curr[j+1]=min(prev[j],prev[j+1],curr[j])+loss
        curr,prev=prev,curr
    return (prev[-1]/(n*k))**.5

def shape(a,b):
    x=a-a.mean(axis=0)
    y=b-b.mean(axis=0)
    rho=(x*y).sum(axis=0)/np.sqrt((x*x).sum(axis=0)*(y*y).sum(axis=0))
    return 1.-rho.mean()

def checks(symbol,tally,bad,errors):
    b=book(symbol)
    meta=META[symbol]
    d=dates(b['dates'])
    expected,q,bp=common(b['legs'])
    if meta.get('projected'):
        # Credit selects the dates but the display clock and moves are SPX.
        expected=expected[expected<=np.datetime64(meta['last'])]
        q=q[:len(expected)]
    if not np.array_equal(d,expected):
        bad['calendar'].add(symbol)
        return
    delta=changes(q,bp)
    t=len(d)-1
    gap=np.r_[0,np.cumsum(np.diff(d)>np.timedelta64(14,'D'))]
    idx=np.asarray(list(map(int,b['traces'])))
    look=idx[:,None]+np.arange(-60,0)
    vol=delta[look].std(axis=1,ddof=1)
    shown=np.array([[l['sigma'] for l in b['traces'][str(i)]['legs']] for i in idx])
    vol_error=np.max(abs(vol-shown))
    errors['daily_sd_abs']=max(errors['daily_sd_abs'],vol_error)
    if vol_error>3e-6: bad['sigma'].add(symbol)
    tally['daily_sigma']+=vol.size
    decoded={}
    tails={}
    for i,sd in zip(idx,shown):
        rec=b['traces'][str(i)]
        past=rec['past']
        if 'tail' in rec:
            tail=rec['tail']
        else:
            tail=len(b64decode(rec['legs'][0]['data']))//2-past-1
        tails[i]=tail
        y=native(q[i-past:i+tail+1],past,bp)
        decoded[i]=y[:past+1]/sd
        assert gap[i-past]==gap[i+tail] and gap[i-60]==gap[i]
        for j,trace in enumerate(rec['legs']):
            if 'data' in trace:
                strip=np.frombuffer(b64decode(trace['data']),dtype='<i2')*trace['step']
                if np.any(abs(strip*sd[j]-y[:,j]) > .50001*trace['step']*sd[j]+4e-6):
                    bad['strip'].add(symbol)
                tally['strip_points']+=len(strip)
            assert set(trace['moves'])=={str(n) for n in HORIZONS if n<=tail}
            for horizon,move in trace['moves'].items():
                error=abs(move-y[past+int(horizon),j])
                errors['native_horizon_abs']=max(errors['native_horizon_abs'],error)
                if error>5e-6:bad['horizon'].add(symbol)
                tally['native_'+horizon]+=1
    assert tails[t]==0
    score={}
    for width,methods in b['groups'].items():
        w=int(width)
        lead=decoded[t][-w-1:]
        for method,groups in methods.items():
            for minimum,g in groups.items():
                tally['groups']+=1
                assert 0<=len(g['refs'])<=min(5,g['n'])
                for j,(i,distance,tail) in enumerate(g['refs']):
                    tally['ranked_references']+=1
                    assert int(minimum)<=tail<=tails[i] and i+tail<t-max(w,60) and i-w>=0
                    assert gap[i-w]==gap[i+tail]
                    if meta.get('projected'):
                        assert distance is None
                        tally['credit_display_only']+=1
                        continue
                    assert all(abs(k-i)>=60 for k,_,_ in g['refs'][:j])
                    if j:assert distance>=g['refs'][j-1][1]
                    if (i,w,method) in score: continue
                    candidate=decoded[i][-w-1:]
                    cost={'vol':lambda:np.mean((lead-candidate)**2)**.5,
                          'shape':lambda:shape(lead,candidate),
                          'dtw':lambda:warp(lead,candidate)}[method]()
                    score[i,w,method]=cost
                    error=abs(distance-cost)
                    errors['distance_'+method]=max(errors['distance_'+method],error)
                    if error>2e-4: bad[method].add(symbol)
                    tally['unique_'+method]+=1
    tally['books']+=1

def main():
    tally=Counter()
    bad={k:set() for k in ['calendar','sigma','strip','horizon','vol','shape','dtw']}
    errors=Counter()
    for symbol,meta in META.items():
        if meta.get('rev'):checks(symbol,tally,bad,errors)
    print(json.dumps(dict(counts=tally,maximum_error=errors,
         outside_tolerance={k:sorted(v) for k,v in bad.items()}),indent=2))

if __name__=='__main__':main()
