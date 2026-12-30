"""Extract only numeric public ISM subindices from contemporary release headings."""
import hashlib
import pickletools
import re
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import requests
from sources import CACHE,D,save

BASE='https://raw.githubusercontent.com/mike0sv/Reuters-full-data-set/f364f74ff3ac1652f16ac9127405684d000230b7/data/'


def parse(day):
    # Never unpickle a download. Inspect only string opcodes.
    ref=BASE+day+'.pkl'
    fn=CACHE/'reuters'/(day+'.pkl')
    if fn.exists():
        data=fn.read_bytes()
    else:
        res=requests.get(ref,timeout=45)
        res.raise_for_status()
        data=res.content
    url=last=''
    for _,s,pos in pickletools.genops(data):
        if not isinstance(s,str):
            continue
        match=re.search(r'Employment Index at ([.0-9]+)%',s)
        if url.startswith('http') and last.startswith(day) and match and 'Non-Manufacturing' in s:
            return dict(day=day,position=pos,ident=url.rsplit('/',1)[-1],raw_clock=last.split('\xa0')[-1],
                        employment=float(match[1]),url=ref,sha256=hashlib.sha256(data).hexdigest())
        url,last=last,s
    return None


def run():
    f=pd.read_csv(CACHE/'ff.csv',header=None)
    days=f[(f[1]=='USD')&(f[3]=='ISM Services PMI')&f[0].between('2008-12','2014-03')][0].str[:10].str.replace('-','')
    with ThreadPoolExecutor(3) as pool:
        data=[r for r in pool.map(parse,days) if r]
    save(pd.DataFrame(data),'wire_employment',D)


if __name__=='__main__':
    run()
