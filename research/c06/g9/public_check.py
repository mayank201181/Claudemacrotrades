"""Replay the public branch clocks against a pinned check. Run from a C06 checkout."""
from datetime import UTC, date, datetime, timedelta
import base64
import csv
from io import BytesIO, StringIO
import json
from math import isclose
import random
import subprocess
import openpyxl
from pathlib import Path
from zoneinfo import ZoneInfo
import sys
from urllib.request import Request, urlopen

sys.path[:0] = [str(Path.cwd()), str(Path(__file__).resolve().parents[1])]
from snapshot import get, REFS
from scripts import desk_health as health
from history import extensions, engine, release_clock, publication
seed = 20261216
SY = seed // 10000
DAY = timedelta(days=1)


def fx_clocks():
    rows = 0
    first = date(SY, 1, 1)
    for i in range(370):
        d = first + i * DAY
        # The comparison is by civil time, so both winter and summer UTC cuts are exercised.
        ny = datetime(d.year,d.month,d.day,17,tzinfo=ZoneInfo('America/New_York'))
        for instant, due in ((ny - timedelta(seconds=1),d - DAY),(ny,d)):
            while due.weekday() > 4 or (due.month,due.day) in ((1,1),(12,25)):
                due -= DAY
            actual,_ = engine.observation(dict(calendar="FX",asset_class="FX"),instant.astimezone(UTC))
            assert due.isoformat() == actual
            rows += 1
    print("NY close boundary checks",rows,"mismatches 0")


def fixture():
    # All prices are generated. Exercise JPY and non-JPY pips, null spot, signed
    # rates and asynchronous rows without including any external observation.
    rng = random.Random(seed)
    out = []
    for j, key in enumerate(('FWD_USDJPY_1M_T','FWD_EURUSD_1Y_T','SYNTH')):
        start = date(SY,12,31) - 30*DAY
        dates = [(start+i*DAY).isoformat() for i in range(51) if (i+j)%4]
        data = dict(id=key,d=dates,c=[rng.randrange(-64,64)/8 for _ in dates],rolls=[])
        for f in "ohl":
            data[f] = [None]*len(dates)
        if j < 2:
            data['spot'] = [None if i%7==0 else rng.randrange(11,23)/8 for i in range(len(dates))]
        meta = dict(id=key,unit='pips' if j<2 else '%',bar_type='close',asset_class='FX' if j<2 else 'Rates',
                    sub_class='TRADED' if j<2 else 'Swap',first=dates[0],last=dates[-1],status='ok')
        out.append(dict(data=data,meta=meta,to=dates[-4],**{'from':dates[2]}))
    return out


def verify_exports(items, result):
    book = openpyxl.load_workbook(BytesIO(base64.b64decode(result['workbook'])),read_only=True)
    assert book.sheetnames == [x['meta']['id'] for x in items]+['Closes']
    checked, alignment = 0, {}

    def compare(actual, wanted):
        nonlocal checked
        day_value = actual[0] if isinstance(actual[0],str) else actual[0].date().isoformat()
        assert day_value == wanted[0]
        for got, expected in zip(actual[1:],wanted[1:],strict=True):
            if expected is None:
                assert got is None or got == ''
            else:
                assert isclose(float(got),expected,rel_tol=1e-10,abs_tol=1e-10)
        checked += 1

    for j,item in enumerate(items):
        data = item['data']
        values = list(book[data['id']].values)[13:]
        lines = list(csv.reader(StringIO(result['csvs'][j])))[13:]
        expected = []
        for i,day in enumerate(data['d']):
            if not item['from'] <= day <= item['to']:
                continue
            close = data['c'][i]
            cells = [day,None,None,None,close]
            if 'spot' in data:
                spot = data['spot'][i]
                if spot is None:
                    cells.extend([None]*3)
                else:
                    outright = spot + close / (100 if j==0 else 10000)
                    diff = 100 * (outright/spot - 1) * 365 / (30 if j==0 else 365)
                    cells.extend([spot,outright,diff])
            expected.append(cells)
            alignment.setdefault(day,[None]*len(items))[j] = close
        for xlsx, line, row in zip(values,lines,expected,strict=True):
            compare(xlsx,row)
            compare(line,row)
    for actual, day in zip(list(book['Closes'].values)[13:],sorted(alignment),strict=True):
        compare(actual,[day,*alignment[day]])
    book.close()
    print(result['version'], "spreadsheet rows verified",checked,"including",len(alignment),"aligned dates")

