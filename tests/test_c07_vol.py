"""End-to-end deterministic synthetic checks for G5-10 and G5-13."""
import csv
import io
from datetime import date, datetime, timedelta, timezone
import json
from math import erf, sqrt
import zipfile

import numpy as np
import pandas as pd
import pytest

from scripts.bundle import bundle
from scripts.deskpack import deskpack
from vol import audit, daily, dtcc, engine, sources
from vol.print_mix import PrintMix, comparable

SEED = 20261217
DAY = timedelta(days=1)
KNOWN = date.fromisoformat(str(SEED))
CUT = KNOWN - DAY
BEFORE = CUT - 7*DAY
PAIR = 'EURUSD'
NOW = [[iv,30,0,1,.52] for iv in (9,10,11)] + [[40,31,0,0,-.48]]
THEN = [[iv,30,0,1,.54] for iv in (7,8,9)] + [[iv,31,0,0,-.46] for iv in (35,36,37,38,39)]


def put(root, day, tape, gaps=()):
    doc = dict(date=str(day), version=dtcc.VERSION, raw=100, atm=tape)
    if gaps is not None:
        doc['spot_gaps'] = gaps
    dtcc.gzip_json(root/'vol/dtcc/days'/f'{day}.json.gz', doc)


def load(root, cutoff=CUT, known=KNOWN):
    dtcc.aggregate(root, str(cutoff))
    with (root/'vol/iv/fx_dtcc.csv').open() as f:
        rows = list(csv.DictReader(f))
    mix = PrintMix(root/'vol', rows, str(cutoff), str(known), dtcc.configure())
    def cell(sym=PAIR, stale=False):
        book = engine._iv_book([r for r in rows if r['symbol']==sym], engine.day(cutoff))
        info = engine._iv_info(book, engine.day(cutoff), engine.day(known))
        mark, i = engine._current_iv(book, engine.day(cutoff), engine.day(known))
        current = dict(iv=engine.num(mark), iv_date=str(info['date']) if i>=0 else None)
        return mix.cell(sym, 21, info, current, stale)
    return mix, cell


def test_weighted_strata_differ_from_bucket_change(tmp_path):
    put(tmp_path, CUT, {PAIR:NOW})
    put(tmp_path, BEFORE, {PAIR:THEN})
    mix, cell = load(tmp_path)
    x = cell()
    assert (mix.report, mix.prior) == (str(CUT), str(BEFORE))
    assert (x['state'], x['matched'], x['move']) == ('observed', 4, 2)
    assert x['sample'] == dict(date=str(CUT), n=4, dte=30, forward_share=.75, mad=1.,
                               dates=[str(CUT)], expiry_min=str(CUT+30*DAY), expiry_max=str(CUT+31*DAY))
    assert x['reference']['date']==str(BEFORE) and x['reference']['n']==8
    assert cell(stale=True)['move'] is None
    mix.quotes[PAIR,21,str(CUT)]['iv'] = '100'
    assert cell()['move'] is None and cell()['sample'] is None


@pytest.mark.parametrize('edge', [.4,.45,.5,.55,.6])
def test_solved_deltas_at_the_same_band_boundary(edge):
    from math import exp
    from statistics import NormalDist
    def trade(vol):
        s = vol*sqrt(30/365)
        z = NormalDist().inv_cdf(edge)
        k = exp(.5*s*s-z*s)
        premium = edge - k*NormalDist().cdf(z-s)
        iv, delta = dtcc.tape._invert(1,k,30,premium,'CALL')
        return [iv*100,30,0,0,delta]
    n, change = comparable([trade(.11)]*3,[trade(.10)]*3)
    assert n == 3 and change == pytest.approx(1,abs=1e-4)
    assert comparable([[11,30,0,0,edge-.00001]]*3,[trade(.10)]*3) == (0,None)


@pytest.mark.parametrize('different', [[7,31,0,1,.52],[7,30,1,1,.52],[7,30,0,0,.52],
                                       [7,30,0,1,-.52],[7,30,0,1,.55]])
def test_strike_maturity_and_convention_are_binding(different):
    assert comparable(NOW[:3], [*THEN[:2], different]) == (2, None)
    assert comparable(NOW[:3], [v[:4] for v in THEN[:3]]) == (None, None)
    assert comparable(THEN, NOW) == (4, -2)


def test_exact_ndo_pool_dates_and_legacy_no_weekly_move(tmp_path):
    put(tmp_path, CUT-2*DAY, {'USDKRW':[[10,29,1,0],[12,32,1,1]]})
    put(tmp_path, CUT, {'USDKRW':[[14,30,1,1],[70,37,0,1]],
                        PAIR:[v[:4] for v in NOW]})
    put(tmp_path, BEFORE, {PAIR:THEN,'USDKRW':THEN})
    _, cell = load(tmp_path)
    x = cell('USDKRW')
    assert x['state']=='pooled' and x['move'] is None and x['sample']['mad']==2
    assert x['sample']['dates']==[str(CUT-2*DAY),str(CUT)] and x['sample']['n']==3
    assert x['sample']['expiry_min']==str(CUT+27*DAY) and x['sample']['expiry_max']==str(CUT+30*DAY)
    assert cell()['sample'] and cell()['matched'] is None


