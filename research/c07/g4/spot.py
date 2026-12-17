"""Public data only. Run from the repo root with the countries-data directory and optionally --live."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'countries'))
import fetch_all as feeds

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('public', type=Path)
parser.add_argument('--live', action='store_true', help='Check official sites over HTTPS')
args = parser.parse_args()
snap = json.loads((args.public / 'snapshot.json').read_bytes())
series = snap['series']
rows = feeds.read_map()

if args.live:
    uk = [r for r in rows if r['module'] == 'detail_boe_survey']
    today = datetime.now(ZoneInfo('Asia/Singapore')).date().isoformat()
    checked, _ = feeds.refresh(uk, snap, today, 2, None, feeds.utc())
    for r in uk:
        key = r['country'] + '/' + r['indicator']
        actual = checked['series'][key]
        assert actual['state'] == 'ok', actual.get('error')
        assert actual['survey']['published'] <= today and actual['survey']['link'] == actual['source_url']
        if actual['observation_date'] == series[key]['observation_date']:
            assert abs(series[key]['value'] - actual['value']) < 1e-6
    print('G4-25', len(uk), 'survey definitions verified', actual['survey'])

import comparisons as cmp
meta = {(r['country'], r['indicator']): r for r in rows}
visible = json.loads((args.public / 'countries.json').read_bytes())['rows']
cmp.attach(visible, snap, meta)
fiscal = [r for r in visible if r.get('fiscal_pair', {}).get('following') is not None]
for r in fiscal:
    following = series[r['c'] + '/' + r['i'].replace('this_year', 'next_year')]
    assert following['observation_date'] == r['d'] and following['weo_year'] == r['weo_year'] + 1
    assert abs(r['fiscal_pair']['pp'] - (following['value'] - series[r['c'] + '/' + r['i']]['value'])) <= 0.00051
profiles = [r for r in visible if 'peer' in r.get('profile', {})]
assert fiscal and profiles
for r in profiles:
    p = r['profile']
    others = sorted(x['profile']['current'] for x in profiles if x['i'] == r['i'] and x['c'] != r['c']
                    and x['profile']['table'] == p['table'] and x['profile']['issue'] == p['issue'])
    n = len(others)
    assert n == p['n']
    if n >= 3:
        assert abs((others[(n-1)//2]+others[n//2])/2 - p['peer']) < 0.00051
print('G4-24', len(fiscal), 'fiscal pairs,', len(profiles), 'matched debt editions', snap['fetch_utc'])

if args.live:
    import official_rates
    us = next(r for r in rows if r['country']=='United States' and r['splice_into']=='yield_10y')
    body, receipt = feeds.request_body(feeds.spec(us))
    data = official_rates.parse(body, dict(us, _fetched_utc=receipt['fetch_utc']))
    end, value = data[-1]
    s = dict(indicator='yield_10y', value=value, frequency='daily', unit=us['unit'], observation_date=end)
    cmp.rate_context(s, data, us, {})
    prior = s['rate_context']['date']
    assert abs(s['rate_context']['bp'] - (value - dict(data)[prior])*100) < 1e-5
    print('G4-24', end, s['rate_context'])
