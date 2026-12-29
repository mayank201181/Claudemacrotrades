"""Independent offline checks for the reported growth and statement samples."""
from pathlib import Path
import pandas as pd
import numpy as np

D = Path(__file__).resolve().parents[1]


def data(name):
    return pd.read_csv(D / (name+".csv"))


def growth():
    x = data("t04_episodes")
    assert x.date.is_unique and x.date.is_monotonic_increasing
    assert (x.start.iloc[1:].values > x.date.iloc[:-1].values).all()
    assert x.release_count.ge(4).all() and x.miss_count.ge(3).all()
    span = (pd.to_datetime(x.meeting) - pd.to_datetime(x.date)).dt.days
    assert span.between(1,42).all()
    assert len(x) == 622 and x.prior_bp.count() == 125
    for prices, n, hikes, misses in [
            (x.prior_bp,9,8,["2016-06-02"]),
            (x.pre_first_bp,5,3,["2008-06-16","2008-09-09"])]:
        r = x.loc[prices.gt(15) & prices.le(25)].dropna(subset=["delivered"])
        assert r.groupby("meeting").delivered.nunique().eq(1).all()
        r = r.drop_duplicates("meeting")
        assert len(r)==n and r.delivered.gt(0).sum()==hikes
        assert list(r.loc[~r.delivered.gt(0),"date"]) == misses
    dec = data("t04_december")
    dec = dec[dec.date.str.startswith("2026-12-28")].set_index("name")
    assert dec.loc[["Dallas","retail stocks","wholesale"],"before_forecast"].isna().all()
    assert dec.at["goods","before_forecast"]==-148 and dec.at["goods","actual"]==-162.7


def nowcast():
    g = data("t05_goods")
    x = g.loc[g.source.eq("ForexFactory") & g.forecast.notna()].copy()
    assert np.allclose(x.actual - x.forecast,x.surprise)
    last = x.surprise.shift().expanding(min_periods=12)
    z = (x.surprise-last.mean())/last.std()
    assert np.allclose(x.z,z,equal_nan=True,atol=1e-6)
    y = x.loc[z.notna() & x.delta.notna()]
    assert len(y)==108 and y.delta.lt(0).sum()==72
    miss = y[y.z.le(-1)]
    assert len(miss)==30 and miss.delta.lt(0).sum()==26 and miss.delta.le(-1).sum()==6
    assert g.iloc[-1].date=="2026-12-28" and pd.isna(g.iloc[-1].z)
    p = data("t05_paths")
    p = p[p.event.eq("updates") & p.asset.eq("US2")]
    assert len(p)==38 and p.D0.lt(0).sum()==23 and p.next.lt(0).sum()==16
    a = data("t05_first_gdp")
    official = a.loc[a.n_cuts.gt(0),"gdp_surprise"]
    assert official.count()==22 and official.lt(0).sum()==13
    assert a.gdp_surprise.count()==48 and a.gdp_surprise.lt(0).sum()==26


def remarks():
    s = data("t06_admission")
    assert s.loc[s.primary,"date"].tolist()==["2016-01-22","2018-08-14"]
    a = data("t06_cases")
    primary=a[a.tier.eq("direct")]
    assert primary.D1.lt(0).sum()==2 and primary.D2.lt(0).sum()==1
    assert primary.D1_n.tolist()==[162,1388]
    assert primary.D1_base_fall.tolist()==[79,284]
    assert a.hike.eq("no").all()
    assert a.rate_coverage.map(lambda s:len(set(s.split("/")))==1).all()
    assert len(data("t06_nearest"))==5
    check = data("market_audit")
    assert len(check)==19*7 and not check.duplicated(["date","code"]).any()
    assert check.loc[check.source.ne("closed"),"mark"].notna().all()
    end = check[check.date.eq("2026-12-28")].set_index("code")
    assert round(end.at["IDR","ECB"])==18448 and end.at["IDR","H1"]==18458
    x = data("market_fx_dates")
    assert x.prior_weekday_abs_bp.lt(x.stamp_abs_bp).all()


def serial():
    q = data("t07_months")
    assert len(q)==11*32*12 and not q.duplicated(["code","date"]).any()
    missing = (q.missing_window+q.missing_lead).gt(0)
    assert missing.equals(q.qualifies.eq("unknown"))
    valid = q.hits.ge(15) & q.gap_pct.ge(-1)
    assert valid.equals(q.qualifies.eq("yes"))
    assert set(q.loc[q.live & valid,"code"])=={"IDR","PHP","MXN","TRY"}
    hist = q.loc[valid & ~q.live]
    dec = hist.loc[hist.year_end]
    assert len(dec)==21 and dec.next20.count()==19 and dec.next20.gt(0).sum()==15
    assert dec.direction.ne("unknown").sum()==10
    reviewed=data("t07_policy_check")
    assert not reviewed.duplicated(["code","date"]).any()
    reviewed=reviewed.loc[reviewed.qualifies.eq("yes")]
    assert set(map(tuple,reviewed[["code","date"]].values)) == set(map(tuple,hist[["code","date"]].values))
    confirmed=reviewed[reviewed.checked_direction.ne("unknown")]
    assert (confirmed.checked_date > confirmed.date).all()
    assert confirmed.checked_date.max() <= "2026-12-28"
    for flag, expected in [(True,(2,8,4,7)),(False,(68,92,29,152))]:
        z=reviewed.loc[reviewed.year_end.eq(flag)]
        assert tuple(z.checked_direction.value_counts().reindex(["raise","hold","cut","unknown"]))==expected
    other = hist.loc[~hist.year_end]
    assert other.next20.count()==311 and other.next20.gt(0).sum()==209
    for x, expected in [(dec,(3,3)), (other,(13,64))]:
        y=x[x.code.isin(["PHP","IDR"]) & x.next5.notna() & x.next20.notna()]
        assert ((y.next5.lt(0)&y.next20.gt(0)).sum(),len(y))==expected


if __name__=="__main__":
    growth()
    nowcast()
    remarks()
    serial()
    print("T04–07 counts, clocks, release surprises, decisions, comparisons and FX dating passed")
