"""Rebuild the frozen numerical study from the public source snapshots."""
import os,sys,subprocess,json,hashlib,importlib.metadata
from pathlib import Path
from freeze import check,digest
ROOT=Path(__file__).resolve().parent
def run(name,*args):
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}
    print('Running',name,*args,flush=True)
    subprocess.run([sys.executable,str(ROOT/(name+'.py')),*args],cwd=ROOT,env=env,check=True)
def checksums():
    m=check()
    for name,sha in m.get('files',{}).items():
        if digest(ROOT/name)!=sha:raise AssertionError('Hash mismatch '+name)
    print('Verified',len(m.get('files',{})),'committed hashes')
def main():
    check()
    for name in ('snapshots','fred_validate','boj','boj_stance','boj_pricing','us_dates','verbal','iv','redteam_clock','desk','data'):
        run(name)
    from data import boundaries
    run('replicate_independent','--certified-through',str(boundaries()[1].date()))
    for name in ('reconcile','model','curve_bound','score','sensitivity','episodes','placebo','redteam','sources','report','audit'):
        run(name)
    if '--check' in sys.argv:checksums()
if __name__=='__main__':main()
