"""Write local C20 research outputs from scored CSVs. No repository or network actions."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from inputs import ASOF
from lean_engine import KEY
from update_week import SPECS

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "tables"
# The primary comparison instrument is fixed per country for legibility.
# Retain the other markets and the raw changes in the CSV tables.
ASSET = {"jp": ("JPY", "60m"), "cn": ("AUD", "60m"), "us": ("TY", "60m"),
         "kr": ("KOSPI", "close"), "in": ("Nifty", "close")}
NAMES = {
    "jp_ip": ("Japan preliminary IP", "% m/m"),
    "jp_retail": ("Japan retail sales", "% y/y"),
    "cn_mfg": ("China manufacturing PMI", "index"),
    "cn_nonmfg": ("China non-manufacturing PMI", "index"),
    "us_chicago": ("Chicago PMI", "index"),
    "us_claims": ("US initial claims", "thousands"),
    "kr_exports": ("Korea exports", "% y/y"),
    "kr_cpi": ("Korea CPI", "% y/y"),
    "in_iip": ("India industrial production", "% y/y"),
    "us_dallas": ("Dallas Fed general activity", "index"),
    "us_goods": ("US advance goods balance", "USD bn"),
}


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k,v in o.items()}
    if isinstance(o, (list,tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.generic):
        o = o.item()
    if o is None or (isinstance(o,float) and not math.isfinite(o)):
        return None
    return o


def iso(v):
    return pd.Timestamp(v).tz_convert("UTC").isoformat().replace("+00:00", "Z")


def table(name):
    return pd.read_csv(TABLES / f"{name}.csv")


def label(v):
    return {1:"above", 0:"none", -1:"below"}[int(v)]


def build():
    week = table("calendar")
    archive = pd.read_csv(ROOT/".cache/events.csv")
    prior = archive[archive.actual.notna()].groupby("release").tail(1).set_index("release")
    checks = table("calendar_checks")
    features = table("live_inputs")
    scores = table("scores")
    outcomes = scores.set_index(KEY + ["run","part"]).sort_index()
    tests = table("placebo")
    tests = tests[tests.case.eq("full")].set_index(KEY)
    now = table("live_models").set_index(KEY)
    direction = table("directions").set_index(KEY+["side"])
    markets = table("market_leans").set_index(KEY + ["asset","horizon"])
    us = table("market_us_directions")
    us = us[us["sample"].eq("full")].set_index(KEY+["asset","horizon","side"])
    levels = table("breakpoints").set_index(KEY)
    ranking = []
    for key, live in now.iterrows():
        whole = outcomes.loc[key + ("all","full")]
        extras = {}
        for tag, run, part in [("early","all","first"),("late","all","second"),("ex","ex2020_21","full")]:
            x = outcomes.loc[key + (run,part)]
            extras.update({f"{tag}_{c}":x[c] for c in ("n","hits","gain")})
        ranking.append({**dict(zip(KEY,key)), "grade":live.grade, "ready_now":live.ready,
            "raw":live.raw, "threshold":live.rule_sd/2, "direction":label(live.lean) if live.ready else "not tested",
            "p_same_side":live.p, "eligible":whole.eligible, "n":whole.n, "hits":whole.hits,
            "ties":whole.ties,"big_right":whole.big_right,"big_wrong":whole.big_wrong,
            "mae_before":whole.mae_base,"mae_after":whole.mae_adjusted,
            "split_after":whole.split,**extras,"brier":whole.brier,
            "p_shuffle":tests.loc[key,"p_shuffle"] if key in tests.index else None, "q":live.q,"why":live.why})
    pd.DataFrame(ranking).to_csv(TABLES / "scorecard.csv", index=False, float_format="%.9g")

    def market(key, side):
        asset, window = ASSET[key[0][:2]]
        idx = key+(asset,window)
        m = markets.loc[idx]
        result = dict(asset=asset,horizon=window,unit=m.unit,polarity=int(m.polarity),
                      basis="Median change signed by rule and asset response. Positive follows the call.",
                      **{k:m[k] for k in ("right_n","right_med","wrong_n","wrong_med","tie_n",
                                          "pre_n","pre_aligned","priced_med","unpriced_med")})
        if side and key[0].startswith("us_"):
            if idx+(label(side),) not in us.index:
                result["same_direction"] = None
                return result
            same = us.loc[idx+(label(side),)]
            result["same_direction"] = {k:same[k] for k in
                ("right_n","right_med","wrong_n","wrong_med","pre_positive","pre_n","ordinary_med",
                 "right_excess_n","right_excess_med","right_excess_positive",
                 "wrong_excess_n","wrong_excess_med","wrong_excess_positive")}
        return result

    def model(key):
        s = outcomes.loc[key+("all","full")]
        m = now.loc[key]
        side = int(m.lean)
        d = direction.loc[key + (side,)] if side and key+(side,) in direction.index else None
        out = dict(model=key[2], grade=m.grade,
            mechanical=label(side) if m.ready else "not tested",
            correction_before_gate=m.raw, half_sd=m.rule_sd/2, applied=m.correction,
            adjusted=m.base + m.correction, p=m.p, side_n=int(d.n) if d is not None else None,
            side_hits=int(d.hits) if d is not None else None, n=int(s.n), hits=int(s.hits), ties=int(s.ties),
            mae_base=s.mae_base, mae_adjusted=s.mae_adjusted, big_right=int(s.big_right),
            big_wrong=int(s.big_wrong), q=m.q, reason=m.why,
            market=market(key,side))
        if key in levels.index:
            limits = levels.loc[key]
            out["sensitivity"] = {k:limits[k] for k in ("measure","measure_now","benchmark_below_for_up",
                                                          "benchmark_above_for_down","absolute_input_needed")}
        return out

    data = []
    for r in week.itertuples():
        rid = r.release
        keys = [rule["name"] for rule in SPECS[rid]]
        refkey = (rid,"consensus",keys[0])
        rules = [model((rid,"consensus",name)) for name in keys]
        first = rules[0]
        missing = pd.isna(r.consensus)
        active = first["grade"]=="A" and first["mechanical"] in ("above","below") and not missing
        primary = "not tested" if missing else first["mechanical"] if active else "none"
        benchmark = "No archived forecast" if missing else "calendar forecast proxy"
        other = checks[checks.release.eq(rid) & checks.value.notna()]
        record = dict(release=rid, name=NAMES[rid][0], unit=NAMES[rid][1],
            time_utc=iso(r.time_utc), time_sgt=pd.Timestamp(r.singapore).isoformat(),
            period=now.loc[refkey,"period"], consensus=r.consensus, consensus_type=benchmark,
            source=r.source, snapshot_utc=r.snapshot_utc,
            checks=[dict(source=o.source, value=o.value, snapshot_utc=o.snapshot_utc)
                    for o in other.itertuples() if o.source!=r.source],
            last_calendar=r.last, lean=primary, p=first["p"] if active else None, n=first["n"],
            hits=first["hits"], grade=first["grade"], reference=keys[0], market=first["market"],
            inputs=[dict(series=i.series, time_utc=iso(i.time_utc), actual=i.actual, consensus=i.consensus,
                         source=i.source) for i in features[features.release==rid].itertuples()],
            as_of=iso(ASOF), rules=rules)
        record["last_first_print"] = prior.loc[rid,"actual"]
        record["last_released_utc"] = iso(prior.loc[rid,"time_utc"])
        if rid == "us_chicago":
            record["pending"] = [{"series":"dallas","time_utc":iso(week.loc[week.release.eq("us_dallas"),"time_utc"].item())}]
        if missing:
            record["seasonal"] = dict(label="seasonal benchmark only",
                value=now.loc[(rid,"seasonal",keys[0]),"base"],
                rules=[model((rid,"seasonal",name)) for name in keys])
        data.append(record)
    assert len(data)==len(SPECS)==11
    (ROOT/"leans.json").write_text(json.dumps(clean(data),indent=2,ensure_ascii=False,allow_nan=False)+"\n")


if __name__=="__main__":
    build()
