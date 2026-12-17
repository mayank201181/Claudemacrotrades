import json

import pandas as pd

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