def later():
    commit = Path(__file__).with_name('health_head.txt').read_text().strip()
    url = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/' + commit + '/health.json'
    with urlopen(Request(url,headers={'User-Agent':'MacroDesk/C06'}),timeout=30) as stream:
        doc = json.load(stream)
    print("Latest recheck",commit,doc['checked_utc'],"failed tabs",
          [r['tab'] for r in doc['tabs'] if r['status']=='fail'],
          "jobs",[x.split(' https:')[0] for x in doc['failing_jobs']])
    return doc


def missing_coverage(at, version):
    # Isolate both implementations. Do not use live jobs, secrets or dispatch.
    filename = 'scripts/desk_health.py'
    text = (subprocess.check_output(['git','show','6ca027bde8cb4d2ed9a12dcd4545f297efb6fb85:'+filename])
            if version == 'base' else Path(filename).read_bytes())
    test = dict(__name__='offline_health', __file__=str(Path(filename).resolve()))
    exec(compile(text, filename, 'exec'), test)
    day = test['expected_session'](at).isoformat()
    equity = dict(last=day, id='INDEX', calendar='XNYS', status='fresh')

    def fake_ledger(branch, root, _day):
        if branch == 'countries':
            (root / branch).mkdir()
            (root / branch / 'countries.json').write_text(json.dumps(
                dict(fetch_utc=at.isoformat(),as_of=day,rows=[])))
        return dict(series=[equity])

    def fake_get(url, *args):
        if url.endswith('/labels.json'):
            return dict(rows=[dict(asset='INDEX',cls='equities',last_date=day)])
        if url.endswith('/cftc.json'):
            report = test['cftc_tab'](dict(meta={}), at)['expected']
            return dict(meta=dict(report_date=report),rows=[])
        return dict(built_at=at.isoformat(),series=[])

    test.update(get=fake_get, remote=fake_ledger, flows_enabled=lambda: False,
                history_tab=lambda *_: dict(tab='History',branch='history',status='ok'),
                post=None, repair=None)
    doc = test['check'](at, token=None, do_repair=False)
    rows = [t for t in doc['tabs'] if t['branch'] in ('drivers','trend','alt','asiaflows','countries','cftc')]
    assert all(t.get('repair') is None for t in rows)
    print(version, 'equity-only Drivers and Trend, four empty publications',
          {x['branch']:x['status'] for x in rows}, 'repair requests 0')

source = get('health', 'health.json')
at = datetime.fromisoformat(source['checked_utc'])
print(f"health-data commit {REFS['health']} checked {at.isoformat()}")
rows = {t["branch"]: t for t in source['tabs']}
print("Failed publication checks", [tab["tab"] for tab in rows.values() if tab["status"] == "fail"])
print("Job failures", [line.split(' https:')[0] for line in source['failing_jobs']])
print("History", {k:rows["history"][k] for k in ("status","as_of","stale","failed","affected","rows")})
print("Flows generated in receipt vs pinned branch",rows["flows"]["generated_utc"], get("flows","flows.json")["generated_utc"])
newer = later()
for key in ('technicals','hybrid','vol','drivers','countries'):
    report = get(key, 'freshness.json')
    spot = [r for r in report['series'] if '/' not in r['id'] and r['calendar']=='FX' and r['last']]
    print(key, 'FX rows with date', len(spot), 'latest', max([x['last'] for x in spot], default=None))
    if key!='countries':
        published = health.market_tab(key,report,health.expected_session(at))
        assert published['as_of'] == max(x['last'] for x in spot)
        assert published['as_of'] == rows[key]['as_of']
