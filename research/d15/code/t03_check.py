"""Recount key episodes, hit rates and calendar legs without vectorized event logic."""
from hashlib import sha256
import json
import math
import re

import numpy as np
import pandas as pd

from t03_sources import BASE, CUT, WORK, checked_panel
from t03_scan import ALL, FROZEN, JOINT, LATE


def load(name):
    return pd.read_csv(BASE / f't03_{name}.csv')


def main():
    panel,_=checked_panel()
    x=panel.reset_index(drop=True)
    anchors=load('dates').set_index('US_anchor')
    assert sha256((BASE/'t03_dates.csv').read_bytes()).hexdigest()==FROZEN
    v=x.VIX.to_list()
    m=x.MOVE.to_list()
    prices=x.SPX.to_list()
    dates=panel.index
    starts={k:[] for k in JOINT}
    flags={k:[] for k in JOINT}
    eligible=[]
    for i in range(63,len(v)):
        low=v[i]==min(v[i-62:i+1])
        prior=v[i-1]==min(v[i-63:i])
        jumps=[m[i]/m[i-n]-1>=.05 for n in (1,5)]
        for k,b in zip(JOINT,[low and jumps[0],low and jumps[1],prior and jumps[0]],strict=True):
            if b:
                flags[k].append(i)
        if i<73 or any(math.isnan(n) for n in m[i-15:i+1]):
            continue
        eligible.append(i)
        for k in JOINT:
            if flags[k] and flags[k][-1]==i and (len(flags[k])==1 or flags[k][-2]<i-10):
                starts[k].append(i)
    assert len(eligible)==8970
    for k in JOINT:
        assert list(anchors.index[anchors[k]==1])==[str(dates[i].date()) for i in starts[k]]
    assert dates[starts['Prior1'][-1]]==pd.Timestamp(CUT)
    assert (anchors.loc[CUT,list(JOINT)]==[0,0,1]).all()
    result=load('summary').set_index(['era','h','asset','screen'])
    for era,year in [(ALL,1990),(LATE,2016)]:
        for h in [5,10]:
            for delay,label in [(0,'Size'),(2,'Delayed')]:
                sizes={}
                for i in eligible:
                    a=i+delay
                    b=a+h
                    if dates[i].year<year or b>=len(prices) or dates[b].year!=dates[a].year:
                        continue
                    sizes[i]=125.33*sum(abs(math.log(prices[j]/prices[j-1])) for j in range(a+1,b+1))/h
                threshold=np.median(list(sizes.values()))
                for tag in JOINT:
                    sub=[sizes[i] for i in starts[tag] if i in sizes]
                    y=result.loc[era,h,label,tag]
                    assert y.all_n==len(sizes) and y.n==len(sub)
                    # Ordinary thresholds for an odd number of dates include one exact median.
                    assert y.hits==sum(n<threshold for n in sub)
                    assert np.isclose(y['median'],np.median(sub),atol=1e-5)
    years=load('annual_legs')
    assert (years.year_end.str[:4]==years.anchor.str[:4]).all()
    assert ((years.h1+years.h2)==years.h).all()
    assert (years.h1==3).all()
    for yr in range(1990,2026):
        j=dates.searchsorted(pd.Timestamp(yr,12,31),side='right')-1
        for h in [5,10]:
            vals=years[(years.h==h)&(years.asset=='VIX')&(years.anchor.str.startswith(str(yr)))]
            assert len(vals)==1
            z=vals.iloc[0]
            assert z.anchor==str(dates[j-3].date()) and z.finish==str(dates[j+h-3].date())
            assert np.isclose(z.leg1,v[j]-v[j-3]) and np.isclose(z.leg2,v[j+h-3]-v[j])
    for table in ('summary','pre','regimes','upcoming','season'):
        q=load(table)
        assert q.hits.le(q.n).all() and q.all_hits.le(q.all_n).all() and q.n.le(q.all_n).all()
        small=q[q.n.between(1,9)]
        assert small.flag.eq('THIN').all() and small.chance_pct.between(0,100).all()
        assert (small.dates.astype(str).str.split().str.len()==small.n).all()
    nr=load('nearest')
    assert (nr.groupby(['screen','asset']).size()==5).all()
    assert (nr.pre_mark<nr.date).all() and (nr.to_10<=CUT).all()
    assert len(nr)==105
    for file in [BASE/'t03.md',WORK/'section.md']:
        for link in re.findall(r'\]\(([^)]+)\)',file.read_text()):
            assert link.startswith('https://') or (BASE/link).is_file(),link
    assert json.loads((WORK/'digest.json').read_text())['topic']==3
    print('Verified episode inventory, five/ten-session size, both clocks, all 36 turns, splits and links.')


if __name__=='__main__':
    main()
