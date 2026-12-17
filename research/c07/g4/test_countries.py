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


def test_decision_sgt_rollover_ambiguity_and_unconfirmed_moves(monkeypatch):
    import decisions as d
    record = dict(date='2025-01-22', clock='14:00', tz='America/New_York', previous='2024-12-10',
                  instrument='Target midpoint', prior=4.125, bp=25, rate=4.375, effective='')
    monkeypatch.setattr(d, 'archive', lambda _: {d.FED: record, 'India': record})
    daily = dict(unit='% p.a.', value=4.125, observation_date='2025-01-21', state='ok', frequency='daily')
    snap = dict(series={d.FED+'/policy_rate': daily, 'India/policy_rate': daily}, as_of='2025-01-23')

    def attached(stamp):
        rows = [dict(c=c, i='policy_rate') for c in (d.FED, 'India')]
        d.attach(rows, dict(snap, fetch_utc=stamp), set(), {}, {})
        assert 'decision' not in rows[1]
        return rows[0].get('decision')

    assert not attached('2025-01-22T18:59:59+00:00')
    p = attached('2025-01-22T19:00:00+00:00')
    assert p['sgt'] == '2025-01-23 03:00' and p['bp'] is None
    record['quoted'] = 'yes'
    assert attached('2025-01-22T19:00:00+00:00')['bp'] == 25
    timed = dict(record)
    record.update(evidence_after='2025-01-22T14:50:00-05:00', effective=record['date'], evidence='proof')
    p = attached('2025-01-22T19:49:59+00:00')
    assert p['bp'] == 25 and not p['effective'] and not p['evidence']
    assert attached('2025-01-22T19:50:00+00:00')['effective'] == record['date']
    record.clear()
    record.update(timed)
    record['clock'] = ''
    assert not attached('2025-01-23T04:59:59+00:00')
    assert attached('2025-01-23T05:00:00+00:00')['fixing'] == 4.125
    record['instrument'] = ''
    assert not attached('2025-01-23T05:00:00+00:00')


def test_reported_time_cannot_open_the_release_gate_or_pass_a_conflicting_wire(monkeypatch):
    import decisions as d
    record = dict(date='2025-03-06', clock='', tz='Asia/Seoul', previous='2025-01-09',
                  instrument='Test', prior=3, bp=0, rate=3, effective='', news_link='wire',
                  reference='09:30', reference_kind='usual release ≈', reference_url='context',
                  news_utc='2025-03-06T00:31:04+00:00')
    monkeypatch.setattr(d, 'archive', lambda _: {'Test': record})
    daily = dict(unit='% p.a.', value=3, observation_date=record['date'], state='ok', frequency='daily')
    def read(stamp):
        row = dict(c='Test', i='policy_rate')
        snap = dict(series={'Test/policy_rate':daily}, as_of='2025-03-07', fetch_utc=stamp)
        d.attach([row], snap, set(), {}, {})
        return row.get('decision')
    assert read('2025-03-06T14:59:59+00:00') is None
    p = read('2025-03-06T15:00:00+00:00')
    assert 'local' not in p and 'sgt' not in p
    assert p['reference_local'] == '09:30 Seoul' and p['reference_sgt'] == '2025-03-06 08:30'
    assert p['news_sgt'] == '2025-03-06 08:31:04'
    for value in ('09:32', '25:00', 'TBC', ''):
        record['reference'] = value
        assert 'reference_sgt' not in read('2025-03-06T15:00:00+00:00')


def test_implementation_note_must_confirm_fed_range():
    import decisions as d
    statement = ('February 19, 2025 For release at 2:00 p.m. EST '
                 'The Committee decided to lower the target range for the federal funds rate by 1/4 percentage point to 3-3/4 to 4 percent')
    note = ('Effective February 20, 2025, the Federal Open Market Committee directs the Desk to: '
            'conduct operations with a target range of 3-3/4 to 4 percent')
    last = dict(rate=4.125, date='2025-01-15', link='', evidence='', time_source='')

    def verify(implementation):
        return d.current(d.FED, '2025-02-19', last, lambda url: statement if url.endswith('a.htm') else implementation)

    assert verify(note)['bp'] == -25
    with pytest.raises(ValueError, match='mismatch'):
        verify(note.replace('3-3/4', '3-1/4'))
    with pytest.raises(ValueError, match='date'):
        verify(note.replace('20, 2025', '18, 2025'))
    last['rate'] = 3.625
    with pytest.raises(ValueError, match='prior decision'):
        verify(note)