for key, fn in [('seasonality','meta.json'), ('analogs','index.json'), ('technicals-h4','h4.json')]:
    d = get(key,fn)
    if key == 'analogs':
        built = datetime.fromisoformat(d['cutoff'])
        allowed = (at - built).total_seconds() / 3600
        print(key, 'index cutoff', built.isoformat(), 'age hours', round(allowed, 2))
    elif key == 'technicals-h4':
        built = datetime.fromisoformat(d['generated_utc'])
        print(key, 'generated UTC', built.isoformat(), 'age minutes', round((at - built).total_seconds()/60, 1))
    else:
        print(key, 'history through', d['asof'], 'NY clock', at.astimezone(ZoneInfo('America/New_York')).isoformat())
    if hasattr(health, "publication_tab"):
        checked = health.publication_tab(key, d, at)
        advanced = health.publication_tab(key, d, at + timedelta(days=8))
        print(key,'receipt present',key in rows, 'replayed', checked['status'], 'after 8d',advanced['status'], 'repair', advanced['repair'])
    else:
        print(key, 'receipt present', key in rows)

catalogue = extensions.universe()
print("History public catalogue", len(catalogue), "print-driven", sum(publication.policy(s)[0] == 'print' for s in catalogue))
is_curve = lambda s: s['asset_class'] == 'Rates' and s['id'].startswith('CRV_')
print("Curves with registered alternate prefix", [s['id'] for s in catalogue if is_curve(s) and s.get('prefix')][:10])
specs = [s for s in catalogue if s['id'] in ('CRV_UK_GOV_2Y','CRV_UK_GOV_5Y','CRV_UK_GOV_10Y')]
assert len(specs) == 3 and all(s['source'] == 'Bank of England' for s in specs)
pause = release_clock.BOE_LAST
next_release = release_clock._release(release_clock.BOE_RETURN, release_clock.BY_SOURCE['Bank of England'])
inside = release_clock._release(pause + timedelta(days=6), release_clock.BY_SOURCE['Bank of England'])
due = health.prior_close(pause, specs[0]['calendar'], 'daily').isoformat()
legs = []
for s in specs:
    expected, forward = engine.observation(s, inside)
    item = engine.freshness(dict(engine.blank(s), last=due, status='ok', rows=2), expected, forward, now=inside)
    assert item['stale'] == 0 and item['release']['due'] == due
    legs.append(item)
print("BoE last due close",due,"during pause",inside.isoformat(),"next release",next_release.isoformat())
fx_clocks()
payload = dict(receipt=source,newer=newer, legs=legs, inside=inside.isoformat(), resume=next_release.isoformat(),
               items=fixture())
process = subprocess.run(['node',Path(__file__).with_name('compare.cjs')],input=json.dumps(payload),
                         text=True,check=True,stdout=subprocess.PIPE)
results = [json.loads(s) for s in process.stdout.splitlines()]
for result in results:
    verify_exports(payload['items'],result)
print("Case | base | checkout")
for key in results[0]['result']:
    print(key, *(json.dumps(result['result'][key],sort_keys=True) for result in results),sep=' | ')

for version in ('base','checkout'):
    missing_coverage(at, version)
doc = get('cftc','cftc.json')
print('CFTC report date',doc['meta']['report_date'],'matching rows',
      sum(x.get('d') == doc['meta']['report_date'] for x in doc['rows']))
for branch, file in [('alt','alt.json'), ('asiaflows','asiaflows.json')]:
    doc = get(branch, file)
    print(branch,'series',len(doc['series']),'dated',sum(bool(s.get('as_of')) for s in doc['series']),
          'with failure report',sum(bool(s.get('error')) for s in doc['series']))
doc = get('countries','countries.json')
print('Countries rows',len(doc['rows']),'fetch UTC',doc['fetch_utc'])
