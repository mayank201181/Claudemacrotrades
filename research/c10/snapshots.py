"""Pin or restore only the public raw observations and derived NY daily tape.
The 451 MiB Dukascopy archive is fetched separately for an optional raw tick audit.
"""
from pathlib import Path
import argparse,zipfile,json,hashlib
from freeze import digest,check
from fetch import ROOT
WORK=ROOT/'work'
BUNDLE=ROOT/'market_inputs.zip'
PUBLIC=['raw/mof.csv','raw/h10.zip','raw/yahoo.json','redteam/ny.csv','redteam/day.csv',
        'raw/duka1m.bi5','raw/dukaNY.bi5','raw/redteam_fixed.json','raw/dukadaily.bi5','raw/USDJPY_202405_BID.bi5']
PUBLIC += [f+'.meta' for f in PUBLIC if f.startswith('raw/')]
PUBLIC += ['raw/'+key+'.error' for key in ['fred.csv','fredalt.csv','alfred.csv','jyvix.csv','vxyen.csv','cboefxy.csv','cboevxjyn.csv','fxYVOL.json','fxYVIX.json','fxYVIXalt.json']]
def pin():
    # Only public response receipts and the named market inputs may enter the bundle.
    with zipfile.ZipFile(BUNDLE,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in PUBLIC:
            src=WORK/name
            if name.endswith('.meta'):
                meta=json.loads(src.read_text())
                assert meta['sha256']==digest(WORK/name[:-5])
                assert meta['url'].startswith('https://') and '@' not in meta['url']
            info=zipfile.ZipInfo(name,(2026,12,17,0,0,0))
            z.writestr(info,src.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
def restore():
    m=check()
    if 'snapshots' in m:assert digest(BUNDLE)==m['snapshots']['market_inputs.zip']
    with zipfile.ZipFile(BUNDLE) as z:
        assert sorted(z.namelist())==sorted(PUBLIC)
        for name in PUBLIC:
            dest=WORK/name
            dest.parent.mkdir(exist_ok=True,parents=True)
            content=z.read(name)
            if dest.exists() and dest.read_bytes()!=content:
                raise RuntimeError(f'Different local file at {dest}. Use a clean scratch directory.')
            if not dest.exists():dest.write_bytes(content)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--pin',action='store_true')
    if p.parse_args().pin:pin()
    restore()
