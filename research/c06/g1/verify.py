"""Run the G1 tests from an unchanged pinned or fixed working tree. Capture aggregate results only."""
import glob
import json
from pathlib import Path
import re
import subprocess
import sys

def check(args):
    p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if p.returncode:
        raise RuntimeError(f'{args[0]} failed. Run the command in the checkout for diagnostics.')
    return p.stdout

py=[sys.executable,'-m','pytest','-q','--disable-warnings','tests/technicals','scripts/trendlabels',
    *sorted(glob.glob('tests/test_c05*.py')),'tests/test_a59_technical_dates.py',*glob.glob('research/c06/g1/test_*.py')]
node=['node','--test',*sorted(glob.glob('tests/c05_*.test.cjs')),'tests/technicals/chart_freshness.test.cjs',
      *glob.glob('research/c06/g1/*.test.cjs')]
output={'checkout':check(['git','rev-parse','HEAD']).strip()}
status=check(py)
output['python']=status.strip().splitlines()[-1].split(' in ')[0]
js=check(node)
output['node']={k:int(v) for k,v in re.findall(r'(pass|fail|skipped) (\d+)',js)}
render=json.loads(check(['node','tests/technicals_render.cjs']))
output['overview_render']=render['result']
output['render_groups']=len(render['checks'])
print(json.dumps(output,indent=2))
