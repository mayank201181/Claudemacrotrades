"""G5-11/12. Verify eligibility and families independently of presentation order."""
from copy import deepcopy
from datetime import date, timedelta
import itertools
import json
import math

import numpy as np
import pytest

from hybrid import audit_dependence, corr_shift, evolving, mechanical
from hybrid.audit_output import ANCHOR_LIMIT
from research.c07.g5.hybrid_spot import block_stress, SEED
from scripts.bundle import bundle
from scripts.deskpack import deskpack


@pytest.fixture
def family(monkeypatch):
    rng = np.random.default_rng(SEED)
    last = date.fromisoformat(str(SEED))
    symbols = ['US5Y', 'US5Y30Y'] + [f'X{i}' for i in range(10)]
    end = evolving._day(last)
    days = np.arange(end-300, end+1)
    moves = {s: rng.normal(size=len(days)-1) for s in symbols + ['USDTRY','STALE']}
    moves['X1'][-20:] = -moves['X0'][-20:] + .1 * moves['X1'][-20:]
    books = {s:(days, np.r_[0., np.cumsum(x)], True, None, None, np.zeros(len(days))) for s,x in moves.items()}
    meta = {s:dict(symbol=s, stale=s=='STALE', status='ok') for s in books}
    monkeypatch.setattr(evolving,'CTX',dict(as_of=str(last), endday=end, assets=books, meta=meta))
    doc = corr_shift.build({'X0__X1':['linked']})
    return json.loads(json.dumps(doc, allow_nan=False)), moves, symbols


def test_full_family_precedes_cut_and_related_filter(family):
    doc, moves, syms = family
    assert len(doc['all']) == 50 < doc['pairs'] == 66
    assert doc['adjustment']['shared'] == 1
    tests = {}
    for a, b in itertools.combinations(sorted(syms), 2):
        def z(s):
            return math.atanh(np.corrcoef(moves[a][s],moves[b][s])[0,1])
        tests[a,b] = math.erfc(abs(z(slice(-20,None))-z(slice(-270,-20)))/math.sqrt(2/17+2/247))
    order = sorted(tests, key=tests.get)
    assert doc['significant'] == sum(p < .05 for k,p in tests.items() if k != ('X0','X1'))
    for tag in ('unrelated','all'):
        for r in doc[tag]:
            key = r['a'],r['b']
            bh = min(tests[k]*len(order)/(i+1) for i,k in enumerate(order) if i >= order.index(key))
            assert r['bh'] == pytest.approx(bh,abs=1.e-9)
            assert r['by'] == pytest.approx(min(1,bh*sum(1/i for i in range(1,67))),abs=1.e-9)
            assert r['p'] == round(tests[key],6)
            assert r['lag250']['n'] == 249 and r['lag20']['n'] == 19
            assert doc['calendar'][r['intervals'][-1]][1] == doc['as_of']
            if tag=='unrelated': assert not r['related']
    assert len(json.dumps(doc).encode()) < ANCHOR_LIMIT
    audit_dependence.corr_shift_doc(doc,set(syms))


def test_derived_only_guard(family):
    doc, _, syms = family
    for field,value in [('by',-1),('intervals',list(range(270))[::-1]),
                        ('lag20',dict(same=0, a_leads=1,b_leads=-1,n=20)),('raw',[0])]:
        bad=deepcopy(doc)
        bad['all'][0][field]=value
        with pytest.raises(ValueError):audit_dependence.corr_shift_doc(bad,set(syms))


def test_lag_does_not_bridge_a_holiday():
    x = np.random.default_rng(SEED).normal(size=20)
    days = np.r_[0:11,12:21]
    y = np.roll(x,1)
    y[11] = 100
    lag = corr_shift._lag(days,days+1,np.column_stack([x,y]))
    assert lag['n']==18 and lag['a_leads']==1 and abs(lag['b_leads'])<1
    assert corr_shift._lag(days[:7],days[:7]+1,np.column_stack([x,y])[:7])['a_leads'] is None


