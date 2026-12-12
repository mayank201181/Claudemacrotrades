"""Offline contracts between the Countries slim payload, A55 and the browser."""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from scripts import freshness

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def pack(tmp_path_factory):
    tmp = tmp_path_factory.mktemp('presence')
    series = {}
    for c, i, d in [('United States', 'yield_10y', '2026-12-10'),
                    ('Japan', 'fx_usd', '2026-11-03'), ('Japan', 'fx_fix', '2026-11-03')]:
        series[c+'/'+i] = dict(country=c, indicator=i, value=1, observation_date=d,
                              observation_age_days=2, frequency='daily', unit='fixture', state='ok')
    source, out = tmp / 'snap.json', tmp / 'countries.json'
    source.write_text(json.dumps(dict(series=series, as_of='2026-12-12')))
    subprocess.run([sys.executable, ROOT/'countries/slim.py', source, out], check=True)
    return json.loads(out.read_text())


def test_ecb_fix_uses_the_publisher_calendar_even_on_a_japanese_holiday(pack):
    rows = list(freshness.countries(pack, ROOT, date(2026, 11, 4)))
    jp = [r for r in rows if r['id'].startswith('Japan/')]
    assert len(jp) == 2 and all(r['calendar'] == 'XECB' and r['status'] == 'fresh' for r in jp)


@pytest.fixture(scope='module')
def screens(pack):
    code = """
const fs = require('fs'), vm = require('vm');
const pack = JSON.parse(fs.readFileSync(0,'utf8'));
let calls = 0;
const ctx = {window:{}, document:{getElementById:()=>true}, day:12, fail:false,
  fetch:async()=>{ calls++; if (ctx.fail) throw new Error('offline');
    return {ok:true,json:async()=>({...pack,as_of:'2026-12-'+ctx.day})}; }};
vm.createContext(ctx);
vm.runInContext('Date.now=()=>Date.UTC(2026,11,day)', ctx);
vm.runInContext(fs.readFileSync('site/countries.js','utf8'), ctx);
const el = {querySelectorAll:()=>[],querySelector:()=>null};
(async()=>{
  const results=[];
  for (const day of [12, 12, 15, 16]) {
    ctx.day=day; ctx.fail=day===16;
    await ctx.window.MacroDeskCountries.render(el,{esc:String, active:()=>true});
    results.push([calls,el.innerHTML]);
  }
  console.log(JSON.stringify(results));
})();
"""
    return json.loads(subprocess.run(['node', '-e', code], cwd=ROOT, input=json.dumps(pack),
                                     text=True, capture_output=True, check=True).stdout)


def test_one_missing_session_is_visible_even_on_a_successful_fetch(screens):
    html = screens[0][1]
    assert 'stale by 1 trading day' in html and 'lines fresh today' not in html


def test_refreshes_after_sgt_rollover_and_labels_a_failed_refresh(screens):
    assert [x[0] for x in screens] == [1, 1, 2, 3]
    assert 'as of 2026-12-15' in screens[2][1]
    assert 'Refresh failed' in screens[3][1] and 'as of 2026-12-15' in screens[3][1]
