"""Synthetic tests of reason codes, daily return sampling and replacement rankings."""
import json
import numpy as np
import pandas as pd
import pytest
from hybrid import mechanical as m


@pytest.mark.parametrize("a,b,expected",[
    ("AUDCNH","AUDUSD",["FX_SHARED_SIDE"]),
    ("EURJPY","USDJPY",["FX_SHARED_SIDE"]),
    ("USDJPY","USDKRW",["FX_SHARED_SIDE"]),
    ("USDCNH","EURUSD",[]),
    ("USDCNH","USDCNY",["FX_SHARED_SIDE","CNY_CNH_EQUIVALENT"]),
    ("USDCNH","CNYUSD",["CNY_CNH_EQUIVALENT"]),
    ("AUDCNH","EURCNY",[]),
    ("XAUUSD","EURUSD",[]),
    ("GLD","XAUUSD",["ETF_FUTURE_UNDERLYING"]),
    ("USO","WTI",["ETF_FUTURE_UNDERLYING"]),
    ("EWZ","BOVESPA",[]),
    ("TLT","US30Y",[]),
    ("DXY","EURUSD",["DXY_MAJORITY_COMPONENT"]),
    ("DXY","USDEUR",["DXY_MAJORITY_COMPONENT"]),
    ("DXY","EURJPY",[]),
    ("DXY","USDJPY",[]),
])
def test_economic_rules_are_symmetric(a,b,expected):
    assert m.reasons(a,b)==m.reasons(b,a)==expected


def test_curve_tenors_thresholds_and_multiple_reasons():
    grid=m._curve_grid(["US2Y","US5Y","US10Y","US30Y","US2Y10Y","DE2Y","DE10Y"])
    assert m.reasons("US2Y","US10Y",.91,grid)==["SAME_CURVE_2_STEPS","ABS_DAILY_CORR_GT_080"]
    assert m.reasons("US2Y","US10Y",.90,grid)==["ABS_DAILY_CORR_GT_080"]
    assert m.reasons("US5Y","US30Y",-.95,grid)==["ABS_DAILY_CORR_GT_080"]
    assert m.reasons("US2Y","US30Y",.99,grid)==["ABS_DAILY_CORR_GT_080"]
    assert m.reasons("US2Y","DE10Y",.95,grid)==["ABS_DAILY_CORR_GT_080"]
    assert m.reasons("US2Y","US2Y10Y",.95,grid)==["ABS_DAILY_CORR_GT_080"]
    for rho in (-.8,.8,None,np.nan):assert m.reasons("WTI","SPX",rho,grid)==[]
    assert m.reasons("USO","WTI",-.81)==["ETF_FUTURE_UNDERLYING","ABS_DAILY_CORR_GT_080"]


def series(levels,days):
    return pd.Series(levels,index=pd.to_datetime(["2025-01-"+d for d in days]))


def test_daily_correlation_uses_native_consecutive_intervals_with_identical_endpoints():
    a=series([100,102,108,105,109,101],["02","03","06","07","08","09"])
    # X is closed on the sixth. Its 03→07 change must not align to A's 06→07 move.
    x=series([4.0,4.02,4.08,4.12,4.03],["02","03","07","08","09"])
    r,n=m.correlation_report({"A":a,"X":x},{"A":{},"X":{"asset_class":"rates"}})
    ar=np.array([102/100-1,109/105-1,101/109-1])
    xr=np.array([2,4,-9])
    assert n["A__X"]==3
    assert r["A__X"]==pytest.approx(np.corrcoef(ar,xr)[0,1])
    assert m.interval_returns(x,{"asset_class":"rates"}).iloc[0]==pytest.approx(2.0)
    cutoff=int(np.datetime64("2025-01-08","D").astype(int))
    assert len(m.interval_returns(a,{"coverage_breaks":[cutoff]}))==len(a)-2


def test_metadata_and_cache_only_build(tmp_path):
    prices=tmp_path/"series"
    prices.mkdir()
    for sym,levels in {"SPX":[100,102,101,104],"NDX":[200,204,202,208],"VIX":[15,15,15,15]}.items():
        pd.DataFrame({"date":["2025-01-02","2025-01-03","2025-01-06","2025-01-07"],"close":levels}).to_csv(prices/(sym+".csv"),index=False)
    meta=[dict(symbol=s,asset_class="equities",unit="%") for s in ["SPX","NDX","VIX","GLD","XAUUSD"]]
    excluded,r,n=m.measure(tmp_path,meta,"2025-01-07")
    assert excluded=={"GLD__XAUUSD":["ETF_FUTURE_UNDERLYING"],"NDX__SPX":["ABS_DAILY_CORR_GT_080"]}
    assert n["NDX__SPX"]==3 and r["NDX__SPX"]==pytest.approx(1)
    assert "NDX__VIX" not in r


def test_rankings_refill_from_the_entire_universe(tmp_path):
    (tmp_path/"pairs").mkdir()
    symbols=["USDCNH"]+[f"P{i:02d}" for i in range(36)]
    for i,sym in enumerate(symbols[1:]):
        rn=100-i
        row=dict(anchor="USDCNH",anchor_direction="up",partner=sym,partner_direction="up",
                 joint_full_pct=rn,independent_full_pct=25,hits_full=rn,n_full=100)
        win=dict(n=1000,age_days=0,end="2025-01-07",stale=False,rarity_pct=100-i/100,
                 move_a=.1,move_b=-.1,z_a=.5,z_b=-.5)
        a,b=sorted(("USDCNH",sym))
        p=dict(a=a,b=b,status="available",candidates=[row],windows={"1":win})
        (tmp_path/"pairs"/(m.key(a,b)+".json")).write_text(json.dumps(p))
    mdata=[dict(symbol=s,unit="%",asset_class="fx") for s in symbols]
    labels={m.key("USDCNH",s):["ABS_DAILY_CORR_GT_080"] for s in symbols[1:5]}
    out=m.rerank_monitor(tmp_path,mdata,labels)
    assert len(out["best_partners"])==15 and len(out["unusual_now"])==30
    assert out["best_partners"][0]["partner"]=="P04" and out["best_partners"][-1]["partner"]=="P18"
    assert out["best_partners_related"][0]["partner"]=="P00"
    assert out["unusual_now"][0]["a"]=="P04" and out["unusual_now_related"][0]["a"]=="P00"
    assert all(m.key(r["a"],r["b"]) not in labels for r in out["unusual_now"])


def test_future_lookup_uses_declared_reference_instrument():
    metadata={"CL_FRONT":{"instrument_type":"future","underlying_symbol":"WTI"},
              "OIL_PRODUCERS":{"instrument_type":"equity","underlying_symbol":"WTI"},"WTI":{}}
    mapping=m._underlyings(metadata)
    assert m.reasons("CL_FRONT","WTI",underlyings=mapping)==["ETF_FUTURE_UNDERLYING"]
    assert m.reasons("OIL_PRODUCERS","WTI",underlyings=mapping)==[]
