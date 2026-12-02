"""Run two full rebuilds with separate inputs, compare results, and reproduce the ZIP."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from package import build,payload,NAME
from rebuild import GENERATED,ROOT

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=3)
    p.add_argument('--output',type=Path,default=ROOT.parent/NAME)
    args=p.parse_args()
    results=sorted((set(GENERATED)-{'checks.csv'})|{'prior_research.csv'})
    with tempfile.TemporaryDirectory() as tmp:
        roots=[Path(tmp)/tag for tag in ('first','second')]
        for dest in roots:
            for path,content in payload(ROOT):
                if path in GENERATED or path in {'offline_rebuilds.json'}:continue
                fn=dest/path;fn.parent.mkdir(parents=True,exist_ok=True);fn.write_bytes(content)
        def rebuild(d):
            start=time.monotonic()
            with (d.parent/(d.name+'.log')).open('w') as log:
                code=subprocess.call([sys.executable,'scripts/rebuild.py','--workers',str(args.workers)],cwd=d,stdout=log,stderr=subprocess.STDOUT)
            if code:
                raise RuntimeError((d.parent/(d.name+'.log')).read_text()[-6000:])
            return time.monotonic()-start
        with ThreadPoolExecutor(max_workers=2) as pool:
            times=list(pool.map(rebuild,roots))
        receipts=[{name:digest(root/name) for name in results} for root in roots]
        if receipts[0]!=receipts[1] or digest(roots[0]/'checks.csv')!=digest(roots[1]/'checks.csv'):
            raise AssertionError([k for k in results if receipts[0][k]!=receipts[1][k]])
        output=json.dumps(receipts[0],sort_keys=True,separators=(',',':')).encode()
        receipt=dict(matched=True,files_compared=len(results),result_set_sha256=hashlib.sha256(output).hexdigest(),
                     files=receipts[0],boundary='Two separate rebuilds from frozen normalized prices, funding and source aggregates. Live price and quoted-forward source receipts remain frozen; historical methods and joint checks regenerated.')
        data=(json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode()
        for i,d in enumerate(roots):
            (d/'offline_rebuilds.json').write_bytes(data)
            import csv
            with (d/'checks.csv').open('a',newline='') as handle:
                csv.writer(handle,lineterminator='\n').writerow(['Two independent offline rebuilds','PASS',
                    f"{len(results)} regenerated numerical/report files byte-identical in independent folders. Digest {receipt['result_set_sha256']}."])
        zips=[Path(tmp)/(d.name+'.zip') for d in roots]
        hashes=[build(d,z)[0] for d,z in zip(roots,zips)]
        if hashes[0]!=hashes[1]:raise AssertionError('full ZIP hashes differ')
        for name in [*results,'checks.csv','manifest.json','offline_rebuilds.json']:
            shutil.copyfile(roots[0]/name,ROOT/name)
        args.output.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(zips[0],args.output)
        print(json.dumps(dict(zip_sha256=hashes[0],bytes=args.output.stat().st_size,matched_files=len(results),
                              elapsed_seconds=times),indent=2))
if __name__=='__main__':main()