def test_boe_agrees_with_majority_amount_and_not_dissenter():
    import decisions as d
    statement = ('The Monetary Policy Committee (MPC) voted by a majority of 8–1 to increase Bank Rate '
                 'by 0.25 percentage points, to 4%. One member voted to increase Bank Rate by 0.5 percentage points, to 4.25%.')
    d.verify_move(d.BOE, statement, 4, 3.75)
    with pytest.raises(ValueError, match='prior decision'):
        d.verify_move(d.BOE, statement, 4, 3.5)
    d.verify_move(d.FED, 'The Committee decided to maintain the target range for the federal funds rate at 4 to 4-1/4 percent', 4.125, 4.125)


def test_first_observation_survives_revisions_but_never_crosses_an_identity_change(monkeypatch):
    import notices
    key = ('Example', 'wages')
    code = '/'.join(key)
    monkeypatch.setattr(notices, 'CALENDAR', {key})
    spec = {key: dict(block='labour', params={'basis': 'average'})}

    def run(values, stamp, old=None, unit='% y/y'):
        day, value = values[-1]
        s = dict(state='ok', observation_date=day, value=value, unit=unit, frequency='monthly', last_success_utc=stamp)
        notices.capture({code: s}, {key: values}, spec, {code: old} if old else {})
        return s

    a = run([('2025-01-31', 1)], '2025-02-04T02:00:00Z')
    b = run([('2025-01-31', 2)], '2025-02-23T02:00:00Z', a)
    c = run([('2025-01-31', 3), ('2025-02-28', 0)], '2025-03-04T02:00:00Z', b)
    d = run([('2025-02-28', 4)], '2025-03-18T02:00:00Z', c)
    v = d['vintage']
    assert (v['prior'], v['revised'], v['first'], d['value']) == (1, 3, 0, 4)
    assert v['prior_seen'] == a['last_success_utc'] and v['first_seen'] == c['last_success_utc']
    start = '2025-03-18T01:59:59Z'
    snapshot = dict(series={code:d}, fetch_utc=start, as_of='2025-03-18')
    def panel(**extra):
        row = dict(c=key[0], i=key[1], d=d['observation_date'])
        notices.attach([row], dict(snapshot, **extra))
        return row.get('vintage')
    assert panel() is None
    assert panel(fetch_complete_utc=d['last_success_utc'])['prior'] == 1
    assert not panel(as_of='2025-03-17',fetch_complete_utc=d['last_success_utc'])
    for field in ['first_seen', 'prior_seen', 'revised_seen']:
        wrong = dict(d, vintage=dict(v, **{field:'2025-03-19T01:00:00Z'}))
        assert not panel(fetch_complete_utc=d['last_success_utc'], series={code:wrong})
    monkeypatch.setattr(notices, 'published', lambda *_: dict(period='2025-01-31'))
    row = dict(c=key[0], i=key[1], d=d['observation_date'], scheduled=True)
    current = dict(c, vintage=dict(c['vintage'],revised=1))
    notices.attach([row], dict(snapshot, series={code:current}))
    assert row['notice']['archived'] and row['vintage']['period'] == row['d']
    for changed in (run([('2025-03-31', 7)], '2025-04-05T02:00:00Z', d, unit='% m/m'),
                    run([('2025-04-30', 8)], '2025-05-05T02:00:00Z', d)):
        assert 'prior' not in changed['vintage']
    spec[key]['params']['basis'] = 'total'
    assert 'previous' not in run([('2025-03-31', 7)], '2025-04-05T02:00:00Z', d)['vintage']


def test_forecast_must_predate_actual_and_revised_prior_must_already_be_public():
    import notices
    event = dict(previous='2025-01-31', period='2025-02-28', released='2025-03-05', clock='09:00',
                 prior_date='2025-02-06', revision_date='2025-03-05', tz='Asia/Tokyo', prior='0', value='0.1',
                 revised='-1', forecast='0', forecast_source='survey', forecast_link='https://test.invalid/',
                 cutoff='2025-03-05T08:59')
    now = datetime.fromisoformat('2025-03-05T00:00:00+00:00')
    assert notices.published(event, now)['forecast'] == 0
    assert not notices.published(dict(event, clock='09:01'), now)
    assert not notices.published(dict(event, revision_date='2025-03-06'), now)
    for p in [dict(event, cutoff='2025-03-05T09:00'), dict(event, forecast_source=''), dict(event, cutoff='')]:
        assert 'forecast' not in notices.published(p, now)
    assert notices.published(dict(event, cutoff='2025-03-04'), now)['forecast'] == 0
    for stamp in ('2025-03-05', '2025-03-06', '2025-02-29', '2025-03-05T08:59Z'):
        assert 'forecast' not in notices.published(dict(event, cutoff=stamp), now)


