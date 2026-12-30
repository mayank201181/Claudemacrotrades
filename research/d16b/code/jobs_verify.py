"""Offline ledger checks. Add --raw for a separate decimal audit of D16 bar files."""
from math import comb, isclose, sqrt
import json
from pathlib import Path

import numpy as np
import pandas as pd


R = Path(__file__).resolve().parents[1]


def read(name):
    return pd.read_csv(R / f"jobs_{name}.csv", parse_dates=["date"], index_col="date")


def min_distance(cases, controls):
    # Independent 1-D dynamic program. An optimum exists with no crossing pairs.
    a, b = sorted(abs(cases)), sorted(abs(controls))
    if len(a) > len(b):
        a,b = b,a
    d = [0] + [float("inf")]*len(a)
    for y in b:
        for i in range(len(a), 0, -1):
            d[i] = min(d[i], d[i-1]+abs(a[i-1]-y))
    return d[-1]


def audit_raw():
    import csv
    import datetime as dt
    from decimal import Decimal
    from hashlib import sha256
    from io import StringIO
    import subprocess
    from urllib.request import urlopen
    from zoneinfo import ZoneInfo

    dates = {r["date"]:r for r in csv.DictReader((R/"jobs_events.csv").open())}
    pin = "173b257d30600dd44e8abeda7598ecd012220f6b:research/d16/details/t02_sources.csv"
    rows = subprocess.check_output(["git","show",pin],cwd=R).decode()
    cache = R/".cache/jobs"
    cache.mkdir(exist_ok=True,parents=True)
    def read_tape(name):
        row, = (r for r in csv.DictReader(StringIO(rows)) if r["file"]==name)
        dest = cache/name
        if not dest.exists():
            with urlopen(row["url"],timeout=90) as f:
                dest.write_bytes(f.read())
        assert sha256(dest.read_bytes()).hexdigest()==row["sha256"]
        return dest

    for asset,unit,start,end in [("TU",128,"07:30","08:30"),("TY",64,"07:30","08:30"),
                                  ("DX",1,"08:30","09:30")]:
        wanted = {dt.date.fromisoformat(d).strftime("%m/%d/%Y"):r
                  for d,r in dates.items() if r[asset+"_hour"]}
        bars = {d:{} for d in wanted}
        with read_tape(asset+".csv").open() as tape:
            for text in tape:
                if text[:10] not in wanted:
                    continue
                d,t,_,high,low,close,_ = text.split(",")
                if start <= t <= end:
                    assert t not in bars[d]
                    bars[d][t] = tuple(map(Decimal,[high,low,close]))
        for day,marks in bars.items():
            row = wanted[day]
            assert len(marks)==13
            move = unit*(marks[end][2]-marks[start][2])
            assert abs(move-Decimal(row[asset+"_hour"]))<Decimal(".0005")
            if asset=="TU":
                for tag,k in [("full","07:30"),("delay","07:35")]:
                    signed = [Decimal(row["sign"])*unit*(z-marks[k][2])
                              for t,p in marks.items() if t>k for z in p]+[Decimal(0)]
                    for field,val in [("mae",min(signed)),("mfe",max(signed))]:
                        got = Decimal(row[tag+"_"+field+"_net"])
                        assert abs(got-val+Decimal(row["cost_128"]))<Decimal(".0005")
    index = {}
    with read_tape("dxy_minute.csv").open() as tape:
        for r in csv.DictReader(tape):
            if r["Datetime"].startswith("2025-02-07"):
                t = dt.datetime.fromisoformat(r["Datetime"]).astimezone(ZoneInfo("America/New_York"))
                index[(t+dt.timedelta(minutes=1)).strftime("%H:%M")] = Decimal(r["Close"])
    dx = index["09:30"] - index["08:30"]
    assert abs(dx-Decimal(dates["2025-02-07"]["DXY_hour"]))<Decimal(".000001")
    print("Independent D16 bar audit passed for TU, TY, DX and DXY.")


