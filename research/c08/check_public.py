"""Verify the distributable C08 results. No Git, ignored input panel or network required."""
from __future__ import annotations

import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import false_discovery_control

from freeze import BRIEF,EXPECTED,GRIDS,MANIFEST,START,verify
from snapshots import DRAWS,END,REPO,ROOT,STUDY,sha

KEY=["economy","family","instrument","event"]


def table(name):
    path=ROOT/name if name.endswith(".gz") else ROOT/(name+".csv")
    return pd.read_csv(path,low_memory=False,keep_default_na=False,na_values=[""])


def same(a,b,tol=5.1e-5):
    np.testing.assert_allclose(a,b,atol=tol,rtol=0,equal_nan=True)


def receipts():
    m=verify(public=True)
    start=json.loads(START.read_text())
    run=json.loads((ROOT/"first_run.json").read_text())
    assert m["brief_sha256"]==EXPECTED and m["requested"]==BRIEF
    if (REPO/BRIEF).exists():
        assert sha(REPO/BRIEF)==EXPECTED
    assert m["sealed_utc"]<start["opened_utc"]==run["opened_utc"]<run["first_file_mtime_utc"]
    assert start["manifest_sha256"]==run["manifest_sha256"]==sha(MANIFEST)
    assert m["asof"]==str(END.date())
    for path,n in m["event_counts"].items():
        c=table(path[:-4])
        assert len(c)==n and c.source.str.match(r"^https?://").all()
        assert not c.duplicated(KEY+["date"]).any()
        assert c[KEY+["date","known","source"]].notna().all().all()
        assert (c.date<=c.known).all() and (c.known<=m["asof"]).all()
    replay=table("replay_checks").set_index("comparison")
    assert not replay.index.has_duplicates and set(replay.index)==set(GRIDS)|{"current_state.md","current_state.csv"}
    assert replay.check.eq("PASS").all()
    for name,r in replay.iterrows():
        digest=run["runs"][name+".csv"]["sha256"] if name in GRIDS else sha(ROOT/name)
        assert digest==r.original_sha256==r.replay_sha256
    assert sha(ROOT/"confirmation_timing.csv.gz")==run["runs"]["confirmation_timing.csv.gz"]["sha256"]
    replica=table("replication")
    assert replica.status.eq("PASS").all() and len(replica)==replica.id.nunique()==25
    for name in ("redteam_checks","audit_confirmation"):
        assert table(name).result.eq("PASS").all()
    print("PASS · receipt order, public SHA-256 inputs, calendars and independent audit records")


def check_calendar():
    c=table("lead_calendar.csv.gz")
    v=table("lead_coverage").set_index("series").sort_index()
    assert not c.duplicated(["series","available"]).any()
    assert (c.month<=c.available).all() and (c.available<=str(END.date())).all()
    assert c.direction.isin([-1,0,1]).all() and c.eligible.isin([0,1]).all()
    assert set(c.series)==set(v.index) and set(table("alt_map").series)==set(v.index[v.origin=="alt"])
    same(c.groupby("series").size(),v.n_usable,0)
    same(c.groupby("series").eligible.sum(),v.n_eligible,0)
    same(c.direction.abs().groupby(c.series).sum(),v.n_turns,0)
    now=table("current_state")
    ranked=table("best_by_economy")
    short=table("shortlist")
    ids=set(table("market_map").economy)
    assert ids==set(ranked.economy)==set(now.economy)
    assert ranked.groupby("economy").family.nunique().eq(5).all() and len(ranked)==5*len(ids)
    assert short.status.eq(STUDY).all() and len(short)<=15
    assert not short.duplicated(["economy","series"]).any()
    assert set(zip(short.economy,short.series))==set(zip(now.economy[now.pm_list==1],now.series[now.pm_list==1]))
    assert now.cut.eq(str(END.date())).all() and now.policy_age_days.dropna().ge(0).all()
    for r in now.dropna(subset=["series"]).itertuples():
        h=c[c.series.eq(r.series)].sort_values("available")
        assert h.available.iloc[-1]==r.last_assessment and h.month.iloc[-1][:7]==r.reference_month
        h=h[(h.available>=str((END-pd.Timedelta(days=89)).date()))&h.direction.ne(0)]
        assert len(h)==r.recent_n and h.eligible.sum()==r.recent_eligible_n
        for val,side in [(r.recent_up,1),(r.recent_down,-1)]:
            assert ("" if pd.isna(val) else val)=="|".join(h.available[h.direction.eq(side)])
    print(f"PASS · {len(c):,} release dates, {len(ids)} economy rows per family and {len(short)} shortlisted leads")


def common():
    z={k:table(k) for k in GRIDS}
    counts=table("grid_counts").set_index("grid")
    for name,data in z.items():
        r=counts.loc[name]
        assert data.status.eq(STUDY).all() and len(data)==r.cells
        assert data.p.count()==r.tested and data.p.lt(.05).sum()==r.p_below_05
        assert data.bh10.sum()==r.bh10 and (ROOT/f"{name}.csv").stat().st_size==r.bytes
    a=pd.concat([df[["p","q","bh10"]] for df in z.values()],ignore_index=True)
    # Independent adjustment on rounded public p values. Allow display precision only.
    q=false_discovery_control(a.p.fillna(1).to_numpy(),method="bh")
    same(q,a.q,1e-6)
    np.testing.assert_array_equal(q<=.10,a.bh10)
    print(f"PASS · common BH adjustment on {len(a):,} rows, {a.p.count():,} testable, {a.bh10.sum():,} flags")
    return z


