"""Audit the published records, walk, clocks and scenario outputs, without network access."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import re

import numpy as np
import pandas as pd

from lean_engine import KEY
from update_week import SPECS, update

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "tables"
CACHE = ROOT / ".cache"
CUTOFF = pd.Timestamp("2026-12-26T04:55Z")


def read(stem):
    return pd.read_csv(TABLES / f"{stem}.csv")


def close(x,y,atol=1e-7):
    assert np.isclose(x,y,rtol=2e-7,atol=atol,equal_nan=True), (x,y)


def fdr_and_scores():
    tests = read("placebo")
    assert len(tests)==215 and set(tests.draws)=={10000}
    assert not tests.duplicated(KEY+["case"]).any()
    # Recalculate adjusted p from the largest rank backwards.
    ordered = tests.sort_values("p_shuffle", ascending=False)
    cap = 1.
    for k,row in enumerate(ordered.itertuples()):
        assert row.p_shuffle > 0
        cap = min(cap, row.p_shuffle*len(tests)/(len(tests)-k))
        close(cap,row.q)
        assert row.pass_10pct == (row.q<=.1)
    dates = read("thin_cases")
    wanted = tests[(tests.case!="full") | (tests.n<=10)]
    assert len(wanted) == dates.groupby(KEY+["case"]).ngroups
    assert not dates.duplicated(KEY+["case","time_utc"]).any()
    for _, d in dates.groupby(KEY+["case"]):
        assert len(d)==d.n.iloc[0] and d.right.sum()==d.hits.iloc[0]
        assert np.array_equal((d.direction*d.surprise>0).astype(int), d.right)
    scores = read("scores").set_index(KEY+["run","part"])
    assert scores.index.is_unique
    grades = read("grades").set_index(KEY)
    assert set(grades[grades.grade.eq("A")].reset_index().query(
        "benchmark=='consensus'").release)=={"us_chicago","us_dallas"}
    for key,g in grades.iterrows():
        for sample in ["all","ex2020_21"]:
            full = scores.loc[key+(sample,"full")]
            first = scores.loc[key+(sample,"first")]
            second = scores.loc[key+(sample,"second")]
            for col in ("eligible","n","hits","wrong","ties","big_right","big_wrong"):
                assert full[col]==first[col]+second[col]
            assert full.n==full.hits+full.wrong+full.ties
            if full.eligible:
                assert full.above+full.below+full.exact==full.eligible
                close(full.gain, full.mae_base-full.mae_adjusted,atol=2e-7)
            if sample=="all" and key[-1]!="unbiased":
                expected = ("D" if full.hits<full.wrong else
                    "C" if full.n<20 or min(first.n,second.n)<5 else
                    "CBA"[int(first.gain>0 and second.gain>0)+int(g.q<=.10)])
                assert g.grade==expected, (key,g.grade,expected)
    walk = read("walk")
    assert not walk.duplicated(KEY+["time_utc"]).any()
    assert (pd.to_datetime(walk.time_utc,utc=True)<=CUTOFF).all()
    for key,h in walk.groupby(KEY):
        h = h.sort_values("time_utc")
        f = scores.loc[key+("all","full")]
        active = h.lean.ne(0)
        assert len(h)==f.eligible and active.sum()==f.n
        assert (np.sign(h["raw"].where(h["raw"].abs()>.5*h.rule_sd,0))==h.lean).all()
        np.testing.assert_allclose(h.correction,h.raw.where(active,0),rtol=2e-7)
        assert f.hits==(h.lean*h.surprise>0).sum()
        big = h.surprise.abs()>=h.sd
        assert f.big_right==((h.lean*h.surprise>0)&big).sum()
        assert f.big_wrong==((h.lean*h.surprise<0)&big).sum()
        close(h.surprise.abs().mean(),f.mae_base)
        close((h.surprise-h.correction).abs().mean(),f.mae_adjusted)
        assert h.loc[~active,"p"].isna().all()
        for side,d in h[active].groupby("lean"):
            prior = (side*d.surprise>0).astype(int).cumsum().shift(fill_value=0)
            n = np.arange(len(prior))
            np.testing.assert_array_equal(n,d.prior_calls)
            np.testing.assert_allclose((1+prior)/(2+n),d.p,rtol=2e-7)
    print(f"Checked {len(walk):,} eligible decisions, {len(scores)} score rows, "
          f"{len(tests)} pooled tests and {len(dates)} small-case rows.")


def records_and_scenarios():
    def bad(s):
        raise ValueError(s)
    leans, index = [json.loads((ROOT / f).read_text(), parse_constant=bad)
                    for f in ("leans.json","codex_research.json")]
    assert len(leans)==11 and {r["release"] for r in leans}==set(SPECS)
    calendar = read("calendar").set_index("release")
    scores = read("scorecard").set_index(KEY)
    assert calendar.index.is_unique and scores.index.is_unique
    required = set("release time_utc consensus lean p n hits grade market inputs as_of".split())
    for row in leans:
        assert required.issubset(row)
        rid = row["release"]
        assert pd.Timestamp(row["as_of"])==CUTOFF
        assert pd.Timestamp(row["time_utc"])==pd.Timestamp(calendar.loc[rid,"time_utc"])
        assert pd.Timestamp(row["time_utc"])==pd.Timestamp(row["time_sgt"])
        assert pd.Timestamp(row["time_utc"])>CUTOFF
        assert all(pd.Timestamp(i["time_utc"])<=CUTOFF for i in row["inputs"])
        assert len(row["rules"])==3 and row["reference"]==SPECS[rid][0]["name"]
        assert row["lean"]==("not tested" if rid.startswith("kr_") else "none") and row["p"] is None
        if rid.startswith("kr_"):
            assert row["consensus"] is None and "seasonal" in row
        else:
            close(row["consensus"],calendar.loc[rid,"consensus"])
        rebuilt = update(rid)
        assert rebuilt["lean"]==row["lean"]
        for i,(obj,r) in enumerate(zip(row["rules"],rebuilt["rules"],strict=True)):
            name = SPECS[rid][i]["name"]
            s = scores.loc[(rid,"consensus",name)]
            assert obj["model"]==r["model"]==name
            assert obj["grade"]==r["grade"]==s.grade
            assert obj["mechanical"]==r["direction"]==s.direction
            assert obj["hits"]==s.hits and obj["n"]==s.n
            if not i:
                for key in ("n","hits","grade","market"):
                    assert obj[key]==row[key]
            if obj["p"] is not None:
                close(obj["p"], (obj["side_hits"]+1)/(obj["side_n"]+2))
                close(obj["p"], r["p"])
            else:
                assert r["p"] is None
        for alt in row["checks"]:
            assert pd.Timestamp(alt["snapshot_utc"])<=CUTOFF
            assert update(rid,alt["value"])["lean"]==row["lean"]
    for entry in index:
        assert set("topic headline n base_rate caveat assets as_of grade why_rejected".split()) == set(entry)
        assert entry["grade"] in "ABCD" and entry["n"]>0 and entry["assets"]
        assert datetime.fromisoformat(entry["as_of"]).date()==CUTOFF.date()
    assert len(set(item["topic"] for item in index))==len(index)
    for release, i, low, high in [
        ("kr_cpi",0,2.4,2.7),("kr_exports",0,93.2,97.5),("jp_ip",0,-.4,1.4),
        ("us_chicago",2,50.6,54.7),("us_dallas",1,-8.3,.3)]:
        for value, side in ((low,"above"),(high,"below"),((low+high)/2,"none")):
            assert update(release,survey=value)["rules"][i]["direction"]==side
    for survey, a, b in [(55.9,20.9,21.),(56.6,29.5,29.6)]:
        for d,side in [(a,"below"),(b,"none"),(200.,"none")]:
            assert update("us_chicago",survey,d)["rules"][2]["direction"]==side
    for case in read("chicago_scenarios").itertuples():
        d = None if pd.isna(case.dallas_scenario) else case.dallas_scenario
        m = update("us_chicago",case.survey,d)["rules"][2]
        close(m["adjusted"],case.forecast)
    print(f"Checked {len(leans)} live records, every primary and secondary direction, "
          f"{len(index)} research items and the two-sided survey and Dallas cutoffs.")


def attribution():
    """Reconcile the frozen call dates and today's single-input sensitivities."""
    x = read("regional_inputs")
    hist = read("walk")
    live = read("live_models")
    assert not x.duplicated(["release","model","series"]).any()
    for (release, model), group in x.groupby(["release","model"]):
        calls = hist[(hist.release == release) & (hist.model == model) &
                     (hist.benchmark == "consensus") & (hist.lean != 0) &
                     (hist.components == len(group))].set_index("period")
        now, = live[(live.release == release) & (live.model == model) &
                    (live.benchmark == "consensus")].itertuples()
        for row in group.itertuples():
            lost = [] if pd.isna(row.lost_call_periods) else row.lost_call_periods.split()
            assert len(set(lost)) == len(lost)
            assert row.complete_calls == len(calls) == row.retained + len(lost)
            assert row.complete_down == (calls.lean < 0).sum()
            assert row.down_retained == row.complete_down - (calls.loc[lost].lean < 0).sum()
            close(row.live_gate, now.rule_sd/2)
            if pd.isna(row.input_z):
                assert row.series == "dallas" and pd.isna(row.live_raw_without)
                continue
            n = group.input_z.count()
            pulse = (group.input_z.sum() - row.input_z) / (n - 1)
            close((row.target_mean + row.target_sd * pulse - now.base)/4, row.live_raw_without)
    assert set(x[(x.live_raw_without >= -x.live_gate)].series) == {"philly"}
    print(f"Checked {len(x)} regional input sensitivities against original calls and live means.")


