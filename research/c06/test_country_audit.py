"""G4 regression checks. The optional observed-data check reads pinned public data locally."""
import csv
import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'countries'))
import fetch_all as feeds
from scripts import freshness

DAY = date(2026, 12, 16)
STAMP = DAY.isoformat() + 'T09:00:00+00:00'


def slim(tmp_path, series, day=DAY, stamp=STAMP):
    src, result = tmp_path / 'input.json', tmp_path / 'countries.json'
    src.write_text(json.dumps(dict(series=series, as_of=day.isoformat(), fetch_utc=stamp)))
    subprocess.run([sys.executable, ROOT / 'countries/slim.py', src, result], check=True)
    return json.loads(result.read_bytes())


def view(doc, country, mode='country', now=STAMP):
    code = """
const fs = require('fs'), vm = require('vm');
const {doc, country, mode, now} = JSON.parse(fs.readFileSync(0,'utf8'));
const ctx = {window:{},document:{getElementById:()=>true},now,
  localStorage: {getItem:key=>({'md.cty.sel':country,'md.cty.view':mode}[key])},
  fetch:async()=>({ok:true,json:async()=>doc})};
vm.createContext(ctx);
vm.runInContext('Date.now=()=>Date.parse(now)',ctx);
vm.runInContext(fs.readFileSync('site/countries.js','utf8'),ctx);
const el = {querySelectorAll:()=>[],querySelector:()=>null};
ctx.window.MacroDeskCountries.render(el,{esc:String,active:()=>true}).then(()=>console.log(el.innerHTML));
"""
    raw = json.dumps(dict(doc=doc, country=country, mode=mode, now=now))
    return subprocess.run(['node', '-e', code], cwd=ROOT, input=raw, text=True, capture_output=True, check=True).stdout


def test_structural_monitor_refresh_and_retention(tmp_path, monkeypatch):
    import zlib
    import fd_fm_pdf
    rows = [r for r in feeds.read_map() if r['module']=='fd_fm_pdf' and r['country']=='Japan']
    assert len(rows)==3

    def pdf(n):
        tokens = ['Table A23. Advanced Economies: Structural Fiscal Indicators', 'Financing Need,',
                  'Maturity,', 'Nonresident', 'Japan'] + [f'{i + n}.0' for i in range(12)]
        stream = zlib.compress(''.join('('+t+') Tj\n' for t in tokens).encode())
        return b'%PDF\n1 0 obj\n/FlateDecode\nstream\n'+stream+b'\nendstream\nendobj'

    def refresh(previous, month, failure=None):
        catalogue = ('PUBLICATION_DATE\n'+date(DAY.year, month, 1).isoformat()+'\n').encode()
        def batches(specs, *_):
            result = {}
            for key in specs:
                detail = key[1].endswith('msa.pdf')
                failed = failure == ('pdf' if detail else 'catalogue')
                meta = dict(fetch_utc=STAMP,http=200)
                if failed:
                    meta.update(http=403,error='HTTP 403')
                result[key] = (b'' if failed else pdf(month) if detail else catalogue),meta
            return result
        monkeypatch.setattr(feeds,'get_batches',batches)
        result = feeds.refresh(rows, previous, DAY.isoformat(), 1, None, STAMP)[0]
        compact = slim(tmp_path,result['series'])
        visible = [r for r in compact['rows'] if r['c']=='Japan']
        assert len(visible)==len(rows)
        assert all('month-end' in r['note'] and r['note'].endswith('.') for r in visible)
        return result

    april = refresh({},4)
    october = refresh(april,10)
    for issue, month, day, part in ((april,4,15,'april'), (october,10,31,'october')):
        for row in rows:
            current = issue['series']['Japan/'+row['indicator']]
            assert current['state']=='ok' and current['value']==month+row['params']['col']
            assert current['observation_date']==date(DAY.year,month,day).isoformat()
            assert f'/{part}/' in current['source_url']
        for fail in ('pdf','catalogue'):
            held = refresh(issue,10,fail)
            for key, latest in issue['series'].items():
                carry = held['series'][key]
                assert carry['state']=='retained'
                for field in ('value','observation_date','source_url','last_success_utc'):
                    assert carry[field]==latest[field]
    with pytest.raises(ValueError, match='not a PDF'):
        fd_fm_pdf.parse(b'error',rows[0])


def test_structural_monitor_public_edition_selection():
    import fd_fm_pdf
    if 'C06_CACHE' not in os.environ:
        pytest.skip('set C06_CACHE to the pinned public snapshot')
    doc = json.loads((Path(os.environ['C06_CACHE'])/'countries/countries.json').read_bytes())
    month = {r['d'] for r in doc['rows'] if r['i']=='imf_growth_this_year'}
    assert len(month)==1
    catalogue = ('PUBLICATION_DATE\n'+month.pop()+'\n').encode()
    old = {(r['c'],r['i']):r for r in doc['rows']}
    rows = [r for r in feeds.read_map() if r['module']=='fd_fm_pdf']
    assert len(rows)==62
    for row in rows:
        pinned = old[row['country'],row['indicator']]
        assert pinned['st']=='retained' and '/april/' in pinned['src']
        selected = fd_fm_pdf.discover(catalogue,row)
        if row['country']=='India':
            assert selected==pinned['src']
        else:
            assert '/october/' in selected and selected.endswith('/english/msa.pdf')
            assert 'without these tables' not in row['notes']
        with pytest.raises(ValueError, match='verified IMF'):
            fd_fm_pdf.discover(('PUBLICATION_DATE\n'+STAMP+'\n').encode(),row)


