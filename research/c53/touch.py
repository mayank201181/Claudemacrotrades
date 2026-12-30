"""Optional cache of per-line commit days for the C53 baseline. No authors or source text."""
import json, re, subprocess, sys
from collections import defaultdict
from pathlib import Path
from inventory import REV, git

if __name__=='__main__':
    base=Path(sys.argv[1]).resolve()
    if base.is_relative_to(Path.cwd()):
        raise SystemExit('Cache must be outside checkout')
    base.mkdir(exist_ok=True,parents=True)
    commits,days={},defaultdict(set)
    for row in git('log',REV,'--format=%H %cs','--name-only','--no-renames').decode().splitlines():
        if re.fullmatch(r'[0-9a-f]{40} \d{4}-\d\d-\d\d',row):
            sha,date=row.split()
            commits[sha]=date
        elif row:
            days[row].add(date)
    n=0
    for f in git('ls-tree','-r','--name-only',REV).decode().splitlines():
        if len(days[f])<2 or not re.search(r'\.(py|[cm]?[jt]s|gs|css|append|cpp|hpp|sh|html|svg|sql|json|txt|yml)$',f):
            continue
        dest=base/(f+'.json')
        if dest.exists():
            continue
        ranges=[]
        for line in git('blame','--incremental',REV,'--',f).decode(errors='replace').splitlines():
            m=re.fullmatch(r'([a-f0-9]{40}) \d+ (\d+) (\d+)',line)
            if m:
                ranges.append((int(m[2])-1,int(m[3]),commits[m[1]]))
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_text(json.dumps(sorted(ranges)))
        n+=1
        if n%50==0: print(n,flush=True)
    print(n,'new date maps')
