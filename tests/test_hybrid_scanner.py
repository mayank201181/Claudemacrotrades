"""Hand-calculated joint/conditional denominators, both fits, and carry-forward behavior."""
import numpy as np

from hybrid import scanner


def test_joint_conditional_and_regime_counts_by_hand():
    # Each group contains 4 anchor hits, 4 partner hits, 3 joint hits.
    # The zero-move test splits equally by sign, so app calibration chooses up at .01%.
    a=np.tile([3.,3.,3.,-3.,-3.,-3.,-3.,3.],10)
    c=np.tile([4.,-4.,4.,-4.,4.,-4.,-4.,4.],10)
    ok=np.ones(len(a),"u1")
    reg=np.tile([1,1,0,0,0,0,0,0],10).astype("u1")
    expiry=np.arange(20000,20000+len(a),dtype=np.int32)
    out=np.full((2,2,2,len(scanner.COLS)-4),np.nan)
    scanner._kernel()(80,1,40,0,0,a,c,ok,ok,reg,expiry,np.array([2.,5.]),np.full(4,.5),
                      np.full(4,.5),scanner.SEED,out)
    row=dict(zip(scanner.COLS[4:],out[0,0,0]))
    assert (row["n"],row["a"],row["c"],row["j"])==(80,40,40,30)
    assert row["j"]/row["n"]==.375 and row["j"]/row["a"]==.75
    assert (row["nr"],row["jr"],row["n1"],row["j1"])==(20,10,40,15)
    assert (row["side"],row["move"],row["side1"],row["move1"])==(1,.01,1,.01)
    assert row["jR1"]==15 and row["jF1"]==30
    assert 0<row["jlo"]<.375<row["jhi"]<1
    assert 0<row["clo"]<.75<row["chi"]<1
    assert np.isclose(row["neffJ"],80) and np.isclose(row["neffC"],40)
    assert row["q50"]==4 and row["q75"]==4


def test_bp_scoring_at_zero_and_fractional_boundary():
    # The original app omits zero entry/exit observations from paired hit counts.
    # Keep source arithmetic for strikes in basis points at the 25bp boundary.
    x=np.tile([.25,.2499999999999,-.25,-.5],20).astype(float)
    y=np.tile([.25,-.5,.5,-.25],20).astype(float)
    n=len(x);ok=np.ones(n,"u1");ok[0]=0
    out=np.full((2,2,2,len(scanner.COLS)-4),np.nan)
    scanner._kernel()(n,1,40,1,1,x,y,ok,np.ones(n,"u1"),np.ones(n,"u1"),
                      np.arange(n,dtype=np.int32),np.array([25.,50.]),np.full(4,.5),
                      np.full(4,.5),scanner.SEED,out)
    row=dict(zip(scanner.COLS[4:],out[0,0,0]))
    assert (row["n"],row["a"],row["j"])==(79,19,19)
    assert row["q50"]==25


def test_loaded_shard_is_derived_only_and_preserves_prior_on_failure(tmp_path):
    import math
    import pandas as pd
    raw=tmp_path/"raw"; raw.mkdir()
    dates=pd.bdate_range("2019-01-02","2022-12-01")
    meta=[]
    for k,sym in enumerate(["A","B","MISSING"]):
        if sym!="MISSING":
            levels=[90+math.sin(t/(20+k))*5+t/1000 for t in range(len(dates))]
            pd.DataFrame(dict(date=dates,close=levels)).to_csv(raw/(sym+".csv"),index=False)
        meta.append(dict(symbol=sym,unit="%",status="ok" if sym!="MISSING" else "unavailable",
                         stale=sym=="MISSING",last_date="2022-12-01" if sym!="MISSING" else None,
                         error="timeout" if sym=="MISSING" else ""))
    first,second=tmp_path/"first",tmp_path/"second"
    scanner.scan_all(raw,meta,"2022-12-01",first,workers=1,anchors=["A"])
    h,r=scanner.load_shard(first/"anchors/A_up.json")
    assert h["candidate_status"][h["candidates"].index("MISSING")]["status"]=="unavailable"
    assert all(isinstance(x["n"],int) for x in r)
    (raw/"B.csv").unlink()
    meta[1].update(status="error",stale=True,error="timeout")
    scanner.scan_all(raw,meta,"2022-12-02",second,previous_dir=first,workers=1,anchors=["A"])
    h2,r2=scanner.load_shard(second/"anchors/A_up.json")
    assert r==r2
    carried=h2["candidate_status"][h2["candidates"].index("B")]
    assert carried["statistics_as_of"]=="2022-12-01" and carried["stale"]
    assert carried["status"]=="carried_prior"


def test_partial_archive_gap_and_corrupt_input(tmp_path):
    import pandas as pd
    from hybrid import monitor
    raw=tmp_path/"series"; raw.mkdir()
    dates=pd.bdate_range("2015-01-01","2021-12-01")
    keep=(dates<"2018-01-01")|(dates>"2018-03-01")
    for sym in ("A","B"):
        d=dates[keep] if sym=="B" else dates
        p=100*np.exp(.015*np.sin(np.arange(len(d))/12)+np.arange(len(d))/10000)
        pd.DataFrame({"date":d,"close":p}).to_csv(raw/(sym+".csv"),index=False)
    meta=[dict(symbol=s,unit="%",asset_class="fx",status="ok",stale=False,
               history_sufficient=True,rows=len(dates),last_date="2021-12-01") for s in ("A","B")]
    meta[1].update(status="stale",stale=True,incomplete_history=True,error="incomplete history")
    _,book,_,rec=scanner._setup(raw,meta,"2021-12-01")
    grid=scanner._pair_rows(book["A"],book["B"],rec,0,scanner._kernel())[0]
    assert len(meta[1]["coverage_breaks"])==1
    # The 21 gap-crossing starts are excluded, while both complete intervals contribute.
    assert grid[0][7]==sum(keep)-42
    first=tmp_path/"first"
    scanner.scan_all(raw,meta,"2021-11-30",first,workers=1,anchors=["A"])
    monitor.build(raw,meta,"2021-11-30",first,workers=1)
    second=tmp_path/"second"
    scanner.scan_all(raw,meta,"2021-12-01",second,previous_dir=first,workers=1,anchors=["A"])
    monitor.build(raw,meta,"2021-12-01",second,previous=first,workers=1)
    h,r=scanner.load_shard(second/"anchors/A_up.json")
    assert h["candidate_status"][0]["status"]=="calculated_partial"
    assert h["candidate_status"][0]["last_expiry"]=="2021-12-01"
    assert monitor.load(second/"pairs/A__B.json")["windows"]["1"]["end"]=="2021-12-01"
    monitor.dump(second/"hybrid.json",{"universe":meta})
    (raw/"B.csv").write_text("date,close\n2021-12-01,invalid\n")
    third=tmp_path/"third"
    scanner.scan_all(raw,meta,"2021-12-02",third,previous_dir=second,workers=1,anchors=["A"])
    monitor.build(raw,meta,"2021-12-02",third,previous=second,workers=1)
    h2,r2=scanner.load_shard(third/"anchors/A_up.json")
    assert r==r2 and meta[1]["input_invalid"] and meta[1]["last_date"]=="2021-12-01"
    assert h2["candidate_status"][0]["status"]=="carried_prior"
    assert monitor.load(third/"pairs/A__B.json")["status"]=="carried"
