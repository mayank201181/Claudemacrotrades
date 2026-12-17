"""Diagnostic, not a forecast or a trading rule. Exact synchronized annual sign permutations.
For 5/5 the direction is chosen after observation. Under a sign flip the absolute median
of any winning row is simply the median of the magnitudes. Ties at zero cannot win.
"""
from itertools import product
import json
from statistics import median, mean
from collections import Counter
from check import get

m = get('seasonality','meta.json')
data = get('seasonality','upcoming.json')
assets = {s['id']: s for s in m['series']}
eligible = Counter()
qualified = set()
families = Counter()
windows = []
for sid, s in assets.items():
    current = s['last'] == m['asof'] and s['status']=='ok' and not s['stale']
    k0 = s["scale"] * (4 if s["unit"] == "bp" else .4)
    for i, entry in enumerate(data[sid]):
        sample = entry[m['horizons'].index(5)]
        v = sample[:5]
        if None in v:
            continue
        if i==0:
            eligible["five_full"] += 1
            eligible["input_ok"] += int(current)
        if 0 in v or median(map(abs,v)) < k0:
            continue
        pattern=tuple(1 if x>0 else -1 for x in v)
        windows.append((sid,i,pattern))
        if i==0:
            eligible["magnitude_and_nonzero"]+=1
        if len(set(pattern)) != 1:
            continue
        if i==0:
            eligible["observed"]+=1
            eligible['observed_current']+=int(current)
            families[s["group"]]+=1
            older = sample[5:10]
            if None not in older:
                eligible['full_prior_block']+=1
                eligible['same_sign_prior_majority']+=int(sum(x*pattern[0]>0 for x in older)>=3)
        if i==1 and current:
            eligible["observed_current_upcoming_one"]+=1
        qualified.add(sid)
eligible['observed_best_of_eleven']=len(qualified)
brief, scanned = [], []
for flips in product([-1,1],repeat=5):
    inv = tuple(-i for i in flips)
    matches = [(s,i) for s,i,p in windows if p==flips or p==inv]
    brief.append(sum(i==0 for _,i in matches))
    scanned.append(len({s for s,_ in matches}))
assert mean(brief)==eligible['magnitude_and_nonzero']/16
def distribution(v):
    return dict(permutations=len(v), low=min(v),high=max(v),mean=mean(v),median=median(v))
print(json.dumps(dict(counts=eligible, observed_by_group=families, synchronized_brief=distribution(brief),
                      synchronized_upcoming=distribution(scanned)),indent=2,sort_keys=True))
