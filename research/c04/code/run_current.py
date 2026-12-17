"""Refresh the descriptive C04 atlas. The default is a new, public-source run.

Run from a repository checkout with the pinned Python requirements. Examples
are in research/c04/README.md. Inputs and cache files stay outside the repo.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parents[1]
REPO=HERE.parents[1]
sys.path.insert(0,str(REPO))
os.environ.setdefault('MPLCONFIGDIR',str(Path(tempfile.gettempdir())/'c04-matplotlib'))
os.environ.setdefault('NUMBA_CACHE_DIR',str(Path(tempfile.gettempdir())/'c04-numba'))
os.environ.setdefault('MPLBACKEND','Agg')
import pandas as pd
import requests

C01='c6cfd84df28b3c2a50497035727c343dff599985'
ORIGIN='https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/'
SEED=20261215
FX_CODE={
    'fx.py':'6a48a505bb6848b3b746eeffa93a0213076f89365ee9c90b642bcb881409bf55',
    'fx_fetch.py':'b952c5945c38232e7d4d2eb57749dad47f991a2c9bc414afda24d8846ab9afc7',
    'fx_check.py':'bfcaed39ff299481e6f710f0bd4a4c7a551fdb0084babd0e39db76df96f9ae79',
    'coverage.csv':'ee994951179b3b149e57f113c83d56ef2cb3559bec028a71ba69cd59f7a71778'}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pinned(work,fetch,files=FX_CODE):
    """Import only C01 modules with trusted SHA-256. Never checkout a data branch."""
    dest=work/'pinned'/C01
    for name,digest in files.items():
        rel='research/c01/'+name
        p=dest/rel
        if not p.is_file():
            p.parent.mkdir(exist_ok=True,parents=True)
            b=None
            if shutil.which('git'):
                result=subprocess.run(['git','show',C01+':'+rel],capture_output=True,cwd=REPO)
                if not result.returncode:
                    b=result.stdout
            if b is None and fetch:
                r=requests.get(ORIGIN+C01+'/'+rel,timeout=45)
                r.raise_for_status()
                b=r.content
            if b is None or hashlib.sha256(b).hexdigest()!=digest:
                raise OSError('Missing or changed C01 dependency '+rel)
            p.write_bytes(b)
        if sha(p)!=digest:
            raise ValueError('C01 checksum failure '+rel)
    sys.path[:0]=[str(dest),str(dest/'research/c01')]
    importlib.invalidate_caches()


def asof(value=None):
    now=pd.Timestamp.now(tz='UTC').floor('s')
    if value is None:
        return now
    t=pd.Timestamp(value)
    if t.tzinfo is None:
        t=t.tz_localize('UTC')
        if len(value)==10:
            t=min(t+pd.Timedelta(days=1,seconds=-1),now)
    t=t.tz_convert('UTC').floor('s')
    if t>now or pd.isna(t):
        raise ValueError('Use a completed cutoff')
    return t


def inputs(work,target,cutoff,fetch,prior=None):
    """Rebuild core inputs. A fresh weekly run uses a new raw directory."""
    raw=work/'raw'
    (target/'bars').mkdir(parents=True,exist_ok=True)
    pinned(work,fetch)
    import cash_source,rates_source,fx_source,backdrop,divergence
    # Market feeds share a public throttle, each FX builder controls its own pool.
    with ThreadPoolExecutor(3) as pool:
        jobs=[pool.submit(mod.build,raw/n,target,cutoff,fetch,**({'prior':prior} if n=='rates' and prior else {}))
              for n,mod in [('cash',cash_source),('rates',rates_source),('backdrop',backdrop)]]
        for task in jobs:
            task.result()
    fx_source.build(raw/'fx',target,cutoff,fetch)
    divergence.build(raw/'divergence',target,cutoff,fetch)
    (target/'as_of.txt').write_text(cutoff.isoformat()+'\n')


def provenance(target,output,cutoff,with_fx=False):
    sources=[]
    for group in ('cash','rates','fx','backdrop','divergence'):
        p=target/('sources_'+group+'.csv') if group!='fx' else target/'fx/sources.csv'
        f=pd.read_csv(p,dtype=str).fillna('')
        f['group']=group
        if 'fetched_utc' in f:
            f['retrieved_utc']=f.fetched_utc
        sources.append(f)
    table=pd.concat(sources,ignore_index=True)
    keep=[k for k in ['group','key','path','status','retrieved_utc','url','sha256','body_sha256'] if k in table]
    b=table[keep].to_csv(index=False,lineterminator='\n').encode()
    (output/'sources.csv.gz').write_bytes(gzip.compress(b,mtime=0))
    for item in ('coverage_backdrop.csv','coverage_divergence.csv'):
        shutil.copyfile(target/item,output/item)
    files=[p for p in output.iterdir() if p.name not in {'checks.csv','wide_checks.csv','wide_flags.csv'} and p.suffix in {'.csv','.md','.html','.gz','.png','.parquet'}]
    files+=list((output/'charts').glob('*.png'))
    if not with_fx:
        files=[f for f in files if not f.name.startswith(('fx_continuity','fx_triangle'))]
    files=[f for f in files if not f.name.endswith('_checks.csv')]
    rec=dict(as_of_utc=cutoff.isoformat(), c01=C01, seed=SEED,
             source_records=len(table), outputs={str(p.relative_to(output)):sha(p) for p in sorted(files)})
    (output/'manifest.json').write_text(json.dumps(rec,indent=2,sort_keys=True)+'\n')


def render(target,output,cutoff):
    import atlas,current_text,divergence,explorer,figures,swings,year_view
    if (target/'as_of.txt').read_text().strip()!=cutoff.isoformat():
        raise ValueError('Mismatch between the target and the as-of timestamp')
    output.mkdir(parents=True,exist_ok=True)
    (output/'checks.csv').unlink(missing_ok=True)  # Never carry forward stale verification.
    (output/'year_checks.csv').unlink(missing_ok=True)
    records,tapes,reports,coverage=atlas.frames(target,output)
    swings.build(records,tapes,output)
    year_view.build(target,output)
    current_text.render(target,output,tapes,reports,coverage,cutoff)
    figures.generate(records,coverage,output)
    explorer.render(records,output,cutoff.date().isoformat())
    divergence.render(target,output,cutoff)
    shutil.copyfile(HERE/'code'/'method.md',output/'method.md')
    provenance(target,output,cutoff)
    print('Core atlas',output,len(records),'views',len(reports['analogs']),'single-market matches')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--as-of',help='ISO date (end UTC) or timezone-aware cutoff, default now')
    p.add_argument('--work',type=Path,help='Private, outside the repository. Use a new directory for each as-of.')
    p.add_argument('--output',type=Path,help='Phase 1 folder, or parent of all five phase folders with --all')
    p.add_argument('--all',action='store_true',help='Build all phases, including the entire daily scan and dated synthesis')
    p.add_argument('--verify',action='store_true',help='Recheck selections, clocks, dates, continuations and arithmetic in --all')
    p.add_argument('--prior',type=Path,help='Private prior workspace for verified closed histories and the dated UK rates archive')
    p.add_argument('--replay',action='store_true',help='Use archived raw bytes, no network requests')
    p.add_argument('--render-only',action='store_true',help='Re-render an already built private panel')
    p.add_argument('--build-name',default='core')
    p.add_argument('--inputs-only',action='store_true')
    p.add_argument('--wide',action='store_true',help='Also build every daily tenor in the broad universe')
    p.add_argument('--verify-wide',action='store_true',help='Run the independent broad-universe audit for a core build')
    a=p.parse_args()
    if a.replay and a.render_only:
        p.error('Choose one of --replay or --render-only')
    if (a.replay or a.render_only) and not a.work:
        p.error('Point --work to an existing private capture')
    if a.all:
        if a.build_name!='core' or a.inputs_only:
            p.error('--all uses the default private directory names and materialises every phase')
        a.wide=True
    if a.verify:
        if not a.all:
            p.error('--verify requires --all')
        a.verify_wide=True
    if a.prior and (a.replay or a.render_only):
        p.error('Use --prior only on a fresh capture')
    if a.verify_wide and (not a.wide or a.inputs_only or a.build_name!='core'):
        p.error('The independent broad audit requires --wide with default build name and outputs')
    cutoff=asof(a.as_of)
    work=a.work.resolve() if a.work else Path(tempfile.mkdtemp(prefix='c04-'))
    if (a.replay or a.render_only) and not (work/'raw/as_of.txt').is_file():
        p.error('Missing private capture clock in --work')
    if work.is_relative_to(REPO):
        p.error('Place private files outside the repository')
    if a.prior:
        a.prior=a.prior.resolve()
        if a.prior==work or not (a.prior/'raw/as_of.txt').is_file():
            p.error('Point --prior to a distinct previous workspace, with raw/as_of.txt')
        if pd.Timestamp((a.prior/'raw/as_of.txt').read_text().strip())>=cutoff:
            p.error('The prior capture must predate the requested cutoff')
    if a.build_name in ('','.','..') or Path(a.build_name).name!=a.build_name:
        p.error('build-name must be a directory name')
    work.mkdir(exist_ok=True,parents=True)
    raw=work/'raw'
    raw.mkdir(exist_ok=True)
    clock=raw/'as_of.txt'
    if a.as_of is None and (a.replay or a.render_only) and clock.is_file():
        cutoff=pd.Timestamp(clock.read_text().strip())
    if clock.exists() and clock.read_text().strip()!=cutoff.isoformat():
        p.error('Use a fresh --work directory for a different as-of')
    clock.write_text(cutoff.isoformat()+'\n')
    print('Cutoff',cutoff,'Private work',work,flush=True)
    target=work/a.build_name
    root=None
    if a.all:
        import refresh_phases
        root=a.output.resolve() if a.output else work/'release'
        if root.is_relative_to(REPO) and root!=HERE:
            p.error('Put --all results in a fresh external folder or in research/c04 itself')
        if root==work or root.is_relative_to(raw):
            p.error('Output must be separate from inputs')
        a.output=root/'phase1'
        root.mkdir(exist_ok=True,parents=True)
    elif not a.output:
        a.output=work/('daily_wide' if a.wide else 'daily')
    if not a.inputs_only:
        output=a.output.resolve()
        if output==work or any(output.is_relative_to(work/d) for d in
                ('raw','staged','pinned',a.build_name,'scans','wide','local_credit')):
            p.error('Keep rendered files separate from input histories and private credit files')
        old=output/'manifest.json'
        if old.exists():
            old_date=pd.Timestamp(json.loads(old.read_text())['as_of_utc'])
            if old_date!=cutoff:
                p.error('Choose a fresh output folder for a new cutoff')
        if not a.wide and (output/'wide').exists():
            p.error('Choose another destination for the daily-only report to keep the broad scan intact')
    if a.output.resolve().is_relative_to(REPO) and not a.output.resolve().is_relative_to(HERE):
        p.error('All checkout outputs belong under research/c04')
    if not a.render_only:
        if not a.replay:
            # A public IUDMNPY snapshot, if staged, must be seen before the
            # UK10Y input is built. Do not depend on the post-scan load.
            import stage
            try:
                stage.restore(work,True)
            except (OSError,subprocess.CalledProcessError) as exc:
                print('Optional staged series unavailable for daily scan:',exc)
        inputs(work,target,cutoff,not a.replay,a.prior)
    if not a.inputs_only:
        render(target,a.output.resolve(),cutoff)
    if a.wide:
        import wide
        wide.refresh(work,target,a.output.resolve(),cutoff,not a.replay,not a.render_only,a.inputs_only)
        if not a.inputs_only:
            import fx_continuity,fx_triangles
            home=work if target.name=='core' else work/(target.name+'_expanded')
            fx_continuity.build(work,a.output.resolve(),cutoff,core=target,home=home)
            fx_triangles.build(work,a.output.resolve(),cutoff,core=target,home=home)
            if target.name=='core':
                import local_credit
                local_credit.build(work,cutoff)
                if a.verify_wide and not local_credit.verify(work):
                    raise ValueError('The private credit charts do not reconcile to the saved selections')
            attach_fx(a.output)
            provenance(target,a.output,cutoff,with_fx=True)
        if a.verify_wide:
            import wide_check
            ok=wide_check.validate(work,a.output.resolve())
            for filename in ('wide_checks.csv','wide_flags.csv'):
                shutil.copyfile(work/filename,a.output/filename)
            if not ok:
                raise ValueError('See wide_checks.csv')

    if a.all:
        if not a.render_only:
            # Finish the entire market scan before probing macro availability.
            refresh_phases.prepare(work,a.prior,not a.replay)
            refresh_phases.construct(work,cutoff,not a.replay)
        refresh_phases.publish(work,root,cutoff,not (a.replay or a.render_only))
        if a.verify:
            refresh_phases.verify(work,root,cutoff)
        import release
        release.finish(work,root,cutoff,a.verify)
        print('Read',root/'phase5/synthesis.md')


def attach_fx(out):
    p=out/'analogs_now.md'
    s=p.read_text()
    if '(fx_continuity.md)' not in s:
        s=s.replace('[Method](method.md)','[Method](method.md) · [FX gaps and the shorter KRW comparison](fx_continuity.md) · [Direct versus cross quotes](fx_triangles.md)')
    p.write_text(s)


if __name__=='__main__':
    main()
