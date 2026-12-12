"""Local shape checks. No network, no downloaded records."""
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'countries'))
import fetch_all as feeds
import derive

STAMP = '2026-12-12T00:00:00+00:00'


def test_daily_policy_never_inherits_a_more_recent_yield_date():
    country = 'United States'
    key = country, 'policy_rate'
    points = {key: [('2026-12-08', 1)], (country, 'yield_2y'): [('2026-12-08', 2), ('2026-12-11', 2)]}

    def dates(freq):
        return [d for d, _ in derive.derive(points, [country], {}, money_rows={key: {'frequency': freq}})
                [country, 'y2_less_policy']]

    assert dates('daily observations; weekly publication') == ['2026-12-08']
    assert dates('on change') == ['2026-12-08', '2026-12-11']


def test_splice_advances_and_protects_prior_observation(monkeypatch):
    rows = [r for r in feeds.read_map() if r['country'] == 'South Korea'
            and r['indicator'] in ('core_cpi_yoy', 'core_cpi_yoy__pub')]
    key = 'South Korea/core_cpi_yoy'
    main = next(r for r in rows if not r.get('splice_into'))
    page = b"""<h2><a onclick="fn_detail('1', 'demo')">Consumer Price Index</a></h2>"""
    table = (b'<table><tr><td>year</td><td>2026</td></tr><tr><td>Oct</td><td>Nov</td><td>Dec</td></tr>'
             b'<tr><td>CPI excluding food and energy prices</td><td>2</td><td>3</td><td>4</td></tr></table>')
    sdmx = b'REF_AREA,FREQ,TIME_PERIOD,OBS_VALUE\nKOR,M,2025-10,100\nKOR,M,2026-10,102\n'

    def batch(keys, *args):
        return {k: (sdmx if k == feeds.spec(main) else page if k[1] == rows[1]['url'] else table,
                    {'http': 200, 'fetch_utc': STAMP}) for k in keys}

    rows.sort(key=lambda r: bool(r.get('splice_into')))
    monkeypatch.setattr(feeds, 'get_batches', batch)
    first = feeds.refresh(rows, {}, '2026-12-12', 1, None, STAMP)[0]
    assert first['series'][key]['observation_date'] == '2026-11-30'
    second = feeds.refresh(rows, first, '2027-01-12', 1, None, STAMP)[0]
    assert second['series'][key]['observation_date'] == '2026-12-31'
    assert second['series'][key]['publisher']['used']
    table = table.replace(b'>2<', b'>8<')
    bad = feeds.refresh(rows, second, '2027-01-13', 1, None, STAMP)[0]['series'][key]
    assert bad['state'] == 'retained' and bad['observation_date'] == '2026-12-31'
    assert ('South Korea', 'core_cpi_yoy') not in feeds.HIST


def test_empty_fetch_stops_before_staging(tmp_path, monkeypatch):
    path = tmp_path / 'snapshot.json'
    path.write_text('{}')
    monkeypatch.setattr(sys, 'argv', ['fetch_all.py', '--out', str(path)])
    empty = {'requests': 1, 'series': {'demo': {'state': 'retained'}}}
    with patch.object(feeds, 'refresh', return_value=(empty, 1)):
        with pytest.raises(SystemExit, match='zero successful'):
            feeds.main()
    assert json.loads(path.read_text()) == {}
