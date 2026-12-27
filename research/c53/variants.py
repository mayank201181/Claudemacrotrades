"""Build only the three isolated timing variants from the speed report. No checkout edits."""
from pathlib import Path
import re, shutil, subprocess, sys

home=Path(__file__).resolve().parent
scratch=Path(sys.argv[1]).resolve()
if scratch.is_relative_to(home.parent.parent):
    raise SystemExit("Keep the lab outside the report checkout")
base=scratch/'before'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=base,text=True).strip()=='42c10620dbe162e5213399573bf5bfed21ea9dc8'
subprocess.run(['git','diff','--exit-code','HEAD','--','site'],cwd=base,check=True)
diffs=re.findall(r'^```diff\n(.*?)^```', (home/'speed.md').read_text(),re.M|re.S)
assert len(diffs)==3
for diff,tag,name in zip(diffs,['v1','v2','v3b'],['seasonality.js','seasonality.js','app.js']):
    targets=re.findall(r'^(?:--- a/|\+\+\+ b/)([^\n]+)',diff,re.M)
    assert targets==['site/'+name]*2
    patch=diff.encode()
    dest=scratch/tag
    dest.mkdir()
    shutil.copytree(base/'site',dest/'site',ignore=shutil.ignore_patterns('node_modules','config.js','.env*'))
    for args in (['--check'],[],['--reverse','--check']):
        subprocess.run(['git','apply',*args,'-'],cwd=dest,input=patch,check=True)
    subprocess.run(['node','--check',dest/'site'/name],check=True)
    print(tag,name,'verified')
