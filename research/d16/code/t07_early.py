"""December previews and January starts, Reuters public title metadata 2007–16.
Only inspect text lines. Never unpickle archive objects or follow story links.
"""
from t07_inputs import ROOT,OUT,RAW,GIT,get,bulk,json
import pandas as pd
import re
from t07_wires import EN

PIN='f364f74ff3ac1652f16ac9127405684d000230b7'
REPO='mike0sv/Reuters-full-data-set'
def scan():
    get(('reuters.tree',GIT+REPO+'/git/trees/'+PIN+'?recursive=1'))
    files=json.loads((ROOT/'reuters.tree').read_text())['tree']
    names=[i['path'] for i in files if re.fullmatch(r'data/20\d{2}(?:12(?:1[5-9]|2[0-9]|3[01])|01(?:0[1-9]|10))[.]pkl',i['path'])]
    ids=[(p[5:13]+'.txt',RAW+REPO+'/'+PIN+'/'+p) for p in names]
    recs=bulk(ids)
    lines=[]
    for rec in recs:
        path=ROOT/rec['file']
        if not path.exists(): continue
        raw=path.read_bytes().decode('ascii','replace').splitlines()
        matches=[(i,v[2:-1]) for i,v in enumerate(raw) if v.startswith(('S"', "S'")) and re.search(EN,v) and 'http' not in v]
        rec['candidate_count']=len(matches)
        rec['utc_stamps']=sum('UTC' in i for i in raw)
        lines.extend([(rec['file'][:8],i,t) for i,t in matches])
    pd.DataFrame(recs).to_csv(OUT/'t07_early.csv',index=False)
    pd.DataFrame(lines,columns=['date','row','title']).to_csv(ROOT/'old_hits.csv',index=False)
    print(len(lines),len(names))


if __name__=='__main__':
    scan()