def test_availability_stale_thin_empty_partial_and_unpriced(tmp_path):
    put(tmp_path, BEFORE-DAY, {PAIR:THEN})
    put(tmp_path, CUT-DAY, {PAIR:NOW}, gaps=None)
    put(tmp_path, CUT, {'USDJPY':NOW[:2],'AUDUSD':NOW}, gaps=['AUDUSD/21','NZDUSD/21'])
    mix, cell = load(tmp_path, known=CUT)
    assert mix.report == str(CUT-DAY) and cell()['sample']['date']==str(CUT-DAY)
    assert cell('USDJPY')['state']=='unverified' and cell()['move'] is None
    mix, cell = load(tmp_path)
    assert (cell()['state'], cell()['n'], cell()['stale']) == ('none',0,False)
    assert cell('USDJPY')['state']=='thin' and cell('USDJPY')['n']==2
    for sym in ('AUDUSD','NZDUSD'):
        assert cell(sym)['state']=='unverified' and cell(sym)['n'] is None
    assert cell('EURPLN') == {'state':'unsupported'}
    dtcc.put_state(tmp_path/'vol/dtcc/state.json', dict(partial=[str(CUT)]))
    mix, cell = load(tmp_path)
    assert mix.report==str(CUT-DAY) and mix.due==str(CUT)
    mix, cell = load(tmp_path, CUT+10*DAY, CUT+11*DAY)
    assert mix.report is None and cell()['stale'] and cell()['state']=='unverified'


def test_parser_tracks_signed_delta_and_clock_gaps(monkeypatch):
    stamp=datetime.combine(CUT,datetime.min.time(),tzinfo=timezone.utc)
    dtcc.configure()
    s=stamp.timestamp()
    price=erf(.1*sqrt(30/365)/sqrt(8))
    row=dict.fromkeys(dtcc.tape.FIELDS,'')
    row.update(action='NEWT',event='TRAD',exec=stamp.isoformat(),product='FX Option Vanilla',style='EURO',
               expiry=str(CUT+30*DAY),ccy1='EUR',ccy2='CHF',n1='1',n2='1',strike_pair='EURCHF',
               strike='1',premium_ccy='CHF',premium=str(price))
    monkeypatch.setattr(dtcc.tape,'report_rows',lambda _:iter([
        dict(row,id=str(i),call_currency=a,put_currency=b) for i,(a,b) in enumerate([('EUR','CHF'),('CHF','EUR')])]))
    def parse(bars):
        return dtcc.extract_day(None,str(CUT),dtcc.spot_lookup(bars))
    for bars in ({'EURCHF':{s:1}}, {'EURUSD':{s:1}, 'USDCHF':{s:1}}):
        r=parse(bars)
        a,b=r['atm']['EURCHF']
        assert a[4]>0>b[4] and r['spot_gaps']==[]
    for bars in ({'EURCHF':{s+1:1}}, {'EURCHF':{s-7201:1}}, {'EURUSD':{s:1}, 'USDCHF':{s-3600:1}}):
        r=parse(bars)
        assert not r['atm'] and r['spot_gaps']==['EURCHF/21']


def test_wrong_report_member_fails_closed(tmp_path):
    src = tmp_path/dtcc.raw_name(str(CUT))
    with zipfile.ZipFile(src,'w') as z:
        z.writestr(dtcc.raw_name(str(BEFORE))[:-4]+'.csv','')
    dest=tmp_path/'report.json.gz'
    assert 'identity' in dtcc.reprocess((src,str(CUT),dest))[-1] and not dest.exists()


@pytest.mark.parametrize('fault', ['valid','premium_ccy','call_currency','bad_row','wrong_utc'])
def test_zero_activity_requires_a_verifiable_utc_file(tmp_path, fault):
    path, dest = tmp_path/dtcc.raw_name(str(CUT)), tmp_path/'day.json.gz'
    fields = [k for k in dtcc.tape.FIELDS if k != fault]
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow([dtcc.tape.FIELDS[k][0] for k in fields])
    row = dict(id='1',action='NEWT',event='TRAD',product='FX Option Vanilla',expiry=str(CUT+30*DAY),
               exec=str(CUT)+('T20:00:00-08:00' if fault=='wrong_utc' else 'T14:00:00Z'))
    w.writerow([row.get(k,'') for k in fields])
    if fault == 'bad_row':
        w.writerow(['2','NEWT'])
    with zipfile.ZipFile(path,'w') as z:
        z.writestr(path.stem+'.csv',f.getvalue())
    assert not dtcc.reprocess((path,str(CUT),dest))[-1]
    assert dtcc.read_json(dest)['spot_gaps'] == ([] if fault=='valid' else None)


