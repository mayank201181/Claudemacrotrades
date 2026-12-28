from pathlib import Path
import json,datetime as dt,hashlib
root=Path(__file__).resolve().parent
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def check():
    m=json.loads((root/'manifest.json').read_text())
    assert m['definitions_sha256']==digest(root/'definitions.md')
    return m
if __name__=='__main__':
    path=root/'manifest.json'
    if not path.exists():
        m={'frozen_at_utc':dt.datetime.now(dt.UTC).isoformat(),'seed':20261217,'cut_utc':'2026-12-17T09:54:02Z','definitions_sha256':digest(root/'definitions.md'),'literature_sha256':digest(root/'prior_research.csv')}
        with path.open('x') as f:json.dump(m,f,indent=2)
    print(check())