def comparisons(z):
    t=z["turning_point_table"]
    assert not t.duplicated(KEY+["series","period"]).any()
    assert t.groupby(KEY+["series"]).period.nunique().eq(4).all()
    assert (t.n_calendar>=t.n_released).all() and (t.n_released>=t.n_events).all()
    same(t.n_hit/t.n_events,t.hit_rate)
    same(t.n_false/t.n_turns,t.false_alarm)
    assert t.loc[t.n_events.gt(0),"null_hit"].notna().all()
    assert t.loc[t.n_turns.gt(0),"null_false"].notna().all()
    assert t.loc[t.n_events.gt(0),"n_null"].eq(DRAWS).all()
    assert t.lead_min.dropna().ge(30).all() and t.lead_max.dropna().le(270).all()
    for field in ("lead_min","lead_median","lead_max"):
        assert (t[field].notna()==t.n_hit.gt(0)).all()
    for name,keys in [("fx_regime_corr",["pair","driver","regime","freq"]),
                      ("tail_corr",["economy","series","kind","target","window"])]:
        d=z[name]
        assert not d.duplicated(keys).any()
        assert d.n.le(d.n_full).all()
        assert d.loc[d.r.notna(),["fr","null_r","null_fr","fr_diff"]].notna().all().all()
        with np.errstate(divide="ignore",invalid="ignore"):
            same(d.r/np.sqrt(d.r**2+d.var_ratio*(1-d.r**2)),d.fr,5e-4)
        same(d.r-d.r_full,d["diff"],.00065)
        same(d.fr-d.r_full,d.fr_diff,.00065)
        good=d.p.lt(1)
        assert d.loc[good,["lo","hi","fr_lo","fr_hi","fr_diff_lo","fr_diff_hi"]].notna().all().all()
        for col in ["lo","fr_lo","fr_diff_lo","diff_lo"]:
            valid=d[col].notna()
            assert (d.loc[valid,col]<=d.loc[valid,col[:-2]+"hi"]).all()
    g=z["confirmation"]
    assert not g.duplicated(KEY+["proxy","direction","period","desk","series"]).any()
    assert ((g.n_plus<=g.n)&(g.n_hit<=g.n)&(g.n_plus_hit<=g.n_plus)&(g.n_plus_hit<=g.n_hit)).all()
    same(g.n_hit/g.n,g.precision)
    same(g.n_plus_hit/g.n_plus,g.precision_plus)
    assert (g.hit_rate_plus.dropna()<=g.loc[g.hit_rate_plus.notna(),"hit_rate"]).all()
    assert g.loc[g.n_plus.gt(0),"placebo_precision"].notna().all()
    assert g.loc[g.desk.eq("TL1"),"n"].eq(0).all()
    ledger=table("confirmation_timing.csv.gz")
    assert ledger.status.eq(STUDY).all() and (ledger.date<=ledger.known).all()
    assert len(ledger)==table("audit_confirmation").iloc[0].n
    j=z["stabilisation"]
    assert not j.duplicated(["equity","pair","sessions","comparison"]).any()
    assert j.sessions.isin([5,10,20,40]).all() and j.n.le(j.n_raw).all() and j.n_raw.le(j.n_calendar).all()
    assert j.loc[j.n.gt(0),["placebo","obs","p","matched_dates"]].notna().all().all()
    same(j.matched_dates.str.count(r"\|").fillna(-1)+1,j.n,0)
    print("PASS · comparison keys, denominators, controls, directional adjustment and recognition dates")


def gallery(f):
    g=table("charts/event_index")
    assert not g.duplicated(["series","economy","family"]).any() and g.n_months.ge(5).all()
    assert g.status.eq(STUDY).all() and g.file.nunique()==len(g)
    charts={ROOT/p for p in g.file}|{ROOT/"charts"/"regimes"/(r+".png") for r in set(f.regime)}
    assert {p for p in (ROOT/"charts").rglob("*.png") if p.parent.name!="joint"}==charts
    doc=(ROOT/"charts"/"README.md").read_text()
    for path in sorted(charts):
        assert str(path.relative_to(ROOT/"charts")) in doc
        with Image.open(path) as im:
            assert im.format=="PNG" and min(im.size)>=300
            im.verify()
    study=(ROOT/"study.md").read_text()
    assert study.startswith((ROOT/"prior.md").read_text().strip())
    assert all(f"**{k} · PASS**" in study for k in "abcdefg")
    for src in [*ROOT.glob("*.md"),ROOT/"charts"/"README.md"]:
        for target in re.findall(r"\]\(([^)\s]+)\)",src.read_text()):
            dest=target.split("#",1)[0]
            if dest and not dest.startswith(("http:","https:","../../")):
                assert (src.parent/dest).is_file(), (src.name,dest)
    print(f"PASS · {len(g)} event profiles, {f.regime.nunique()} regime maps, report and local links")


def main():
    if not __debug__:
        raise RuntimeError("Run without Python -O so all verification assertions execute")
    from export_joint import restore
    restore(legacy_only=True)
    receipts()
    check_calendar()
    z=common()
    comparisons(z)
    gallery(z["fx_regime_corr"])


if __name__=="__main__":
    main()
