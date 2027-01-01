"""C17 B5–B9. Synthetic public-shape releases and frozen clocks only."""
from datetime import date, datetime
import random

import pytest

from countries import fetch_all as feeds
from countries.mod import asia36survey, fd_auction


def freeze(monkeypatch, instant):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromisoformat(instant).astimezone(tz)
    monkeypatch.setattr(fd_auction.dt, 'datetime', Clock)


@pytest.mark.parametrize('mode,at,expected', [
    ('jp', '2026-12-31T15:00:00+00:00', '2027-01-01'),
    ('tw', '2026-12-31T16:00:00+00:00', '2027-01-01'),
    ('nz', '2026-12-31T11:00:00+00:00', '2027-01-01'),
    ('nz', '2026-06-30T11:59:00+00:00', '2026-06-30'),  # daylight time off
    ('us_xml', '2027-01-01T04:59:00+00:00', '2026-12-31'),
    ('ca', '2027-01-01T04:59:00+00:00', '2026-12-31'),
    ('de', '2026-12-31T23:00:00+00:00', '2027-01-01'),
    ('es', '2026-12-31T23:00:00+00:00', '2027-01-01'),
    ('fr', '2026-12-31T23:00:00+00:00', '2027-01-01'),
])
def test_auction_keeps_today_and_advances_at_local_midnight(monkeypatch, mode, at, expected):
    freeze(monkeypatch, at)
    monkeypatch.setattr(fd_auction, 'events', lambda *_: ['2026-06-30', '2026-12-31', '2027-01-01'])
    rows = fd_auction.parse(b'', {'params': {'mode': mode}})
    assert rows == [(at[:10], expected)]  # UTC check date from source_map.csv


@pytest.mark.parametrize('mode,body,link', [
    ('jp', b'<a href="/cal/2701e.htm">Jan</a><a href="/cal/2702e.htm">Feb</a>', '/cal/2701e.htm'),
    ('nz', b'<a href="/jan">Government Bond Tender Schedule - January 2027</a>'
           b'<a href="/feb">Government Bond Tender Schedule - February 2027</a>', '/jan')
])
def test_monthly_catalogue_rolls_with_issuer(monkeypatch, mode, body, link):
    freeze(monkeypatch, '2026-12-31T15:15:00+00:00')
    row = {'url': 'https://example.org/', 'params': {'mode': mode}}
    assert fd_auction.discover(body, row) == 'https://example.org' + link
    assert row['params']['_next'] != 'https://example.org' + link


def test_issuer_ahead_of_desk_does_not_lose_schedule(monkeypatch):
    at = '2026-12-31T15:15:00+00:00'  # Jan in Tokyo, Dec in Singapore
    freeze(monkeypatch, at)
    row = next(r for r in feeds.read_map() if r['country'] == 'Japan' and r['indicator'] == 'auction_calendar')
    def fetch(keys, *_):
        return {key: (b'<a href="/cal/2701e.htm">Jan</a>' if key[1] == row['url'] else
                      b'<tr><td>Dec. 31, 2026</td></tr><tr><td>Jan. 5, 2027</td></tr>',
                      {'http': 200, 'fetch_utc': at}) for key in keys}
    monkeypatch.setattr(feeds, 'get_batches', fetch)
    data, _ = feeds.refresh([row], {}, '2026-12-31', 1, None, at)
    result = data['series']['Japan/auction_calendar']
    assert result['state'] == 'ok' and result['value'] == '2027-01-05'
    assert result['observation_date'] == '2026-12-31' and result['observation_age_days'] == 0


@pytest.mark.parametrize('end,prior,change', [
    ('2024-02-15', '2023-11-15', 2.0), ('2024-02-29', '2023-11-30', -1.0)
])
@pytest.mark.parametrize('name', ['biweekly_cpi_yoy', 'biweekly_core_cpi_yoy'])
def test_like_quincena_cross_year(end, prior, change, name):
    row = dict(country='Mexico', indicator=name, frequency='semimonthly')
    pts = [('2023-11-15', 2.), ('2023-11-30', 5.), (end, 4.)]
    record = feeds.metrics(pts, row)
    assert (record['comparison_date'], record['three_month_change']) == (prior, change)
    missing = feeds.metrics([p for p in pts if p[0] != prior], row)
    assert all(missing[k] is None for k in ('comparison_date', 'three_month_change', 'three_month_direction'))
    assert feeds.metrics(pts, dict(row, frequency='monthly'))['comparison_date'] == '2023-11-30'


@pytest.mark.parametrize('title', ['Business Expectation Index', 'Business Expectations Index'])
@pytest.mark.parametrize('expanded', [True, False])
def test_ios_index_not_change_and_survey_quarter(title, expanded):
    fields = '<th>Change over previous quarter</th><th>Change over previous year</th>' if expanded else ''
    changes = '<td>-1.5</td><td>2.3</td>' if expanded else ''
    html = (f'<table><tr><th>{title}</th></tr><tr><th>Quarter</th>'
            f'<th>Business Assessment Index (BAI)</th>{fields}<th>BEI</th></tr>'
            f'<tr><td>Q4:2025-26</td><td>111</td>{changes}<td>122</td></tr></table>').encode()
    assert asia36survey.extract(html, 'rbi_ios', 'bei') == {'2025-12-31': 122.}
    assert asia36survey.extract(html, 'rbi_ios', 'bai') == {'2026-03-31': 111.}


