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


def test_daily_reports_follow_legacy_sweep_retry_only_missing_and_preserve_withdrawals(tmp_path, monkeypatch):
    from datetime import date
    cache = tmp_path / 'dtcc'
    tape.save_json(cache / 'state.json', dict(week=[2026, 49], attempt_as_of='2026-12-02',
                   complete=True, covered_days=['2026-12-01', '2026-12-02']))
    def prior(day):
        return tape.atm_mark((day, '2027-01-05', 'EURUSD'), [{'iv': .1, 'fwd_flag': 'spot'}] * 3)

    old = [prior(day) for day in ('2026-12-02','2026-12-03','2026-12-04')]
    tape.save_marks(cache / 'marks.csv', {(r['date'],r['expiry'],r['pair']): r for r in old})
    monkeypatch.setattr(tape, 'configure_pairs', lambda: {'EURUSD':'EURUSD=X'})
    monkeypatch.setattr(tape, 'get_bars', lambda item,start,end: ('EURUSD',{t: 1.0 for t in range(start,end,3600)}))
    calls = []
    failed = {date(2026,12,4)}

    def report(day, dest):
        calls.append(day.isoformat())
        if day in failed:
            raise TimeoutError
        return dest / day.isoformat(), 'DTCC public S3'
    monkeypatch.setattr(tape, 'fetch_report', report)
    monkeypatch.setattr(tape.tape, 'process_zip', lambda *args: ([],{},12))

    first = tape.refresh(tmp_path, '2026-12-04')
    assert set(calls) == {'2026-12-03','2026-12-04'}
    assert not first['complete'] and first['pending_days'] == ['2026-12-04']
    assert first['verified_days'] == ['2026-12-01','2026-12-02','2026-12-03']
    assert {r[0] for r in tape.read_marks(cache/'marks.csv')} == {'2026-12-02','2026-12-04'}

    # A seed or rehydrated public row on a day with a verified withdrawal cannot
    # reappear when a different report failed in the latest run.
    monkeypatch.setattr(implied, 'PACKAGE', tmp_path)
    tape.save_marks(tmp_path/'dtcc_seed.csv', {(r['date'],r['expiry'],r['pair']):r for r in old})
    class ReachedIndex(Exception):
        pass
    def check_records(records, as_of):
        assert {k[0] for k in records} == {'2026-12-02','2026-12-04'}
        raise ReachedIndex
    monkeypatch.setattr(implied, 'index_marks', check_records)
    with pytest.raises(ReachedIndex):
        implied.build('2026-12-04',tmp_path/'stage',tmp_path)

    failed.clear()
    calls.clear()
    retry = tape.refresh(tmp_path, '2026-12-04')
    assert calls == ['2026-12-04'] and retry['complete']
    assert retry['report_sources'] == {'2026-12-04':'DTCC public S3'}
    assert retry['verified_days'] == ['2026-12-01','2026-12-02','2026-12-03','2026-12-04']
    assert {r[0] for r in tape.read_marks(cache/'marks.csv')} == {'2026-12-02'}
    calls.clear()
    assert tape.refresh(tmp_path,'2026-12-04') == retry and not calls
    monday = tape.refresh(tmp_path,'2026-12-07')
    assert monday['complete'] and len(calls) == 11 and min(calls) == '2026-11-23'
    assert max(calls) == '2026-12-07' and '2026-12-04' in calls


def test_missing_spot_input_never_withdraws_and_retries(tmp_path,monkeypatch):
    cache = tmp_path/'dtcc'
    old = tape.atm_mark(('2026-12-04','2027-01-05','EURUSD'), [{'iv':.1,'fwd_flag':'spot'}]*3)
    tape.save_marks(cache/'marks.csv',{('2026-12-04','2027-01-05','EURUSD'):old})
    monkeypatch.setattr(tape,'configure_pairs',lambda: {'EURUSD':'EURUSD=X'})
    monkeypatch.setattr(tape,'fetch_report',lambda day,dest:(dest/day.isoformat(),'DTCC PPD'))
    monkeypatch.setattr(tape.tape,'process_zip',lambda *args:([],{},0))
    def unavailable(*args):
        raise TimeoutError
    monkeypatch.setattr(tape,'get_bars',unavailable)
    partial=tape.refresh(tmp_path,'2026-12-04',days=1)
    assert not partial['complete'] and partial['pending_days']==['2026-12-04']
    assert len(tape.read_marks(cache/'marks.csv'))==1
    monkeypatch.setattr(tape,'get_bars',lambda item,start,end:('EURUSD',{t: 1.0 for t in range(start,end,3600)}))
    assert tape.refresh(tmp_path,'2026-12-04')['complete']
    assert tape.read_marks(cache/'marks.csv')=={}


