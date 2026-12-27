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
        failures=Counter(re.findall(r"^  location: '[^']*?/(?:before|after)/([^']+)'",s,re.M))
        if sum(failures.values())!=values['fail']:
            failures=Counter(re.findall(r'^not ok (\d+) -',s,re.M))
        assert sum(failures.values())==values['fail'], f
        return (values['pass'],values['fail'],values['skipped'],0),failures
    line=s.rstrip().splitlines()[-1]
    end={k.removesuffix('s'):int(n) for n,k in re.findall(r'\b(\d+) (passed|failed|skipped|errors?|xfailed|xpassed)\b',line)}
    assert ' in ' in line and end, f
    failures=Counter(re.findall(r'^(?:FAILED|ERROR) ([^ \n]+)',s,re.M))
    res=tuple(end.get(x.removesuffix('s'),0) for x in ('passed','failed','skipped','error'))
    assert res[1]+res[3]==sum(failures.values()),(f,res,sum(failures.values()))
    return res,failures

def table():
    print('| Group | Before P/F/S/E | Omit four P/F/S/E | Same failures |')
    print('|---|---:|---:|---|')
    for name in ('python','scripts','prompt','research.c06','research.c07','research.c15',
                 'node','other','archive','timing','ts','mts'):
        (a,old),(b,new)=(counts(tag,name) for tag in ('before','after'))
        same=old==new
        num=lambda v:'/'.join(map(str,v))
        print(f'| {name} | {num(a)} | {num(b)} | {"Yes" if same else "No"} |')
        if not same:
            print('Only before',list((old-new).items()),file=sys.stderr)
            print('Only after',list((new-old).items()),file=sys.stderr)
        if old:
            print(name,Counter(n.split('::')[0].split(':')[0] for n in old.elements()),file=sys.stderr)
    print()

if __name__=='__main__':
    table()
