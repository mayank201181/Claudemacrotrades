"""Offline adversarial controls around Countries' public snapshot."""
from datetime import datetime
from pathlib import Path
import sys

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
    cells = [{'A': 'Positive balances indicate test credit availability/defaults to be higher'},
             {'C': '2026'}, {'C': 'Q2', 'D': 'Q3'},
             {'A': row['params']['label'], 'B': 'Past three months', 'C': '5', 'D': '-7'}]
    monkeypatch.setattr(survey, 'sheet_rows', lambda body, sheet: cells)

    def run(previous, stamp, failure=False):
        def batches(specs, *_):
            def get(url):
                failed = failure and url == link
                body = link.encode() if url == row['url'] else page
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
    assert lost['survey']['published'] == check['published']
    assert run({}, '2026-10-19T15:00:00+00:00')['series'][key]['state'] == 'unavailable'


def test_boe_requires_release_and_workbook_to_match():
    wrong = b'Credit Conditions Survey - 2026 Q2 /-/media/boe/files/credit-conditions-survey/2026/ccs-2026-q1-annex.xlsx'
    with pytest.raises(ValueError, match='disagree'):
        survey.discover_second(wrong, {'_quarter': '2026-Q2'})
