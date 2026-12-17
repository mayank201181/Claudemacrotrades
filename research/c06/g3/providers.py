"""Recompute the remaining Shiller chart moves from the public mirror."""
import csv
from io import StringIO
import json

from fresh import pull, get

def shiller(out):
    raw=pull(out,'https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv')
    data=list(csv.DictReader(StringIO(raw.decode('utf-8-sig'))))
    cols={'US-equity-average':'SP500','Long-yield':'Long Interest Rate','CAPE':'PE10'}
    future=data[-1]['Date'][:7]
    out.update(mirror_last_month=future)
    summary={}
    for category,field in cols.items():
        lookup={r['Date'][:7]:float(r[field]) for r in data if r[field] and r[field] not in ('NA','null')}
        changes=[]
        misses=0
        for p in get('analogs','macro.json')['data']:
            if not p['id'].endswith('-'+category) or '-input-' in p['id']:continue
            for line in p['lines']:
                base=lookup[line['end'][:7]]
                for d,y in zip(line['dates'],line['y']):
                    k=d[:7]
                    if k not in lookup:misses+=1;continue
                    factor=100/base if category=='US-equity-average' else 100 if category=='Long-yield' else 1
                    changes.append(abs(y-(lookup[k]-base)*factor))
        summary[category]=dict(overlapping_points=len(changes),missing=misses,above_rounding=sum(x>5.1e-6 for x in changes))
    out.update(points=summary)


if __name__=='__main__':
    output={}
    shiller(output)
    print(json.dumps(output,indent=2))