def times():
    clocks = read("input_clocks")
    assert (clocks.min_lead_hours>0).all()
    assert (pd.to_datetime(clocks.last_input, utc=True) <= CUTOFF).all()
    known = read("regional_clocks")
    assert (pd.to_datetime(known.print_asof_utc,utc=True)>pd.to_datetime(known.release_utc,utc=True)).all()
    k = known[known.survey_available]
    assert (pd.to_datetime(k.forecast_asof_utc,utc=True)<pd.to_datetime(k.release_utc,utc=True)).all()
    if not (CACHE / "ledger.csv").exists():
        return
    logs = pd.read_csv(CACHE / "ledger.csv", low_memory=False)
    hours = (pd.to_datetime(logs.time_utc_target, utc=True) - pd.to_datetime(logs.time_utc, utc=True)).dt.total_seconds()/3600
    assert hours.gt(0).all()
    assert pd.to_datetime(logs.time_utc,utc=True).le(CUTOFF).all()
    assert hours[logs.release.eq("us_chicago") & logs.model.isin(["east","regions"])].gt(96).all()
    assert hours[logs.model.eq("adp")].gt(120).all() and hours[logs.model.eq("adp")].le(336).all()
    assert not logs.duplicated(KEY+["series","period"]).any()
    print(f"Checked {len(logs):,} input uses against the cutoff, target and special lead times.")


def documents():
    for md in ROOT.glob("*.md"):
        src = md.read_text()
        for url in re.findall(r"\]\(([^)]+)\)",src):
            if not url.startswith(("https:","http:","#")):
                assert (ROOT / url.split("#")[0]).exists(), (md,url)
        cols = None
        for line in src.splitlines():
            if line.startswith("|"):
                cols = cols or line.count("|")
                assert cols==line.count("|"), (md,line)
            else:
                cols=None
    assert sum(line.startswith("|") for line in (ROOT/"brief.md").read_text().splitlines())==13
    print("Checked relative links and Markdown tables.")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--replay", type=Path, help="Optional independent engine CLI output directory")
    args = p.parse_args()
    fdr_and_scores()
    records_and_scenarios()
    attribution()
    times()
    if args.replay:
        for name in ("scores","grades","placebo","calibration","thin_cases"):
            pd.testing.assert_frame_equal(read(name),pd.read_csv(args.replay / (name+".csv")),
                                          check_dtype=False,rtol=1e-7,atol=1e-8)
        print("Standalone engine results match.")
    documents()
