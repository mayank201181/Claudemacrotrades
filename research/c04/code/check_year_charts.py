"""Audit all end-year display intervals, dates, outcomes and intraperiod extremes."""
from pathlib import Path

import numpy as np
import pandas as pd

from check_overlay_coverage import model


def run(work:Path,folder:Path):
    """Validate against the SPX closes used for the separate independent date search."""
    if not __debug__:
        raise RuntimeError("Enable assertions for the visual audit")
    import check_years
    dates,level,sd,_=check_years.inputs(work)
    dates=dates.astype(str)
    d=model(folder/"spx_years.html")
    leg=d["leg"]
    endpoint=np.array(leg["j"])
    close=np.array(leg["z"]).cumsum()
    rows=pd.read_parquet(folder/"year_windows.parquet")
    led=pd.read_csv(folder/"year_endpoints.csv.gz").set_index("end")
    assert len(endpoint)==len(led)+1 and np.array_equal(dates[endpoint[:-1]],led.index)
    assert endpoint[-1]==len(level)-1
    assert led.backdrop.tolist()==leg["backdrop"]
    assert d["methods"]==list(check_years.METHODS)
    i=0
    limit=np.zeros(len(endpoint),int)
    longest=np.array(d["windows"],dtype=object)
    assert len(longest)==check_years.MAX_WIDTH-check_years.MIN_WIDTH+1
    groups=rows.groupby(["window","method"],sort=False)
    keys=set()
    for w,panel in enumerate(d["windows"],5):
        for k,(total,arr) in enumerate(panel):
            group=groups.get_group((w,d["methods"][k]))
            slot,rank,count,dist=np.array(arr).T
            ix=slot.astype(int)
            j=endpoint[ix]
            assert (group.eligible_total==total).all() and count.sum()==total
            assert np.array_equal(group["end"],dates[j]) and np.array_equal(group["start"],dates[j-w])
            assert np.array_equal(group.eligible_year,count) and np.array_equal(group.rank_all,rank)
            assert np.allclose(group.distance,dist,rtol=0,atol=5.01e-9)
            assert group.as_of.eq(dates[-1]).all() and group.current_start.eq(dates[-1-w]).all()
            assert np.all(j+60<len(dates)-1-max(60,w))
            i+=len(group)
            np.maximum.at(limit,ix,w)
            keys.update((year,w,d["methods"][k]) for year in group.year)
    assert i==len(rows)
    limit[-1]=check_years.MAX_WIDTH
    maxerr=0.
    tested=0
    z=np.array(leg["d"])
    for q,j in enumerate(endpoint):
        end=j+60 if j<endpoint[-1] else j
        sl=slice(j-limit[q],end+1)
        assert np.array_equal(z[sl],dates[sl])
        exact=100*(level[sl]/level[j]-1)/sd[j]
        plotted=(close[sl]-close[j])*leg["f"][q]
        maxerr=max(maxerr,np.max(np.abs(exact-plotted)))
        tested+=len(exact)
    assert maxerr<.00101
    j=endpoint[:-1]
    p=level[j[:,None]+np.arange(61)]
    target=100*(p/p[:,0:1]-1)
    downward=100*(p/np.maximum.accumulate(p,axis=1)-1)
    upward=100*(p/np.minimum.accumulate(p,axis=1)-1)
    np.testing.assert_allclose(led.daily_vol,sd[j],rtol=1e-9)
    for ix,h in enumerate((5,10,20,60)):
        span=slice(None,h+1)
        assert np.array_equal(led["date_"+str(h)],dates[j+h])
        expected={"next":target[:,h],"drawdown":downward[:,span].min(axis=1),
                  "runup":upward[:,span].max(axis=1),"min":target[:,span].min(axis=1),"max":target[:,span].max(axis=1)}
        for key,val in expected.items():
            np.testing.assert_allclose(led[f"{key}_{h}"],val,atol=1e-9,rtol=1e-9)
            if f"{key}_{h}_vol" in led:
                np.testing.assert_allclose(led[f"{key}_{h}_vol"],val/sd[j]/np.sqrt(h),atol=1e-9,rtol=1e-9)
        np.testing.assert_allclose(np.array(leg["moves"])[:,ix],target[:,h],rtol=0,atol=.0000051)
    for k,field in (("dd","drawdown_60"),("runup","runup_60")):
        np.testing.assert_allclose(leg[k],led[field],rtol=0,atol=.00000051)
    short=pd.read_csv(folder/"year_examples.csv")
    index=rows.set_index(["year","window","method"])
    for rec in short.itertuples():
        k=rec.year,rec.window,rec.method
        assert k in keys and rec.end==index.at[k,"end"] and rec.start==index.at[k,"start"]
        assert rec.figure==f"spx_years.html#{k[0]}/{k[1]}/{k[2]}"
        for h in (5,10,20,60):
            assert abs(getattr(rec,f"next_{h}")-led.at[rec.end,f"next_{h}"])<1e-8
    return [
        dict(check="SPX end-year chart dates",status="PASS",detail=f"{i:,} loaded entries and all start, match and through dates."),
        dict(check="SPX end-year overlay values",status="PASS",detail=f"{tested:,} coordinates in the union of display windows. Maximum error {maxerr:.5g} daily SD."),
        dict(check="SPX end-year continuations",status="PASS",detail=f"{len(j):,} distinct end dates, four horizons, scaled moves and excursions. {len(short)} example rows.")
    ]
