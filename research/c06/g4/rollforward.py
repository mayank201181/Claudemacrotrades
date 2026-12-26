"""Read-only comparison of a newer public countries-data build versus the pinned audit."""
import csv
from datetime import datetime, timezone
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snapshot import REFS, REPO, CACHE, get


def read(sha):
    assert re.fullmatch('[0-9a-f]{40}', sha)
    path = CACHE / 'countries' / ('rollforward-' + sha + '.json')
    if not path.exists():
        url = f'https://raw.githubusercontent.com/{REPO}/{sha}/countries.json'
        with urlopen(Request(url, headers={'User-Agent':'MacroDesk/C06'}), timeout=60) as r:
            body = r.read()
        json.loads(body)
        path.write_bytes(body)
    return json.loads(path.read_bytes())


def report(sha):
    before = get('countries','countries.json')
    after = read(sha)
    old = {(r['c'],r['i']):r for r in before['rows']}
    current = {(r['c'],r['i']):r for r in after['rows']}
    decisions = {r['country']:r for r in csv.DictReader((HERE.parent/'policy/decisions.csv').open())}
    daily = {r['key'] for r in csv.DictReader((HERE/'daily.csv').open())}
    covered = {r['key'] for r in csv.DictReader((HERE/'notices.csv').open())}
    print('Snapshot',after['fetch_utc'],sha, 'rows',len(current),'added',len(current.keys()-old.keys()))
    items = []
    for k in sorted(set(old) | set(current)):
        c,i = k
        if (i not in ('policy_rate','last_rate_change','overnight_less_policy','financial_stress_index',
                      'real_policy_rate','y2_less_policy')
            and not (c == 'India' and ('overnight' in i or 'rbi' in i or 'fx_' in i or 'call' in i))
            and '/'.join(k) not in daily | covered):
            continue
        a,b = old.get(k,{}),current.get(k,{})
        delta, current_gap = '', ''
        if i=='policy_rate' and c in decisions and b.get('v') is not None:
            delta=round(100*(b['v']-a['v']),3)
            current_gap=round(float(decisions[c]['official_minus_published_bp'])-delta,3)
        local = ''
        if c == 'Brazil' and i == 'policy_rate':
            local = datetime.fromisoformat(after['fetch_utc']).astimezone(ZoneInfo('America/Sao_Paulo')).date().isoformat()
        r=dict(country=c,indicator=i,pinned_date=a.get('d'),observed=b.get('d'),state=b.get('st','missing'),
               source=b.get('ag'),effective_publisher_from=b.get('sj'),pending=b.get('pending'),
               change_bp=delta,decision_minus_build_bp=current_gap,brasilia_date=local)
        items.append(r)
        if current_gap != '' and (current_gap or delta or b.get('pending')) or (c=='India' and i!='last_rate_change'):
            print(c,i,'old',a.get('d'),'observed',b.get('d'),'status',b.get('st'),'decision gap bp',current_gap,'pending',b.get('pending'))
    with (HERE/'rollforward.csv').open('w') as stream:
        out=csv.DictWriter(stream,list(items[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(items)
    (HERE/'rollforward.json').write_text(json.dumps(dict(
        baseline=REFS['countries'],new_build=sha,fetch_utc=after['fetch_utc'],
        latest_checked_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
        rows=len(current), new_rows=len(current.keys()-old.keys()), checked=len(items)),indent=2)+'\n')


if __name__ == '__main__':
    target = subprocess.check_output(['git','ls-remote','https://github.com/'+REPO+'.git','refs/heads/countries-data'],
                                     text=True).split()[0] if '--latest' in sys.argv else sys.argv[1]
    report(target)
