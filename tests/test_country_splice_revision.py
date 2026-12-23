"""A publisher's revised recent tail must not hold back its newer print. Generated values, no network."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'countries'), str(ROOT / 'countries' / 'mod')]
import apac35
import fd30
import fetch_all as feeds

DATES = [f'{y}-{m}' for y in range(2021, 2026) for m in ('03-31', '06-30', '09-30', '12-31')]
OLD = [(d, -20.0 + (4 if i % 2 else 0)) for i, d in enumerate(DATES)]


def join(new, target='current_account', unit='USD billion', module='pub35_window', old=OLD):
    rows = [dict(country='X', indicator=target, unit=unit, module='m', frequency='quarterly', splice_into=''),
            dict(country='X', indicator=target + '__pub', unit=unit, module=module, frequency='quarterly',
                 splice_into=target, agency='A')]
    out = {'X/' + target: dict(state='ok', unit=unit, observation_date=old[-1][0], value=old[-1][1]),
           'X/' + target + '__pub': dict(state='ok', source_url='u', last_success_utc='t')}
    pts = {('X', target): list(old), ('X', target + '__pub'): list(new)}
    feeds.splice(rows, out, pts, '2026-06-01')
    return out['X/' + target], dict(pts['X', target])


def test_recent_revision_is_taken_with_the_new_print():
    new = OLD[:-2] + [(OLD[-2][0], -23.0), (OLD[-1][0], -18.0), ('2026-03-31', -25.0)]
    line, series = join(new)
    assert (line['observation_date'], line['value']) == ('2026-03-31', -25.0)
    assert line['publisher']['used'] and line['publisher']['revised_from'] == OLD[-2][0]
    assert series[OLD[-2][0]] == -23.0 and series[OLD[-1][0]] == -18.0 and series[OLD[0][0]] == OLD[0][1]


@pytest.mark.parametrize('new', [
    [(d, v * 1.3) for d, v in OLD] + [('2026-03-31', -25.0)],                     # another concept throughout
    OLD[:3] + [(OLD[3][0], -30.0)] + OLD[4:] + [('2026-03-31', -25.0)],           # an old mismatch, not a tail
    OLD[-6:-1] + [(OLD[-1][0], -18.0), ('2026-03-31', -25.0)],                    # too few agreeing periods
    OLD[:-1] + [(OLD[-1][0], -1600.0), ('2026-03-31', -2500.0)],                  # a unit slip
])
def test_other_mismatches_still_refuse_the_publisher(new):
    line, series = join(new)
    assert not line['publisher']['used'] and series == dict(OLD) and line['value'] == OLD[-1][1]


def test_market_yields_never_accept_a_revision():
    line, series = join(OLD[:-1] + [(OLD[-1][0], -18.0), ('2026-01-05', -18.0)], 'yield_10y', '%', 'official_rates')
    assert not line['publisher']['used'] and series == dict(OLD)


def customs(monthly, ministry):
    row = {'params': {'kind': 'cn_prelim', 'prelim_col': 'Export-Import Balance', '_trade_history': dict(ministry)}}
    cells = [["(1) China's Total Export & Import Values, Nov 2026 (in USD)"], ['Unit: USD 100 Million'],
             ['Item', '11', '1-to-11'], ['Export-Import Balance', monthly, '9']]
    page = '<table>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in cells) + '</table>'
    return dict(apac35.parse(page.encode(), row))


def test_china_ministry_revision_replaces_the_preliminary_print():
    before = {'2026-10-31': 105.277}
    assert customs('1,175.4', before)['2026-11-30'] == pytest.approx(117.54)
    assert customs('1,175.4', {**before, '2026-11-30': 117.522})['2026-11-30'] == 117.522
    with pytest.raises(ValueError, match='normal revision'):
        customs('1,175.4', {**before, '2026-11-30': 105.0})


def test_unreported_debt_stock_is_not_a_zero(monkeypatch):
    monkeypatch.setattr(fd30, 'collect_wb', lambda body, p: {'2014Q4': {p['s'][0]: 0}, '2015Q1': {p['s'][0]: 5.0}})
    row = {'params': {'kind': 'wb', 'c': 'CHN', 's': ['DT.DOD.DECT.CD.AR.US']}}
    assert [v for _, v in fd30.parse(b'', row)] == [5.0]
