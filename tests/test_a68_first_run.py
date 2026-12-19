"""Local Technicals replay. All quotes are synthetic, no network or private cache."""
import csv
import json
import os
import subprocess
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from flows import audit, build, diagnostics as diag, expansion, sources
from scripts.flows_release import verify
from technicals import data


def make_vault(root):
    """Produce the actual Technicals manifest and native files for the four inputs."""
    root = Path(root)
    now = pd.Timestamp("2026-12-15T05:32:00Z")
    metadata = pd.read_csv(Path(data.__file__).with_name("coverage.csv")).set_index("asset")

    def bars(index, symbol):
        # Vary closes to exercise real cleaning, including stale-bar detection.
        price = {"USDJPY": 110., "GBPUSD": 1.4, "EURUSD": 1.2, "DXY": 90.}[symbol]
        x = price * (1 + np.arange(len(index)) % 31 / 10000)
        return pd.DataFrame({"open": x, "high": x * 1.001, "low": x * .999, "close": x}, index=index)

    def yahoo(symbol, _root, hourly):
        if hourly:
            return pd.DataFrame(columns=data.OHLC, index=pd.DatetimeIndex([], tz="UTC")), "UTC"
        assert symbol == "DXY"
        daily = bars(pd.bdate_range(metadata.at[symbol, "first"], "2026-12-14"), symbol)
        daily.attrs["tail_note"] = "Synthetic overnight check"
        return daily, "America/New_York"

    def dukascopy(symbol, _root):
        first = pd.Timestamp(metadata.at[symbol, "first"], tz="America/New_York")
        hours = pd.date_range(first.tz_convert("UTC") - pd.Timedelta(days=1), now,
                              inclusive="left", freq="h")
        return bars(hours, symbol)

    with patch.object(data.f, "yahoo_frame", yahoo), patch.object(data.f, "duka_frame", dukascopy):
        rows = [data.get(symbol, root, now, "replay")[0]
                for symbol in ("DXY", "EURUSD", "GBPUSD", "USDJPY")]
    for row in rows:
        assert row["first"] == metadata.at[row["asset"], "first"]
        assert row["last"] == "2026-12-14"
    data.atomic_csv(pd.DataFrame(rows), root / "coverage.csv")
    return root


NOW = datetime(2026,12,15,5,32,tzinfo=timezone.utc)
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def vault(tmp_path_factory):
    return make_vault(tmp_path_factory.mktemp('technical-root'))


def test_vault_matches_the_native_writer(vault):
    quotes = build.markets(vault, NOW, gbp=True)
    assert set(quotes)=={'USDJPY','EURUSD','GBPUSD','DXY'}
    assert all(s.index[-1] == pd.Timestamp('2026-12-14') for s in quotes.values())
    assert all(s.index[0] <= build.START for s in quotes.values())


@pytest.mark.parametrize('symbol,column,value,reason', [
    ('DXY','source','FX provider text','fx_index_source'),
    ('DXY','rows','10','fx_metadata'),
    ('USDJPY','last','2026-01-01','fx_metadata'),
    ('EURUSD','source','unapproved snapshot','fx_source'),
    ('GBPUSD','first','2026-06-01','fx_history_short')])
def test_vault_failures_have_fixed_codes(vault, tmp_path, symbol, column, value, reason):
    import shutil
    root = tmp_path / 'copy'
    shutil.copytree(vault, root)
    with (root/'coverage.csv').open() as f:
        records = list(csv.DictReader(f))
    row = next(r for r in records if r['asset']==symbol)
    row[column] = value
    if reason=='fx_history_short':
        file = root/'bars/GBPUSD.csv'
        df = pd.read_csv(file)
        df = df[df.date >= value]
        data.atomic_csv(df,file)
        row['rows'] = str(len(df))
    data.atomic_csv(pd.DataFrame(records), root/'coverage.csv')
    with pytest.raises(diag.Fault, match='^'+reason+'$'):
        build.markets(root,NOW,gbp=True)


