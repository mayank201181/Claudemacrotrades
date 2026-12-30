"""Read a complete independent replay with python3 speed_summary.py TIMINGS_JSONL."""
from pathlib import Path
from statistics import median
from collections import Counter
import json, sys
rows=[json.loads(l) for l in Path(sys.argv[1]).read_text().splitlines() if l.startswith('{')]
print(rows[0])
timeouts=[r for r in rows if r.get('retry')]
for r in timeouts:
    print('Navigation timed out, reported separately. Set, case and arm',r['set'],r['kind'],r['variant'])
    assert any(x.get('attempt')==2 and all(x[k]==r[k] for k in ('set','kind','variant')) for x in rows)
rows=[r for r in rows if not r.get('retry')]
assert not any('error' in r for r in rows)
assert len(rows)==1+2*rows[0]['sets']*len(rows[0]['subset'])
for kind in rows[0]['subset']:
    out={variant:[r for r in rows if r.get('kind')==kind and r['variant']==variant] for variant in (0,kind)}
    assert [x['set'] for x in out[0]]==[x['set'] for x in out[kind]]==list(range(1,rows[0]['sets']+1))
    print('Comparison '+str(kind),'n',len(out[0]),'per arm')
    def desc(a): return f"{median(a):.1f} [{min(a):.1f},{max(a):.1f}]"
    metric='news' if kind==3 else 'table'
    for stage in ['dom','frame','paint']:
        before,after=([x['rounds'][-1][metric][stage] for x in arm] for arm in out.values())
        paired=[x-y for x,y in zip(before,after)]
        print(stage,'baseline',desc(before),'variant',desc(after),'medians difference',round(median(before)-median(after),1),'paired savings',desc(paired),'wins',sum(s>0 for s in paired))
        if stage=='paint':
            print('baseline samples',*[round(x,1) for x in before])
            print('variant samples',*[round(x,1) for x in after])
    for k,arm in out.items():
        data=[x['rounds'][-1] for x in arm]
        print(k,'requests',dict(Counter(m for y in data for m in y['details'])),'cache hits',dict(Counter(m for y in data for m in y['cache'])),'index RPC',dict(Counter(y['feeds'] for y in data)))
        print(k,'row count',dict(Counter(y[metric]['rows'] for y in data)),'y',desc([y[metric]['y'] for y in data]),'bodyY',desc([y[metric]['bodyY'] for y in data]))
        if 'cost' in data[0][metric]:
            print(k,'median request / response bytes / encrypted transfer',*[median(y[metric]['cost'][field] for y in data) for field in ('requests','bodyBytes','wire')])
        if arm[0].get('cores') is not None:
            print(k,'whole-host cores used',desc([x['cores'] for x in arm]))
print('Total measured wall s', round(sum(r.get('wall',0) for r in rows)/1000,2))
