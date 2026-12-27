"""Cache only the public files the browser uses, outside the checkout. Python 3.11+."""
import concurrent.futures, json, pathlib, subprocess, sys
from urllib.parse import quote

# Pass an external folder containing 'heads' from git ls-remote --heads origin.
# Add newly observed browser paths on the command line (branch/some.json).
W = pathlib.Path(sys.argv[1]).resolve()
if W.is_relative_to(pathlib.Path.cwd()):
    raise SystemExit("Use a scratch folder outside the checkout")
heads = {ref.removeprefix('refs/heads/'): sha for sha, ref in
         (line.split() for line in (W / 'heads').read_text().splitlines())}
sources = {
    'alt': 'alt', 'analogs': 'index attention assets/SPX', 'asiaflows': 'asiaflows flows_rank',
    'attention': 'desk_attention', 'cftc': 'cftc attention hist',
    'countries': 'countries attention', 'drivers': 'drivers laggards',
    'flowcal': 'flowcal', 'flows': 'flows', 'health': 'health',
    'hybrid': 'hybrid evolving/ranks/21_1Y_excess', 'milton': 'mb', 'nextdays': 'nextdays',
    'seasonality': 'moves moves_rank moves_scan meta upcoming screen bt analogs',
    'technicals': 'indicators attention ta_comparisons', 'technicals-h4': 'h4 attention',
    'trend': 'labels ta_summary ta_context attention', 'vol': 'vol snap/21 attention',
}
def cache(path):
    branch, name = path.split('/', 1)
    assert branch in heads and name.endswith('.json') and '..' not in path
    out = W / 'data' / path
    assert out.resolve().is_relative_to(W / 'data')
    if out.exists():
        json.loads(out.read_bytes())
        return
    out.parent.mkdir(exist_ok=True, parents=True)
    url = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/'
    r = subprocess.run(['curl', '-fsSL', '--retry', '3', '--max-time', '90',
                        url + heads[branch] + '/' + quote(name)], capture_output=True)
    if r.returncode:
        print('Missing', path, r.stderr.splitlines()[-1][:80], flush=True)
        return
    json.loads(r.stdout)
    out.write_bytes(r.stdout)
    print(path, len(r.stdout), flush=True)

paths = sys.argv[2:] or [b + '-data/' + f + '.json' for b, names in sources.items()
                         for f in names.split()] + ['seasonality-stories/stories.json']
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    list(pool.map(cache, paths))