def test_first_publication_with_partial_issuer_and_empty_private_book(vault,tmp_path,monkeypatch):
    # Intercept only source responses. Reuse the actual loader, private capture,
    # aggregations, JSON audit and isolated two-file commit verifier.
    registry = sources.register()
    keep = {'IE00B6YX5C33','IE000XZSV718'}
    for vendor,bucket,hedge in [('amone','us','no'),('amova','us','no'),
                                ('ssga','us','yes'),('ssga','global','no')]:
        keep.add(next(f['id'] for f in registry if (f['issuer'],f['bucket'],f['hedge']) ==
                      (vendor,bucket,hedge) and f['currency'] in ('USD','JPY','EUR')))
    monkeypatch.setattr(expansion,'register',lambda:[r for r in registry if r['id'] in keep])
    monkeypatch.setattr(sources.time,'sleep',lambda _:None)
    monkeypatch.setattr(diag,'counts',diag.empty())
    calls=[]
    def fake(url, **kw):
        assert not kw['allow_redirects'] and url not in calls
        calls.append(url)
        name = diag.issuer(url)
        if url.endswith('/robots.txt'):
            status = 403 if name=='amone' else 404
        else:
            assert name != 'amone'
            status = 403 if name=='mufg' else 200
        return SimpleNamespace(status_code=status,content=b'private response', text='secret')
    monkeypatch.setattr(sources.requests,'get',fake)
    idx=pd.bdate_range('2016-07-08','2026-12-14')
    qty=np.arange(len(idx),dtype=float)+10000.
    frame=pd.DataFrame(index=idx,data={'nav':1.,'shares':qty,'assets':qty})
    def parse(raw, row):
        # A late Japan launch must never leave a one-origin headline.
        return (frame.loc['2025-11-17':] if row['origin']=='Japan' else frame).copy()
    monkeypatch.setattr(expansion,'parse',parse)
    monkeypatch.setattr(build,'datetime',SimpleNamespace(now=lambda tz:NOW))
    state=tmp_path/'ledger.json'
    state.write_text('{"version":1,"funds":{}}')
    state.chmod(0o600)
    safe=tmp_path/'safe'
    monkeypatch.setenv('FLOWS_SAFE',str(safe))
    monkeypatch.setenv('A68_PRIVATE_STATE',str(state))
    monkeypatch.setenv('A68_CAPTURE','1')
    monkeypatch.setenv('NY17_TECHNICALS_ROOT',str(vault))
    monkeypatch.setattr(sys,'argv',['flows.build','--out',str(tmp_path/'out')])
    diag.guarded(build.main,'startup')
    snap=tmp_path/'out/flows.json'
    audit.audit(snap)
    doc=json.loads(snap.read_bytes())
    assert doc['excluded_issuers']==['amone'] and 'AM One' in doc['scope']
    assert doc['issuer_http']['mufg']=={'policy':{'404':1},'files':{'403':1}}
    assert doc['issuer_http']['amone']=={'policy':{'403':1},'files':{}}
    assert doc['coverage']['mufg']=={'registered':41,'failed':41,'refused':True}
    for rows in [doc['daily'],doc['weekly']]:
        assert rows[0]['series']['Europe']['value'] is not None
        assert rows[0]['series']['total']['value'] is None
        assert rows[-1]['series']['total']['value'] is not None
    assert doc['as_of']=='2026-12-14' and doc['week_end']=='2026-12-11'
    assert len(doc['coverage']['prospective'])==2 and not any(
        x['active'] for x in doc['coverage']['prospective'].values())
    assert 'mufg_files_403=1' in diag.render(safe,'ok')
    assert 'private response' not in snap.read_text()
    sources.robots.cache_clear()
    assert all(len(r)==1 for r in json.loads(state.read_bytes())['funds'].values())

    release=tmp_path/'release'
    release.mkdir()
    def git(*args):
        subprocess.run(['git','-C',str(release),*args],check=True)
    git('init','-q','-b','flows-data')
    (release/'site').mkdir()
    (release/'site/vercel.json').write_text('{"git":{"deploymentEnabled":false}}\n')
    (release/'flows.json').write_bytes(snap.read_bytes())
    git('add','--','site/vercel.json','flows.json')
    git('-c','user.name=fixture','-c','user.email=test@example.invalid','commit','-qm','synthetic')
    verify(release,snap)
    doc['issuer_http']['mufg']['files']['nav']=1
    with pytest.raises(diag.Fault,match='audit_http'):
        audit.validate(doc)


def test_do_not_lose_published_issuer_or_origin(monkeypatch):
    def refused(url):
        raise sources.Refused(403)
    with pytest.raises(diag.Fault,match='source_http_403'):
        expansion.history(refused,previous={'excluded_issuers':[]})
    with pytest.raises(diag.Fault,match='source_http_403'):
        expansion.history(refused)


def test_only_numeric_http_counts_and_no_tracebacks(tmp_path,monkeypatch):
    safe=tmp_path/'safe'
    monkeypatch.setenv('FLOWS_SAFE',str(safe))
    monkeypatch.setattr(diag,'counts',diag.empty())
    def fail():
        diag.record('www.am.mufg.jp','files',200)
        with diag.stage('private_store'):
            raise RuntimeError('private response\n::error::secret')
    with pytest.raises(diag.Fault):
        diag.guarded(fail,'startup')
    assert diag.render(safe,'startup')=='private_store mufg_files_200=1'
    for key,value in [('nav',1),('404\n::warning::secret',1),('403',True),('407',1.3),('200',501)]:
        note=json.loads(safe.read_text())
        note['http']['mufg']['files'][key]=value
        safe.write_text(json.dumps(note))
        assert diag.render(safe,'startup')=='startup'
    safe.write_text('not a receipt')
    assert diag.render(safe,'startup')=='startup'