def test_dtcc_public_mirror_requires_exact_report_identity(tmp_path,monkeypatch):
    import io
    from datetime import date
    from zipfile import ZipFile
    day = date(2026,12,4)
    name = 'CFTC_CUMULATIVE_FOREX_2026_12_04'
    def contents(inner):
        raw = io.BytesIO()
        with ZipFile(raw,'w') as archive:
            archive.writestr(inner+'.csv','header\n')
        return raw.getvalue()
    calls=[]
    def get(url, **kwargs):
        calls.append(url)
        if url.startswith(tape.BASE):
            raise TimeoutError
        return contents(name)
    monkeypatch.setattr(tape,'get_bytes',get)
    path, provider=tape.fetch_report(day,tmp_path)
    assert calls==[tape.BASE+name+'.zip',tape.S3_BASE+name+'.zip'] and provider=='DTCC public S3'
    assert path.name==name+'.zip'
    path.unlink()
    monkeypatch.setattr(tape,'get_bytes',lambda *a,**k:contents('CFTC_CUMULATIVE_FOREX_2026_12_03'))
    with pytest.raises(ValueError):
        tape.fetch_report(day,tmp_path)
    assert not path.exists()


def test_spot_gaps_preserve_restated_marks_and_allow_independently_qualified_groups(tmp_path,monkeypatch):
    from datetime import timedelta
    day = '2026-12-04'
    stamp = datetime(2026,12,4,22,tzinfo=timezone.utc)
    cache=tmp_path/'dtcc'
    input_time={s:int(stamp.timestamp()) for s in ('EURUSD','USDJPY','USDMYR')}
    def trades(pair,n,expiry='2027-01-04'):
        return [dict(iv=.1, fwd_flag='spot', date_utc=day, delta=.5, pair=pair, expiry=expiry,
                     dissemination_id=(pair,i)) for i in range(n)]
    old={}
    for expiry in ('2027-01-04','2027-02-04'):
        key=(day,expiry,'EURUSD')
        old[key]=tape.atm_mark(key,trades('EURUSD',5,expiry))
    tape.save_marks(cache/'marks.csv',old)
    monkeypatch.setattr(tape,'configure_pairs',lambda:{s:s for s in input_time})
    monkeypatch.setattr(tape,'fetch_report',lambda day,dest:(dest/day.isoformat(),'DTCC PPD'))
    def get_bars(item,start,end):
        s=item[0]
        return s,{input_time[s]:1.0,input_time[s]-3600:1.0}
    monkeypatch.setattr(tape,'get_bars',get_bars)
    def parse(path,lookup):
        rows=[]
        for pair in input_time:
            # A morning trade lacks a completed quote.
            assert lookup(pair,stamp-timedelta(hours=6)) is None
            if lookup(pair,stamp) is not None:
                rows.extend(trades(pair,3))
        return rows,{},24
    monkeypatch.setattr(tape.tape,'process_zip',parse)
    # All three feeds have returned a current response, but EURUSD's matched
    # subset could omit other option and forward prints. Preserve previous values.
    first=tape.refresh(tmp_path,day,days=1)
    assert first['complete'] and set(first['withdrawal_gaps'][day])==set(input_time)
    marks=tape.read_marks(cache/'marks.csv')
    assert len(marks)==4 and marks[(day,'2027-01-04','EURUSD')]['n']=='5'
    assert (day,'2027-02-04','EURUSD') in marks and (day,'2027-01-04','USDJPY') in marks

    # One unrelated ticker has only old quotes. Valid new JPY pricing survives,
    # the report retries and nothing previously verified is erased.
    input_time['USDMYR'] -= 4*86400
    jpy=(day,'2027-01-04','USDJPY')
    del marks[jpy]
    tape.save_marks(cache/'marks.csv',marks)
    partial=tape.refresh(tmp_path,day,force=True,days=1)
    assert not partial['complete'] and partial['pending_days']==[day]
    assert jpy in tape.read_marks(cache/'marks.csv')
    # A lonely Friday print for each ticker and unpriceable morning trades
    # are also incomplete. A failed reread never widens prior seed exceptions.
    input_time['USDMYR'] += 4*86400
    monkeypatch.setattr(tape,'get_bars',lambda item,*a:(item[0],{input_time[item[0]]:1.0}))
    thin=tape.refresh(tmp_path,day,days=1)
    assert not thin['complete'] and thin['withdrawal_gaps']==first['withdrawal_gaps']
    # Even a fully read revision which now exposes a previously unseen gap
    # cannot resurrect an old seed object already verified as withdrawn.
    state=tape.json.loads((cache/'state.json').read_text())
    state['withdrawal_gaps'][day]=['EURUSD']
    tape.save_json(cache/'state.json',state)
    monkeypatch.setattr(tape,'get_bars',get_bars)
    reread=tape.refresh(tmp_path,day,days=1)
    assert reread['complete'] and reread['withdrawal_gaps'][day]==['EURUSD']
    for s in input_time:
        input_time[s]-=4*86400
    before=(cache/'marks.csv').read_bytes()
    stale=tape.refresh(tmp_path,day,force=True,days=1)
    assert not stale['complete'] and not stale['new_marks'] and (cache/'marks.csv').read_bytes()==before