def test_weo_reference_year_survives_rollover_and_failure(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from datetime import timezone
    import fd30
    country = 'Australia'
    keys = ['imf_growth_this_year', 'imf_growth_next_year']
    rows = [r for r in feeds.read_map() if r['country'] == country and r['indicator'] in keys]
    assert len(rows) == 2
    p = rows[0]['params']
    publication = DAY.isoformat()
    years = [DAY.year + i for i in range(3)]

    def refresh(previous, moment, n):
        clock = SimpleNamespace(datetime=SimpleNamespace(now=lambda tz: moment.astimezone(tz)), timezone=timezone)
        monkeypatch.setattr(fd30, 'dt', clock)
        stamp = moment.isoformat()
        body = 'COUNTRY,INDICATOR,TIME_PERIOD,OBS_VALUE,PUBLICATION_DATE\n' + ''.join(
            f"{p['c']},{p['s']},{yr},{idx + 1},{publication}\n" for idx,yr in enumerate(years[:n]))
        meta = dict(fetch_utc=stamp, http=200) if n else dict(fetch_utc=stamp,http=503,error='fixture')
        monkeypatch.setattr(feeds, 'get_batches', lambda specs, *_: {k:(body.encode(),meta) for k in specs})
        result = feeds.refresh(rows, previous, moment.date().isoformat(), 1, None, stamp)[0]
        doc = slim(tmp_path, result['series'], moment.date(), stamp)
        compact = {r['i']:r for r in doc['rows'] if r['c'] == country}
        for i in keys:
            assert compact[i]['weo_year'] == result['series'][country + '/' + i]['weo_year']
            assert compact[i]['d'] == publication
            assert str(compact[i]['weo_year']) in compact[i]['note']
        return result, [compact[k] for k in keys]

    turn = datetime(years[1],1,1,tzinfo=timezone.utc)
    opening, pair = refresh({}, turn - timedelta(hours=1), 2)
    assert [r['weo_year'] for r in pair] == years[:2]
    partial, pair = refresh(opening, turn, 2)
    assert [(r['weo_year'],r['st'],r['v']) for r in pair] == [(years[1],'ok',2),(years[1],'retained',2)]
    fresh, pair = refresh(partial, turn + timedelta(hours=1), 3)
    assert [r['weo_year'] for r in pair] == years[1:]
    _, held = refresh(fresh, turn + timedelta(days=1), 0)
    assert [(r['weo_year'],r['st']) for r in held] == [(y,'retained') for y in years[1:]]
    screen = view(dict(rows=held, as_of=turn.date().isoformat(), cal=[]), country)
    assert all(f'WEO {y}' in screen for y in years[1:])


def test_weo_legacy_note_does_not_prove_retained_target(tmp_path):
    key = 'imf_growth_this_year'
    entries = {c+'/'+key:dict(country=c,indicator=key,frequency='Semiannual vintage',state='retained',
                              observation_date=DAY.isoformat(),value=1,unit='% y/y') for c in ['Australia','India']}
    doc = slim(tmp_path, entries)
    rows = {r['c']:r for r in doc['rows'] if r['i']==key}
    assert all('weo_year' not in r for r in rows.values())
    assert 'unverified' in rows['Australia']['note'] and 'unverified' not in rows['India']['note']
    assert 'WEO target year unverified' in view(doc, 'Australia')


def test_weo_public_reference_year_matches_edition(tmp_path):
    cache = os.environ.get('C06_CACHE')
    if not cache:
        pytest.skip('requires pinned public Countries files')
    doc = json.loads((Path(cache)/'countries/countries.json').read_text())
    pairs = [r for r in doc['rows'] if r['i'].startswith('imf_') and r['i'].endswith('_year') and r['c']!='India']
    assert len(pairs) == 150
    year = datetime.fromisoformat(doc['fetch_utc']).year
    assert all(f"reference year {year + int(r['i'].endswith('_next_year'))}" in r['note'] for r in pairs)
    # Older files do not carry the year selected by the live parser.
    assert 'WEO target year unverified' in view(doc, 'Australia')


def test_trade_breakdown_shows_display_units_age_and_matching_rank_only():
    products = [dict(product=f'P{n}',hs6=str(400000+n),usd_thousands=n*1000000) for n in (5,3,4,2,1)]
    base = dict(c='Mexico', i='exports_top5_products', b='trade_detail', st='ok',
                d=(DAY-timedelta(days=501)).isoformat(), f='annual', age=501,
                v=json.dumps(products), u='ranked names, USD and shares')
    other = dict(base, b='energy_commodities', i='main_commodity_export',
                 v=json.dumps(products[1]), u='HS6 name/code and USD thousands')
    doc = dict(rows=[base,other], cal=[], as_of=DAY.isoformat(), ok=2, total=2)
    html = view(doc,'Mexico')
    assert 'P3 3.0 bn' in html and 'USD bn · #3 of 5 HS6 exports' in html
    assert 'USD thousands' not in html and html.count('observation 501d old') == 2
    for bad in [dict(base, d=DAY.isoformat()),dict(base, c='Canada'),dict(base,v='['),
                dict(base,v=json.dumps(products[:-1]+[products[0]])),
                dict(base,v=json.dumps([dict(p,usd_thousands=p['usd_thousands']+1) for p in products]))]:
        doc['rows'][0] = bad
        assert 'export rank unverified' in view(doc, 'Mexico')


def test_trade_breakdown_age_is_distinct_from_retention_and_missing_is_not_zero():
    row = dict(c='China', i='imports_top5_partners_monthly', b='trade_detail', st='retained',
               d=(DAY-timedelta(days=75)).isoformat(), f='monthly', age=75,
               v=json.dumps([dict(partner='A', share_pct=2)]), u='ranked partners and USD')
    customs = dict(row, i='china_customs_by_partner_preliminary', u='JSON object, USD millions',
                   v=json.dumps(dict(A=dict(exports_usd_million=1000),B=dict(imports_usd_million=0))))
    doc = dict(rows=[row,customs],cal=[],as_of=DAY.isoformat(),ok=0,total=2)
    html = view(doc,'China')
    assert 'Share of imports' in html and 'A 2.0%' in html
    assert 'kept' in html and '75d old' not in html and 'USD millions' not in html
    assert 'A exp 1.0 / imp — bn' in html and 'B exp — / imp 0.0 bn' in html
    row.update(age=76,st='ok',d=(DAY-timedelta(days=76)).isoformat())
    assert view(doc,'China').count('observation 76d old') == 1


@pytest.mark.skipif(not os.getenv('C06_CACHE'), reason='requires pinned trade observations')
def test_public_trade_breakdown_and_india_control():
    doc = json.loads((Path(os.environ['C06_CACHE'])/'countries/countries.json').read_bytes())
    for c in ('Australia','France','Philippines','United States','India'):
        item = next(r for r in doc['rows'] if r['c']==c and r['i']=='main_commodity_export')
        html = view(doc,c)
        if c=='India':
            assert item['u'] in html and 'of 5 HS6 exports' not in html
            continue
        items = next(r for r in doc['rows'] if r['c']==c and r['i']=='exports_top5_products')
        x = json.loads(item['v'])
        assert item['d']==items['d']
        rank = json.loads(items['v']).index(x)+1
        assert f'USD bn · #{rank} of 5 HS6 exports' in html
        assert f"observation {item['age']}d old" in html and 'USD thousands' not in html


def test_composition_label_follows_source_not_country_name():
    row = dict(c='Euro area', i='hours_worked', b='labour', st='ok', d=DAY.isoformat(),
               f='quarterly', v=1, u='% y/y', note='reporting geography EA.')
    doc = dict(rows=[row], cal=[], as_of=DAY.isoformat(), ok=1, total=1)
    assert 'EA · changing membership' in view(doc, row['c'])
    row['note'] = 'reporting geography EA21.'
    assert 'changing membership' not in view(doc, row['c'])
    row['note'] = 'EA21 fixed composition.'
    assert 'EA21 · fixed membership' in view(doc, row['c'])
    row['c'] = 'Germany'
    assert 'membership' not in view(doc, row['c'])


@pytest.mark.skipif(not os.getenv('C06_CACHE'), reason='requires pinned public compact')
def test_euro_membership_on_public_labour_rows():
    doc = json.loads((Path(os.environ['C06_CACHE'])/'countries/countries.json').read_bytes())
    html = view(doc, 'Euro area')
    assert html.count('EA · changing membership') == 2
    assert html.count('EA21 · fixed membership') >= 3


def test_us_tic_labels_preserve_the_country_subtotal(tmp_path):
    key = 'tic_net_us_equities'
    raw = {'United States/'+key: dict(country='United States', indicator=key, state='ok',
           unit='USD millions', observation_date=DAY.isoformat(), value=1, frequency='monthly')}
    doc = slim(tmp_path,raw)
    row = doc['rows'][0]
    assert row['v'] == 1 and 'All Countries (69995)' in row['note']
    assert 'international and regional organisations' in row['note']
    assert 'All Countries · excludes' in view(doc,'United States')
    rows = [r for r in feeds.read_map() if r['country']=='United States' and r['indicator'].startswith('tic_net_us_')]
    assert len(rows)==3 and all(r['params']['country_name']=='All Countries' for r in rows)


@pytest.mark.skipif(not os.getenv('C06_CACHE'), reason='requires public compact')
def test_existing_us_tic_edition_discloses_coverage():
    doc = json.loads((Path(os.environ['C06_CACHE'])/'countries/countries.json').read_bytes())
    html = view(doc,'United States')
    assert html.count('All Countries · excludes') == 3
    assert 'All Countries · excludes' not in view(doc,'Canada')


def test_older_leg_controls_both_receipt_and_sgt_rollover(tmp_path, monkeypatch):
    rows = [r for r in feeds.read_map() if r['country'] in ('United States', 'Japan')
            and r['indicator'] == 'yield_10y']
    local = DAY.isoformat()
    base = (DAY - timedelta(days=2)).isoformat()
    points = {'Japan': [(local, 2.5)], 'United States': [(base, 1.0)]}
    monkeypatch.setattr(feeds, 'get_batches', lambda keys, *_:
                        {key: (b'', {'http': 200, 'fetch_utc': STAMP}) for key in keys})
    for row in rows:
        module = feeds.importlib.import_module(row['module'])
        monkeypatch.setattr(module, 'parse', lambda body, r: points[r['country']])
    series = feeds.refresh(rows, {}, local, 1, None, STAMP)[0]['series']
    spread = series['Japan/spread_10y_ust']
    assert spread['value'] == 150 and spread['observation_date'] == local and spread['benchmark_date'] == base
    doc = slim(tmp_path, series)
    receipt = next(r for r in freshness.countries(doc, ROOT, DAY) if r['id'].endswith('spread_10y_ust'))
    assert receipt['last'] == base and receipt['lag_sessions'] == 1
    assert 'UST 14 Dec 26 · stale by 1 trading day' in view(doc, 'Japan')
    assert 'UST 14 Dec 26 · stale by 2 trading days' in view(doc, 'Japan', now=local+'T16:01:00Z')
    points['United States'].append((local, 1.5))
    new = feeds.refresh(rows, {}, local, 1, None, STAMP)[0]['series']['Japan/spread_10y_ust']
    assert 'benchmark_date' not in new and new['value'] == 100


def test_monthly_spread_keeps_monthly_percentiles(tmp_path, monkeypatch):
    rows = [r for r in feeds.read_map() if r['country'] in ('United States', 'Australia')
            and r['indicator'] == 'yield_10y']
    ref = [(DAY.replace(month=i, day=j).isoformat(), j / 10) for i in range(1, 13) for j in (1, 3)]
    loc = [(d, 2) for d, v in ref if d.endswith('03')]
    monkeypatch.setattr(feeds, 'get_batches', lambda keys, *_:
                        {key: (b'', {'http': 200, 'fetch_utc': STAMP}) for key in keys})
    for row in rows:
        module = feeds.importlib.import_module(row['module'])
        monkeypatch.setattr(module, 'parse', lambda body, r: ref if r['country'] == 'United States' else loc)
    series = feeds.refresh(rows, {}, DAY.isoformat(), 1, None, STAMP)[0]['series']
    spread = series['Australia/spread_10y_ust']
    assert spread['value'] == 180 and spread['percentile']['1'] == 50
    doc = slim(tmp_path, series)
    row = next(r for r in doc['rows'] if r['i'] == 'spread_10y_ust')
    assert row['f'] == 'monthly' and 'monthly averages' in row['u']
    assert 'lag_sessions' not in row


@pytest.mark.skipif(not os.getenv('C06_CACHE'), reason='requires the pinned G4 public inputs')
def test_published_spreads():
    raw = json.loads((Path(os.environ['C06_CACHE']) / 'countries/snapshot.json').read_bytes())
    data = raw['series']
    base = data['United States/yield_10y']
    count = 0
    for key, row in data.items():
        if row['indicator'] != 'spread_10y_ust' or row['state'] != 'ok':
            continue
        local = data[row['country'] + '/yield_10y']
        if local['frequency'] != 'daily' or local['observation_date'] <= base['observation_date']:
            continue
        assert row['value'] == round(100 * (local['value'] - base['value']), 2)
        count += 1
    assert count > 0


def test_policy_warning_uses_actual_release_instant_and_exempts_change_only(tmp_path):
    with (ROOT / 'countries/cb_meetings.csv').open() as f:
        release = next(x for x in csv.DictReader(f) if x['country'] == 'Canada')
    from zoneinfo import ZoneInfo
    when = datetime.fromisoformat(release['decision_date'] + 'T' + release['decision_time_local']).replace(
        tzinfo=ZoneInfo(release['tz'])).astimezone(ZoneInfo('Asia/Singapore'))
    d = (when.date() - timedelta(days=1)).isoformat()
    entries = {'Canada/' + i: dict(country='Canada', indicator=i, observation_date=d,
                                   observation_age_days=1, state='ok', value=1, unit='%',
                                   frequency='daily observations; weekly publication')
               for i in ('policy_rate', 'last_rate_change', 'y2_less_policy')}
    def pack(at):
        return slim(tmp_path, entries, at.date(), at.isoformat())['rows']

    assert all('policy_check' not in row for row in pack(when - timedelta(minutes=1)))
    assert all((row.get('policy_check') or row.get('pending')) == release['decision_date'] for row in pack(when))
    entries['Canada/policy_rate']['frequency'] = 'on change'
    assert all('policy_check' not in row for row in pack(when))
    entries['Canada/policy_rate'].update(frequency='daily observations; weekly publication',
                                         observation_date=release['decision_date'])
    assert all('policy_check' not in row for row in pack(when))


def test_all_surfaces_distinguish_retention_and_unavailable():
    old = (DAY - timedelta(days=17)).isoformat()
    row = dict(c='Canada', i='cpi_yoy', b='inflation', st='retained', d=old, f='monthly',
               last_good_utc=old + 'T00:00:00Z', v=1, lag='pending release', u='% y/y')
    rows = [row, dict(row, i='exports_top5_partners_monthly', b='trade_detail',
                      v='[{"partner":"test","share_pct":2}]'),
            dict(row, i='auction_calendar', v=old, b='fiscal_detail', lag=None)]
    event = dict(c='Canada', i=['cpi_yoy'], d=DAY.isoformat(), k='data', ev='CPI')
    doc = dict(rows=rows, cal=[event], as_of=DAY.isoformat(), ok=0, total=len(rows))
    html = view(doc, 'Canada')
    assert html.count('kept · last fetch succeeded 17d ago') == 3
    assert 'unavailable' in html and old not in html
    assert 'pending release' in html.split('cty-glance')[1].split('cty-block')[0]
    calendar = view(doc, 'Canada', mode='calendar')
    assert 'Last observed' in calendar and 'kept · last fetch succeeded 17d ago' in calendar


@pytest.mark.skipif(not os.getenv('C06_CACHE'), reason='requires the pinned G4 public inputs')
def test_pinned_overdue_policy_and_glance(tmp_path):
    folder = Path(os.environ['C06_CACHE']) / 'countries'
    raw = json.loads((folder / 'snapshot.json').read_bytes())
    old = json.loads((folder / 'countries.json').read_bytes())
    doc = slim(tmp_path, raw['series'], date.fromisoformat(raw['as_of']), raw['fetch_utc'])
    flagged = {r['c'] for r in doc['rows'] if r['i'] == 'policy_rate' and (r.get('policy_check') or r.get('pending'))}
    assert {'New Zealand', 'Canada', 'Indonesia'} <= flagged
    assert 'Taiwan' not in flagged
    assert not any(r.get('policy_check') for r in doc['rows'] if r['c'] == 'India')
    fields = ('st', 'd', 'v', 'u', 'f')
    before = {r['i']: tuple(r[k] for k in fields) for r in old['rows'] if r['c'] == 'India'}
    after = {r['i']: tuple(r[k] for k in fields) for r in doc['rows'] if r['c'] == 'India'}
    assert before == after
    html = view(doc, 'Indonesia', now=raw['fetch_utc'])
    glance = html.split('cty-glance')[1].split('cty-block')[0]
    assert 'Historical · verify' in html
    assert 'kept' in glance and 'newer period scheduled' in glance
    us = view(doc, 'United States', now=raw['fetch_utc'])
    assert '2y less policy' in us and 'Priced path' not in us
    current = next(r for r in doc['rows'] if (r['c'],r['i'])==('United States','industrial_production'))
    prior = next(r for r in old['rows'] if (r['c'],r['i'])==('United States','industrial_production'))
    assert '2017' not in current['u'] and current['u'].startswith('% y/y')
    assert (current['d'],current['v'],current['chg']) == (prior['d'],prior['v'],prior['chg'])


def test_treasury_curve_identity_and_completed_close():
    import official_rates
    nominal = b'Date,2 Yr,5 Yr,10 Yr,30 Yr\n12/16/2026,4,5,6,7\n12/15/2026,2,4,3,5\n'
    real = b'Date,5 YR,10 YR,30 YR\n12/16/2026,1,2,3\n12/15/2026,2,3,4\n'
    row = dict(params=dict(source='treasury', tenors=['10 YR', '2 YR']), _fetched_utc=STAMP)
    assert official_rates.parse(nominal, row) == [('2026-12-15', 100)]
    row['_fetched_utc'] = '2026-12-16T22:00:00Z'
    assert official_rates.parse(nominal, row)[-1] == ('2026-12-16', 200)
    with pytest.raises(ValueError, match='Unexpected'):
        official_rates.parse(real, row)
    row['params'].update(real=True, tenors=['10 YR'])
    assert official_rates.parse(real, row)[-1] == ('2026-12-16', 2)
    with pytest.raises(ValueError, match='Unexpected'):
        official_rates.parse(nominal, row)
    with pytest.raises(ValueError, match='conflicting'):
        official_rates.parse(real + b'12/16/2026,1,3,4\n', row)


def test_policy_splice_checks_overlap_and_updates_change_date(monkeypatch):
    rows = [r for r in feeds.read_map() if r['country'] == 'United Kingdom'
            and r['indicator'] in ('policy_rate', 'policy_rate__pub', 'last_rate_change')]
    daily = b'TIME_PERIOD,OBS_VALUE\n2026-12-10,3\n2026-12-11,4\n2026-12-14,4\n'
    official = b'DATE,IUDBEDR\n10 Dec 2026,3\n11 Dec 2026,4\n14 Dec 2026,4\n15 Dec 2026,4\n'
    def collect(body, prior=None):
        monkeypatch.setattr(feeds, 'get_batches', lambda keys, *_:
                            {key: (body if 'bankofengland.co.uk' in key[1] else daily,
                                   {'http': 200, 'fetch_utc': STAMP}) for key in keys})
        return feeds.refresh(rows, prior or {}, DAY.isoformat(), 1, None, STAMP)[0]
    kept = collect(official)
    assert kept['series']['United Kingdom/policy_rate']['observation_date'] == '2026-12-15'
    assert kept['series']['United Kingdom/last_rate_change']['value'] == '2026-12-11'
    raised = collect(official.replace(b'15 Dec 2026,4', b'15 Dec 2026,5'))
    assert raised['series']['United Kingdom/last_rate_change']['value'] == '2026-12-15'
    repeated = collect(official.replace(b'15 Dec 2026,4', b'15 Dec 2026,5'), raised)
    lr = repeated['series']['United Kingdom/last_rate_change']
    assert lr['state']=='ok' and lr['value']=='2026-12-15' and 'error' not in lr
    assert lr['source_agency']=='Bank of England'
    # A strictly newer release now carries the previous accepted print into the merge.
    later = collect(official.replace(b'15 Dec 2026,4', b'16 Dec 2026,5'), kept)['series']
    assert later['United Kingdom/policy_rate']['state'] == 'ok'
    assert later['United Kingdom/last_rate_change']['value'] == '2026-12-16'
    unchanged = collect(official.replace(b'15 Dec 2026,4', b'16 Dec 2026,5'), raised)['series']
    assert unchanged['United Kingdom/last_rate_change']['value'] == '2026-12-15'
    # Without a new print the rollback and unchanged last-change date still apply.
    partial = collect(official.replace(b'15 Dec 2026,4\n', b''), kept)['series']
    assert partial['United Kingdom/policy_rate']['state']=='retained'
    assert partial['United Kingdom/last_rate_change']['value']=='2026-12-11'
    for invalid in [official.replace(b'14 Dec 2026,4', b'14 Dec 2026,4.01'),
                    official.replace(b'11 Dec 2026,4\n', b'')]:
        assert collect(invalid)['series']['United Kingdom/policy_rate']['observation_date'] == '2026-12-14'
        retained = collect(invalid, kept)['series']['United Kingdom/policy_rate']
        assert retained['observation_date'] == '2026-12-15' and retained['state'] == 'retained'


@pytest.mark.skipif(not (os.getenv('C06_G4_CACHE') and os.getenv('C06_CACHE')), reason='requires public publisher replay cache')
def test_official_tails_against_public_pinned_inputs():
    import hashlib
    import official_rates
    cache = Path(os.environ['C06_G4_CACHE'])
    folder = Path(os.environ['C06_CACHE']) / 'countries'
    observed = json.loads((folder / 'snapshot.json').read_bytes())['series']
    verified = []
    for row in feeds.read_map():
        if row['module'] != 'official_rates':
            continue
        key = row['country'] + '/' + row['splice_into']
        source = feeds.spec(row)
        digest = hashlib.sha256(json.dumps(source).encode()).hexdigest()
        meta = json.loads((cache / (digest + '.json')).read_bytes())
        body = (cache / (digest + '.body')).read_bytes()
        assert hashlib.sha256(body).hexdigest() == meta['sha256']
        tail = dict(official_rates.parse(body, dict(row, _fetched_utc=meta['fetch_utc'])))
        old = observed[key]
        assert max(tail) > old['observation_date']
        assert tail[old['observation_date']] == pytest.approx(old['value'], abs=1e-6)
        if row['splice_into'] == 'policy_rate':
            slug = row['country'].lower().replace(' ', '_')
            base = dict(json.loads((folder / 'hist' / (slug + '.json')).read_bytes())['policy_rate']['p'])
            overlap = set(base) & set(tail)
            assert len(overlap) > 3 and all(base[d] == tail[d] for d in overlap)
        verified.append(key)
    assert len(verified) == 10


def test_glance_and_calendar_distinguish_growth_from_gdp_share():
    row = dict(c='Australia', i='real_gdp_yoy', b='growth_slow', st='ok', d=DAY.isoformat(),
               f='quarterly', v=1, u='Real GDP, production measure, seasonally adjusted, y/y %')
    rows = [row, dict(row, i='core_cpi_mom', b='inflation', u='Quarterly trimmed mean CPI, q/q %'),
            dict(row, i='current_account_gdp', b='external', u='% of GDP')]
    event = dict(c=row['c'], i=[r['i'] for r in rows], d=row['d'], k='data', ev='Test')
    doc = dict(rows=rows, cal=[event], as_of=row['d'], ok=len(rows), total=len(rows))
    country = view(doc, row['c'])
    glance = country.split('cty-glance')[1].split('cty-block')[0]
    assert '% y/y' in glance and glance.count('% GDP') == 1
    assert 'Core CPI q/q' in country
    calendar = view(doc, row['c'], mode='calendar')
    assert 'Core CPI q/q 1.00 % q/q' in calendar and '1.00 % y/y' in calendar and '1.00 % GDP' in calendar


def test_sarb_series_basis_requires_matching_publisher():
    row = dict(c='South Africa',i='current_account_gdp',ag='South African Reserve Bank',b='external',
               st='ok',v=1,chg=1,f='quarterly',u='% of GDP',d=DAY.isoformat(),
               src='https://custom.resbank.co.za/series')
    doc = dict(rows=[row],cal=[],as_of=DAY.isoformat(),ok=1,total=1)
    html = view(doc, row['c'])
    assert html.count('SARB API · history can differ from release tables') == 2
    for alt in (dict(row,ag='Other'),dict(row,src=''),dict(row,c='Canada'),dict(row,i='current_account')):
        doc['rows']=[alt]
        assert 'SARB API' not in view(doc,alt['c'])


@pytest.mark.skipif(not os.getenv('C06_CACHE'), reason='requires the public South Africa sources')
def test_public_sarb_amount_and_ratio_have_different_vintages():
    doc = json.loads((Path(os.environ['C06_CACHE'])/'countries/countries.json').read_bytes())
    lines = {r['i']:r for r in doc['rows'] if r['c']=='South Africa'}
    amount,ratio = lines['current_account'],lines['current_account_gdp']
    assert amount['d'] < ratio['d'] and amount['e']=='HTTP 404'
    html = view(doc,'South Africa')
    assert 'SARB release workbook' in html and 'SARB API' in html


def test_history_same_date_two_rounding_scales_and_retry():
    code = """
const fs=require('fs'),vm=require('vm');
const day='2026-06-30', points=[1.00004,1.00007,10.005,10.006,null,-9.99999];
let n=0;
const env = {window:{},fetch:async()=>{
  const x=points[n++];
  return {ok:true,json:async()=>({a:{p:[['2026-03-31',1],[day,x]]}})};
}};
vm.createContext(env);
vm.runInContext(fs.readFileSync('site/countries.js','utf8').replace('window.MacroDeskCountries = {','window.MacroDeskCountries = { histPanel,'),env);
(async()=>{
  const output = [];
  for (const [c,v] of [['A',1],['B',1],['B',10],['C',10],['D',0],['E',-10]]) {
    const box={querySelectorAll:()=>[],querySelector:()=>({})};
    await env.window.MacroDeskCountries.histPanel(box,{c,i:'a',d:day,v,u:'test'},String);
    output.push(box.innerHTML.includes('Download CSV')?'ok':box.innerHTML.includes('values differ')?'mismatch':'other');
  }
  console.log(JSON.stringify([n,...output]));
})();
"""
    result = subprocess.run(['node','-e',code],cwd=ROOT,text=True,capture_output=True,check=True)
    assert json.loads(result.stdout)==[6,'ok','mismatch','ok','mismatch','mismatch','ok']


def test_history_and_csv_use_full_row_definition():
    code = """
const fs = require('fs'), vm = require('vm');
const h = {u:'percentage balance',p:[['2025-03-31',99], ['2025-06-30',100]]};
const button = {}, box = {querySelectorAll:()=>[],querySelector:()=>button};
const anchor = {click(){},remove(){}};
let csv;
const ctx = {document:{createElement:()=>anchor,body:{appendChild(){}}},
  window:{URL:{createObjectURL:b=>{csv=b;}}}, Blob,
  fetch:async()=>({ok:true,json:async()=>({consumer_confidence:h})})};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('site/countries.js','utf8').replace('window.MacroDeskCountries = {','window.MacroDeskCountries = { histPanel,'),ctx);
const row = {c:'New Zealand',i:'consumer_confidence',d:h.p[1][0],u:'Index, Westpac'};
(async()=>{
  const panel = ctx.window.MacroDeskCountries.histPanel;
  await panel(box,row,String);
  console.log(box.innerHTML);
  button.onclick({stopPropagation(){}});
  console.log(await csv.text());
  await panel(box,{...row,d:h.p[0][0]},String);
  console.log(box.innerHTML);
})();
"""
    result = subprocess.run(['node', '-e', code], cwd=ROOT, text=True, capture_output=True, check=True).stdout
    assert 'observations · Index, Westpac' in result and 'date,consumer_confidence (Index  Westpac)' in result
    assert 'percentage balance' not in result and 'History and row dates differ' in result


def test_inegi_inpp_extracts_annual_direction_in_mixed_sentences():
    import us_other

    def change(sentence):
        # INEGI 11501 structure with synthetic values. Month and year can differ in sign.
        payload = [{"periodoInformacion": "Noviembre de 2026", "tituloIngles": "PPI",
                    "resumenNoticia": "El INPP total, incluido petróleo, " + sentence + " a tasa anual."}]
        row = dict(params=dict(kind='mx_release', tag='INPP'))
        return us_other.parse(json.dumps(payload).encode(), row)[0]

    assert change('disminuyó 2 % a tasa mensual e incrementó 3.5 %') == ('2026-11-30', 3.5)
    assert change('creció 2% a tasa mensual y 3,5%')[1] == 3.5
    assert change('aumentó 2% a tasa mensual y disminuyó 3,5%')[1] == -3.5
    assert change('disminuyó 2% a tasa mensual y 3,5%')[1] == -3.5
    assert change('cayó 3.5%')[1] == -3.5
    for unknown in ('se movió 3.5%', '3.5%', 'creció -3.5%', 'aumentó 2% a tasa mensual y varió 3,5%'):
        with pytest.raises(ValueError, match='INPP'):
            change(unknown)


def test_brazil_policy_date_does_not_cross_midnight_with_singapore(monkeypatch):
    rows = [r for r in feeds.read_map() if r['country'] == 'Brazil'
            and r['indicator'] in ('policy_rate', 'policy_rate__pub', 'rates_curve_policy_rate',
                                   'rates_curve_policy_rate__pub', 'last_rate_change')]
    bis = b'TIME_PERIOD,OBS_VALUE\n2026-12-10,3\n2026-12-11,4\n2026-12-14,4\n'
    br = json.dumps([dict(data=f'{d}/12/2026', valor='3' if d==10 else '5' if d==17 else '4')
                     for d in (10,11,14,15,16,17)]).encode()

    def build(utc, prior):
        monkeypatch.setattr(feeds, 'get_batches', lambda keys, *_:
                            {key: (br if 'bcb.gov.br' in key[1] else bis,
                                   {'http': 200, 'fetch_utc': utc}) for key in keys})
        return feeds.refresh(rows, prior, '2026-12-17', 1, None, utc)[0]

    after = build('2026-12-17T03:00:00+00:00', {})
    assert after['series']['Brazil/policy_rate']['observation_date'] == '2026-12-17'
    assert after['series']['Brazil/last_rate_change']['value'] == '2026-12-17'
    assert after['series']['Brazil/last_rate_change']['source_agency'] == 'Banco Central do Brasil'
    before = build('2026-12-16T17:47:30+00:00', after)
    for i in ('policy_rate', 'rates_curve_policy_rate'):
        assert before['series']['Brazil/' + i]['observation_date'] == '2026-12-16'
    assert before['series']['Brazil/last_rate_change']['value'] == '2026-12-11'
    # An explicit historical replay can end earlier than today's local date.
    # Failure must not reintroduce a future print via the retained snapshot.
    later = '2026-12-17T03:15:00+00:00'
    monkeypatch.setattr(feeds, 'get_batches', lambda keys, *_:
                        {key: (b'', dict(http=503, fetch_utc=later, error='offline')) for key in keys})
    past = feeds.refresh(rows, after, '2026-12-15', 1, None, later)[0]
    for indicator in ('policy_rate', 'rates_curve_policy_rate', 'last_rate_change'):
        row = past['series']['Brazil/' + indicator]
        assert row['state'] == 'unavailable' and row['observation_age_days'] is None


def test_dated_change_is_separate_from_three_month_and_ignores_private_series(tmp_path):
    points = [('2025-03-10', 1), ('2026-12-15', 1.25)]
    r = dict(country='Taiwan', indicator='policy_rate', frequency='on change', unit='% p.a.')
    metric = feeds.metrics(points,r)
    assert metric['three_month_change'] is metric['comparison_date'] is None
    assert metric['previous_observation'] == {'date':points[0][0], 'change':0.25}
    for row in (dict(r,country='India'),dict(r,indicator='yield_2y'),dict(r,indicator='nowcast')):
        assert 'previous_observation' not in feeds.metrics(points,row)
    assert 'previous_observation' not in feeds.metrics(points[1:],r)
    assert 'previous_observation' not in feeds.metrics([('2026-09-15',1),points[1]],r)
    doc = slim(tmp_path, {'Taiwan/policy_rate':dict(r,**metric,state='ok')})
    html = view(doc,'Taiwan')
    assert '+25.00 bp' in html and 'vs 10 Mar 25' in html
    del doc['rows'][0]['prev']
    doc['rows'][0]['pcts']={'5':0}
    html = view(doc,'Taiwan')
    assert 'No 3m change' in html and '5y available' in html


def test_matched_curve_label_is_not_used_for_a_fallback_monthly_average(tmp_path,monkeypatch):
    rows = [r for r in feeds.read_map() if r['country'] in ('Australia','South Korea')
            and r['indicator'] in ('slope_2s10s','yield_10y')]
    monkeypatch.setattr(feeds,'get_batches',lambda keys,*_:
                        {k:(b'',{'http':200,'fetch_utc':STAMP}) for k in keys})
    for row in rows:
        module = feeds.importlib.import_module(row['module'])
        monkeypatch.setattr(module,'parse',lambda body,r: [(DAY.isoformat(),1)])
    result = feeds.refresh(rows,{},DAY.isoformat(),1,None,STAMP)[0]['series']
    for c,description in [('Australia','RBA daily zero-coupon'),('South Korea','ADB daily close')]:
        assert description in result[c+'/curve_2s10s']['unit']
    cleaned = slim(tmp_path, result)['rows']
    assert all('OECD monthly average' in r['u'] for r in cleaned if r['i']=='yield_10y')
    info = {}
    months = [(DAY.replace(month=m,day=1).isoformat(),1) for m in range(1,7)]
    dates = [((DAY.replace(month=1,day=1)+timedelta(days=n)).isoformat(),0.75) for n in range(181)]
    feeds.derive.derive({('Australia','yield_10y'):months,('Australia','yield_2y'):dates},
                        ['Australia'],{},spread_info=info)
    assert info['Australia','curve_2s10s'] == {'frequency':'monthly'}


@pytest.mark.skipif(not os.getenv('C06_CACHE'), reason='requires pinned public histories')
def test_public_eligible_prior_count_and_dates():
    from countries import market_history
    folder = Path(os.environ['C06_CACHE']) / 'countries'
    data = json.loads((folder/'countries.json').read_bytes())['rows']
    allowed = market_history.macro_keys()
    local = {}
    dated = 0
    for row in data:
        c,i = row['c'],row['i']
        if row['chg'] is not None or row['pcts'] or c=='India':
            continue
        slug = market_history.slug(c)
        if slug not in local:
            local[slug] = json.loads((folder/'hist'/(slug+'.json')).read_bytes())
        points = local[slug].get(i,{}).get('p',[])
        if not points:
            continue
        result = feeds.metrics(points,dict(country=c,indicator=i,frequency=row['f']))
        if result.get('previous_observation'):
            assert (slug,i) in allowed
            prior = result['previous_observation']
            assert prior['date'] == points[-2][0] < row['d'] == points[-1][0]
            assert prior['change'] == points[-1][1]-points[-2][1]
            dated += 1
    assert dated == 27


def test_auction_expiry_uses_publisher_date():
    rows = [dict(c=c,i='auction_calendar',b='fiscal_detail',v=DAY.isoformat(),d=DAY.isoformat(),
                 st='ok',u='local date',f='daily schedule') for c in ('Japan','Taiwan','Canada')]
    doc = dict(rows=rows,as_of=DAY.isoformat(),ok=3,total=3)
    # The Singapore date has rolled over, but Canada is still on the auction date.
    for c in ('Japan','Taiwan'):
        assert 'unavailable' in view(doc,c,now='2026-12-16T17:47:30Z')
    assert DAY.isoformat() in view(doc,'Canada',now='2026-12-17T01:00:00Z')
    assert 'unavailable' in view(doc,'Canada',now='2026-12-17T05:00:00Z')


def test_treasury_first_january_session_requires_prior_year_overlap(monkeypatch):
    rows = [r for r in feeds.read_map() if r['country']=='United States'
            and r['indicator'] in ('yield_10y','yield_10y__pub')]
    for row in rows:
        if row['module']=='official_rates':
            row['url']=row['url'][:-8]+'2026.csv'
    old = b'Date,2 Yr,5 Yr,10 Yr,30 Yr\n12/29/2025,1,2,3,4\n12/30/2025,1,2,3,4\n12/31/2025,1,2,3,4\n'
    new = b'Date,2 Yr,5 Yr,10 Yr,30 Yr\n01/02/2026,2,3,4,5\n'
    hist = b'observation_date,DGS10\n2025-12-29,3\n2025-12-30,3\n2025-12-31,3\n'
    utc='2026-01-02T22:15:00Z'

    def collect(december):
        def get(keys,*_):
            out={}
            for key in keys:
                body=hist if 'fred.stlouisfed.org' in key[1] else december if key[1].endswith('2025.csv') else new
                out[key]=(body,dict(http=200,fetch_utc=utc,sha256='digest')) if body else (
                    b'',dict(http=404,fetch_utc=utc,error='failed'))
            return out
        monkeypatch.setattr(feeds,'get_batches',get)
        return feeds.refresh(rows,{},'2026-01-03',1,None,utc)[0]['series']['United States/yield_10y']

    assert collect(old)['observation_date']=='2026-01-02'
    assert collect(old)['publisher']['prior_year_sha256']=='digest'
    assert collect(old.replace(b',3,4',b',3.01,4'))['observation_date']=='2025-12-31'
    assert collect(None)['observation_date']=='2025-12-31'


@pytest.mark.parametrize('country',['Brazil','New Zealand'])
def test_untimed_decision_uses_same_local_clock_before_and_after(tmp_path,country):
    from zoneinfo import ZoneInfo
    with (ROOT/'countries/cb_meetings.csv').open() as f:
        event = next(r for r in csv.DictReader(f) if r['country']==country and
                     r['event_type']=='policy decision' and not r['decision_time_local'])
    d = event['decision_date']
    local = datetime.fromisoformat(d+'T23:59').replace(tzinfo=ZoneInfo(event['tz']))
    obs = (local.date()-timedelta(days=1)).isoformat()
    source = {country+'/policy_rate':dict(country=country,indicator='policy_rate',observation_date=obs,
                 observation_age_days=1,state='ok',value=1,unit='%',frequency='daily observations; weekly publication')}
    def row(t):
        sgt=t.astimezone(ZoneInfo('Asia/Singapore'))
        return slim(tmp_path,source,sgt.date(),sgt.isoformat())['rows'][0]
    before = row(local)
    assert before.get('policy_check')==d and not before.get('pending')
    assert row(local+timedelta(minutes=2)).get('pending')==d
