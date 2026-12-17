"""No market downloads. Synthetic inputs exercise clocks, conversions and the release boundary."""
from datetime import datetime, date, timezone
import csv
import json
from pathlib import Path

import pandas as pd
import pytest

from flows import audit, build, engine, sources

UTC = timezone.utc
NOW = datetime(2026,12,15,2,0,tzinfo=UTC)


def test_clocks():
    # Japan's Emperor's birthday, UK Christmas + substitute Boxing Day.
    j = engine.deadline('XJPX',0,date(2026,2,20),datetime(2026,2,23,23,tzinfo=UTC))
    assert j['due']=='2026-02-20' and j['stale_days']==0
    u = engine.deadline('XLON',0,date(2026,12,24),datetime(2026,12,28,23,tzinfo=UTC))
    assert u['due']=='2026-12-24' and u['stale_days']==0
    delayed = engine.deadline('XLON',2,date(2026,12,9),NOW)
    assert delayed['due']=='2026-12-10' and delayed['stale_days']==1
    assert engine.deadline('XLON',1,date(2026,12,14),NOW)['next_due_utc'].startswith('2026-12-16')


def test_launch_split_merger_switch_close_and_reanchor():
    d = pd.bdate_range('2026-09-01',periods=7)
    q = pd.DataFrame(dict(shares=[3,4,20,25,40,41,0],nav=[5,5,1,1,1,1,1],
                          assets=[15,20,20,25,40,41,0]),index=d)
    f = dict(origin='Europe',bucket='us')
    s,reason,_=engine.strip(q,f,None,{d[3]:'merger',d[4]:'switch'})
    assert s.isna().tolist()==[True,False,True,True,True,False,True]
    assert reason.iloc[2]=='possible_split' and engine.etf_flow(4,20,1,5)==0
    assert s.iloc[1]==5e-9 and s.iloc[5]==1e-9
    assert engine.strip(q.drop(index=d[4]),f,None)[1].at[d[5]]=='reanchor'


def test_return_stripping_and_inverted_usd_quote():
    assert engine.mutual_flow(20,30,2,3)==0
    times=pd.date_range('2026-10-13',periods=3)
    f=dict(origin='Japan',bucket='us')
    q=pd.DataFrame(dict(nav=[3,4,4],tr=[3,4,4],assets=[3,5,6]),index=times)
    v,reason,_=engine.strip(q,f,pd.Series([2.,2.],index=times[:2]))
    assert v.iloc[1]==.5e-9 and reason.iloc[2]=='missing_fx'
    assert engine.strip(q,f,pd.Series(.5,index=times))[0].iloc[1]==2e-9


def test_ny_hour_no_fixed_utc_cutoff():
    def data(day):
        return json.dumps(dict(status=0,data=[dict(openTime=int(pd.Timestamp(day).timestamp()*1000),
                                                    close='2',low='1',high='3')]))
    assert sources.gmo_bar(data('2026-07-06T20:00Z'),'1h',NOW)
    assert not sources.gmo_bar(data('2026-12-11T20:00Z'),'1h',NOW)
    assert sources.gmo_bar(data('2026-12-11T21:00Z'),'1h',NOW)
    assert not sources.gmo_bar(data('2026-12-15T21:00Z'),'1h',NOW)


def test_vault_schema_and_source(tmp_path):
    path=tmp_path/'bars'
    path.mkdir()
    lines=['asset,rows,first,last,source']
    for sym in ['DXY','USDJPY','EURUSD']:
        source='Yahoo chart | DX-Y.NYB exchange daily OHLC' if sym=='DXY' else 'Dukascopy BID hourly -> 17:00 America/New_York'
        (path/(sym+'.csv')).write_text('date,open,high,low,close\n2016-07-11,2,3,1,2\n2026-12-14,2,3,1,2\n')
        lines.append(f'{sym},2,2016-07-11,2026-12-14,{source}')
    coverage=tmp_path/'coverage.csv'
    coverage.write_text('\n'.join(lines))
    assert all(len(x)==2 for x in build.markets(tmp_path,NOW).values())
    coverage.write_text(coverage.read_text().replace('Dukascopy BID hourly -> 17:00','H.10 noon'))
    with pytest.raises(ValueError):
        build.markets(tmp_path,NOW)


def test_rank_zero_spread_and_missing_friday():
    idx=pd.to_datetime(['2026-12-03','2026-12-10','2026-12-11'])
    close=pd.Series([1,2,2],index=idx)
    prices=build.weekly_close(close,True)
    assert list(prices)==[2]
    assert build.distribution(close).pct.iloc[-1]==pytest.approx(100*2.5/3)
    assert build.distribution(close*0).z.isna().all()


def test_no_unexpected_register_columns():
    rows=sources.register()
    assert len(rows)>=90 and len({r['id'] for r in rows})==len(rows)
    assert set(rows[0])==set('id origin name issuer code currency hedge bucket url'.split())
    with open(sources.ROOT/'weights.csv') as file:
        weights=list(csv.DictReader(file))
        assert all(w['first_use']>w['as_of'] and 0<float(w['us_weight'])<1 for w in weights)
    assert {p.suffix for p in sources.ROOT.iterdir() if p.is_file()} <= {'.py','.md','.csv'}
    assert {p.name for p in sources.ROOT.glob('*.csv')} <= {'funds.csv','weights.csv','prior_research.csv','mufg.csv','mufg_closed.csv','prospective.csv'}


def test_daily_weekly_accounting_and_injection(monkeypatch,tmp_path):
    idx=pd.bdate_range('2024-11-01','2026-12-14')
    frames={}
    funds=[]
    for k,(origin,hedge,bucket) in enumerate([('Japan','no','us'),('Europe','no','us'),('Japan','yes','us'),('Japan','no','global')]):
        key='313161' if bucket=='global' else str(k)
        funds.append(dict(id=key,origin=origin,bucket=bucket,hedge=hedge,currency='JPY' if origin=='Japan' else 'USD'))
        qty=pd.Series(range(10,10+len(idx)),index=idx,dtype=float)
        frames[key]=pd.DataFrame(dict(nav=2,shares=qty,assets=2*qty))
    monkeypatch.setattr(build,'START',idx[0])
    quotes={k:pd.Series(2.,index=idx) for k in ('USDJPY','EURUSD','DXY')}
    doc=build.document(funds,frames,quotes,NOW)
    audit.validate(doc)
    assert doc['weekly'][-1]['series']['total']['value']==pytest.approx(15e-9,abs=1e-11)
    assert doc['daily'][-1]['series']['hedged']['value']==1e-9
    for key in ('shares','NAV','aum_usd','classes','raw'):
        doc['weekly'][0]['series']['total'][key]=1
        with pytest.raises(ValueError):
            audit.validate(doc)
        del doc['weekly'][0]['series']['total'][key]
    for field in ("nav","shares","aum_usd"):
        doc["coverage"][field]=0
        with pytest.raises(ValueError):
            audit.validate(doc)
        del doc["coverage"][field]
    doc['scope']='arbitrary upstream data'
    with pytest.raises(ValueError):
        audit.validate(doc)
