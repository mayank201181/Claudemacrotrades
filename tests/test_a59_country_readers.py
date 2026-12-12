"""Small provider-shape fixtures. No calls to public feeds."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'countries' / 'mod'))
import a35_au_accounts as au
import jp35_rank
import national_semis as kr
import supplement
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
