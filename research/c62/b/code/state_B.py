"""Run from pack. Build only the inherited point-in-time states and verify against A."""
from pathlib import Path
import sys, hashlib
import numpy as np
import pandas as pd
A=Path('a_out')
OUT=Path('../out')
WORK=Path('work')
sys.path.insert(0,str(A/'code'))
import states
from data_A import costs, dollar, G10
from stats_A import hac,bh,BASE,NW,SHIFTS,PERIODS
def verify():
    for row in (OUT/'freeze_B.sha256').read_text().splitlines():
        check,f=row.split('  ')
        assert hashlib.sha256((OUT/f).read_bytes()).hexdigest()==check,f
def save(name,rows):
    df=rows if isinstance(rows,pd.DataFrame) else pd.DataFrame(rows)
    path=OUT/name
    df.to_csv(path,index=False,float_format='%.11g',compression={'method':'gzip','mtime':0,'compresslevel':2} if name.endswith('.gz') else None)
    print(name,len(df))
if __name__=='__main__':
    WORK.mkdir(exist_ok=True)
    verify()
    bars=states.read()
    assert not bars.reset_index().duplicated(['market','date']).any()
    assert bars.groupby('segment').apply(lambda x:x.index.is_monotonic_increasing).all()
    assert (bars.high>=bars[['open','close']].max(axis=1)).all() and (bars.low<=bars[['open','close']].min(axis=1)).all()
    assert (bars.low[bars.basis=='close']==bars.high[bars.basis=='close']).all()
    s=states.build(bars,target=WORK)
    assert s.index.equals(bars.index)
    assert (WORK/'states_today.csv').read_bytes()==(A/'states_today.csv').read_bytes()
    s.to_pickle(WORK/'state.pkl')
    print(s.shape)
