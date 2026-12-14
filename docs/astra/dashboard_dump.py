#!/usr/bin/env python3
"""Read-only dump of the whole Macro Desk dashboard into a local folder (stdlib only).

Public tabs come straight from the repo's data branches (no sign-in).
Private tabs (Takeaways themes, trade books, digests, feeds, questions, voices, positioning, drivers, trend runs)
come through the whole-dashboard share link's read function, which needs the link key and an approved device token.
Both are given to you by the owner and must never be written into a file, a log or a pull request.

  python3 dashboard_dump.py --out desk_dump                       # public tabs only
  MACRO_DESK_KEY=... MACRO_DESK_DEVICE=... python3 dashboard_dump.py --out desk_dump --days 30   # everything

The Historical data tab is not included (private store, sign-in only).
"""
import argparse, json, os, sys, time, urllib.request, urllib.error

REPO = 'mayank201181/Claudemacrotrades'
RAW = f'https://raw.githubusercontent.com/{REPO}'
TREE = f'https://api.github.com/repos/{REPO}/git/trees'
SB = 'https://diiwqbxyhtgvozhncoef.supabase.co/rest/v1/rpc/dash_share_all'
PUBLISHABLE = 'sb_publishable_brk4QefQ4bHXdKY1lNBbbA_5LR2AsAr'  # public by design, see site/config.js
BRANCHES = ['countries-data', 'cftc-data', 'drivers-data', 'trend-data', 'health-data', 'hybrid-data', 'vol-data', 'technicals-data']
# hybrid-data holds ~12,700 small files; only its top-level and implied/ files are fetched unless --full is given.
BIG = {'hybrid-data': ('anchors/', 'evolving/', 'pairs/')}
UA = {'User-Agent': 'macro-desk-reader/1'}


def get(url, data=None, headers=None, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 or i == tries - 1:
                raise
        except urllib.error.URLError:
            if i == tries - 1:
                raise
        time.sleep(2 * (i + 1))


def save(path, blob):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(blob)


def public(out, full):
    n = 0
    for b in BRANCHES:
        tree = json.loads(get(f'{TREE}/{b}?recursive=1'))
        for t in tree['tree']:
            p = t['path']
            if t['type'] != 'blob' or p.startswith('site/'):
                continue
            if not full and any(p.startswith(x) for x in BIG.get(b, ())):
                continue
            save(os.path.join(out, 'public', b, p), get(f'{RAW}/{b}/{p}'))
            n += 1
    print(f'public: {n} files')


def private(out, key, device, days):
    hdr = {'apikey': PUBLISHABLE, 'Content-Type': 'application/json'}

    def rpc(fn, args=None):
        body = json.dumps({'p_k': key, 'p_device': device, 'p_fn': fn, 'p_args': args or {}}).encode()
        return json.loads(get(SB, data=body, headers=hdr))

    def keep(name, fn, args=None):
        try:
            d = rpc(fn, args)
        except Exception as e:  # one slow read must not stop the rest
            print(f'  skipped {name}: {e}', file=sys.stderr)
            return None
        save(os.path.join(out, 'private', name + '.json'), json.dumps(d, ensure_ascii=False).encode())
        return d

    idx = keep('index', 'dash_index')
    for m in ('fable', 'opus', 'gemini'):
        keep(f'trades_{m}', 'dash_trades', {'p_model': m})
    for x in ('questions', 'positioning', 'drivers', 'trend'):
        keep(x, 'dash_' + x)
    for s in ('all', 'live'):
        keep(f'voices_{s}', 'dash_voices', {'p_scope': s})
    seen = set()
    for row in (idx or {}).get('digests', []):
        k = (row['model'], row['d'])
        if k in seen or len({d for _, d in seen} | {row['d']}) > days:
            continue
        seen.add(k)
        keep(f"digests/{row['d']}_{row['model']}", 'dash_digest', {'p_model': row['model'], 'p_d': row['d']})
    for fam in ('takeaways', 'youtube', 'podcast', 'grok', 'substack'):
        fi = keep(f'feeds/{fam}_index', 'dash_feed_index', {'p_family': fam}) or []
        for row in fi[:days]:
            keep(f"feeds/{fam}/{row['d']}", 'dash_feed', {'p_family': fam, 'p_d': row['d']})
    print('private: done')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='desk_dump')
    ap.add_argument('--days', type=int, default=14, help='days of digests and feeds to fetch')
    ap.add_argument('--full', action='store_true', help='also fetch every hybrid anchor/pair/evolving file (~12,700)')
    a = ap.parse_args()
    public(a.out, a.full)
    key, dev = os.environ.get('MACRO_DESK_KEY'), os.environ.get('MACRO_DESK_DEVICE')
    if key and dev:
        private(a.out, key, dev, a.days)
    else:
        print('private tabs skipped (set MACRO_DESK_KEY and MACRO_DESK_DEVICE)')
