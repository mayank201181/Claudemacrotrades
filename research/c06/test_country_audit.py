"""G4 regression checks. The optional observed-data check reads pinned public data locally."""
import csv
import io
import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'countries'))
import fetch_all as feeds
import derive
from scripts import freshness

DAY = date(2026, 12, 16)
STAMP = DAY.isoformat() + 'T09:00:00+00:00'


def slim(tmp_path, series, day=DAY, stamp=STAMP):
    src, result = tmp_path / 'input.json', tmp_path / 'countries.json'
    src.write_text(json.dumps(dict(series=series, as_of=day.isoformat(), fetch_utc=stamp)))
    subprocess.run([sys.executable, ROOT / 'countries/slim.py', src, result], check=True)
    return json.loads(result.read_bytes())


def view(doc, country, mode='country', now=STAMP):
    code = """
const fs = require('fs'), vm = require('vm');
const {doc, country, mode, now} = JSON.parse(fs.readFileSync(0,'utf8'));
const ctx = {window:{},document:{getElementById:()=>true},now,
  localStorage: {getItem:key=>({'md.cty.sel':country,'md.cty.view':mode}[key])},
  fetch:async()=>({ok:true,json:async()=>doc})};
vm.createContext(ctx);
vm.runInContext('Date.now=()=>Date.parse(now)',ctx);
vm.runInContext(fs.readFileSync('site/countries.js','utf8'),ctx);
const el = {querySelectorAll:()=>[],querySelector:()=>null};
ctx.window.MacroDeskCountries.render(el,{esc:String,active:()=>true}).then(()=>console.log(el.innerHTML));
"""
    raw = json.dumps(dict(doc=doc, country=country, mode=mode, now=now))
    return subprocess.run(['node', '-e', code], cwd=ROOT, input=raw, text=True, capture_output=True, check=True).stdout


def test_older_leg_controls_both_receipt_and_sgt_rollover(tmp_path, monkeypatch):
    rows = [r for r in feeds.read_map() if r['country'] in ('United States', 'Japan')
            and r['indicator'] == 'yield_10y']
    local = DAY.isoformat()
    base = (DAY - timedelta(days=2)).isoformat()
    points = {'Japan': [(local, 2.5)], 'United States': [(base, 1.0)]}
    monkeypatch.setattr(feeds, 'get_batches', lambda keys, *_:
                        {key: (b'', {'http': 200, 'fetch_utc': STAMP}) for key in keys})
    for row in rows:
        module = feeds.importlib.import_module(row['module'])
        monkeypatch.setattr(module, 'parse', lambda body, r: points[r['country']])
    series = feeds.refresh(rows, {}, local, 1, None, STAMP)[0]['series']
    spread = series['Japan/spread_10y_ust']
    assert spread['value'] == 150 and spread['observation_date'] == local and spread['benchmark_date'] == base
    doc = slim(tmp_path, series)
    receipt = next(r for r in freshness.countries(doc, ROOT, DAY) if r['id'].endswith('spread_10y_ust'))
    assert receipt['last'] == base and receipt['lag_sessions'] == 1
    assert 'UST 14 Dec 26 · stale by 1 trading day' in view(doc, 'Japan')
    assert 'UST 14 Dec 26 · stale by 2 trading days' in view(doc, 'Japan', now=local+'T16:01:00Z')
    points['United States'].append((local, 1.5))
    new = feeds.refresh(rows, {}, local, 1, None, STAMP)[0]['series']['Japan/spread_10y_ust']
    assert 'benchmark_date' not in new and new['value'] == 100


def test_monthly_spread_keeps_monthly_percentiles(tmp_path, monkeypatch):
    rows = [r for r in feeds.read_map() if r['country'] in ('United States', 'Australia')
            and r['indicator'] == 'yield_10y']
    ref = [(DAY.replace(month=i, day=j).isoformat(), j / 10) for i in range(1, 13) for j in (1, 3)]
    loc = [(d, 2) for d, v in ref if d.endswith('03')]
    monkeypatch.setattr(feeds, 'get_batches', lambda keys, *_:
                        {key: (b'', {'http': 200, 'fetch_utc': STAMP}) for key in keys})
    for row in rows:
        module = feeds.importlib.import_module(row['module'])
        monkeypatch.setattr(module, 'parse', lambda body, r: ref if r['country'] == 'United States' else loc)
    series = feeds.refresh(rows, {}, DAY.isoformat(), 1, None, STAMP)[0]['series']
    spread = series['Australia/spread_10y_ust']
    assert spread['value'] == 180 and spread['percentile']['1'] == 50
    doc = slim(tmp_path, series)
    row = next(r for r in doc['rows'] if r['i'] == 'spread_10y_ust')
    assert row['f'] == 'monthly' and 'monthly averages' in row['u']
    assert 'lag_sessions' not in row


@pytest.mark.skipif(not os.getenv('C06_CACHE'), reason='requires the pinned G4 public inputs')
def test_published_spreads():
    raw = json.loads((Path(os.environ['C06_CACHE']) / 'countries/snapshot.json').read_bytes())
    data = raw['series']
    base = data['United States/yield_10y']
    count = 0
    for key, row in data.items():
        if row['indicator'] != 'spread_10y_ust' or row['state'] != 'ok':
            continue
        local = data[row['country'] + '/yield_10y']
        if local['frequency'] != 'daily' or local['observation_date'] <= base['observation_date']:
            continue
        assert row['value'] == round(100 * (local['value'] - base['value']), 2)
        count += 1
    assert count > 0
