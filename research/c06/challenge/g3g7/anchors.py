"""Synthetic risk gaps and the final two fallback state months across year-end."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType
import numpy as np
import pandas as pd

seed = 20261216
root = Path(sys.argv[1]).resolve()
end = pd.to_datetime(str(seed)) + pd.DateOffset(months=1)

def read(ref, filename):
    path = 'analogs/' + filename + '.py'
    module = ModuleType(filename)
    module.__file__ = str(root/path)
    text = subprocess.check_output(['git','show',ref+':'+path],cwd=root) if ref else (root/path).read_bytes()
    exec(compile(text,path,'exec'),module.__dict__)
    return module

def probe(ref):
    summary, macro = read(ref,'summary'), read(ref,'macro')
    out = Counter(gap_mismatch=0, state_date_mismatch=0, input_date_mismatch=0)
    for gap in [14,15,28]:
        d = pd.date_range(end=end,periods=340)
        d = (d[:100]-pd.Timedelta(days=gap-1)).append(d[100:])
        tape = pd.Series(np.arange(1,1+len(d)),index=d)
        for offset in [0,1,15,30,45,58,59]:
            for h in [20,31,44]:
                candidates = [100+offset,160]
                moves = np.ones(len(tape))
                moves[candidates] = -2
                moves[-1] = -1
                picks,mode,_ = summary._choose(tape,np.ones(len(tape)),moves,moves,h)
                wanted = []
                for i in candidates:
                    if max(np.diff(d[i-60:i+h+1].values)) > np.timedelta64(14,'D'):
                        continue
                    if not wanted or i-wanted[-1]>=60:
                        wanted.append(i)
                out['gap_cases'] += 1
                out['gap_mismatch'] += int(mode!='BOTH' or list(picks)!=wanted)
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(end=end,periods=6000)
    feeds = {}
    for k,field in enumerate(['US2Y10Y','WTI','DXY','TIPS','CP']):
        s = pd.Series(np.exp(rng.normal(size=len(dates))),index=dates)
        if k:
            s = s.drop(s.groupby(s.index.to_period("M")).tail(k).index)
        feeds[field] = s
    h15 = {k:feeds[k] for k in ['CP','TIPS']}
    frame,prices = macro._features(feeds,{'H15':h15},end)
    for fields in macro.BROAD:
        for name in fields:
            if name not in frame:
                frame[name] = rng.normal(size=len(frame))
    for step in (0,1,2):
        panel = frame.copy()
        anchor = end.to_period('M')-step
        panel.loc[anchor+1:,'CPI'] = np.nan
        pages = {p['id']:p['lines'][0] for p in macro._panel(panel,prices,end,macro.BROAD)}
        for name,field in [('2s10s','US2Y10Y'),('Oil','WTI'),('DXY','DXY'),('CP','CP'),('TIPS','TIPS')]:
            line = pages['macro-broad-input-'+name]
            last = feeds[field].loc[str(anchor)].index.max()
            out['state_input_cases'] += 1
            out['state_date_mismatch'] += int(line['end'] != str(min(end,anchor.to_timestamp('M')).date()))
            out['input_date_mismatch'] += int(line.get('observation') != str(last.date()))
    return dict(ref=ref or 'fix', seed=seed, **out)

for revision in ['6ca027b',None]:
    print(json.dumps(probe(revision)))
