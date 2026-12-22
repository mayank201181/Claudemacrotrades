"""Small provider-shape fixtures. No calls to public feeds."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'countries' / 'mod'))
import a35_au_accounts as au
import jp35_rank
import national_semis as kr
import national_series
import supplement
import ukza36_sarb
import us35_partners


def test_publication_month_follows_the_subject():
    report = ("The office announced that Korea’s exports increased in November 2026. "
              "Semiconductor exports fell 8 percent to $4 billion.").encode()
    for measure, target in [('growth', -8), ('value', 4000)]:
        row = dict(params=dict(kind='kr', measure=measure))
        assert kr._parse_current(report, row) == [('2026-11-30', target)]
        early = report.replace('that Korea’s exports increased in November 2026'.encode(),
                               b'that in November 2026, Korea reported an increase')
        assert kr._parse_current(early, row) == [('2026-11-30', target)]
        with pytest.raises(ValueError):
            kr._parse_current(report.split(b'. ')[0], row)


def test_empty_cells_before_expectations_table():
    table = (b'<tr></tr><tr><td>Table 3: Household Inflation Expectations</td></tr>'
             b'<tr><td>Nov-26</td>' + 12*b'<td>1</td>' + b'</tr>')
    assert supplement.parse(table, dict(params=dict(kind='india'))) == [('2026-11-30', 1)]


def test_conversion_uses_positive_monthly_usd_per_aud():
    raw = b'observation_date,EXUSAL\n2026-10-01,2\n2026-11-01,3\n'
    row = dict(params=dict(denominator='fx', fx_code='EXUSAL', sign=1, period='M'),
               _native={'2026-10-31': 500})
    assert au.parse(raw, row) == [('2026-10-31', 1)]
    for bad in (b'Time Period\n', raw.replace(b'EXUSAL', b'AUD_PER_USD'), raw.replace(b',2\n', b',0\n')):
        with pytest.raises(ValueError, match='EXUSAL'):
            au.parse(bad, row)
    row['params']['period'] = 'Q'
    assert au.parse(raw, row) == []


def test_country_codes_exclude_us_group_totals(monkeypatch):
    data = [{'A': 'YEAR', 'B': 'CTY_CODE', 'C': 'CTYNAME', 'D': 'EJAN', 'E': 'IJAN'}]
    for n, code in enumerate(['0015', '0003', '1220', '2010', '5700', '5880', '5800']):
        data.append({'A': '2000', 'B': code, 'C': 'demo', 'D': str(10-n), 'E': str(10-n)})
    monkeypatch.setattr(us35_partners, 'sheet_rows', lambda *_: iter(data))
    for flow in ['exports', 'imports']:
        series = us35_partners.parse(b'demo', dict(params=dict(indicator=flow+'_top5_partners_monthly')))
        assert [r['iso'] for r in json.loads(series[0][1])] == ['CAN','MEX','CHN','JPN','KOR']


def test_country_codes_japan_lookup(monkeypatch):
    page = b'<a href="d42ma001.csv">regions</a><a href="d41ma.csv">world</a>'
    def get(verb, url):
        if url.endswith('/fx'):
            return b'FXERM07<tr><td>2000/01</td><td>0</td><td>1</td></tr>'
        if url.endswith('d41ma.csv'):
            return b'x\nx\nx\nx\n2000/01,20,20'
        return b'x\nx\nmonth,Exp-105,Exp-103,Exp-106,Exp-108,Exp-304\nx\n2000/01,5,4,3,2,1'
    monkeypatch.setattr(jp35_rank.pub35_aux, 'request', get)
    row = dict(url='https://example.invalid/', params=dict(flow='exports', minimum_regions=1, fx_url='/fx'))
    series = jp35_rank.parse(page, row)
    assert [r['iso'] for r in json.loads(series[0][1])] == ['CHN','KOR','TWN','HKG','USA']


def test_new_zealand_balance_of_payments_reads_the_zipped_release_at_fed_rates():
    import io
    import zipfile
    import a35_nz_bop as bop
    table = (b'Series_reference,Period,Data_value\n'
             b'CA,2026.06,-1000\nCA,2026.09,-3000\nOTHER,2026.09,5\n')
    fx = b'observation_date,EXUSNZ\n2026-07-01,0.5\n2026-08-01,0.6\n2026-09-01,0.7\n'
    store = io.BytesIO()
    with zipfile.ZipFile(store, 'w') as z:
        z.writestr('balance-of-payments-sep26-csv-tables.csv', table)
    params = dict(series={'CA': 1}, denominator='fx', fx_url='https://fred.example/x', fx_code='EXUSNZ')
    for body in (table, store.getvalue()):
        row = dict(params=params)
        assert bop.discover_second(body, row) == params['fx_url']
        # June has no complete quarter of rates, so it is left out rather than filled.
        assert bop.parse(fx, row) == [('2026-09-30', pytest.approx(-1.8))]
    with zipfile.ZipFile(store, 'a') as z:
        z.writestr('second.csv', table)
    with pytest.raises(ValueError):
        bop.discover_second(store.getvalue(), dict(params=params))
    for bad in (b'<html>', fx.replace(b'EXUSNZ', b'EXUSAL'), fx.replace(b'0.6', b'0'), b'observation_date,EXUSNZ\n'):
        with pytest.raises(ValueError):
            bop.parse(bad, row)


def test_arcgis_quota_error_inside_http_200_is_a_429():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'countries'))
    import fetch_all
    host, quota = 'services9.arcgis.com', b'{"error":{"code":429,"message":"Too many requests."}}'
    assert fetch_all.arcgis_status(host, 200, quota) == 429
    assert fetch_all.arcgis_status('example.org', 200, quota) == 200
    assert fetch_all.arcgis_status(host, 200, b'{"features":[]}') == 200
    assert fetch_all.arcgis_status(host, 200, b'{"error":"text"}') == 200


def test_canada_gdp_release_list_picks_the_monthly_bulletin():
    page = (b'<a href="/daily-quotidien/270503/dq270503a-eng.htm">Gross domestic product by industry: '
            b'Provinces and territories <span>2026</span></a>'
            b'<a href="/daily-quotidien/261130/dq261130b-eng.htm">Gross domestic product by industry '
            b'<span>September 2026</span></a>')
    row = dict(url='https://www150.statcan.gc.ca/n1/dai-quo/ssi/homepage/rel-com/theme36-eng.htm',
               params=dict(kind='ca'))
    assert national_series.discover(page, row) == (
        'https://www150.statcan.gc.ca/n1/daily-quotidien/261130/dq261130b-eng.htm')


def test_sarb_current_account_reads_the_api_in_rand_billions():
    name = 'Current account balance (R millions, seasonally adjusted at annual rate)'
    body = json.dumps([dict(Period='2026-09-30T00:00:00', Timeseries=name, Value=-1500),
                       dict(Period='2026-06-30T00:00:00', Timeseries=name, Value=-205000),
                       dict(Period='2026-12-31T00:00:00', Timeseries=name, Value=None)]).encode()
    row = dict(params=dict(api=True))
    assert ukza36_sarb.parse(body, row) == [('2026-06-30', -205), ('2026-09-30', -1.5)]
    with pytest.raises(ValueError):
        ukza36_sarb.parse(b'[]', row)
