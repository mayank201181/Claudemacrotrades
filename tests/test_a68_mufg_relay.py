import json

import pandas as pd
import pytest

from flows import engine, expansion


def doc(n=300):
    days = pd.bdate_range('2025-01-06', periods=n)
    rows = [[d.date().isoformat(), 1.5, 1e12] for d in days]
    return dict(version=1, as_of=rows[-1][0], registered=41,
                buckets={k: dict(classes=c, rows=rows) for k, c in
                         (('us', 16), ('hedged', 8), ('global', 14))})


def test_relay_rows_become_three_japan_classes():
    raw = json.dumps(doc()).encode()
    out = expansion.relay(get=lambda url: raw)
    assert [(f['bucket'], f['hedge'], f['members']) for f, _ in out] == [
        ('us', 'no', 16), ('us', 'yes', 8), ('global', 'no', 14)]
    fund, q = out[0]
    rates = pd.Series(150., index=q.index)
    flow, reason, _ = engine.strip(q, fund, rates)
    assert reason.eq('').all() and abs(flow.iloc[0] - 0.01) < 1e-12


def test_bad_relay_keeps_mufg_refused():
    bad = doc(); bad['buckets'].pop('hedged')
    assert expansion.relay(get=lambda url: json.dumps(bad).encode()) is None
    assert expansion.relay(get=lambda url: b'not json') is None
    short = doc(100)
    assert expansion.relay(get=lambda url: json.dumps(short).encode()) is None


def test_refused_mufg_falls_back_to_relay(monkeypatch):
    raw = json.dumps(doc()).encode()
    monkeypatch.setattr(expansion, 'relay', lambda get=None: expansion.__dict__['_r'](raw))
    expansion._r = lambda raw: [(dict(id='mufg_relay_us', origin='Japan', currency='JPY', hedge='no',
                                      bucket='us', members=16), pd.DataFrame())]
    def refuse(url):
        raise PermissionError('policy')
    optional = [dict(id=str(i), url=f'https://www.am.mufg.jp/{i}.csv') for i in range(41)]
    funds, frames, status = expansion.add_optional([], {}, optional, refuse)
    assert status == {'registered': 41, 'failed': 0, 'refused': False}
    assert [f['id'] for f in funds] == ['mufg_relay_us']



