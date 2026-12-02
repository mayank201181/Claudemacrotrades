"""Exact-underlier/tenor and cache tests for the public Cboe reader."""
from vol import cboe


def test_index_units_and_native_maturity(tmp_path,monkeypatch):
    payload=b"DATE,OPEN,HIGH,LOW,CLOSE\n01/02/2020,10,10,10,10\n01/03/2020,20,20,20,20\n"
    monkeypatch.setattr(cboe,'_download',lambda url:payload)
    marks,rows=cboe.fetch(tmp_path,'2020-01-03')
    assert marks['SPX',21]['2020-01-03']==0.2
    assert ('SPX',5) not in marks and ('SPX',10) not in marks
    short=next(r for r in rows if r['index']=='VIX9D')
    assert short['calendar_days']==9 and short['session_tenor'] is None and short['last_percentile']==100
    assert ('GLD',21) in marks and ('XAUUSD',21) not in marks
    assert ('USO',21) in marks and ('WTI',21) not in marks
    assert ('EWZ',21) in marks and ('BOVESPA',21) not in marks
    assert ('FXI',21) in marks and ('HSCEI',21) not in marks
    assert ('TLT',21) in marks and ('US10Y',21) not in marks
    def fail(_url):raise RuntimeError("Cboe in transport cooldown")
    monkeypatch.setattr(cboe,'_download',fail)
    marks,rows=cboe.fetch(tmp_path,'2020-01-20')
    assert all(row['status']=='stale' and row['refresh_status']=='refresh_failed' for row in rows)
    assert ('SPX',21) in marks
    marks,rows=cboe.fetch(tmp_path,'2019-01-01',refresh=False)
    assert not marks and all(row['last_date'] is None for row in rows)


def test_named_cboe_close_and_zero_filter():
    assert cboe.parse(b"DATE,OVX\n12/01/2026,43.73\n11/30/2026,0\n","OVX")=={'2026-12-01':43.73/100}


def test_exhausted_source_budget_and_deadline_restoration(tmp_path,monkeypatch):
    old=cboe.transport.SHARED.clock()+500
    monkeypatch.setattr(cboe.transport.SHARED,'deadline',old)
    def never(*args,**kwargs):
        raise AssertionError("Exhausted budget must not open a socket")
    monkeypatch.setattr(cboe.transport.SHARED,'opener',never)
    marks,rows=cboe.fetch(tmp_path,'2020-01-02',budget=0)
    assert not marks and all(row['status']=='missing' and row['refresh_status']=='refresh_failed' for row in rows)
    assert cboe.transport.SHARED.deadline==old
