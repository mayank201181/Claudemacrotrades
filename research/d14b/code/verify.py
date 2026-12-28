"""Offline, independent checks on the published ledgers. Run from research/d14b."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

from decision import bh, grade

TASK = Path("../../astra_tasks/D14b_confirm_2026-12-28.md")
DIGEST = "6410004482925b2e8bea73551ec72fd7c1b93f1a75edf311b20f2aee08e895ac"


def table(name):
    return pd.read_csv(f"tables/{name}.csv", keep_default_na=False, na_values=[""])


def equal(x,y,atol=2e-7):
    np.testing.assert_allclose(np.asarray(x,dtype=float),np.asarray(y,dtype=float),
                               rtol=2e-7,atol=atol,equal_nan=True)


def mc_check(published, exact, trials):
    # Conservative independent check of the Monte Carlo tail, including plus-one rounding.
    assert abs(published-exact) <= 6*(exact*(1-exact)/trials)**.5 + 2/(trials+1)


def sale():
    cp = table("1_coupon")
    us = cp[cp.country.eq("US")]
    base = table("1_us_sales")
    two = base[base.asset.eq("2y")].copy()
    assert two.date.is_unique and two.week_id.is_unique
    assert set(two.date) == set(us.loc[us.asset.eq("2y"),"date"])
    assert two.holiday.eq(two.date.str[5:].between('12-26','12-31')).all()
    equal(two.d0,100*(two.close_pct-two.prior_pct))
    for horizon in ["d0","d1","d2","month"]:
        cross = base[horizon+"_turn"].notna()
        equal(base.loc[cross,horizon],(base[horizon+"_dec"]+base[horizon+"_jan"])[cross])
    early = two[two.date.lt("2003-01-01")]
    assert early.groupby(early.date.str[:4]).size().eq(12).all()
    assert len(early)==276 and early.also_fiscal.all()
    assert early[early.holiday].d0.to_list()==[8,-8,-13,0,-7]
    assert len(early[~early.holiday])==271 and early[~early.holiday].d0.gt(0).sum()==131
    modern = two[two.date.ge("2003-01-01")]
    replay = table("1_d14_replay")
    assert modern.date.to_list()==replay.date.to_list()
    equal(modern.d0, replay.d0)
    equal(modern.month, replay.month)
    for a, nh, k, n, m in [(modern,13,11,287,121),(modern[modern.month.gt(0)],9,9,148,69)]:
        assert (a.holiday.sum(),a.loc[a.holiday,'d0'].gt(0).sum(),len(a),a.d0.gt(0).sum())==(nh,k,n,m)
    dec = table("1_december")
    assert dec.no_coupon.eq(~dec.date.isin(us.date)).all()
    assert dec.loc[dec.after & dec.no_coupon].groupby(dec.date.str[:4]).date.first().to_list()==dec[dec.first_free].date.to_list()
    assert dec.loc[dec.after].groupby(dec.date.str[:4]).date.first().to_list()==dec[dec["first"]].date.to_list()
    for country,n in [('CA',379),('DE',282),('UK',75)]:
        s=cp[(cp.country==country)&(cp.date<'2026-01-01')]
        assert s.date.nunique()==n and not s.date.str[5:].ge('12-26').any()
    matches = table("1_matches")
    assert matches.match.is_unique and len(matches)==65 and matches.groupby('date').size().eq(5).all()
    assert matches.match.str[5:7].ne("12").all() and matches.month.gt(0).eq(matches.match_month.gt(0)).all()
    equal(matches.match_d0,matches.match.map(modern.set_index("date").d0))
    paths = table("1_paths")
    assert paths.date.to_list()==two[two.holiday].date.to_list()
    equal(paths.cash_d0_bp,two[two.holiday].d0)
    equal(paths.cash_net_bp,paths.cash_d0_bp-.25)
    # Raw reference prices rounded for CSV. One unit is 1/256 of a price point.
    for dest,px in [('prior_bid','bid_px'),('prior_close','close_px'),('prior_next','next_px')]:
        equal(paths[dest],256*(paths.prior_px-paths[px]),atol=.0003)
    equal(paths.bid_next,256*(paths.bid_px-paths.next_px),atol=.0003)
    for window in ['daily','rth']:
        for ext in ['min','max']:
            equal(paths[f'{ext}_{window}_net_adr'], paths[f'{ext}_{window}_net_ticks']/paths[f'{window}_adr20_ticks'])
    assert paths.roll_ticks.dropna().eq(0).all() and paths.roll_next_ticks.dropna().eq(0).all()
    proxy = table("1_asia")
    equal(proxy.asia_close,256*(proxy.asia-proxy.close),atol=.0003)
    equal(proxy.asia_close_net,proxy.asia_close-2)
    assert proxy.lag_min_asia.dropna().between(0,5).all()
    # Convolve exact stratum distributions independently of simulation code.
    pmf = np.array([1.])
    for _,a in modern.groupby(modern.month.gt(0)):
        take=a.holiday.sum()
        pmf=np.convolve(pmf,hypergeom.pmf(range(take+1),len(a),a.d0.gt(0).sum(),take))
    chance=table("1_chance").set_index("null")
    cal=np.array([1.])
    for y in modern.loc[modern.holiday,"date"].str[:4]:
        g=dec[dec.date.str.startswith(y)].d0.dropna()
        rate=g.gt(0).mean()
        cal=np.convolve(cal,[1-rate,rate])
    for name,dist in [('sales',pmf),('December',cal)]:
        r=chance.loc[name]
        mc_check(r.p_raw,dist[11:].sum(),r.draws)
        equal(r.p_raw,(r.raw_exceed+1)/(r.draws+1))
        equal(r.p_search,(r.max_exceed+1)/(r.draws+1))
        assert r.draws>=10000 and r.p_raw<=r.p_search
        print(name,"exact tail",round(dist[11:].sum(),7),"simulation",r.p_raw,"max",r.p_search)
    family=table("1_family")
    assert family.groupby('null').size().to_dict()==chance.family_size.to_dict()
    assert grade(1/5-131/271,True,chance.p_search.max(),1)=='D'
    print("Auction calendars, prices, five-per-case matches, split legs and outcomes verified.")


if __name__ == "__main__":
    assert hashlib.sha256(TASK.read_bytes()).hexdigest()==DIGEST
    sale()
