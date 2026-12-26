"""Mirror public derived books by digest and report session coverage. No underlying levels are exported."""
import hashlib
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from snapshot import download, get, REFS, REPO

utc=lambda:datetime.now(timezone.utc).isoformat(timespec='seconds')
def files(index):
    for item in index['universe']:
        if item.get('rev'):
            yield 'assets/'+item['symbol']+'.json',item['rev']
    for section,meta in index['sections'].items():
        yield section+'.json',meta['rev']

def audit(pair):
    name,rev=pair
    try:
        content=download('analogs',name).read_bytes()
    except HTTPError as e:
        return dict(status='source_blocked' if e.code in (401,403,429,451) else 'HTTP '+str(e.code),name=name)
    raw=json.loads(content)
    return dict(name=name,bytes=len(content),status='match' if hashlib.sha256(content).hexdigest()==rev else 'wrong_hash',edition=raw.get('cutoff'),identity=raw.get('id')==name.removesuffix('.json'))

def main():
    idx=get('analogs','index.json')
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows=list(pool.map(audit,files(idx)))
    assets=idx['universe']
    result=dict(pinned=REFS['analogs'],as_of=idx['as_of'],cutoff=idx['cutoff'],build_id=idx['build_id'],
                files=len(rows),file_hashes=Counter(x['status'] for x in rows),
                bytes=sum(row.get('bytes',0) for row in rows)+download('analogs','index.json').stat().st_size,
                identities_checked=sum(x.get('identity') is True for x in rows),editions=Counter(x.get('edition','unavailable') for x in rows),
                failed=[r['name'] for r in rows if r['status']!='match'],
                sections={k:v['pages'] for k,v in idx['sections'].items()},
                universe=len(assets),packed=sum(bool(a.get('packed')) for a in assets),
                projected=sum(bool(a.get('rev') and a.get('projected')) for a in assets),
                unavailable=[a['symbol'] for a in assets if not a.get('rev')],
                already_behind={a['symbol']:[a['last'],a['expected']] for a in assets if a.get('last') and a['last']<a['expected']})
    if '--live' in sys.argv:
        url=f'https://raw.githubusercontent.com/{REPO}/analogs-data/index.json'
        result['latest']=dict(url=url,utc=utc())
        try:
            with urlopen(Request(url,headers={'User-Agent':'MacroDesk/C06'}),timeout=30) as r:
                current=json.load(r)
            result['latest'].update(cutoff=current['cutoff'],build_id=current['build_id'])
        except HTTPError as e:
            result['latest'].update(status='source_blocked',code=e.code)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