@pytest.mark.parametrize('last', [date(2024, 2, 29), date(2026, 12, 31), date(2027, 1, 31)])
def test_seasonal_adjustment_uses_previous_60_calendar_months(last):
    rng = random.Random(20261219)
    points = [(feeds.shift_months(last, offset).isoformat(), rng.uniform(-1, 1)) for offset in range(-80, 1)]
    points[-62] = (points[-62][0], 10000.)  # outside the window even in December
    points[-61] = (points[-61][0], -40.)   # boundary month belongs
    del points[-8]  # a hole must not extend the window
    prior = [v for d, v in points[:-1] if d >= feeds.shift_months(last, -60).isoformat()]
    same = [v for d, v in points[:-1] if d >= feeds.shift_months(last, -60).isoformat()
            and date.fromisoformat(d).month == last.month]
    expected = points[-1][1] - sum(same) / len(same) + sum(prior) / len(prior)
    assert feeds.derive._sa_mom(points)[-1] == (last, pytest.approx(expected))
    assert feeds.derive._sa_mom(points[:48]) == []


@pytest.mark.parametrize('base', ['2023-11-15', '2023-11-30', None])
def test_pre_fix_retained_quincena(monkeypatch, base):
    at = '2024-02-23T01:00:00+00:00'
    row = next(r for r in feeds.read_map() if r['country'] == 'Mexico' and r['indicator'] == 'biweekly_cpi_yoy')
    key = 'Mexico/biweekly_cpi_yoy'
    previous = {'series': {key: dict(value=2., observation_date='2024-02-15', three_month_change=1.,
                                    three_month_direction='up', comparison_date=base)}}
    monkeypatch.setattr(feeds, 'get_batches', lambda keys, *_: {
        k: (b'', dict(http=503, error='offline', fetch_utc=at)) for k in keys})
    result = feeds.refresh([row], previous, at[:10], 1, None, at)[0]['series'][key]
    assert result['state'] == 'retained' and result['value'] == 2.
    assert result['three_month_change'] == (1. if base == '2023-11-15' else None)


def test_singapore_receipts_level_and_growth_have_distinct_units_and_history(monkeypatch, tmp_path):
    import json
    import subprocess
    import sys
    from countries import market_history, attention_scan
    key = 'government_operating_revenue_yoy'
    row = next(r for r in feeds.read_map() if r['country'] == 'Singapore' and r['indicator'] == 'monthly_fiscal')
    at = '2026-12-19T00:00:00+00:00'
    def refresh(values, previous=None):
        columns = [dict(key=k, value=str(v)) for k, v in values.items()]
        body = json.dumps({'Data': {'row': [
            {'rowText': 'Other', 'columns': []},
            {'rowText': 'Total Government Operating Revenue', 'columns': columns}
        ]}}).encode()
        monkeypatch.setattr(feeds, 'get_batches', lambda keys, *_: {
            k: (body, dict(http=200, fetch_utc=at)) for k in keys})
        return feeds.refresh([row], previous or {}, at[:10], 1, None, at)[0]
    values = {'2025 Jul': 50, '2025 Oct': 100, '2026 Jul': 55, '2026 Oct': 80}
    snap = refresh(values)
    raw = snap['series']['Singapore/monthly_fiscal']
    assert raw['unit'] == 'SGD millions' and raw['value'] == 80.
    yoy = snap['series']['Singapore/' + key]
    assert yoy['unit'].startswith('% y/y') and yoy['value'] == -20.
    assert yoy['three_month_change'] == -30. and yoy['comparison_date'] == '2026-07-31'
    assert yoy['observation_date'] == '2026-10-31' and yoy['state'] == 'ok'
    feeds.write_history(snap, tmp_path / 'hist')
    hist = json.loads((tmp_path / 'hist/singapore.json').read_text())
    assert hist['monthly_fiscal']['p'][-1][1] == 80 and hist[key]['p'][-1][1] == -20
    assert ('singapore', key) in market_history.macro_keys()
    src, dest = tmp_path / 'snapshot.json', tmp_path / 'countries.json'
    src.write_text(json.dumps(snap))
    subprocess.run([sys.executable, feeds.ROOT / 'slim.py', src, dest], check=True)
    slim = {r['i']: r for r in json.loads(dest.read_text())['rows']}
    assert slim[key]['b'] == 'fiscal' and slim[key]['v'] == -20
    assert slim[key]['src'] == slim['monthly_fiscal']['src'] and slim[key]['src'].startswith('https://')
    assert 'operating revenue' in attention_scan.identity(slim['monthly_fiscal'])[0].lower()
    # Missing/zero denominators and gaps at the latest print never yield a raw level under a y/y key.
    for base in (0, None):
        sparse = dict(values)
        if base is None:
            del sparse['2025 Oct']
        else:
            sparse['2025 Oct'] = base
        assert 'Singapore/' + key not in refresh(sparse)['series']
        kept = refresh(sparse, snap)['series']['Singapore/' + key]
        assert kept['value'] == -20 and kept['state'] == 'retained'
    non_sg = {('Canada', 'monthly_fiscal'): [('2025-10-31', 1.), ('2026-10-31', 2.)]}
    assert ('Canada', key) not in feeds.derive.derive(non_sg, ['Canada'], {})


def test_rbi_links_to_the_old_host_go_to_the_classic_site():
    from countries.mod import rbi_live
    want = 'https://web.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=1'
    for host in ('https://www.rbi.org.in', 'http://www.rbi.org.in', 'https://rbi.org.in', 'https://web.rbi.org.in'):
        assert rbi_live.classic(host + '/scripts/BS_PressReleaseDisplay.aspx?prid=1') == want
    for other in ('https://rbidocs.rbi.org.in/rdocs/a.xlsx', 'https://data.rbi.org.in/x'):
        assert rbi_live.classic(other) == other
