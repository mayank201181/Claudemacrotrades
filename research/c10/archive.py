"""Freeze hashes. Archive exploratory script versions separately from the runnable pipeline."""
from freeze import *
import zipfile,importlib.metadata,platform
def archive():
    with zipfile.ZipFile(root/'exploratory_scripts.zip','w') as z:
        for f in sorted((root/'work').rglob('*.py')):
            if not f.is_file() or 'replay_test' in str(f) or 'pr_copy' in str(f):continue
            info=zipfile.ZipInfo(f.relative_to(root).as_posix(),(2026,12,17,0,0,0))
            z.writestr(info,f.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
def record():
    m=check()
    m['freeze_commit']='d7df021'
    m['python']=platform.python_version()
    m['package_versions']={x:importlib.metadata.version(x) for x in ['pandas','numpy','scipy','scikit-learn','lxml']}
    m['hash']='SHA-256'
    m['snapshots']={n:digest(root/n) for n in ['market_inputs.zip','dexjpus.csv.gz','prior_research.csv']}
    m['files']={f.name:digest(f) for f in sorted(root.iterdir()) if f.is_file() and f.name!='manifest.json'}
    m['source_note']='Market input archive contains raw cp932 MoF, Board H.10, Yahoo raw responses including an excluded partial bar, and the derived NY session tape. See coverage.csv for timestamps, access and URLs.'
    m['outcome_cutoff']=json.loads((root/'today.json').read_text())['certified_through']
    m['frozen_at_utc']=check()['frozen_at_utc']
    (root/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
if __name__=='__main__':
    archive()
    record()
