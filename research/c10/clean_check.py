"""Run the full --check replay with only tracked snapshots, no HTTP or cached sources."""
from pathlib import Path
import tempfile, json, shutil, os, sys, subprocess
from freeze import check
ROOT=Path(__file__).resolve().parent
def smoke():
    m=check()
    base=ROOT/'work'
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='replay_test',dir=base) as td:
        temp=Path(td)
        target=temp/'research/c10'
        target.mkdir(parents=True)
        for f in [*m['files'],'manifest.json']:
            shutil.copyfile(ROOT/f,target/f)
        ref='astra_tasks/C10_mof_yen_intervention_odds.md'
        (temp/'astra_tasks').mkdir()
        shutil.copyfile(ROOT.parents[1]/ref,temp/ref)
        guard=temp/'sitecustomize.py'
        guard.write_text("import sys\ndef audit(event, args):\n    if event in ('socket.connect','socket.getaddrinfo'):\n        raise RuntimeError('Network access in offline replay')\nsys.addaudithook(audit)\n")
        env={**os.environ,'PYTHONPATH':str(temp),'PYTHONDONTWRITEBYTECODE':'1'}
        child=subprocess.run([sys.executable,'research/c10/replay.py','--check'],cwd=temp,env=env,capture_output=True,text=True)
        print(child.stdout[-400:],child.stderr[-1500:])
        if child.returncode:
            from freeze import digest
            print('Different hashes',[f for f,sha in m['files'].items() if digest(target/f)!=sha])
            child.check_returncode()
if __name__=='__main__':smoke()
