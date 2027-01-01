"""Hand arithmetic and independent paired medium-block resampling checks."""
import json
import math

import numpy as np
import pandas as pd
import pytest

from vol import engine


def frame():
    return pd.DataFrame({"close":[100,100.5,99,100.3,102,101],
                         "high":[180,102,100.7,101,103,103.5],
                         "low":[50,99,98,98.8,100.2,100]},
                        index=pd.bdate_range("2026-11-20",periods=6))


def test_terminal_range_ohcl_barrier_and_fixed_grid():
    row={"symbol":"EURUSD","asset_class":"fx","unit":"%"}
    f=frame();o=engine.outcomes(f,row,5);logret=abs(math.log(1.01))*100
    assert o["terminal_abs"][-1]==pytest.approx(logret)
    assert o["rv"][-1]==pytest.approx(logret*math.sqrt(math.pi/2)*math.sqrt(252/5))
    assert o["range"][-1]==pytest.approx(5.5)
    assert o["parkinson"][-1]==pytest.approx(100*math.log(103.5/98)*math.sqrt(252/5/(4*math.log(2))))
    r=[math.log(y/x)*100 for x,y in zip(f.close,f.close[1:])]
    assert o["classic_rv"][-1]==pytest.approx(math.sqrt(252*sum(z*z for z in r)/5))
    hits=engine.hit_values(o,1.,2.)[0]
    assert hits.tolist()==[0,1,1,1,0,1,0,1,0]
    assert engine.fix(10,row)==pytest.approx(1+5/16)
    assert engine.fix(21,{"symbol":"DXY","asset_class":"fx_index"})==2
    assert engine.fix(42,{"symbol":"US10Y","asset_class":"rates"})==32.5
    assert engine.fix(42,{"symbol":"XAUUSD","asset_class":"fx"})==6
    f.iloc[1,1]=np.nan
    missing=engine.outcomes(f,row,5)
    assert np.isnan(missing["range"][-1]) and np.isfinite(missing["rv"][-1])


def test_zero_yields_basis_points_and_cutoff():
    f=frame();f=(f-100)/10
    row=dict(symbol="JGB10Y",unit="bp",asset_class="rates")
    o=engine.outcomes(f,row,5)
    assert o["terminal_abs"][-1]==pytest.approx(10)
    assert o["range"][-1]==pytest.approx(55)
    assert o["parkinson"][-1]==pytest.approx(55*math.sqrt(252/5/(4*math.log(2))))
    dated=[dict(date="2026-11-19",available_date="2026-11-20",iv=9,provider="public"),
           dict(date="2026-11-20",available_date="2026-11-21",iv=12,provider="public"),
           dict(date="2026-11-27",available_date="2026-11-28",iv=14,provider="public")]
    book=engine._iv_book(dated,engine.day("2026-11-27"))
    actual,_=engine._match(book,[engine.day("2026-11-20")])
    assert actual[0]==9
    assert engine._match(book,[engine.day("2026-11-20")],publication_lag=1)[0][0]==12
    assert engine._current_iv(book,engine.day("2026-11-27"),engine.day("2026-11-28"))[0]==14
    swap=engine._swap(o,book,5)
    assert swap["n"]==1 and swap["mean_variance_pnl"]==pytest.approx(9**2-o["rv"][-1]**2)
    p=engine._percentiles(1,np.array([1,2,3,4]),np.array([0.,1.,2.,100.]),4)
    assert p["full"]["n"]==3 and p["full"]["p"]==50


def test_missing_values_and_block_bootstrap_matching_draw_paths():
    n,split,t=100,65,6;z=np.arange(n);a=(z%7).astype(float);b=(z%11<6).astype(float);a[::9]=np.nan;b[::7]=np.nan
    matrix=np.column_stack((a,b))
    out=engine.summaries(matrix,[1,0],[0,split],t,draws=199)
    expected=[];mask=(1<<64)-1
    state=20261202^(n<<32)^((n-split)<<12)^t
    def rand():
        nonlocal state
        state=(state+0x9e3779b97f4a7c15)&mask
        r=((state^(state>>30))*0xbf58476d1ce4e5b9)&mask
        r=((r^(r>>27))*0x94d049bb133111eb)&mask
        return r^(r>>31)
    def sample(i,j):
        width=j-i;out=[]
        while len(out)<width:
            s=rand()%width
            out.extend(i+(s+k)%width for k in range(min(t,width-len(out))))
        return out
    for _ in range(199):
        older,recent=sample(0,split),sample(split,n);joint=older+recent
        expected.append([np.nanmedian(a[recent])-np.nanmedian(a[joint]),np.nanmean(b[recent])-np.nanmean(b[joint])])
    assert np.allclose(out[1,:,4:6],np.quantile(expected,[.025,.975],axis=0).T)
    np.testing.assert_allclose(out,engine.summaries(matrix,[1,0],[0,split],t,draws=199),equal_nan=True)


