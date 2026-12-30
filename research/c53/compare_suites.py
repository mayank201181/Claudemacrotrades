"""Compare paired offline logs. Output only counts and test identifiers, never payloads."""
from collections import Counter
from pathlib import Path
import re, sys

w=Path(sys.argv[1]).resolve()
def counts(tag,key):
    f=w/f'{tag}-{key}.log'
    s=f.read_text(errors='replace')
    if key in ('ts','mts','timing','node','other','archive'):
        values=dict((k,int(v)) for k,v in re.findall(r'^# (tests|pass|fail|cancelled|todo|skipped) (\d+)$',s,re.M))
        assert values.get('tests') and values['cancelled']==0 and values['todo']==0, f
        assert values['tests']==sum(values[k] for k in ('pass','fail','skipped')),f
        failures=Counter(re.findall(r"^  location: '[^']*?/(?:before|after)/([^']+)'",s,re.M))
        if sum(failures.values())!=values['fail']:
            failures=Counter(re.findall(r'^not ok (\d+) -',s,re.M))
        assert sum(failures.values())==values['fail'], f
        return (values['pass'],values['fail'],values['skipped'],0),failures
    line=s.rstrip().splitlines()[-1]
    end={k.removesuffix('s'):int(n) for n,k in re.findall(r'\b(\d+) (passed|failed|skipped|errors?|xfailed|xpassed)\b',line)}
    assert ' in ' in line and end, f
    failures=Counter(re.findall(r'^(?:FAILED|ERROR) ([^ \n]+)',s,re.M))
    # pytest counts failing unittest subtests in "failed", but prints passing
    # subtests separately. Preserve parameters so that different viewports
    # cannot compare equal just because they share a parent test.
    for parameters,node in re.findall(r'^SUBFAILED(\([^\n]*?\))? ([^ \n]+)',s,re.M):
        failures[node+parameters]+=1
    res=tuple(end.get(x.removesuffix('s'),0) for x in ('passed','failed','skipped','error'))
    assert res[1]+res[3]==sum(failures.values()),(f,res,sum(failures.values()))
    return res,failures

def statuses(tag,kind):
    """Use paired suite exit receipts, including a targeted repeat if present."""
    by_name = {}
    for path in sorted(w.glob('*-status'),key=lambda p:p.stat().st_mtime):
        current = None
        for line in path.read_text().splitlines():
            if line.startswith(str(w)):
                current=Path(line).name.removesuffix('.log')
                continue
            if current and current.startswith(tag+'-'+kind+'.'):
                name=current.removeprefix(tag+'-')
                match=re.fullmatch(re.escape(name)+' ([-0-9]+)',line)
                if match:
                    by_name[name]=int(match[1])
    return by_name

def table():
    totals=[[0]*4 for _ in range(2)]
    num=lambda v:'/'.join(map(str,v))
    print('| Group | Before P/F/S/E | Omit four P/F/S/E | Same failures |')
    print('|---|---:|---:|---|')
    for name in ('python','scripts','prompt','research.c06','research.c07','research.c15',
                 'node','other','archive','timing','ts','mts'):
        (a,old),(b,new)=(counts(tag,name) for tag in ('before','after'))
        same=old==new
        for total,row in zip(totals,[a,b]):
            for j,count in enumerate(row):
                total[j]+=count
        print(f'| {name} | {num(a)} | {num(b)} | {"Yes" if same else "No"} |')
        if not same:
            print('Only before',list((old-new).items()),file=sys.stderr)
            print('Only after',list((new-old).items()),file=sys.stderr)
        if old:
            print(name,Counter(n.split('::')[0].split(':')[0] for n in old.elements()),file=sys.stderr)
    print(f'| **Runner totals** | **{num(totals[0])}** | **{num(totals[1])}** | |')
    print('\nSeparate executable checks count one script per exit, regardless of internal assertions.\n')
    print('| Group | Before passed / ran | Omit four passed / ran | Same exits |')
    print('|---|---:|---:|---|')
    for kind in ('standalone','browser','probe'):
        a,b=statuses('before',kind),statuses('after',kind)
        assert a and a.keys()==b.keys(), (kind,a.keys()^b.keys())
        n=len(a)
        passed=lambda d:sum(v==0 for v in d.values())
        print(f'| {kind} | {passed(a)} / {n} | {passed(b)} / {n} | {"Yes" if a==b else "No"} |')
        for tag,out in [('before',a),('after',b)]:
            print(kind,tag,n,'scripts;',sum(v==0 for v in out.values()),'passed;',
                  'nonzero',[k for k,v in out.items() if v!=0],file=sys.stderr)
        print(kind,'different exit codes',[k for k in a if a[k]!=b[k]],file=sys.stderr)

if __name__=='__main__':
    table()