def test_both_tapes_skip_the_same_open_day():
    # A shared weekend is continuous, unlike a missing weekday on both sides.
    from scripts.freshness import _sessions
    end = date.fromisoformat(str(SEED))
    sessions = sorted(d for d in _sessions('XNYS',end.year) if d<=end)[-22:]
    del sessions[10]
    days = np.array([evolving._day(d) for d in sessions])
    x = np.random.default_rng(SEED).normal(size=(20,2))
    x[9] = (1e5,-1e5)
    lag = corr_shift._lag(days[:-1],days[1:],x,('XNYS','XNYS'))
    assert lag['gaps']==[9] and lag['n']==17
    targets = np.array([j for j in range(1,20) if j not in (9,10)])
    assert lag['b_leads']==round(np.corrcoef(x[targets,0],x[targets-1,1])[0,1],4)
    assert lag['a_leads']==round(np.corrcoef(x[targets-1,0],x[targets,1])[0,1],4)


def test_synchronous_blocks():
    x = np.random.default_rng(SEED).normal(size=(312,7))
    for size in (5,10):
        counts = block_stress(x,size,draws=50)
        assert counts.shape==(50,3) and np.all(np.diff(counts,axis=1)<=0)
        assert np.array_equal(counts,block_stress(x,size,draws=50))


def test_only_declared_legs_count():
    syms={'US2Y','US2Y30Y','US5Y30Y','US5Y','US2Y99Y'}
    shared=mechanical.shared_components(syms)
    assert shared=={'US2Y__US2Y30Y':['US2Y'], 'US2Y30Y__US5Y30Y':['US30Y'], 'US5Y__US5Y30Y':['US5Y']}
    assert mechanical.reasons('US2Y','US2Y30Y')==[]
    relation=dict(shared=shared,reasons=mechanical.REASONS,pairs={})
    audit_dependence.related(relation,syms)
    shared['US2Y__US2Y99Y']=['US2Y']
    with pytest.raises(ValueError):audit_dependence.related(relation,syms)


def test_mismatched_holiday_removes_cross_gap_and_its_lag_target(family, monkeypatch):
    old, _, _ = family
    a,b=old['all'][0]['a'],old['all'][0]['b']
    assets={s:evolving.CTX['assets'][s] for s in (a,b)}
    ds,px,rate,x,y,g=assets[a]
    assets[a]=(np.delete(ds,-3),np.delete(px,-3),rate,x,y,np.delete(g,-3))
    monkeypatch.setitem(evolving.CTX,'assets',assets)
    doc=corr_shift.build({})
    row,=doc['all']
    assert row['lag20']['n']==18 and row['lag250']['n']==249
    dates=[doc['calendar'][j] for j in row['intervals']]
    gone=evolving.scanner._iso(int(ds[-3]))
    assert all(gone not in d for d in dates)
    assert dates[-2][1] < dates[-1][0] and dates[-1][1] == row['end']


def test_digest_keeps_one_snapshot_and_rejects_bad_samples(family, monkeypatch):
    from types import SimpleNamespace
    doc, _, _ = family
    today = date.fromisoformat(doc["as_of"])
    for module in (bundle, deskpack):
        monkeypatch.setattr(module, "get", lambda path: doc)
    def both(today=today):
        lines = []
        deskpack.freshness("hybrid-data/evolving/corr_shift.json", "Correlation shifts", today, [], lines, "")
        return lines[-1], bundle.hybrid(today)[-1]
    pack, direct = both(today+timedelta(days=8))
    for line in (pack, direct):
        assert "BH" in line and "BY" in line and doc["as_of"] in line and "STALE" in line
    fake = SimpleNamespace(main=lambda: print(f"2 VOL\n3 HYBRID AND CORRELATIONS\n- keep me\n- {pack}\n4 TECHNICALS"))
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: fake)
    embedded = "\n".join(bundle.deskpack())
    assert "- keep me" in embedded and "BH " not in embedded and "4 TECHNICALS" in embedded
    assert "unavailable" in bundle.hybrid(today)[-1]  # old embedded reader
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: deskpack)
    sample = doc["adjustment"]
    for changes in (dict(last_end=None), dict(first_end="undated"), dict(bh=-1),
                    dict(first_end=str(today-timedelta(days=1)), last_end=str(today+timedelta(days=1)))):
        doc["adjustment"] = dict(sample, **changes)
        assert all("unavailable" in line and "BH " not in line for line in both())
    doc.update(adjustment=sample, as_of=str(today+timedelta(days=1)))
    assert all("unavailable" in line for line in both())
