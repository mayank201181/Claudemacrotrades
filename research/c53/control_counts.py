"""Recount the control evidence offline. Pass a sheet path or use the published CSV."""
import csv
import re
import sys
from collections import Counter
from pathlib import Path

path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name('buttons.csv')
with path.open(encoding='utf8', newline='') as handle:
    rows = list(csv.DictReader(handle))
assert len({(r['source'],r['area'],r['choice']) for r in rows}) == len(rows)
for row in rows:
    assert None not in row and None not in row.values()
    assert all(v for k,v in row.items() if k not in ('choice','observed_requests','other_checks','fault'))

def keyboard(row,width):
    result=row['keyboard_activation']
    if result.startswith('390 '):
        result=result[4:].split(' / 1280 ')[int(width==1280)]
    return result

def count(name,condition):
    phone,desktop=({i for i,r in enumerate(rows) if condition(r,w)} for w in (390,1280))
    print(name,len(phone),len(desktop),len(phone|desktop),len(phone&desktop))
    return phone|desktop

def actions(name,allowed):
    return count(name,lambda r,w:r['at_'+str(w)] in allowed)

press=re.compile(r'(?:(?:Enter|ArrowDown|Space) (?:fired click(?:/change)?|changed DOM|sent request|on submit|sent query|sent, no event seen)|Enter, tab active)')
print('Evidence • 390, 1280, either, both')
seen=count('Seen',lambda r,w:r['at_'+str(w)]!='not reached')
actions('Activated',{'repeat checked','pressed twice','activated','opened twice','tab opened','form submitted'})
actions('Activated twice',{'pressed twice','opened twice'})
count('Direct key',lambda r,w:press.fullmatch(keyboard(r,w)))
count('Key with event or change',lambda r,w:
      press.fullmatch(keyboard(r,w)) and 'no event' not in keyboard(r,w))
actions('Shortcut',{'shortcut tested'})
actions('Access',{'gate flow','owner list shown'})
actions('View',{'route exercised'})
actions('Link inspected',{'href read'})
print('Source locations • total, observed',len({r['source'] for r in rows}),
      len({rows[i]['source'] for i in seen}))
print('Rows • total, observed, fault flags',len(rows),len(seen),sum(bool(r['fault']) for r in rows))

modes='offline timeout 401 403 503 empty_200 bad_json held_31s'.split()
unseen={'not exercised','not run','no sample'}
def gaps(name,group):
    def missing(r,m):
        return any(s in r[m] for s in unseen)
    print(name,len(group),sum(any(missing(r,m) for m in modes) for r in group),
          sum(all(r[m] in unseen for m in modes) for r in group),
          [sum(missing(r,m) for r in group) for m in modes])

print('Gaps • rows, any, all absent, by mode',modes)
gaps('All',rows)
gaps('Tabs',[r for r in rows if r['failure_scope']=='tab'])
gaps('Access',[r for r in rows if r['failure_scope'].endswith(' boundary')
               or r['failure_scope'] in ('access-list read','visitors read')])
gaps('View URLs',[r for r in rows if r['kind']=='view'])
gaps('Request recorded',[r for r in rows if r['observed_requests']])
secondary=[r for r in rows if r['failure_scope'].split(', parent')[0] in
           ('secondary injection','secondary read, no direct injection','same request family sample','same handler sample')]
gaps('Secondary',secondary)

# A single substituted result can mark a whole row as a sample. Expand the
# two widths before counting the underlying evidence for each failure mode.
def evidence(v):
    if v in unseen:
        return 'missing'
    if v.startswith('sample '):
        return 'sample'
    if v.startswith('parent '):
        return 'parent'
    return 'direct'

by_mode={m:Counter() for m in modes}
direct_per_row=Counter()
for row in secondary:
    observations=[]
    for mode in modes:
        value=row[mode]
        pair=value[4:].split(' / 1280 ') if value.startswith('390 ') else [value,value]
        assert len(pair)==2
        types=[evidence(v) for v in pair]
        by_mode[mode].update(types)
        observations.extend(types)
    direct_per_row[observations.count('direct')]+=1
print('Secondary cells • mode, direct, sample, parent, missing')
for mode,c in by_mode.items():
    print(mode,*(c[k] for k in ('direct','sample','parent','missing')))
total=sum(by_mode.values(),Counter())
assert total.total()==len(secondary)*2*len(modes)
print('Secondary cells • total',dict(total))
print('Secondary rows • at least one direct, entirely direct',
      len(secondary)-direct_per_row[0],direct_per_row[2*len(modes)])
for column in ('kind','failure_scope','second_press','label','error_message'):
    print(column,dict(Counter(r[column] for r in rows)))
print('Address results, counting rows',dict(Counter(r['destination'] for r in rows if r['kind']=='a')))