def test_workflow_diagnostics_reject_arbitrary_output(tmp_path):
    text=(ROOT/'.github/workflows/flows.yml').read_text()
    func=text[text.index('          flows_checked()'):text.index('          # Only an empty')]
    runner=textwrap.dedent(func)+"""
flows_checked startup python -c 'import sys
from flows import diagnostics as d
def fail():
    print("URL_DO_NOT_LOG")
    with d.stage("fx_metadata"):
        raise ValueError("SECRET_DO_NOT_LOG")
d.guarded(fail,"startup")'
"""
    result=subprocess.run(['bash','-euo','pipefail','-c',runner],capture_output=True,text=True,
        cwd=ROOT, env={**os.environ,'FLOWS_SAFE':str(tmp_path/'safe')})
    assert result.returncode==1 and not result.stderr
    assert result.stdout.strip()=='::error::Collector failed. fx_metadata. Previous release retained.'


def test_first_market_failure_preserves_reason_and_counts_mufg_once(tmp_path,monkeypatch):
    calls=[]
    def get(url, **kw):
        calls.append(url)
        return SimpleNamespace(status_code=404 if url.endswith('/robots.txt') else 200,
                               content=b'NEVER_EXPOSE')
    monkeypatch.setattr(sources.requests,'get',get)
    monkeypatch.setattr(sources.time,'sleep',lambda _:None)
    monkeypatch.setattr(diag,'counts',diag.empty())
    monkeypatch.setattr(sys,'argv',['flows.build','--out',str(tmp_path/'out')])
    safe=tmp_path/'note'
    monkeypatch.setenv('FLOWS_SAFE',str(safe))
    monkeypatch.setenv('NY17_TECHNICALS_ROOT',str(tmp_path))
    with pytest.raises(diag.Fault,match='fx_metadata'):
        diag.guarded(build.main,'startup')
    assert len(calls)==2 and calls[1].endswith('/253266.csv')
    assert diag.render(safe,'startup')=='fx_metadata mufg_files_200=1 mufg_policy_404=1'
    assert not (tmp_path/'out').exists()
    sources.robots.cache_clear()


def test_short_vault_starts_calendar_late_instead_of_failing():
    idx = pd.bdate_range('2024-01-03', '2026-12-14')
    quotes = {'USDJPY': pd.Series(1., idx), 'DXY': pd.Series(1., pd.bdate_range('2016-07-11', '2026-12-14'))}
    start = build.calendar_start(quotes)
    assert start == pd.Timestamp('2024-01-08') and start.weekday() == 0
    full = {'DXY': pd.Series(1., pd.bdate_range('2016-07-11', '2026-12-14'))}
    assert build.calendar_start(full) == build.START


def test_carry_keeps_published_rows_before_a_rolled_fx_start():
    panel = pd.DataFrame({'total': [3., 4.], 'Japan': [1., 2.]},
                         index=pd.to_datetime(['2025-01-10', '2025-01-17']))
    rows = [dict(date='2025-01-03', series={'total': {'value': 2.}, 'Japan': {'value': None}}),
            dict(date='2025-01-10', series={'total': {'value': 9.}, 'Japan': {'value': 9.}})]
    out = build.carry(panel, rows)
    assert list(out.index.date.astype(str)) == ['2025-01-03', '2025-01-10', '2025-01-17']
    assert out.loc['2025-01-03', 'total'] == 2. and pd.isna(out.loc['2025-01-03', 'Japan'])
    assert out.loc['2025-01-10', 'total'] == 3.


def test_one_japanese_publisher_down_publishes_the_rest(monkeypatch):
    # Planned maintenance at one Japanese publisher (HTTP 503 from 17 Dec 2026)
    # must not freeze the release. It is left out whole and named; SSGA stays required.
    idx = pd.bdate_range('2024-01-01', '2026-12-14')
    frame = pd.DataFrame(index=idx, data={'nav': 1., 'shares': 1., 'assets': 1.})
    monkeypatch.setattr(expansion, 'parse', lambda raw, row: frame.copy())
    monkeypatch.setattr(expansion, 'add_optional', lambda funds, frames, optional, get:
                        (funds, frames, {'registered': 41, 'failed': 41, 'refused': True}))
    monkeypatch.setattr(sources.time, 'sleep', lambda s: None)
    monkeypatch.setattr(diag, 'counts', diag.empty())
    def run(name):
        def fake(url, **kw):
            if url.endswith('/robots.txt'):
                return SimpleNamespace(status_code=404, content=b'', text='')
            down = diag.issuer(url) == name
            return SimpleNamespace(status_code=503 if down else 200, content=b'', text='')
        monkeypatch.setattr(sources.requests, 'get', fake)
        sources.robots.cache_clear()
        return expansion.history(sources.download, previous={'excluded_issuers': []})
    funds, frames, _, omitted = run('smdam')
    assert omitted == ['smdam']
    assert funds and not any(diag.issuer(f['url']) == 'smdam' for f in funds)
    assert any(diag.issuer(f['url']) == 'amone' for f in funds)
    with pytest.raises(diag.Fault, match='source_http_503'):
        run('ssga')
    sources.robots.cache_clear()
