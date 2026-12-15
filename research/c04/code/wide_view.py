"""Compact chart coordinates for every reported daily match.

Different windows can contain the same portion of a path. Store a union of
*display increments*, in arbitrary vertical units. The only way to plot a
path to scale is with the matching endpoint's own normalizer. Mask every
unused observation and never export source quote levels.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from chartbook import save_book
from paths import alias, HORIZONS, METHODS
from atlas import working_tape
from wide import tape


def pack_leg(t,j,w,leg,title):
    valid=(j>=w)&(j<=t.t)
    assert valid.all()
    end=np.minimum(t.t,j+t.look)
    starts=j-w
    count=np.zeros(t.t+2,dtype=np.int32)
    np.add.at(count,starts,1)
    np.add.at(count,end+1,-1)
    used=np.cumsum(count[:-1])>0
    count[:]=0
    np.add.at(count,starts+1,1)
    np.add.at(count,end+1,-1)
    need=np.cumsum(count[:-1])>0
    q=t.values[:,leg]
    f=t.multiplier[j,leg]
    assert np.isfinite(f).all()
    scale=f.max()*1024
    coord=np.rint((q-q[0])*scale)
    change=np.diff(coord,prepend=0.)
    change[~need]=0
    decoded=np.cumsum(change)
    k=np.arange(5)
    # Check both sides of the plotted path. Display error is bounded by
    # one part in 1024 of the endpoint’s daily volatility.
    for loc in (starts,end):
        errs=((decoded[loc]-decoded[j])/scale-(q[loc]-q[j]))*f
        assert np.max(np.abs(errs))<.00101
    assert abs(change).max()<2**52
    assert np.all(j[:-1]+60<=t.t)
    moves=[np.round(t.native_moves(i,60,leg)[list(HORIZONS)],5).tolist() for i in j[:-1]]
    days=np.where(used,t.dates.strftime('%Y-%m-%d'),"").tolist()
    return dict(title=title,unit='bp' if t.rates[leg] else '%',d=days,
                z=change.astype(np.int64).tolist(),j=j.tolist(),
                f=[float(f'{v:.10g}') for v in f/scale],moves=moves)


def pack_market(core,wide,temp,row):
    a=row['asset']
    tt=tape(core,wide,row)
    df=pd.read_parquet(temp/a/'matches.parquet')
    ends=df.groupby('end').window.max()
    j=tt.dates.get_indexer(pd.to_datetime(ends.index))
    assert np.all(j>=0)
    w=np.append(ends.to_numpy(dtype=int),int(df.window.max()))
    j=np.append(j,tt.t)
    # Each row in the small integer array points to one of the chart endpoints.
    m=int(df.window.max())
    ids=np.full((3,m-4,5),-1,np.int32)
    im=pd.Index(METHODS).get_indexer(df.method)
    assert np.min(im)>=0
    ids[im,df.window.to_numpy()-5,df['rank'].to_numpy()-1]=ends.index.get_indexer(df.end)
    assert (ids>=0).sum()==len(df)
    legs=[]
    if row['restricted']:
        x=working_tape(core,'SPX')
        loc=x.dates.searchsorted(tt.dates[j],side='right')-1
        legs=[pack_leg(x,loc,w,0,'SPX after '+a+' matches')]
    else:
        for leg,name in enumerate(tt.names):
            legs.append(pack_leg(tt,j,w,leg,alias(name) if a=='BASKET' else row['name']))
    return dict(symbol=a,group=row['asset_class'],name=row['name'],last=row['last'],
                limited=bool(row['restricted']),stale=int(row['stale_days'] or 0),
                max=m,menu=ids.tolist(),legs=legs)


def make(core,wide,temp,out,src):
    """Alphabetical books stay usable on a phone without a separate server."""
    result={}
    data={}
    for row in src.loc[src.matches.gt(0)].sort_values('asset').to_dict('records'):
        a=row['asset']
        bucket='A_F' if a[0]<='F' else 'G_N' if a[0]<='N' else 'O_T' if a[0]<='T' else 'U_Z'
        data.setdefault(bucket,{})[a]=pack_market(core,wide,temp,row)
    for k,markets in data.items():
        def part(d,label):
            path=out/('paths_'+label+'.html')
            try:
                save_book(path,'Daily paths  /  '+label.replace('_','–'),markets=d)
            except RuntimeError:
                if len(d)<=1:
                    raise
                path.unlink(missing_ok=True)
                its=list(d.items())
                i=len(d)//2
                part(dict(its[:i]),label+'a')
                part(dict(its[i:]),label+'b')
                return
            for name in d:
                result[name]=path.name
        part(markets,k)
    return result