def test_daily_publication_audit_and_digests(tmp_path, monkeypatch):
    root=tmp_path/'vol'
    put(tmp_path, CUT, {PAIR:NOW, 'USDCZK':NOW})
    put(tmp_path, BEFORE, {PAIR:THEN})
    dtcc.aggregate(tmp_path, str(CUT))
    days=pd.bdate_range(end=CUT,periods=64)
    close=np.exp(np.random.default_rng(SEED).normal(0,.006,len(days)).cumsum())
    symbols={PAIR,'USDCZK'}
    meta=[]
    monkeypatch.setattr(sources,'fx_universe',lambda:symbols)
    for sym in sorted(symbols):
        sources.write_bars(root,sym,{str(d.date()):(v,v*1.01,v*.99,v) for d,v in zip(days,close)})
        coverage=dict(rows=len(days),ny17_rows=len(days),h10_rows=0,ny17_pct=100,
                      source_counts={'ny17-yahoo':len(days)},first_date=str(days[0].date()),
                      last_date=str(CUT),latest_source='ny17-yahoo',h10_ranges=[])
        meta.append(dict(sources.spec(sym),status='ok',stale=False,source='ny17-yahoo',as_of=str(CUT),
                         fx_history='ny17-v1',fx_coverage=coverage,first_date=coverage['first_date'],last_date=str(CUT)))
    engine.dump(root/'catalog.json',meta)
    class Clock(datetime):
        @classmethod
        def now(cls,tz=None):
            return datetime.combine(KNOWN,datetime.min.time(),tzinfo=tz)
    monkeypatch.setattr(daily,'datetime',Clock)
    out=tmp_path/'out'
    daily.run(tmp_path,None,None,out,str(CUT),1,offline=True)
    assert (out/'maps.json').is_file() and (out/'maps5.json').is_file()
    audit.audit(out)  # Recheck the installed tree including both optional maps.
    data=json.loads((out/'vol.json').read_bytes())
    brief=json.loads((out/'brief.json').read_bytes())
    ready,missing=data['universe']
    assert ready['dtcc_samples']['21']['move']==2
    assert missing['dtcc_samples']['21']=={'state':'unsupported'}
    assert json.loads((out/'assets/USDCZK.json').read_bytes())['tenors']['21']['current']['iv'] is None
    assert brief['dtcc_compare']['matched']==1 and brief['dtcc_compare']['unsupported']==1
    for module in (deskpack,bundle):
        monkeypatch.setattr(module,'get',lambda _:brief)
    lines=[]
    deskpack.vol(CUT+9*DAY,lines,[])
    for block in (lines,bundle.vol(CUT+9*DAY)):
        line,=[s for s in block if s.startswith('DTCC FX')]
        assert 'STALE' in line and str(CUT) in line and str(BEFORE) in line
        assert '1 pair-tenors matched' in line and '1/2 pairs' in line and len(line)<250
    sample=ready['dtcc_samples']['21']
    sample['matched']=2
    with pytest.raises(ValueError): audit.catalog(data)
    sample['matched']=4
    sample['sample']['deltas']=[.51,.51,.52]
    with pytest.raises(ValueError): audit.catalog(data)


def test_optional_diagnostic_never_loses_vol_readings(monkeypatch):
    sample = dict(due_date=str(CUT), report_date=str(CUT), prior_date=str(BEFORE),
                  observed=1, prior_observed=1, checked=2, prior_checked=1, matched=1, unsupported=0, pairs=2)
    brief = dict(as_of=str(CUT), iv_high=[dict(date=str(CUT), n=60, reading="keep me")])
    for module in (bundle, deskpack):
        monkeypatch.setattr(module, "get", lambda path: brief)
    def both(today, now=None):
        lines = []
        deskpack.vol(today, lines, [], now)
        for block in (lines, bundle.vol(today, now)):
            assert any("keep me" in s for s in block)
            yield next(s for s in block if s.startswith("DTCC FX"))
    missing = {k:v for k,v in sample.items() if k != "prior_observed"}
    for bad in (missing, ["bad"], dict(sample, prior_date=str(CUT-DAY)), dict(sample, prior_date=""),
                dict(sample, due_date=str(BEFORE)), dict(sample, matched=2), dict(sample, observed=True)):
        brief["dtcc_compare"] = bad
        assert all("unavailable" in line and "matched" not in line for line in both(KNOWN))
    brief["dtcc_compare"] = sample
    assert all("unavailable" in line for line in both(CUT))  # UTC publication not possible yet
    midnight = datetime.combine(KNOWN, datetime.min.time(), tzinfo=timezone.utc).astimezone(bundle.SGT)
    assert all("unavailable" in line for line in both(KNOWN, midnight-timedelta(seconds=1)))
    assert all("matched 1W" in line for line in both(KNOWN, midnight))
    brief["as_of"] = str(KNOWN+DAY)
    assert all("unavailable" in line for line in both(KNOWN))
