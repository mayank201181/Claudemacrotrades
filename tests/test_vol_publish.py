"""A partial source failure must not turn stale rankings into a fresh morning brief."""
import json
from pathlib import Path
from vol.engine import dump
from vol.publish import brief_and_coverage, cboe_rows
from vol.daily import rebuild_hybrid_if_needed


def test_entry_day_of_cboe_mark_is_conservative():
    days={('SPX',21):{'2026-11-27':.15}}
    cells=cboe_rows(days,[{'symbol':'SPX','session_tenor':21,'index':'VIX'}])
    assert cells[0]['iv']==15
    assert cells[0]['available_date']=='2026-11-28'


def test_dated_cache_reused_without_network(tmp_path,monkeypatch):
    def forbidden(*args,**kwargs):
        raise AssertionError('unexpected Hybrid refresh')
    monkeypatch.setattr('hybrid.collect.collect',forbidden)
    monkeypatch.setattr('vol.sources.fx_universe', lambda: {'EURUSD'})
    dump(tmp_path/'ny17/manifest.json', dict(as_of='2026-12-01', fx_history='ny17-v1', symbols=['EURUSD']))
    (tmp_path/'ny17/EURUSD.csv').touch()
    assert rebuild_hybrid_if_needed(tmp_path,'2026-12-01',1)=='restored'


def test_stale_derived_stats_excluded_from_morning_ranks(tmp_path):
    d={'current':{'terminal_abs':1.,'range':1.1,'iv':6.1,'ratio':.7,'iv_rv':1.1,
                  'end':'2026-11-27','iv_date':'2026-11-27'},
       'percentiles':{f:{'full':{'p':95.,'n':100}} for f in ('iv','iv_rv')},
       'provisional':None,'swap':{'n':10}}
    symbols=['EURUSD','AUDUSD']
    top=[{'symbol':s,'date':'2026-11-27','unit':'%','status':'carried' if i else 'ok','stale':bool(i)}
         for i,s in enumerate(symbols)]
    for s in symbols:
        info = {'provider': 'DTCC CFTC FX cumulative', 'history_end': '2026-11-27'} if s == 'EURUSD' else {'provider': None}
        dump(tmp_path/'assets'/(s+'.json'),{'tenors':{'21':{**d,'iv_info':info}}})
    universe,coverage,brief=brief_and_coverage(tmp_path,[{'symbol':s} for s in symbols],
            {'assets':top,'evolving':[]},'2026-12-01')
    assert universe[0]['dtcc_last_print'] == {'21':'2026-11-27'}
    assert 'dtcc_last_print' not in universe[1]
    assert coverage['with_outcome']==2
    assert all(r['symbol']=='EURUSD' for r in brief['iv_high'])


def test_last_traded_iv_date_does_not_collide_with_volatility_value():
    from vol.audit import DTCC, record
    state={'last_iv_date':'2026-12-01','first_iv_date':'2024-12-02','last_report':'2026-12-01',
           'long_forward_prints':20,'long_prints':30,'empty_reports':3,'errors':0}
    record(state,DTCC)
