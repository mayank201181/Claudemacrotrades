"""Run matched C53 test groups inside an isolated prepared scratch worktree."""
import os, re, subprocess, sys
from pathlib import Path

w = Path(sys.argv[1]).resolve()
tag = Path.cwd().name
if not Path.cwd().is_relative_to(w) or tag not in ('before','after'):
    raise SystemExit('Use the before/after scratch worktrees, with caches outside both')
assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()=='42c10620dbe162e5213399573bf5bfed21ea9dc8'
files = [Path(s) for s in subprocess.check_output(['git','ls-files'],text=True).splitlines()
         if not s.startswith('node_modules/')]
groups = set(sys.argv[2:])
env = os.environ.copy()
failures=[]
for k in ('GH_TOKEN','GITHUB_TOKEN','PG_TEST_URL','SCORER_PSQL','TD_REAL','TD_SHOTS','SHARE_GATE_SITE',
          'ANALOGS_DIR','A44_UI_AUDIT','TRADES_BASE_APP'):
    env.pop(k,None)
env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',
           PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', C07_COT=str(w/'data/cftc-data/cftc.json'))
def run(group,command,**options):
    if groups and group not in groups and group.split('.')[0] not in groups:return
    logfile=w/f'{tag}-{group}.log'
    print(logfile,flush=True)
    with logfile.open('w') as log:
        ret = subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=env|options)
        print(group,ret.returncode,flush=True)
        if ret.returncode: failures.append(group)

pytest = [sys.executable,'-m','pytest','-q','-p','no:cacheprovider','--continue-on-collection-errors','--tb=short']
run('python',pytest+['--import-mode=importlib','tests','--ignore=tests/test_a59_review_windows.py'])
for d in ('c06','c07','c15'):
    run('research.'+d,pytest+['--import-mode=importlib','research/'+d])
regular,standalone=[],[]
for p in files:
    if p.parts[0]=='scripts' and p.match('test_*.py') and 'weekly_review' not in p.parts:
        (regular if re.search('^def test_|^class .*TestCase',p.read_text(),re.M) else standalone).append(p)
run('scripts',pytest+regular)
for p in standalone:
    options = {}
    if 'financepy' in p.name:
        options['PYTHONPATH']=str(w/'finance')+os.pathsep+env.get('PYTHONPATH','')
    run('standalone.'+p.stem,[sys.executable,p],**options)

node = ['node','--require',str(w/'guards/node.cjs'),'--test','--test-concurrency=1','--test-reporter=tap']
timing = Path('tests/a59_order_timing.mjs')
classic = [p for p in files if p.name.endswith('.test.cjs')]
other = [p for p in files if p not in classic and p!=timing and p.suffix in ('.js','.mjs','.cjs')
         and 'node:test' in p.read_text() and p.parts[0] in ('research','scripts','tests')]
run('ts',node+[p for p in files if p.name.endswith('.test.ts') and '_shared' in p.parts])
run('timing',node+['--test-name-pattern=^(a resting limit|the tenth session)',timing])
run('node',node+[p for p in classic if p.parts[0]=='tests'])
run('other',node+other)
run('archive',node+[p for p in classic if p.parts[0]!='tests'])

# One standalone TypeScript suite and one prompt-render check with no database.
run('mts',node+['tests/a57_trend_noon.test.mts'])
run('prompt',pytest+['scripts/weekly_review/tests/test_scorer.py::PromptBuilder::test_build'],
    SCORER_PSQL='false', SCORER_REPO=str(Path.cwd()))
# Optional public data harnesses use directories named after their tab, i.e.
# SCRATCH/public/vol points to SCRATCH/data/vol-data, and likewise for others.
public=w/'public'
dest=w/'pictures'/tag
args = {'c11_attention_browser':[public,public,dest/'c11'],
        'c13_attention_browser':[public,dest/'c13'], 'c16_vol_browser':[public/'vol',dest/'c16'],
        'hybrid_render':[public/'hybrid','site'],'vol_render':[public/'vol','site'],
        'flowcal_browser':[public/'flowcal/flowcal.json']}
for p in files:
    if (p.parts[0]=='tests' and p.suffix in ('.js','.mjs','.cjs') and p not in classic+other+[timing]
         or p.name=='test_site_strike.mjs'):
        if len(sys.argv)>2 and 'browser' not in groups and 'browser.'+p.stem not in groups:continue
        run('browser.'+p.stem, ['node','--require',str(w/'guards/node.cjs'),p]+args.get(p.stem,[]))

# Additional self-contained scripts outside pytest discovery. Offline browser
# fixtures or the same pinned public snapshot. The parity test compares the
# input just before the change that added that test.
if not groups or any(g.split('.')[0]=='probe' for g in groups):
    dest.mkdir(parents=True,exist_ok=True)
    old=w/('drivers-parent-'+tag)
    (old/'drivers_live').mkdir(parents=True,exist_ok=True)
    for file in ['drivers_live/build.py','drivers_live/laggard.py']:
        src=subprocess.check_output(['git','show','e800393f1f45baf3b0698c1cf398a48026c4781d:'+file])
        (old/file).write_bytes(src)
    for file,params in [
            ('publication_guard',[]),
            ('c05_driver_parity',[old]),
            ('history_export',[]),
            ('history_mobile',['--output',dest/'history']),
            ('technicals/a53_mobile',[]),
            ('technicals/a54_print_mobile',['--chromium',env.get('CHROMIUM','/usr/bin/chromium')]),
            ('technicals/technicals_layout',['--sample',public/'technicals'])]:
        output=dest/'history'
        output.mkdir(exist_ok=True)
        script = Path(__file__).with_name(file+'.py') if file=='publication_guard' else Path('tests',file+'.py')
        run('probe.'+Path(file).name,[sys.executable,script,*params],
            PYTHONPATH=env.get('PYTHONPATH','')+os.pathsep+str(Path.cwd()))
if failures:
    print('Nonzero exit in',', '.join(failures))
    sys.exit(1)
