from datetime import date

from vol import dtcc


def test_pool_uses_fresh_asian_ndo_and_only_prior_weekdays():
    h={
        '2026-11-24':{('USDKRW',21):[[10.,30,1,0]]},
        '2026-11-26':{('USDKRW',21):[[99.,35,0,0]]},
        '2026-11-27':{('USDKRW',21):[[12.,31,1,1]]},
        '2026-11-30':{('USDKRW',21):[[14.,29,1,0]],('EURUSD',21):[[8.,32,0,0]]},
        '2026-12-01':{('USDKRW',21):[[92.,30,1,0]]},
    }
    rows=list(dtcc.quote_rows('2026-11-30',h))
    assert len(rows)==1
    row=rows[0]
    assert (row['pool_sessions'],row['days_used'],row['n'],row['n_ndo'],row['n_forward'])==(5,3,3,3,1)
    assert row['iv']==12.
    assert row['source_start']=='2026-11-24'
    assert row['available_date']=='2026-12-01'


def test_liquid_and_mixed_vanillas_use_todays_trade_median():
    h={'2026-11-30':{('EURUSD',21):[[12.,30,0,1],[8.,30,0,0],[10.,28,0,0]],
                      ('USDINR',21):[[5.,26,0,0],[7.,30,1,0],[6.,30,1,1]]}}
    a,b=dtcc.quote_rows('2026-11-30',h)
    assert (a['iv'],a['n'],a['pool_sessions'])==(10.,3,1)
    assert (b['iv'],b['n_ndo'],b['pool_sessions'])==(6.,2,1)
    assert a['expiry_min']<a['expiry_max']


def test_tenor_buckets_are_disjoint_and_actual():
    assert len(dtcc.BY_DTE)==sum(hi-lo+1 for lo,hi in dtcc.BUCKETS.values())
    assert dtcc.BY_DTE[365]==252 and 285 not in dtcc.BY_DTE
    assert dtcc.BY_DTE[15]==10 and dtcc.BY_DTE[7]==5


def test_checked_empty_report_differs_from_failed_feed(tmp_path,monkeypatch):
    # Exercise the publication state without network I/O or worker subprocesses.
    class InlineWorkers:
        def __init__(self,*args,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def map(self,fn,rows):return map(fn,rows)
    labels=['2026-11-30','2026-12-01']
    monkeypatch.setattr(dtcc,'weekdays',lambda as_of:labels)
    monkeypatch.setattr(dtcc,'ProcessPoolExecutor',InlineWorkers)
    monkeypatch.setattr(dtcc,'refresh_bars',lambda *a:{})
    def fake_fetch(url,**kwargs):
        if '2026_11_30' in url:raise TimeoutError()
        return b'checked empty report'
    monkeypatch.setattr(dtcc,'get_bytes',fake_fetch)
    def parse(args):
        path,day,target=args
        dtcc.gzip_json(target,dict(date=day,version=dtcc.VERSION,raw=7,atm={}))
        return day,7,0,None
    monkeypatch.setattr(dtcc,'reprocess',parse)
    cv=dtcc.refresh(tmp_path,labels[-1],workers=1,force=True)
    assert cv['empty_reports']==1 and cv['source_days']==1 and cv['remaining_backfill']==1
    assert not cv['complete'] and cv['errors']==1
    assert not (tmp_path/'vol/dtcc/days/2026-11-30.json.gz').exists()


def test_cache_only_call_preserves_last_failed_weekly_refresh(tmp_path,monkeypatch):
    import json
    import time
    report='2026-12-01'
    root=tmp_path/'vol/dtcc'
    dtcc.gzip_json(root/'days'/f'{report}.json.gz',dict(version=dtcc.VERSION,date=report,raw=3,atm={}))
    root.mkdir(exist_ok=True)
    (root/'state.json').write_text(json.dumps(dict(as_of=report,week=[2026,48],attempt_as_of=report,
        attempt_time=int(time.time()),rows=0,errors={'bars USDMYR':'TimeoutError'})))
    monkeypatch.setattr(dtcc,'weekdays',lambda _: [report])
    def no_network(*a,**kw):raise AssertionError('cooldown must not fetch')
    monkeypatch.setattr(dtcc,'get_bytes',no_network)
    cv=dtcc.refresh(tmp_path,report)
    assert cv['source_days']==1 and cv['remaining_backfill']==0 and cv['empty_reports']==1
    assert cv['refreshed']==0 and cv['errors']==1 and cv['complete'] is False
    assert json.loads((root/'state.json').read_text())['errors']=={'bars USDMYR':'TimeoutError'}
