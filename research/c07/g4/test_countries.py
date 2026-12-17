"""Offline adversarial controls around Countries' public snapshot."""
from datetime import datetime
import io
from pathlib import Path
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'countries'))
import fetch_all as feeds
import detail_boe_survey as survey

STAMP = '2026-11-02T12:00:00+00:00'


def test_boe_archive_keeps_verified_edition_when_definition_changes(monkeypatch):
    row = next(r for r in feeds.read_map() if r['module'] == 'detail_boe_survey')
    key = row['country'] + '/' + row['indicator']
    link = survey.ROOT + '/-/media/boe/files/credit-conditions-survey/2026/ccs-2026-q3-annex.xlsx'
    page = ('Credit Conditions Survey - 2026 Q3 Published on 20 October 2026 '
            'Next publication date: 15 January 2027 ' + link).encode()
    cells = [{'A': survey.DIRECTION},
             {'C': '2026'}, {'C': 'Q2', 'D': 'Q3'},
             {'A': row['params']['label'], 'B': 'Past three months', 'C': '5', 'D': '-7'}]
    monkeypatch.setattr(survey, 'sheet_rows', lambda body, sheet: cells)
    book = io.BytesIO()
    with zipfile.ZipFile(book, 'w') as file:
        file.writestr('xl/workbook.xml', '<workbook/>')

    def run(previous, stamp, failure=False):
        def batches(specs, *_):
            def get(url):
                failed = failure and url == link
                body = link.encode() if url == row['url'] else page
                if url == link:
                    body = book.getvalue()
                return body, dict(http=503 if failed else 200, error='offline' if failed else None, fetch_utc=stamp)
            return {spec: get(spec[1]) for spec in specs}
        monkeypatch.setattr(feeds, 'get_batches', batches)
        return feeds.refresh([row.copy()], previous, stamp[:10], 1, None, stamp)[0]

    good = run({}, STAMP)
    record = good['series'][key]
    check = record['survey']
    assert record['value'] == -7 and record['three_month_change'] == -12
    assert check['published'] == '2026-10-20' and check['due'] == '2027-01-15'
    assert check['link'] == link and check['transport'] == STAMP
    later = '2026-11-03T04:00:00+00:00'
    cells[0]['A'] = cells[0]['A'].replace('higher', 'lower')
    cells[-1]['D'] = '7'
    bad = run(good, later)
    old = bad['series'][key]
    assert old['state'] == 'retained' and old['value'] == -7 and old['last_success_utc'] == STAMP
    assert old['survey']['transport'] == later and old['survey']['concept_warning']
    lost = run(bad, '2026-11-04T02:00:00+00:00', True)['series'][key]
    assert lost['source_url'] == link and lost['survey']['transport'] == later
    assert lost['survey']['published'] == check['published'] and lost['survey']['concept_warning']
    assert run({}, '2026-10-19T15:00:00+00:00')['series'][key]['state'] == 'unavailable'
    book = io.BytesIO(b'<html>Access denied</html>')
    assert run(good, later)['series'][key]['survey']['transport'] == STAMP


def test_boe_requires_release_and_workbook_to_match():
    wrong = b'Credit Conditions Survey - 2026 Q2 /-/media/boe/files/credit-conditions-survey/2026/ccs-2026-q1-annex.xlsx'
    with pytest.raises(ValueError, match='disagree'):
        survey.discover_second(wrong, {'_quarter': '2026-Q2'})
    for issue in ['Published on 14 January 2026', '(to be published at 9.30am) Published on 14 January 2027']:
        page = 'Credit Conditions Survey - 2026 Q4 ' + issue + ' /-/media/boe/files/credit-conditions-survey/2026/ccs-2026-q4-annex.xlsx'
        with pytest.raises(ValueError):
            survey.discover_second(page.encode(), {'_quarter': '2026-Q4'})


