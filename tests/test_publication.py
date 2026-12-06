"""Public branch guard also inspects compressed scanner rows."""
import base64
import gzip
import json
from pathlib import Path

import pytest

from hybrid.audit_output import ANCHOR_COLUMNS, audit_output, public_error


def save(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj))


@pytest.fixture
def branch(tmp_path):
    root=tmp_path/'publish'
    index=dict(schema=1,as_of='2026-12-01',build_id='ce43',universe=[{'symbol':'EURUSD'},{'symbol':'USDJPY'}],
               monitor_universe=['EURUSD','USDJPY'],today={'headline':'No alerts','reading':'','coverage':'Two assets'},
               best_partners=[],unusual_now=[],patterns=[],settings={'flat_z':0.25,'pattern_months':[1,3],'state_order':['down','flat','up']})
    save(root/'hybrid.json',index)
    save(root/'brief.json',dict(as_of=index['as_of'],build_id=index['build_id'],stale_series=[],anchors=[],unusual_now=[],patterns=[]))
    shard={'v':1,'anchor':'EURUSD','direction':'up','codec':'gzip+base64+json','columns':ANCHOR_COLUMNS,'candidates':['USDJPY'],
           'candidate_status':[{'reason':None}],'anchor_status':{'error':None},'tenors':[21,42,63,126,252],
           'targets':['match',0.25],'thresholds':[2,5],'data':base64.b64encode(gzip.compress(b'[]')).decode()}
    save(root/'anchors/EURUSD_up.json',shard)
    return root


def test_fixture_with_partial_set(branch):
    assert audit_output(branch, sample=True)['anchor_files']==1
    with pytest.raises(ValueError):
        audit_output(branch)


@pytest.mark.parametrize('case',['raw_file','bad_field','bad_labels','bad_records','too_big','link','branch_script','permissions','exception_body'])
def test_refuse_publication(branch,case):
    header_path=branch/'anchors/EURUSD_up.json'
    shard=json.loads(header_path.read_text())
    if case=='raw_file':
        (branch/'rates.csv').write_text('date,close\n')
    elif case=='bad_field':
        obj=json.loads((branch/'hybrid.json').read_text()); obj['universe'][0]['history']=[1,2]; save(branch/'hybrid.json',obj)
    elif case=='bad_labels':
        shard['columns'][-1]='daily_returns'; save(header_path,shard)
    elif case=='bad_records':
        shard['data']=base64.b64encode(gzip.compress(b'[["2026-01-01",1]]')).decode(); save(header_path,shard)
    elif case=='too_big':
        (branch/'brief.json').write_text(' '*30_000)
    elif case=='link':
        (branch/'other').symlink_to(header_path)
    elif case=='branch_script':
        (branch/'script.js').write_text('export {}')
    elif case=='permissions':
        header_path.chmod(0o755)
    else:
        shard['anchor_status']['error']='illegal provider payload'; save(header_path,shard)
    with pytest.raises(ValueError):
        audit_output(branch, sample=True)


def test_diagnostics_are_categorised():
    assert public_error('TimeoutError body follows')=='timeout'
    assert public_error('HTTP Error 429: vendor sample was censored')=='rate limited (HTTP 429)'
    assert public_error('ValueError: unexpected provider payload')=='invalid provider response'


def test_no_prices_in_freshness_or_bridge_date_metadata(branch):
    path = branch / 'hybrid.json'
    index = json.loads(path.read_bytes())
    asset = index['universe'][0]
    asset.update(last_date='2026-12-02', bridge_dates=['2026-12-01', '2026-12-02'])
    save(path, index)
    ledger = {'schema': 1, 'branch': 'hybrid', 'as_of': '2026-12-03', 'series': [{
        'id': 'EURUSD', 'last': '2026-12-02', 'expected': '2026-12-02',
        'calendar': 'XFED', 'cadence': 'daily', 'lag_sessions': 0,
        'status': 'fresh', 'reason': 'bridge',
    }]}
    save(branch / 'freshness.json', ledger)
    audit_output(branch, sample=True)
    ledger['series'][0]['levels'] = [1, 2]
    save(branch / 'freshness.json', ledger)
    with pytest.raises(ValueError):
        audit_output(branch, sample=True)
    (branch / 'freshness.json').unlink()
    asset['bridge_dates'] = [['2026-12-01', 1], ['2026-12-02', 2]]
    save(path, index)
    with pytest.raises(ValueError):
        audit_output(branch, sample=True)
