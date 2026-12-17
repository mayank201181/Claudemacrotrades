"""Reconcile public filing panels to fixed observations and check economic-state matching on a known panel."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0,str(Path.cwd()))
from analogs import capex,macro
from books import INDEX,get

def disclosures():
    count=0
    current=INDEX['as_of']
    pages={p['id']:p for p in get('analogs','capex.json')['data']}
    for name,records,idx,base in [('cash',capex.BUYERS,1,2),('sales',capex.BUYERS,1,3),('debt',capex.BUYERS,4,1),
                                  ('revenue',capex.SUPPLIERS,1,None),('profit',capex.SUPPLIERS,2,None)]:
        page=pages['capex-'+name]
        assert page['fixed'] and page['filed_through']<current
        lines={line['label']:line for line in page['lines']}
        for label,zero,_,raw in records:
            l=lines[label]
            assert l['zero']==zero and len(raw)==len(l['y'])
            for i,(row,date,step,y) in enumerate(zip(raw,l['dates'],l['x'],l['y'],strict=True)):
                assert date==row[0] and step==(i-zero)*12
                expected=row[idx]/(row[base] if base else raw[zero][idx])*100
                assert abs(y-expected)<5.1e-7
                count+=1
    return count

def distance_checks():
    rng=np.random.default_rng(20261216)
    index=pd.period_range(end=pd.to_datetime(str(20261216)),periods=301,freq='M')
    checked=0
    for design in (macro.BROAD,macro.LONG):
        fields=sum((list(g) for g in design),[])
        data=rng.poisson(4,(len(index),len(fields))).astype(float)
        table=pd.DataFrame(data,index=index,columns=fields)
        pool,query=table.iloc[:-1],table.iloc[-1]
        for rank in (False,True):
            gaps={}
            for key in fields:
                v=pool[key].to_numpy()
                q=query[key]
                if rank:
                    # Independently count the fraction below, with half-weight on ties.
                    def mid(t):
                        return ((v<t).sum()+.5*(v==t).sum())/len(v)
                    gaps[key]=np.array([mid(x)-mid(q) for x in v])
                else:
                    iqr=np.percentile(v,75)-np.percentile(v,25)
                    gaps[key]=(v-q)/(iqr/1.349 if iqr else np.std(v))
            by_block=[np.mean([gaps[key]**2 for key in block],axis=0) for block in design]
            costs=np.sqrt(np.mean(by_block,axis=0))
            indices=[]
            for i in np.argsort(costs,kind='stable'):
                if all(abs(j-i)>=12 for j in indices):indices.append(i)
                if len(indices)==5:break
            matches=macro._nearest(pool,query,design,rank)
            assert [pool.index[i] for i in indices]==[stamp for stamp,_ in matches]
            assert np.allclose(costs[indices],[a for _,a in matches],atol=1e-12,rtol=0)
            checked+=len(indices)
    return checked

if __name__=='__main__':
    print(json.dumps(dict(filing_points_against_checked_in_extracts=disclosures(),
                     synthetic_selected_distances=distance_checks()),indent=2))