@pytest.mark.parametrize('key', ['Canada/building_permits', 'South Africa/current_account'])
def test_notice_keeps_a_ratio_forecast_off_the_currency_level(key):
    import notices
    event = notices.PUBLICATIONS[key]
    now = datetime.fromisoformat(event['released']+'T23:59:00+00:00')
    n = notices.published(event, now)
    q = n['comparison']
    assert 'forecast' not in n and 'forecast_link' not in n and q['unit'].startswith('%')
    assert q['value'] == float(event['other_actual']) and q['forecast'] == float(event['other_forecast'])
    assert q['unit'] != n['unit'] and q['cutoff'] < n['released']+'T'+n['clock']
    for patch in [dict(other_actual='nan'), dict(other_unit='USD'), dict(forecast='1'),
                  dict(cutoff=n['released']), dict(other_forecast=''), dict(forecast_link='')]:
        out = notices.published(dict(event, **patch), now)
        assert 'forecast' not in out and 'comparison' not in out and out['value'] == n['value']


def test_bounded_notice_lines_pass_through_bundle_without_network(monkeypatch):
    from datetime import date
    import io, json
    from scripts.bundle import bundle
    from scripts.deskpack import deskpack
    today = deskpack.sgt_today()
    rows = [dict(c='test', i='policy_rate',
                 decision=dict(instrument='Base', date=today.isoformat(), rate=2, bp=-25, previous='2025-06-11',
                               fixing=2.25, observed='2025-06-30'))]*5
    rows += [dict(c='test', i='ppi', notice=dict(released=today.isoformat(), issuer='Test', period='2025-05-31',
                 measure='PPI', status='preliminary', value=3, unit='% y/y', previous='2025-04-30', prior=4, revised=5))]
    result = deskpack.country_evidence(today, rows)
    assert len(result) == 5 and '-25 bp' in result[2] and 'revised 5' in result[-1]
    assert not deskpack.country_evidence(date.fromordinal(today.toordinal()+20), rows)
    def get(request, **kwargs):
        if request.full_url.endswith('/countries-data/countries.json'):
            return io.BytesIO(json.dumps(dict(rows=rows, fetch_utc=today.isoformat())).encode())
        raise OSError('offline')

    monkeypatch.setattr('urllib.request.urlopen', get)
    lines = bundle.deskpack()
    assert lines.count(result[1]) == 1
    assert lines[lines.index(result[1]):][:len(result)-1] == result[1:]


def test_policy_refresh_waits_for_release_and_keeps_independent_banks(monkeypatch, tmp_path):
    import decisions as d
    monkeypatch.setattr(d, 'ROOT', tmp_path)
    (tmp_path / 'cb_meetings.csv').write_text('country,decision_date,event_type\n'
        'Australia,2025-03-06,policy decision\nUnited Kingdom,2025-03-06,policy decision\n')
    old = {d.BOE: dict(date='2025-02-06', tz='Europe/London', clock='12:00', rate=4, link='',
                       time_source='', evidence='https://www.bankofengland.co.uk/history'),
           d.RBA: dict(date='2025-02-05', tz='Australia/Sydney', clock='14:30', rate=3,
                       evidence='https://www.rba.gov.au/history')}
    monkeypatch.setattr(d, 'archive', lambda _: {c: p.copy() for c,p in old.items()})

    def request(url):
        if 'rba.gov' in url:
            return b'', {'http': 503}
        if 'history' in url:
            return b'06 Mar 25 4.25', {'http': 200}
        return (b'Bank Rate increased to 4.25% Published on 06 March 2025 '
                b'The MPC voted unanimously to increase Bank Rate by 0.25 percentage points, to 4.25%'), {'http': 200}

    snap = dict(as_of='2025-03-06', fetch_utc='2025-03-06T11:59:59Z')
    assert d.update(snap, {}, request) == 1 and snap['decisions'] == old
    snap['fetch_utc'] = '2025-03-06T12:00:00Z'
    assert d.update(snap, {}, request) == 3
    assert snap['decisions'][d.BOE]['bp'] == 25 and snap['decisions'][d.RBA] == old[d.RBA]
