"""Cache only the public files the browser uses, outside the checkout. Python 3.11+."""
import concurrent.futures, json, pathlib, subprocess, sys
from urllib.parse import quote

# Audit pins from git ls-remote --heads origin on 27 December 2026.
# Add newly observed browser paths on the command line (branch/some.json).
W = pathlib.Path(sys.argv[1]).resolve()
if W.is_relative_to(pathlib.Path.cwd()):
    raise SystemExit("Use a scratch folder outside the checkout")
heads = {
    'alt-data': '34e8ac984914f47b699027bc7536dbe66f52d5b7',
    'analogs-data': '03522b95b1e80214f278b6bb70b7c0c3639f6405',
    'asiaflows-data': '948cf7002893fae78eb02cc4581be2a71729d8e7',
    'attention-data': '97923112ede10027476379f30a64dd2cc121cb41',
    'cftc-data': '822df6369e8251dafaf530b90496d987249f2229',
    'countries-data': 'bf03f43133b64879c502b59663a63768d0d5573b',
    'drivers-data': '5f5cacc9cea8d40aa69b70d07e271b2263ac8b65',
    'flowcal-data': '8a7636c81057fddba6223bfbac6f129ee46e0ecd',
    'flows-data': 'b10a91d6d662517d257a9269669a7015212c3dfc',
    'health-data': '7ad01d095ec0623d0f1687527027e1e4fdfb8385',
    'hybrid-data': '7ef75801691dfb189954c8ad9c666b51466f8407',
    'milton-data': '2f7323485e6148600c102eed17106bfbdbcd7bc9',
    'nextdays-data': 'cbb81cbf286606beeb6a0db349560a5478dffeea',
    'seasonality-data': 'f4521c1671055c9761e77ebd2a8fcb4d33bc85b2',
    'seasonality-stories': 'a04c7ba1f6573b5df51455f0b1e29f3a73d21636',
    'technicals-data': 'f6ce5b7abe51cb10d35dc00e642d5ac0ff7cafbd',
    'technicals-h4-data': '145a8ab1699c5a7cdfe5bac08aee6092b7185d45',
    'trend-data': '9784e48ea6d48af3699592b831245af3284b8d62',
    'vol-data': 'bf58383970e2303b6277bd7288c3416b2e30bc9f',
}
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
