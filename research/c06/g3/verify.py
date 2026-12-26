"""Re-run existing and added tests without contacting private services."""
import glob
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from snapshot import CACHE
env={**os.environ,'CHROMIUM':os.environ.get('CHROMIUM') or shutil.which('chromium'),
     'PYTHON':sys.executable,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','PYTHONPATH':str(Path.cwd())}

def invoke(*args,**extra):
    output=subprocess.run(args,env={**env,**extra},text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if output.returncode:
        raise RuntimeError(' '.join(args)+' failed. Run the test directly for details.')
    return output.stdout.strip()

def main():
    report={'commit':invoke('git','rev-parse','HEAD')}
    tests=sorted(glob.glob('tests/test_analogs_*.py')+glob.glob('research/c06/g3/test_*.py'))
    if '--published-only' not in sys.argv:
        report['pytest']=invoke(sys.executable,'-m','pytest','-q','--import-mode=importlib',*tests).splitlines()[-1].split(' in ')[0]
        report['worker']=invoke('node','tests/analogs_worker.cjs').splitlines()[-1]
        js=invoke('node','--test','tests/analogs_portfolio.cjs',*sorted(glob.glob('research/c06/g3/*.test.cjs')))
        report['node']={k:int(v) for k,v in re.findall(r'(pass|fail|skipped) (\d+)',js)}
        report['render_generated']=invoke('node','tests/analogs_render.cjs').splitlines()[-1]
    if '--published-only' in sys.argv or '--published' in sys.argv:
        report['render_published']=invoke('node','tests/analogs_render.cjs',ANALOGS_DIR=str(CACHE/'analogs')).splitlines()[-1]
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
