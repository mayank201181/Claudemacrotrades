"""Two short synthetic regressions at a segment break and a state/input clock split."""
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd

sys.path.insert(0,str(Path.cwd()))
from analogs import macro,summary

SEED=20261216
END=pd.to_datetime(str(SEED))

def episode():
    days=pd.bdate_range(end=END,periods=340).delete(slice(80,100))
    history=pd.Series(np.linspace(1.,2.,len(days)),index=days)
    move=np.ones(len(days))
    move[[120,160,-1]]=[-2.,-2.,-1.]
    picks,sample,_=summary._choose(history,np.ones(len(days)),move,move.copy(),25)
    return dict(gap_after=79,invalid_at=120,expected_first_valid=160,selected=list(map(int,picks)),sample=sample)

def macro_inputs():
    rng=np.random.default_rng(SEED)
    d=pd.bdate_range(end=END-pd.Timedelta(days=1),periods=6000)
    x=pd.Series(np.exp(rng.normal(size=len(d))),index=d)
    panel,prices=macro._features({'DXY':x,'WTI':x,'US2Y10Y':x},{'H15':{'CP':x,'TIPS':x}},END)
    for block in macro.BROAD:
        for name in block:
            if name not in panel:panel[name]=rng.normal(size=len(panel))
    pages=macro._panel(panel,prices,END,macro.BROAD)
    selected={p['id'].split('-')[-1]:p['lines'][0] for p in pages if '-input-' in p['id'] and
              p['id'].split('-')[-1] in ('DXY','Oil','2s10s','CP','TIPS')}
    assert len(selected)==5
    return dict(state=str(END.date()),expected_last_input=str(d[-1].date()),dated=sum(
        v.get('observation')==str(d[-1].date()) for v in selected.values()),fields=sorted(selected))

if __name__=='__main__':
    print(json.dumps(dict(weekly=episode(),daily_inputs=macro_inputs()),indent=2))
