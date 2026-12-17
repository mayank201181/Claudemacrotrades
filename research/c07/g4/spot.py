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

import decisions as d
d.attach(visible, snap, feeds.derive.EURO, {}, {})
pairs = [r for r in visible if r['i'] == 'policy_rate' and 'decision' in r]
for r in pairs:
    p = r['decision']
    assert r['c'] != 'India' and p['previous'] < p['date'] <= snap['as_of']
    assert p['observed'] == r['d'] and abs(p['fixing'] - r['v']) < .0001
    assert abs((p['rate'] - p['prior'])*100 - p['bp']) < .0001
    if p.get('news_link'):
        assert 'local' not in p and 'sgt' not in p
        assert p['news_local'] and p['news_sgt'] and p['news_utc']
        assert p['reference_url'] != p['news_link'] and p['reference_kind'] and p['reference_local']
        local = datetime.fromisoformat(p['date']+'T'+p['reference']).replace(tzinfo=ZoneInfo(p['tz']))
        assert local.astimezone(d.SGT).strftime('%Y-%m-%d %H:%M') == p['reference_sgt']
        assert local <= datetime.fromisoformat(p['news_utc'])
    if r['c'] == 'Japan':
        assert p['kind'] == 'release' and p['time_source'] == p['link']
print('G4-22', len(pairs), 'decision pairs, earlier fixings',
      [(r['c'],r['d']) for r in pairs if r['d'] < r['decision']['date'] and r['decision']['rate'] != r['v']])
assert pairs
if args.live:
    def download(url):
        body, info = feeds.request_body(('GET', url, '{}', 'null'))
        assert info['http'] == 200, url
        return body.decode('utf-8', 'replace')
    ledger = d.archive({})
    for c in (d.BOE, d.RBA, d.FED):
        p = ledger[c]
        prior = dict(p, date=p['previous'], rate=p['prior'], link=p['prior_link'])
        assert d.current(c, p['date'], prior, download) == p
        print('G4-22', c, p['date'], 'effective', p['effective'], p['bp'], 'bp')

import notices
notices.attach(visible, snap)
events = [r for r in visible if 'notice' in r]
matched = []
for r in events:
    n = r['notice']
    assert n['previous'] < n['period'] < n['released'] <= snap['as_of'] and n['sgt']
    q = n.get('comparison', n)
    if q.get('forecast') is not None:
        assert q['cutoff'] < n['released']+'T'+n['clock'] and q['forecast_link'].startswith('https://')
        assert 'T' in q['cutoff'] or q['cutoff'] < n['released']
        if q is not n:
            assert 'forecast' not in n and n['unit'] != q['unit']
        print('G4-23', r['c'], q['forecast_source'], q['cutoff'], 'gap', round(q['value']-q['forecast'], 4),
              'pp' if q['unit'].startswith('%') else q['unit'])
    if not n['note'] or r['c'] == 'Mexico':
        if r['d'] == n['period']:
            match = n['value']
        elif r['d'] == n['previous']:
            match = n['revised'] if r['c'] == 'Japan' else n['prior']
        else:
            continue
        assert abs(r['v'] - match) < (0.05 if r['c'] == 'South Africa' else 0.005)
        matched.append(r['c'])
assert len(events) == len(notices.PUBLICATIONS) and matched
print('G4-23', len(events), 'linked notices, matched feed readings', matched)

# Rebuild the pinned publication from its unmodified public input. No publisher,
# object-store or authenticated history endpoint is called by this check.
if (args.public / 'hist').is_dir():
    import market_history
    import shutil
    import subprocess
    import tempfile
    old = json.loads((args.public / 'countries.json').read_bytes())
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        shutil.copytree(args.public / 'hist', out / 'hist')
        shutil.copyfile(args.public / 'snapshot.json', out / 'snapshot.json')
        subprocess.run([sys.executable, ROOT / 'countries/slim.py', out / 'snapshot.json',
                        out / 'countries.json'], check=True)
        market_history.audit(out)
        rebuilt = json.loads((out / 'countries.json').read_bytes())
        assert old['cal'] == rebuilt['cal']
        for prior, current in zip(old['rows'], rebuilt['rows'], strict=True):
            assert all(current[k] == v for k, v in prior.items()), (prior['c'], prior['i'])
            if prior['c'] == 'India':
                assert prior == current
        print('Public history audit and legacy fields verified on', len(rebuilt['rows']), 'rows')
