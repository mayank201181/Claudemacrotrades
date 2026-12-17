from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'countries'))
import fetch_all as feeds
import comparisons


@pytest.mark.parametrize('kind', ['cncurve', 'adbcurve'])
def test_single_date_curves_keep_the_previous_observation_through_a_revision(kind):
    spec = next(r for r in feeds.read_map() if r['params'].get('kind') == kind)
    def run(date, value, prior):
        s = dict(indicator=spec['indicator'], country=spec['country'], unit='%', frequency='daily',
                 observation_date=date, value=value, module=spec['module'], source_url=spec['url'], state='ok')
        comparisons.rate_context(s, [(date,value)], spec, prior)
        return s
    old = run('2026-10-30', 2.5, {})
    assert 'bp' not in old['rate_context']
    new = run('2026-11-02', 2.55, old)
    assert new['rate_context']['bp'] == 5
    edit = run('2026-11-02', 2.48, new)
    assert edit['rate_context']['bp'] == -2 and edit['rate_context']['date'] == '2026-10-30'
    for k in ['country', 'indicator', 'unit', 'module', 'source_url', 'source_agency', 'state', 'rate_instrument']:
        assert 'bp' not in run('2026-11-02', 3, {**old,k:'other'})['rate_context']
    assert run('2026-11-09', 2, edit)['rate_context']['bp'] == -48
    assert 'bp' not in run('2026-11-10', 2, edit)['rate_context']


def test_oecd_monthly_units_methodology_and_breaks(monkeypatch):
    row = next(r for r in feeds.read_map() if r['indicator'] == 'interbank_3m' and r['country'] == 'Japan')
    header = 'REF_AREA,TIME_PERIOD,OBS_VALUE,FREQ,MEASURE,UNIT_MEASURE,UNIT_MULT,METHODOLOGY,OBS_STATUS'
    prior = 'JPN,2026-09,2.3,M,IR3TIB,PA,0,N,A'
    latest = 'JPN,2026-10,2.4,M,IR3TIB,PA,0,N,A'
    def context(*lines):
        data = '\n'.join((header, *lines)).encode()
        stamp = '2026-11-21T04:00:00Z'
        monkeypatch.setattr(feeds, 'get_batches', lambda keys,*_: {k:(data,dict(http=200,fetch_utc=stamp)) for k in keys})
        s = feeds.refresh([row.copy()], {}, stamp[:10], 1, None, stamp)[0]['series']['Japan/interbank_3m']
        return s['rate_context']
    assert context(prior, latest)['bp'] == 10
    assert context(prior, latest, prior)['bp'] == 10
    assert 'bp' not in context(prior, latest, prior.replace('2.3','3.2'))
    assert 'bp' not in context(prior, latest[:-1]+'B')
    for edit in [prior.replace('PA','USD'),prior.replace('PA,0','PA,-2'),prior.replace(',N,',',X,')]:
        assert 'bp' not in context(edit,latest)