def test_full_build_uses_relay_when_mufg_refuses(vault, tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    import numpy as np
    from flows import audit, build, sources, diagnostics as diag
    from tests.test_a68_first_run import NOW
    registry = sources.register()
    keep = {'IE00B6YX5C33','IE000XZSV718'}
    for vendor,bucket,hedge in [('amova','us','no'),('ssga','us','yes'),('ssga','global','no')]:
        keep.add(next(f['id'] for f in registry if (f['issuer'],f['bucket'],f['hedge']) ==
                      (vendor,bucket,hedge) and f['currency'] in ('USD','JPY','EUR')))
    monkeypatch.setattr(expansion,'register',lambda:[r for r in registry if r['id'] in keep])
    monkeypatch.setattr(sources.time,'sleep',lambda _:None)
    monkeypatch.setattr(diag,'counts',diag.empty())
    days = pd.bdate_range('2016-07-11','2026-12-14')
    relay_doc = dict(version=1, buckets={k: dict(classes=c, rows=[[d.date().isoformat(), 0.5, 2e12] for d in days])
                                         for k, c in (('us',16),('hedged',8),('global',14))})
    def fake(url, **kw):
        if url == expansion.RELAY:
            return SimpleNamespace(status_code=200, content=json.dumps(relay_doc).encode())
        name = diag.issuer(url)
        status = 404 if url.endswith('/robots.txt') else (403 if name=='mufg' else 200)
        return SimpleNamespace(status_code=status,content=b'x', text='x')
    monkeypatch.setattr(sources.requests,'get',fake)
    monkeypatch.setattr(expansion.requests,'get',fake)
    idx=pd.bdate_range('2016-07-08','2026-12-14')
    qty=np.arange(len(idx),dtype=float)+10000.
    frame=pd.DataFrame(index=idx,data={'nav':1.,'shares':qty,'assets':qty})
    monkeypatch.setattr(expansion,'parse',lambda raw,row: frame.copy())
    monkeypatch.setattr(build,'datetime',SimpleNamespace(now=lambda tz:NOW))
    monkeypatch.delenv('A68_PRIVATE_STATE', raising=False)
    monkeypatch.setenv('NY17_TECHNICALS_ROOT',str(vault))
    monkeypatch.setattr(sys,'argv',['flows.build','--out',str(tmp_path/'out')])
    diag.guarded(build.main,'startup')
    snap = tmp_path/'out/flows.json'
    audit.audit(snap)
    d = json.loads(snap.read_bytes())
    assert d['coverage']['mufg'] == {'registered':41,'failed':0,'refused':False}
    # 2e12 yen of US assets in each of two US buckets at the desk USDJPY.
    assert d['coverage']['classes'] >= 24 and d['coverage']['Japan'] > 10
    assert d['origins']['Japan']['as_of'] == '2026-12-14'


@pytest.fixture
def vault(tmp_path_factory):
    from tests.test_a68_first_run import make_vault
    return make_vault(tmp_path_factory.mktemp('vault'))


def test_trailing_null_rows_do_not_advance_freshness():
    d = doc()
    for b in d['buckets'].values():
        b['rows'][-1][1] = None
    out = expansion.relay(get=lambda url: json.dumps(d).encode())
    last = d['buckets']['us']['rows'][-2][0]
    assert all(str(q.index[-1].date()) == last for _, q in out)


def test_relay_buckets_never_count_as_matched():
    from flows.matched import matched
    days = pd.bdate_range('2026-09-01', '2026-12-11')
    q = pd.DataFrame({'flow': 1.5, 'assets': 1e12}, index=days)
    fund = dict(id='mufg_relay_us', origin='Japan', currency='JPY', hedge='no', bucket='us',
                members=16, relay=True)
    rates = {'JPY': pd.Series(150., index=days)}
    daily, weekly, events, frame = engine.aggregate([fund], {fund['id']: q}, rates, days[-1], days[0])
    weekly['Europe'] = float('nan')
    out = matched([fund], {fund['id']: q}, rates, events, frame, weekly)['origins']['Japan']
    assert out['matched'] == 0 and out['excluded'] == 1


def test_unconfirmed_stale_class_holds_the_relay(monkeypatch):
    from flows import mufg_relay
    import io
    cat = expansion.catalogue(__import__('flows.sources', fromlist=['ROOT']).ROOT / 'mufg.csv')[:2]
    monkeypatch.setattr(mufg_relay, 'catalogue',
                        lambda p: cat if p.name == 'mufg.csv' else [])
    frames = {cat[0]['id']: pd.bdate_range('2016-01-04', '2026-12-11'),
              cat[1]['id']: pd.bdate_range('2016-01-04', '2026-10-07')}
    def parse(raw, f):
        idx = frames[f['id']]
        return pd.DataFrame({'nav': 1., 'tr': 1., 'cash': 0., 'assets': 1e10}, index=idx)
    monkeypatch.setattr(mufg_relay.mufg, 'parse', parse)
    monkeypatch.setattr(mufg_relay, 'BUCKETS', {'us': ('Japan', 'us', 'no')})
    doc = mufg_relay.build(get=lambda url: b'')
    assert doc['as_of'] == '2026-10-07' and doc['closed'] == 0


def test_direct_mufg_answer_is_published_in_the_same_buckets(monkeypatch):
    # 23-24 Dec 2026: MUFG answered the runner itself. Class by class, the fund redeemed
    # in October left every later total empty and the build stopped with history_lost.
    import pandas as pd
    from flows import mufg, mufg_relay, sources
    cat = expansion.catalogue(sources.ROOT / 'mufg.csv')
    closed = {r['id']: r['last_report'] for r in expansion.catalogue(sources.ROOT / 'mufg_closed.csv')}
    def parse(raw, f):
        days = pd.bdate_range('2025-01-06', closed.get(f['id'], '2026-12-22'))
        return pd.DataFrame({'nav': 100., 'tr': 100., 'cash': 0., 'assets': 5e10}, index=days)
    monkeypatch.setattr(mufg, 'parse', parse)
    monkeypatch.setattr(expansion.requests, 'get', lambda *a, **k: (_ for _ in ()).throw(OSError()))
    funds, frames, status = expansion.add_optional([], {}, cat, lambda url: b'')
    assert [f['id'] for f in funds] == ['mufg_relay_us', 'mufg_relay_hedged', 'mufg_relay_global']
    assert set(frames) == {f['id'] for f in funds}
    assert status == {'registered': 41, 'failed': 0, 'refused': False}
    assert all(str(q.index[-1].date()) == '2026-12-22' for q in frames.values())
    bucket = mufg_relay.build(get=lambda url: b'')['buckets']['us']
    want = bucket['rows']
    assert funds[0]['members'] == bucket['classes']
    assert [d.date().isoformat() for d in frames['mufg_relay_us'].index] == [r[0] for r in want]
