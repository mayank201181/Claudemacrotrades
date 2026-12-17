"""Fixed-pool checks independent of the panel's distance and selection helpers."""
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from analogs import macro, publish


def reconcile(x,z,rank):
    publish.check_blocks(z)
    m = pd.Period(z["anchor"],freq="M")
    cols = sum(z["fields"],[])
    pool = x.loc[:m-20,cols].dropna()
    assert len(pool) == z["pool"]
    a = pool.to_numpy()
    y = x.loc[m,cols].to_numpy()
    if rank:
        column_ranks = pd.DataFrame(a).rank().to_numpy()-.5
        query_ranks = (a<y).sum(axis=0)+.5*(a==y).sum(axis=0)
        diff = (column_ranks-query_ranks)/len(a)
    else:
        scales = np.ptp(np.percentile(a,[25,75],axis=0),axis=0)/1.349
        diff = (a-y)/np.where(scales>1e-12,scales,a.std(axis=0))
    k = len(z["fields"])
    squares = np.column_stack([(diff[:,[cols.index(c) for c in block]]**2).mean(axis=1)
                               for block in z["fields"]])
    def order(values):
        ranked = np.argsort(values.mean(axis=1),kind="stable")
        picks = []
        for i in ranked:
            if all(abs(pool.index[i].ordinal-pool.index[j].ordinal)>=12 for j in picks):
                picks.append(i)
                if len(picks)==5:
                    break
        return picks, np.argsort(ranked)+1
    baseline,before = order(squares)
    for i,item in zip(baseline,z["matches"],strict=True):
        assert item["month"]==str(pool.index[i]) and item["rank"]==before[i]
        np.testing.assert_allclose(item["parts"],squares[i]/k,rtol=1e-10)
        np.testing.assert_allclose(item["distance2"],squares[i].mean(),rtol=1e-10)
    for i,omit in enumerate(z["omissions"]):
        revised,after = order(np.delete(squares,i,axis=1))
        assert omit["months"] == [str(pool.index[j]) for j in revised]
        retained = [j for j in baseline if j in revised]
        assert omit["retained"] == len(retained)
        j = max(baseline,key=lambda q:abs(after[q]-before[q]))
        assert omit["pool_shift"] == dict(month=str(pool.index[j]),before=before[j],after=after[j])
        if retained:
            j = max(retained,key=lambda q:abs(baseline.index(q)-revised.index(q)))
            assert omit["list_shift"] == dict(month=str(pool.index[j]),before=baseline.index(j)+1,after=revised.index(j)+1)
        else:
            assert omit["list_shift"] is None


@pytest.mark.parametrize("design,rank",[(macro.BROAD,False),(macro.BROAD,True),(macro.LONG,False)])
def test_fixed_pool_missing_blocks_future_data_and_incomplete_overlay(design,rank):
    day = pd.Timestamp(str(20261217))
    anchor = day.to_period("M")
    rng = np.random.default_rng(20261217)
    months = pd.period_range(end=anchor+1,periods=260,freq="M")
    x = pd.DataFrame({k:rng.normal(size=len(months)) for g in design for k in g},index=months)
    x.loc[months[::23],"CPI"] = np.nan
    if design == macro.BROAD:
        x = x.drop(columns=["Deficit","TIPS"])
    prices = pd.DataFrame({"v":100+rng.normal(size=len(months)),"date":months.to_timestamp("M")},index=months)
    prices.loc[anchor,"date"] = day
    z = macro._panel(x,{"SPX":prices},day,design,rank)[0]["state_blocks"]
    assert z["anchor"] == str(anchor)
    reconcile(x,z,rank)
    if design == macro.BROAD:
        assert z["absent"] == [["Deficit"]] and z["excluded"] == ["TIPS","Deficit"]
    # A missing continuation suppresses that overlay only, including in the diagnostics.
    missing = pd.Period(z["matches"][0]["month"],freq="M")+1
    p = macro._panel(x.loc[:anchor],{"SPX":prices.drop(missing)},day,design,rank)[0]
    assert p["state_blocks"] == z and not p["lines"][1]["label"].startswith("#1 ")
    bad = deepcopy(z)
    bad["matches"][0]["parts"][0] += 1
    with pytest.raises(ValueError,match="Block contribution"):
        publish.check_blocks(bad)
    bad = deepcopy(z)
    bad["omissions"][0]["pool_shift"]["after"] = z["pool"]+1
    with pytest.raises(ValueError,match="Pool rank shift"):
        publish.check_blocks(bad)


def test_zero_gap_ties_keep_the_earliest_month():
    idx = pd.period_range("2000-01",periods=150,freq="M")
    x = pd.DataFrame({k:np.arange(150)%2 for g in macro.LONG for k in g},index=idx)
    z = macro._panel(x,{},idx[-1].to_timestamp("M"),macro.LONG)[0]["state_blocks"]
    reconcile(x,z,False)
    assert z["matches"][0]["month"] == str(idx[1]) and all(m["distance2"]==0 for m in z["matches"])
