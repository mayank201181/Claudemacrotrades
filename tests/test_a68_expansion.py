"""Fictitious units and dates, never published fund figures."""
from datetime import date
import pandas as pd
import pytest
from flows import engine, expansion as x, mufg, ucits, sources


def frame(day, units):
    return pd.DataFrame(dict(nav=[2.],shares=[units],assets=[2.*units]),
                        index=pd.to_datetime([day]))


def test_optional_source_once_then_stop_on_refusal(monkeypatch):
    rows=x.catalogue(x.ROOT/'mufg.csv')
    assert len(rows)==41 and len({f['url'] for f in rows})==len(rows)
    assert {'253266','253425'} <= {f['id'] for f in rows}
    calls=[]
    def get(url):
        calls.append(url)
        if len(calls)==2:
            raise PermissionError
        return b''
    monkeypatch.setattr(mufg,'parse',lambda *a:frame('2025-01-06',5))
    funds, frames, stats=x.add_optional([],{},rows,get)
    assert len(frames)==len(funds)==1 and stats==dict(registered=41,failed=40,refused=True)
    assert calls==[f['url'] for f in rows[:2]]


def test_no_duplicate_pilot_request_or_double_count():
    rows=x.catalogue(x.ROOT/'prospective.csv')
    frames={f['id']:frame('2025-01-06',5) for f in rows if ucits.eligible(f)}
    book, funds={},[]
    def fail(url):
        pytest.fail('Unapproved or duplicate request')
    for _ in range(2):
        stats=x.observe(funds,frames,rows,book,True,date(2025,1,7),fail)
    assert not funds and len(stats)==2 and all(len(v)==1 for v in book.values())
    assert all(not v['active'] for v in stats.values())


def test_approved_daily_only_start_day_two_and_no_revisions(monkeypatch):
    r=next(f for f in x.catalogue(x.ROOT/'prospective.csv') if ucits.eligible(f))
    book, funds, frames={},[],{}
    monkeypatch.setattr(ucits,'parse',lambda raw,f:raw)
    for day, qty in [('2025-01-06',5),('2025-01-07',8)]:
        s=x.observe(funds,frames,[r],book,True,date.fromisoformat(day),lambda _:frame(day,qty))
        assert s[r['id']]['active']==(qty==8) and len(funds)==int(qty==8)
    f=funds[0]
    v,reason,_=engine.strip(frames[f['id']],f,None)
    assert reason.iloc[0]=='baseline' and v.iloc[1]==6e-9
    with pytest.raises(ValueError):
        x.append(book,f,frame(day,9),date.fromisoformat(day))


def test_robots_missing_vs_refusal(monkeypatch):
    from types import SimpleNamespace
    codes=iter([404,403])
    def get(*a,**kw):
        assert kw['headers']['User-Agent']=='Macro-Desk-A68/1.0'
        assert not kw['allow_redirects']
        return SimpleNamespace(status_code=next(codes))
    monkeypatch.setattr(sources.requests,'get',get)
    assert sources.robots('missing.test').can_fetch(sources.AGENT,'https://missing.test/file')
    with pytest.raises(PermissionError):
        sources.robots('refused.test')