def test_provisional_and_failed_cache_carry(tmp_path):
    f=frame();sym="EURUSD"
    (tmp_path/"ohlc").mkdir();(tmp_path/"intraday").mkdir()
    f.rename_axis("date").to_csv(tmp_path/"ohlc/EURUSD.csv")
    row={"symbol":sym,"asset_class":"fx","unit":"%","status":"ok","fixing":"NY","provider":"test"}
    out1,out2=tmp_path/"one",tmp_path/"two"
    engine.build(tmp_path,[row],[],"2026-11-27",out1,workers=1)
    asset=json.loads((out1/"assets/EURUSD.json").read_text())
    assert asset["tenors"]["5"]["provisional"] is None
    partial=dict(close=100,high=102,low=99,date="2026-11-30",observed_at="2026-11-30T13:00:00Z",source="test")
    (tmp_path/"intraday/EURUSD.json").write_text(json.dumps(partial))
    engine.build(tmp_path,[row],[],"2026-11-27",out1,workers=1,now_utc="2026-11-30T13:01:00Z")
    mark=json.loads((out1/"assets/EURUSD.json").read_text())["tenors"]["5"]["provisional"]
    assert mark["end"]=="2026-11-30" and mark["start"]=="2026-11-23" and mark["provisional"]
    assert engine._partial(tmp_path,sym,f,engine.day("2026-11-27"),pd.Timestamp("2026-11-30T12:00Z")) is None
    assert engine._partial(tmp_path,sym,f,engine.day("2026-11-27"),pd.Timestamp("2026-11-30T17:00Z")) is None
    (tmp_path/"ohlc/EURUSD.csv").unlink()
    engine.build(tmp_path,[{**row,"status":"missing"}],[],"2026-11-30",out2,workers=1,previous=out1)
    carried=json.loads((out2/"assets/EURUSD.json").read_text())
    assert carried["stale"] and carried["date"]=="2026-11-27" and carried["statistics_as_of"]=="2026-11-27"
    assert carried["tenors"]["5"]["provisional"] is None
    engine.build(tmp_path,[{**row,"status":"missing","fx_history":"ny17-v1"}],[],"2026-11-30",out2,
                 workers=1,previous=out1)
    migrated=json.loads((out2/"assets/EURUSD.json").read_text())
    assert migrated["date"] is None and migrated["status"]=="missing"
    assert migrated["tenors"]["5"]["current"]["rv"] is None



def test_local_official_close_has_separate_iv_clock_and_dtcc_provenance(tmp_path):
    f=frame();(tmp_path/"ohlc").mkdir()
    spec={"asset_class":"equities","latest_local_closed_date":"2026-11-27","status":"ok","unit":"%"}
    meta=[{**spec,"symbol":"N225"},{**spec,"symbol":"USDJPY","asset_class":"fx"}]
    for r in meta:f.rename_axis("date").to_csv(tmp_path/"ohlc"/(r["symbol"]+".csv"))
    qs=[dict(symbol="N225",date="2026-11-26",available_date="2026-11-27",tenor=5,iv=15,n=8,n_forward=2,n_ndo=1,pool_sessions=3),
        dict(symbol="N225",date="2026-11-27",available_date="2026-11-27",tenor=5,iv=99)]
    engine.build(tmp_path,meta,qs,"2026-11-26",tmp_path/"pub",workers=1,known_on="2026-11-27",now_utc="2026-11-27T11:00Z")
    home=tmp_path/"pub/assets"
    idx,fx=[json.loads((home/(k+".json")).read_text()) for k in ("N225","USDJPY")]
    assert idx["as_of"]=="2026-11-26" and idx["statistics_as_of"]==idx["date"]=="2026-11-27"
    d=idx["tenors"]["5"]
    assert d["current"]["rv"] is not None and d["current"]["iv"]==15
    assert [d["iv_info"][k] for k in ("n_forward","n_ndo","pool_sessions")]==[2,1,3]
    assert fx["date"]=="2026-11-26" and fx["tenors"]["5"]["current"]["rv"] is None


def test_local_close_in_a_new_month_passes_the_audit(tmp_path):
    """India trades on 1 January while the page still stands at 31 December."""
    from vol.audit import asset
    f=frame();f.index=f.index-(f.index[-1]-pd.Timestamp("2026-10-01"));(tmp_path/"ohlc").mkdir()
    f.rename_axis("date").to_csv(tmp_path/"ohlc/NIFTY.csv")
    row=dict(symbol="NIFTY",asset_class="equities",latest_local_closed_date="2026-10-01",status="ok",unit="%")
    engine.build(tmp_path,[row],[],"2026-09-30",tmp_path/"pub",workers=1,known_on="2026-10-01",now_utc="2026-10-01T13:00Z")
    doc=json.loads((tmp_path/"pub/assets/NIFTY.json").read_text())
    assert doc["as_of"]=="2026-09-30" and doc["statistics_as_of"]=="2026-10-01"
    assert asset(doc)>0
    with pytest.raises(ValueError,match="next day"):asset({**doc,"statistics_as_of":"2026-10-02"})
    with pytest.raises(ValueError,match="strictly monthly"):asset({**doc,"statistics_as_of":"2026-09-30"})
