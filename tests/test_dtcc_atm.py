"""Exercise data-timing and co-terminal eligibility rules independently of the live tape."""
from datetime import datetime, timezone
import json
import pytest
from hybrid import dtcc_weekly as tape
from hybrid import implied


def test_completed_hour_excludes_unfinished_candle(monkeypatch):
    bar_open=1800000000
    contents={'chart':{'result':[{'meta':{'symbol':'JPY=X','dataGranularity':'1h'},
        'timestamp':[bar_open,bar_open+3600],'indicators':{'quote':[{'close':[139.,150.]}]}}]}}
    monkeypatch.setattr(tape,'get_bytes',lambda *a,**kw:json.dumps(contents).encode())
    pair,bars=tape.get_bars(('USDJPY','JPY=X'),bar_open,bar_open+7200)
    lookup=tape.spot_lookup({pair:bars})
    assert lookup(pair,datetime.fromtimestamp(bar_open+3500,timezone.utc)) is None
    assert lookup(pair,datetime.fromtimestamp(bar_open+3700,timezone.utc))[0]==139.
    assert lookup(pair,datetime.fromtimestamp(bar_open+7200,timezone.utc))[0]==150.


def test_partial_snapshot_never_becomes_current_triangle():
    by={}
    for s,iv in [('EURUSD',.1),('USDJPY',.08),('EURJPY',.11)]:
        k=('2026-11-24','2026-12-24',s)
        by[k]=dict(date=k[0],expiry=k[1],pair=s,iv=iv,n=3,timing='a2_containing_hour')
    assert implied.pick('EURUSD','USDJPY',21,implied.index_marks(by,'2026-12-01'),'2026-12-01')[0] is None
    for v in by.values():v['timing']='completed_hour'
    r,_=implied.pick('EURUSD','USDJPY',21,implied.index_marks(by,'2026-12-01'),'2026-12-01')
    assert r['rho']==pytest.approx((.11**2-.1**2-.08**2)/(2*.1*.08))
    k=('2026-11-24','2026-12-24','EURJPY')
    by['2026-11-24','2026-12-23','EURJPY']=dict(by.pop(k),expiry='2026-12-23')
    assert implied.pick('EURUSD','USDJPY',21,implied.index_marks(by,'2026-12-01'),'2026-12-01')[0] is None