def test_publication_gate_uses_calendar_when_available():
    row = {'quarter': '2026-Q4', 'published': '2027-01-14'}
    for time, passed in [('09:29:59',False), ('09:30:00',True)]:
        at = datetime.fromisoformat(row['published'] + 'T' + time)
        assert survey.released(row, row['published'], at) is passed
        assert not survey.released(row, '2027-01-13', at)


def test_pair_requires_same_vintage_unit_definition_and_reference_year():
    import comparisons as cmp
    a = dict(state='ok', module='fd30', country='Canada', unit='% GDP', observation_date='2025-10-12',
             evidence_sha256='one', source_url='https://test.invalid/', value=-3.5,
             indicator='imf_budget_balance_this_year', weo_year=2025)
    b = dict(a, indicator='imf_budget_balance_next_year', weo_year=2026, value=-3.7)
    def pair(**kwargs):
        return cmp.fiscal_pair(a, {**b, **kwargs}, '2025-12-31')
    assert pair()['pp'] == -0.2
    assert all(pair(**patch).get('missing') for patch in [
        {'unit': '%'}, {'weo_year': 2025}, {'evidence_sha256': 'different'}, {'observation_date': '2025-05-01'},
        {'state': 'retained'}, {'indicator': 'imf_government_debt_next_year'}, {'country': 'Mexico'}])
    assert cmp.fiscal_pair(a, b, '2026-01-01')['missing']


def test_debt_requires_same_edition_and_excludes_self_and_india():
    import comparisons as cmp
    countries = ['United States', 'Japan', 'Australia', 'South Korea', 'Brazil', 'India']
    ind = 'government_debt_average_maturity'
    rows = [dict(c=c, i=ind) for c in countries]
    series = {c+'/'+ind: dict(state='ok', module='fd_fm_pdf', unit='years', value=x,
                              source_url='https://test.invalid/', observation_date='2027-10-31',
                              fm_prior=dict(date='2027-04-30', value=x-1))
              for c, x in zip(countries, [10, 3, 5, 8, 9, 12])}
    snap = dict(series=series, as_of='2027-11-03')
    cmp.attach(rows, snap, {})
    assert rows[0]['profile']['peer'] == 5 and rows[0]['profile']['n'] == 3
    assert rows[4]['profile']['peer'] is None and 'profile' not in rows[5]
    series['Japan/'+ind]['observation_date'] = '2027-04-30'
    cmp.attach(rows, snap, {})
    assert rows[0]['profile']['n'] == 2 and rows[0]['profile']['peer'] is None


def test_rate_uses_dated_change_not_prior_level_and_masks_a_meeting_roll():
    import comparisons as cmp
    def compare(points, freq='daily', ind='yield_10y', unit='%', params=None):
        s = dict(value=points[-1][1], observation_date=points[-1][0], indicator=ind, unit=unit, frequency=freq)
        cmp.rate_context(s, points, {'params': params}, {})
        return s['rate_context']
    points = [('2026-09-30', 4), ('2026-10-23', 3.5), ('2026-10-30', 3)]
    assert compare(points) == {'date': '2026-10-23', 'bp': -50, 'basis': 'daily curve / benchmark'}
    assert compare(points, 'monthly') == {'date': '2026-09-30', 'bp': -100, 'basis': 'monthly mean'}
    assert 'bp' not in compare(points, unit='bp')
    assert 'bp' not in compare(points, unit='% y/y')
    assert 'bp' not in compare(points, ind='ois_meeting_1')
    assert compare(points, 'monthly; delayed')['bp'] == -100
    assert 'bp' not in compare(points[::2])
    dates = [datetime.fromisoformat('2026-'+x).date() for x in ['10-26','11-21','12-14']]
    assert 'bp' not in compare(points, ind='ois_meeting_1', params=dict(kind='ukpath', meeting=1, _meeting_dates=dates))
    assert 'bp' not in compare(points, ind='ois_meeting_1', params=dict(kind='asx', meeting=1, _meeting_dates=dates))
    assert compare(points, ind='ois_meeting_1', params=dict(kind='ukpath', meeting=1, _meeting_dates=dates[1:]))['bp'] == -50
