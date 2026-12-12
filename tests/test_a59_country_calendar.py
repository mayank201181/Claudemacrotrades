"""Exercise the actual slim and country renderer with release periods and dates only."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def pack(tmp_path_factory):
    tmp = tmp_path_factory.mktemp('calendar')
    series = {}
    for c, i, v, d, f in [
        ('United States', 'cpi_yoy', 1, '2026-11-01', 'monthly'),
        ('Australia', 'niip_gdp', 1, '2025-12-31', 'Annual'),
        ('Canada', 'next_meeting', '2026-12-09', '2026-12-03', 'event/calendar')
    ]:
        series[c+'/'+i] = dict(country=c, indicator=i, value=v, observation_date=d,
                              observation_age_days=41, frequency=f, unit='fixture',
                              state='retained' if c == 'Canada' else 'ok')
    source = tmp / 'snap.json'
    out = tmp / 'countries.json'
    source.write_text(json.dumps(dict(series=series, as_of='2026-12-12')))
    subprocess.run([sys.executable, ROOT/'countries/slim.py', source, out], check=True)
    return json.loads(out.read_text())


def test_us_decisions_cross_midnight_and_dst(pack):
    events = [(e['d'], e['t']) for e in pack['cal'] if e['c'] == 'United States' and e['k'] == 'cb']
    assert events[:2] == [('2027-01-28', '03:00'), ('2027-03-18', '02:00')]


def test_annual_observation_has_no_quarterly_alert(pack):
    row = next(r for r in pack['rows'] if r['i'] == 'niip_gdp')
    assert 'lag' not in row


def test_a_past_decision_is_never_next(pack):
    row = next(r for r in pack['rows'] if r['i'] == 'next_meeting')
    later = next(e for e in pack['cal'] if e['c'] == 'Canada' and e['k'] == 'cb')
    assert row['v'] == later['d'] == '2027-01-27'
    assert row['src'] == later['src']


def test_scheduled_period_in_recent_list(pack):
    code = """
const fs = require('fs'), vm = require('vm');
const pack = JSON.parse(fs.readFileSync(0,'utf8'));
const ctx = {window:{}, document:{getElementById:()=>true},
             fetch:async()=>({ok:true, json:async()=>pack})};
vm.createContext(ctx);
vm.runInContext('Date.now=()=>Date.parse("2026-12-12T00:00:00Z")', ctx);
vm.runInContext(fs.readFileSync('site/countries.js','utf8'), ctx);
const el = {querySelectorAll:()=>[],querySelector:()=>null};
ctx.window.MacroDeskCountries.render(el,{esc:String, active:()=>true}).then(()=>console.log(el.innerHTML));
"""
    html = subprocess.run(['node', '-e', code], cwd=ROOT, input=json.dumps(pack), text=True,
                          capture_output=True, check=True).stdout
    assert 'Past 7 days' in html and '10 Dec' in html.split('Past 7 days')[1][:180]
