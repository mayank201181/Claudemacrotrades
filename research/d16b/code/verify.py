"""Offline reconciliation of the three verdicts, their denominators and published evidence."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import false_discovery_control

import jgb_verify
import jobs_verify
import gold_verify
import path_verify

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("jgb", "jobs", "gold")
BRIEF = "fc978abb3b411699232f76b1abb4709a382d7446a4a80da0d65f55ebc7903fcf"


def read(name, **opts):
    return pd.read_csv(ROOT/(name+".csv"), **opts)


def doc(name):
    return json.loads((ROOT/(name+".json")).read_text())


def check_joint():
    # Derive inputs from each computation independently of the three editorial records.
    j = read("jgb_chance").iloc[0]
    u, g = doc("jobs_chance"), doc("gold_chance")
    joint = read("joint_chance")
    assert j.draws == u["draws"] == g["draws"] == 20_000
    assert joint.draws.eq(j.draws).all() and joint.topic.tolist() == [1, 2, 3]
    raw = [(j.raw_exceed+1)/(1+j.draws), u["p_raw"], g["raw"]["all"]["p"]]
    search = [(j.search_exceed+1)/(1+j.draws), u["p_search"], g["search"]]
    q = false_discovery_control(search, method="bh")
    for x in [*raw, *search, g["raw"]["beats"]["p"]]:
        assert 0 < x <= 1 and abs(x*(1+j.draws)-round(x*(1+j.draws))) < 1e-8
    for col, vals in [("p_raw",raw), ("p_search",search), ("q_bh",q)]:
        np.testing.assert_allclose(joint[col], vals, rtol=0, atol=1e-12)
    assert joint.fdr_pass.tolist() == (q <= .10).tolist()
    fresh = read("jgb_fresh").set_index("sample")
    diff = fresh.loc[["JP5","JP20","JP10 history"], "lift"].mean()
    match = read("jgb_matches").groupby("hike").excess.mean()
    fresh_sign = "agree" if diff > 0 else "reverse" if diff < 0 else "mixed"
    assert joint.fresh.tolist() == [fresh_sign, u["fresh"], g["fresh"]]
    assert joint.matched.tolist() == [match.mean()>0, u["matched"], g["matched"]]
    digest = doc("codex_research")
    assert isinstance(digest, list) and len(digest)==3
    keys = {"topic","headline","n","base_rate","caveat","assets","as_of","why_rejected","grade"}
    for i, (key, item) in enumerate(zip(NAMES,digest)):
        row = joint.iloc[i]
        meta = doc(key)
        assert set(item)==keys and all(item[f] and item[f]==meta[f] for f in keys)
        assert item["topic"]==i+1 and item["n"]==[8,13,24][i]
        assert item["as_of"]=="2026-12-30" and isinstance(item["assets"], list)
        assert meta["fresh"]==row.fresh and meta["matched"]==row.matched
        assert meta["draws"]==row.draws and meta["p_raw"]==raw[i] and meta["p_search"]==search[i]
        passed = sum([bool(row.matched),bool(search[i]<.05),bool(q[i]<=.10)])
        expected = ("D" if row.fresh=="reverse" else "C" if row.fresh!="agree" else
                    {3:"A",2:"B",1:"C",0:"C"}[passed])
        assert row.grade == item["grade"] == expected
    print("All three grades and the BH adjustment reconcile to the individual search probabilities.")


def check_details():
    jp = read("jgb_sessions")
    assert jp.hike.nunique()==8
    for tab in (jp, read("jgb_sales")):
        turn = tab.date.str[:4]!=tab.prior.str[:4]
        assert turn.sum()==1
        assert tab.dec_bp.notna().equals(turn) and tab.jan_bp.notna().equals(turn)
        assert tab.loc[turn,"dec_bp"].eq(0).all()
        assert tab.loc[turn,"jan_bp"].equals(tab.loc[turn,"bp"])

    for flag, n, wins in [("ten",303,155),("regular",237,119)]:
        others = jp.loc[~jp[flag],"hit"]
        assert (others.size, others.sum()) == (n,wins)
    latest = read("jgb_today").iloc[0]
    legs = read("jgb_lookbacks")
    annual = legs[legs.role.eq("published range")]
    assert (annual.low.min(),annual.high.max(),annual.last_pct.iloc[-1]) == (latest.low,latest.high,latest.level)
    assert annual["last"].iat[-1] == latest["last"] and annual.year.tolist()==[2025,2026]
    assert annual.observations.sum()==242
    assert (legs["first"].str[:4] == legs["last"].str[:4]).all()
    pairs = read("jgb_matches")
    for k in ("case","control"):
        a = legs[legs.role.eq(k)].groupby("anchor")
        z = pairs.set_index("date" if k=="case" else "control").sort_index()
        at_high = a.last_pct.last().eq(a.high.max())
        assert at_high.equals(z["high" if k=="case" else "control_high"])
    quote = read("jgb_market_quote").iloc[0]
    assert quote.status=="current" and quote.source_id=="naver:jgb" and quote.observation_date>latest["last"]
    assert jp.date.max() < quote.observation_date and latest.sale=="2027-01-05"
    early = read("jobs_early")
    assert early.nfp_first_check.all() and len(early)==83 and early.complete.sum()==75
    assert early.loc[early.ahe_sign_check.eq(False),"date"].tolist()==["2006-10-06"]
    assert (early.eligible.sum(),early.case.sum())==(30,6)
    assert (early.loc[early.case,"gross_128"].count(),early.loc[early.case,"gross_128"].gt(0).sum())==(3,3)
    jobs = read("jobs_events")
    rolls = read("jobs_rolls")
    assert not rolls.date.duplicated().any() and rolls.unique_ids.eq(1).all()
    assert rolls.loc[rolls["sample"].eq("earlier"), "date"].tolist()==early.loc[early.case,"date"].tolist()
    tu = rolls.loc[rolls["sample"].eq("primary")].reset_index(drop=True)
    assert tu.date.equals(jobs.date) and tu.through.equals(jobs.intraday_next_date)
    assert np.allclose(tu.first_id,jobs.TU_ID) and np.allclose(tu.strip_next_128,jobs.next)
    assert (tu.strip_next_128*jobs.sign>0).sum()==7
    assert tu.loc[tu.last_id.isna(),"through"].tolist()==["2017-07-10"]
    for c in ("independent_roll_128","strip_roll_128_assumed"):
        assert tu[c].isna().equals(tu.last_id.isna()) and tu[c].dropna().eq(0).all()
    assert tu.first_id.eq(tu.last_id).sum()==12
    assert (jobs.first5_gross.sum(),jobs.signed.sum())==(58.5,67.5)
    assert (jobs.delay_net.gt(0).sum(),jobs.delay_net.median(),jobs.delay_net.sum())==(6,-1.75,4.25)
    assert jobs.TY_against.gt(0).sum()==9 and jobs.FV_against.count()==4
    assert (jobs.basket_against.count(),jobs.basket_against.gt(0).sum())==(13,9)
    dx = read("gold_dx_contracts")
    x = read("gold_cross")
    assert x.date.equals(dx.date) and x.dx_bp.equals(dx.dx_bp)
    assert dx.loc[dx.dx_bp.notna(),"independent_ids"].eq(1).all()
    assert dx.dx_roll_bp_assumed.dropna().eq(0).all()
    for field, total, sign, hits in [("silver_bp",16,-1,11),("silver_supplement_bp",6,-1,5),
                                    ("real5_bp",24,1,16),("basket_bp",24,1,21),("dxy_bp",5,1,5),
                                    ("dx_bp",21,1,17),("slv_bp",24,-1,16)]:
        assert (x[field].count(), (sign*x[field]>0).sum()) == (total,hits)
    supplement = read("gold_silver_gaps").set_index("date")
    missing = x.silver_bp.isna() & x.silver_supplement_bp.isna()
    assert x.loc[missing,"date"].tolist()==supplement.index.tolist()
    assert (supplement.complete_marks.eq(31)==supplement.xag_bp.notna()).all()
    assert np.allclose((supplement.exit/supplement.entry-1)*1e4, supplement.xag_bp, equal_nan=True)
    silver = x.silver_bp.fillna(x.silver_supplement_bp).fillna(x.date.map(supplement.xag_bp))
    assert (silver.count(),silver.lt(0).sum())==(23,17)
    assert silver.isna().equals(x.siH27_bp.notna())
    events = read("gold_events")
    assert events.condition.sum()==48
    mirror = events[(events.headline<0) & (events.prices>0)].m30.dropna()
    assert (len(mirror),mirror.gt(0).sum())==(25,14)
    p = read("gold_paths")
    fixed = p[p.late_spot_exit_1030.isna()].late_exit_net
    assert fixed.count()==23 and fixed.gt(0).sum()==15
    assert np.isclose(fixed.median(),.624,atol=.0005)
    assert np.isclose(fixed.nlargest(2).sum()/fixed.sum(),.896,atol=.0005)
    assert p.roll_next_usd.dropna().eq(0).all()
    print("Current marks, annual legs, supplemental inputs and both delayed-entry calculations reconcile.")


def check_receipts():
    for stem in ("jgb_sources","jobs_sources","gold_sources","additional_sources","forecasts","jgb_market_quote","gold_silver_gaps"):
        a = read(stem)
        assert a.sha256.str.fullmatch("[0-9a-f]{64}").all() and a.url.str.startswith("https://").all()
        assert a.groupby("url").sha256.nunique().eq(1).all()
    f = read("forecasts", dtype=str)
    assert len(f)==20 and not f.duplicated(["field","source"]).any()
    assert (f.groupby("field").forecast.count()==2).all()
    assert (pd.to_datetime(f.snapshot_or_commit_utc,utc=True)<=pd.Timestamp("2026-12-30T15:28:19Z")).all()
    assert f.release_utc.eq(np.where(f.field.str.startswith("ism"),"2027-01-05T15:00:00Z",
                                     "2027-01-08T13:30:00Z")).all()
    cols = ["payrolls_k","unemployment_pct","ahe_mom_pct","ism_headline","ism_prices"]
    pivot = f.pivot(index="source",columns="field",values="forecast")[cols]
    assert pivot.loc["tv"].tolist()==["67","4.1","0.3","55.1","69.3"]
    assert pivot.loc["mfb"].tolist()==["25K","4.1%","0.2%","55.5","68"]
    assert pivot.loc[["fxs","fflive"]].isna().all().all()
    print("Source receipt formats and all 20 dated calendar fields checked.")


def check_files():
    brief = ROOT.parents[1]/"astra_tasks/D16b_confirm_2026-12-30.md"
    assert sha256(brief.read_bytes()).hexdigest()==BRIEF
    assert {p.stem for p in ROOT.glob("*.png")} == set(NAMES)
    report = (ROOT/"verdicts.md").read_text()
    lead = report.split("## Joint decision")[0]
    assert "twelve topics with many splits each" in lead
    for k in NAMES:
        lines = doc(k)["lines"]
        assert len(lines)==3 and all(s in lead for s in lines)
        with Image.open(ROOT/(k+".png")) as img:
            assert img.width >= 1000 and img.height >= 600
            img.verify()
        assert report.count("]("+k+".png)")==1
    for d in (ROOT,ROOT/"rules",ROOT/"code"):
        for path in d.glob("*.md"):
            for target in re.findall(r"\]\(([^)]+)\)",path.read_text()):
                if target.startswith(("https://","http://","#")):
                    continue
                assert (path.parent/target.split("#")[0]).is_file(), (path,target)
    rows = [s.split("|")[1:-1] for s in (ROOT/"completeness.md").read_text().splitlines()
            if re.match(r"^\| [123] \|",s)]
    a = pd.DataFrame([[c.strip() for c in r] for r in rows], columns=["item","test","status","reason"])
    assert not a.duplicated(["item","test"]).any()
    assert a.status.isin(["done","partial","not done"]).all() and a.reason.str.len().ge(8).all()
    assert set(a.item)=={"1","2","3"} and a.groupby("item").size().min()>=20
    assert a.test.eq("Joint 10% false-discovery rate").sum()==3
    for path in ROOT.glob("*.csv"):
        with path.open(newline="") as f:
            reader = csv.reader(f)
            cols = next(reader)
            assert len(set(cols)) == len(cols) and all(len(row)==len(cols) for row in reader),path
    print("Brief hash, local links, three charts, CSV columns and",len(a),"coverage rows checked.")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O so validation assertions are enabled.")
    jgb_verify.main()
    jobs_verify.main()
    gold_verify.check()
    path_verify.check()
    check_joint()
    check_details()
    check_receipts()
    check_files()