def main():
    t, c, old = map(read, ["roster","events","early"])
    assert t.index.is_unique and t.index.is_monotonic_increasing and len(t)==239
    local = pd.to_datetime(t.release_utc,utc=True).dt.tz_convert("America/New_York")
    assert local.dt.strftime("%H:%M").eq("08:30").all()
    assert local.dt.strftime("%Y-%m-%d").tolist()==t.index.strftime("%Y-%m-%d").tolist()
    small = t.jobs.abs().between(0,50,inclusive="neither")
    u = np.sign(t.jobs)==np.sign(t.jobless)
    w = np.sign(t.jobs)==-np.sign(t.pay)
    assert small.equals(t.eligible) and (small & u & w).equals(t.case)
    assert t.index[t.case].equals(c.index)
    assert np.allclose(np.sign(t.jobs)*t.m60,t.signed,equal_nan=True)
    assert (t.loc[small,"signed"].count(), (t.loc[small,"signed"]>0).sum())==(112,41)
    assert len(c)==13 and c.signed.gt(0).sum()==12
    assert (c.next*c.sign>0).sum()==7 and c.next.count()==13
    for f in ["jobs","jobless","pay"]:
        assert np.allclose(c[f+"_actual"]-c[f+"_survey"],c[f])
    for time in ("intraday_next_date","FV_prior_date","ZF_daily_date"):
        assert (c[time].isna() | (pd.to_datetime(c[time]).dt.year==c.index.year)).all()
    assert np.array_equal(c.cost_128,np.where(c.half_grid_changes>=20,.25,.5))
    for k in ["full","delay"]:
        x = c[[k+"_low",k+"_high"]].multiply(c.sign,axis=0)
        assert np.allclose(c[k+"_mae_net"],x.min(axis=1)-c.cost_128)
        assert np.allclose(c[k+"_mfe_net"],x.max(axis=1)-c.cost_128)
        assert np.allclose(c[k+"_net"],c[k+"_last"]*c.sign-c.cost_128)
        assert c[k+"_net"].between(c[k+"_mae_net"],c[k+"_mfe_net"]).all()
        assert (c[k+"_mae_net"]<=-c.cost_128).all() and (c[k+"_mfe_net"]>=-c.cost_128).all()
    assert np.allclose(c.signed,c.TU_hour*c.sign)
    assert np.allclose(c.delay_net+c.first5_gross,c.full_net)
    assert np.allclose(c.delay_fixed_net+.5,c.delay_net+c.cost_128)
    for a in ("TY","FV","TU","DX","DXY","USDJPY"):
        polarity = 1 if a in ("TY","FV","TU") else -1
        assert np.allclose(c[a+"_against"],polarity*c.sign*c[a+"_hour"],equal_nan=True)
    assert np.allclose(c.basket_against,-c.sign*c.basket_bp,equal_nan=True)
    for a in ("TY","FV","TU","DX"):
        assert c[a+"_intraday_roll_assumed"].dropna().eq(0).all()
        assert c[a+"_IDs_day"].eq(1).all() and c[a+"_ID"].notna().all()
    assert c.FV_day_roll.eq(0).all() and c.FV_day_same.notna().all()
    assert np.allclose(np.sign(c.FV_day_same),np.sign(c.ZF_daily_128))
    for a in ["DXY","DX"]:
        ix = c[a+"_hour"].notna()
        assert np.array_equal(np.sign(c.loc[ix,a+"_hour"]),np.sign(c.loc[ix,"basket_bp"]))
    known = c.FV_day_roll.notna()
    assert np.allclose((c.FV_day_roll+c.FV_day_same)[known],c.FV_day_strip[known])
    checks = pd.read_csv(R/"jobs_clock.csv").set_index("month")
    keep = (checks.ZN_corr>.70)&(checks.ZN_corr-checks.ZN_runner_up>.1)&(checks.ZF_cross_corr>.50)
    assert keep.equals(checks.admitted)
    assert c.index[c.FV_source.eq("Dex M5")].strftime("%Y-%m").isin(checks.index[keep]).all()

    pairs = pd.read_csv(R/"jobs_pairs.csv",parse_dates=["case","control"])
    assert pairs.case.is_unique and pairs.control.is_unique
    for k in ["case","control"]:
        rows = t.loc[pairs[k]]
        assert rows.case.eq(k=="case").all() and rows.eligible.all()
        assert np.array_equal(rows.fed,pairs.fed)
        assert np.allclose(rows.signed,pairs[k+"_signed"])
        assert np.allclose(rows.jobs,pairs[k+"_k"])
    for action,g in t[small & t.m60.notna()].groupby("fed"):
        pp = pairs[pairs.fed==action]
        aa,bb = g[g.case].jobs,g[~g.case].jobs
        assert len(pp)==min(len(aa),len(bb))
        assert np.isclose(min_distance(aa,bb),pp.abs_gap_k.sum())
    assert (pairs.abs_gap_k==(pairs.case_k.abs()-pairs.control_k.abs()).abs()).all()

    d = pd.read_csv(R/"jobs_diagnostics.csv").set_index("sample")
    for k,mask in [("one",small & (u^w)), ("neither",small & ~u & ~w),
                   ("pay only",small & w & ~u), ("unemployment only", small & u & ~w),
                   ("since 2015",t.case & (t.index.year>=2015)),
                   ("since 2019",t.case & (t.index.year>=2019)),
                   ("hiking",t.case & t.hiking_since.notna()),
                   ("outside hiking",t.case & t.hiking_since.isna())] + [
                       (f"<{k}k",t.jobs.abs().between(0,k,inclusive="neither") & u & w)
                       for k in [25,35,50,75]]:
        z = t.loc[mask,"signed"]
        assert d.at[k,"n"]==z.count() and d.at[k,"hits"]==z.gt(0).sum()
    old_full = old[["payroll_k","u_pp","ahe_pp"]].notna().all(axis=1)
    assert old_full.equals(old.complete)
    assert (old_full & old.payroll_k.abs().between(0,50,inclusive="neither")).equals(old.eligible)
    assert (old.eligible & (old.u_pp*old.payroll_k>0) & (old.ahe_pp*old.payroll_k<0)).equals(old.case)
    assert ((old.marks_of_13==13) & old.eligible).equals(old.gross_128.notna())
    assert np.allclose(old.gross_128-old.cost_128,old.full_net,equal_nan=True)
    for k in ["full","delayed"]:
        y = old[old.gross_128.notna()]
        assert y[k+"_net"].between(y[k+"_worst"],y[k+"_best"]).all()

    p = json.loads((R/"jobs_chance.json").read_text())
    m = pd.read_csv(R/"jobs_search.csv")
    assert m.asset.nunique()==8 and m.leg.nunique()==7
    assert p["candidates"]==m.candidates.sum() and p["reachable"]==m.reachable.sum()
    assert p["matched"]==(pairs.case_signed.gt(0).sum()>pairs.control_signed.gt(0).sum())
    votes = [(int(row.TY_against>0)+int(row.FV_against>0))/(1+int(pd.notna(row.FV_against)))
             for row in c.itertuples()]
    assert np.allclose(c.fresh_vote,votes) and isclose(np.mean(votes),p["fresh_mean"])
    assert p["fresh"]==("agree" if np.mean(votes)>.5 else "reverse" if np.mean(votes)<.5 else "mixed")
    exact = (comb(41,12)*comb(71,1)+comb(41,13))/comb(112,13)
    assert isclose(p["exact"],exact)
    B = p["draws"]
    assert B>=10000 and 0<=p["fixed"]<=p["extreme"]<=B
    assert isclose((p["fixed"]+1)/(B+1),p["p_raw"])
    assert isclose((p["extreme"]+1)/(B+1),p["p_search"])
    assert abs(p["p_raw"]-exact)<6*sqrt(exact*(1-exact)/B)+1/(B+1)
    print("Jobs dates, release fields, bars, stages, unique optimal pairs, effects and inference verified.")


if __name__=="__main__":
    import sys
    main()
    if "--raw" in sys.argv:
        audit_raw()
