"""Offline controls. Run with paths to G1 and G6 checkouts as positional arguments.
For main, omit the arguments and run from the audit checkout at the unchanged base code.
"""
import csv
import inspect
import json
import os
import subprocess
import sys
from collections import Counter
from itertools import product
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import numpy as np
import pandas as pd

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[1]
MAIN = "6ca027b"
FIX = len(sys.argv) > 1
SEED = 20261216
DAY = pd.Timestamp(str(SEED))
NY = "America/New_York"


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).strip()


g1, g6 = (Path(p).resolve() for p in (sys.argv[1:] if FIX else [".", "."]))
paths = [(g1, ["technicals/h4.py", "scripts/trendlabels/trend_stats.py"]),
         (g6, ["drivers_live/build.py", "drivers_live/laggard.py", "flows/build.py"])]
if not FIX:
    assert not any(git(path, "diff", "--name-only", MAIN, "--", *files) for path, files in paths)
# The sibling fix branches own disjoint modules. Put G6 first and load G1 packages explicitly.
sys.path.insert(0, str(g1))
from technicals import h4
from scripts.trendlabels import trend_stats
sys.path.insert(0, str(g6))
from drivers_live import build, laggard
from flows import build as flows
from scripts.freshness import is_session

out = {"g1": git(g1, "rev-parse", "--short", "HEAD") if FIX else MAIN,
       "g6": git(g6, "rev-parse", "--short", "HEAD") if FIX else MAIN}
assert Path(h4.__file__).resolve().is_relative_to(g1)
assert Path(build.__file__).resolve().is_relative_to(g6)


def ledger():
    with (RESEARCH / "g1/carryover.csv").open() as f:
        rows = list(csv.DictReader(f))
    original = list(csv.DictReader(git(g1, "show", MAIN + ":research/c05/audit_findings.csv").splitlines()))
    assert len(rows) == len(original) == len({x["id"] for x in original})
    assert {x["id"]: x["severity"] for x in original} == {x["c05_id"]: x["severity"] for x in rows}
    assert all(x["assessment"] and x["check"] for x in rows)
    out["C05"] = Counter(x["main_status"] for x in rows)


def hourly():
    # Start from valid session opens, then add every possible closed-hour contaminant.
    end = DAY.tz_localize("UTC")
    span = pd.date_range(end=end, periods=52*7*24, freq="h")
    rng = np.random.default_rng(SEED)
    raw = pd.DataFrame(rng.random((len(span), 4)) + 1, index=span,
                       columns=["open", "high", "low", "close"])
    expected = {}
    for stamp in span:
        ny = stamp.tz_convert(NY)
        if ny.weekday() == 5 or (ny.weekday() == 4 and ny.hour >= 17) or (ny.weekday() == 6 and ny.hour < 17):
            continue
        # Next regular boundary strictly after an on-hour start.
        boundary = stamp + pd.Timedelta(hours=4 - ((ny.hour - 17) % 4))
        if boundary <= end:
            expected[boundary] = stamp
    def bars(frame, fx):
        opts = {"fx": fx} if "fx" in inspect.signature(h4.four_hour).parameters else {}
        return h4.four_hour(frame, end, **opts)
    result = bars(raw, True)
    mismatches = sum(t not in result.index or result.at[t, "close"] != raw.at[s, "close"]
                     for t, s in expected.items())
    offset = DAY.tz_localize(NY).replace(hour=12, minute=30).tz_convert("UTC")
    half = raw.head(1).set_axis([offset])
    equity = h4.four_hour(half, offset + pd.Timedelta(hours=5))
    out["G1-01"] = {"expected_bars":len(expected), "missing_or_wrong_close":int(mismatches),
                    "extra_labels":len(set(result.index) - expected.keys()),
                    "equity_offset_grid_hour_NY":equity.index[0].tz_convert(NY).hour}
    # Independent of the live sample, check both sides of the local expiry.
    local = DAY.tz_localize("Asia/Bangkok")
    prior = local - pd.Timedelta(days=1) + pd.Timedelta(hours=17)
    opts = {"asset_id":"SET"} if "asset_id" in inspect.signature(h4.is_current).parameters else {}
    out["G1-02"] = {label:bool(h4.is_current("equities", local+pd.Timedelta(hours=h),prior,prior,**opts))
                    for label,h in (("current_before_bell",16),("current_after_bell",18))}
    # Forced refusal, no remote calls or actual credentials.
    fail = HTTPError("https://example.invalid",403,"synthetic detail",{},None)
    with patch.object(h4.urllib.request,"urlopen",side_effect=fail) as mock, patch.object(h4.time,"sleep"):
        doc = h4.build(now=end,assets=[dict(id="EURUSD")],workers=1)
        out["G1-09"] = {"attempts":mock.call_count, "blocked":doc["errors"]["EURUSD"]=="source_blocked",
                        "exposes_detail":"synthetic detail" in json.dumps(doc)}


def flat():
    seq = [dict(date=DAY+pd.Timedelta(days=i),primary=p,short=1,level=1,ma5=1,ma20=1,ma35=1,spread_atr=1)
           for i,p in enumerate((-1,0,-1,1,-1))]
    result = trend_stats.stats(seq, "rates")
    out["G1-08"] = {"completed_episodes":result["episodes"], "realignments":result["realigned"],
                    "flips":result["flipped"], "flat_suppressed":trend_stats.stats(seq[:2],"rates") is None,
                    "zero_native_bp":trend_stats._gap(dict(ma5=1,ma35=0),1) is not None,
                    "zero_denominator_fx":trend_stats._gap(dict(ma5=1,ma35=0),0) is not None}


def dependence():
    # Stress the upgrade premise on aggregate counts only. No board or ranking.
    base = Path(os.environ.get("C06_CACHE", RESEARCH.parents[2]/"data")) / "technicals"
    index = json.loads((base/"indicators.json").read_text())
    shards = {s["id"]:json.loads((base/"indicator-studies"/(s["id"]+".json")).read_text())
              for s in index["studies"]}
    assert all(v["build_id"] == index["build_id"] for v in shards.values())
    out["G1-13"] = {}
    for frame, status in (("D","status"),("W","weeklyStatus")):
        n = Counter()
        for a in index["assets"]:
            if a[status] != "fresh":
                continue
            votes = Counter()
            for study in index["studies"]:
                state = shards[study["id"]]["rows"][a["id"]][frame][1]
                votes[study["family"]] += (state == "bull") - (state == "bear")
            c = index["confluence"][frame][a["id"]]
            net = c["bull_raw"] - c["bear_raw"]
            assert sum(votes.values()) == net
            if net:
                n["directional"] += 1
                n["opposite"] += any((net-v)*net < 0 for v in votes.values())
                n["flat_or_opposite"] += any((net-v)*net <= 0 for v in votes.values())
            else:
                n["initially_flat"] += 1
        out["G1-13"][frame] = n


def scan():
    days = pd.bdate_range(end=DAY,periods=7)
    for n, sample in enumerate(([1.5], [1.5,1.25])):
        held={str(days[-2].date()):{"S|1":[1.] * 5},str(days[-1].date()):{"S|1":sample}}
        levels, counts=laggard.rate_series(held,"S",1)
        out["G6-02-"+str(n)]={"today_published":DAY.date() in levels,
                              "own_count":int(counts.get(DAY.date(),0))}
    prior = DAY.tz_localize("UTC")-pd.Timedelta(days=1)
    bars = dict(timestamp=[int((prior+pd.Timedelta(hours=6)).timestamp())],indicators={"quote":[{"close":[1.]}]})
    out["G6-06"] = {}
    for k, meta in {"missing":{}, "wrong_symbol":{"symbol":"^GSPC","dataGranularity":"60m"},
                    "wrong_interval":{"symbol":"^N225","dataGranularity":"1d"},
                    "valid":{"symbol":"^N225","dataGranularity":"60m"}}.items():
        price=build.hourly_session_close({**bars,"meta":meta},"NKY",prior.date(),prior+pd.Timedelta(days=1))
        out["G6-06"][k+"_accepted"] = price is not None
    tests=list(product((-1,0,1),(-.3,-.29,0,.29,.3)))
    errors=0
    for x, y in tests:
        bits=build.regime({"rates":[dict(chg_1m=x,usd_1m=y,ccy="S")]})["bits"]
        expected=[] if not x or abs(y)<.3 else ["rates-led vs S" if x*y>0 else "against rates vs S"]
        errors += bits != expected
    out["G6-10"]={"cases":len(tests), "mismatches":errors}
    trials=failed=0
    # One missing print inside seven rows, six real closes. Enumerate ties and both signs.
    for x in product((1.,2.),repeat=6):
        for sign in (1,-1):
            trials+=1
            obs = pd.Series([*x[:3],np.nan,*x[3:]],index=days)
            actual = laggard.trigger(obs,sign>0)
            directed = [s*sign for s in x]
            triggered = (5*directed[-2]<=sum(directed[:-1]) and 5*directed[-1]>sum(directed[1:])) or directed[-1]>max(directed[:-1])
            failed += int(not actual or (actual["status"]=="TRIGGERED")!=triggered)
    out["G6-15"]={"sparse_cases":trials,"mismatches":failed}


def flow():
    holidays = [d for d in pd.date_range(DAY,periods=52,freq="W-FRI") if not is_session("FX",d.date())]
    weds = pd.Series(1.,index=[d-pd.Timedelta(days=2) for d in holidays])
    thurs = weds.set_axis(weds.index + pd.Timedelta(days=1))
    out["G6-11"]={"closed_fridays":len(holidays),
                  "accepted_weds":len(flows.weekly_close(weds,True)),
                  "accepted_thurs":len(flows.weekly_close(thurs,True))}
    weeks=pd.date_range(end=DAY,periods=13,freq="W-FRI")
    panel=pd.DataFrame({"Japan":range(len(weeks))},index=weeks)
    px=pd.Series(1+np.random.default_rng(SEED).random(len(weeks)),index=weeks)
    old=flows.statistics(panel,{"USDJPY":px,"DXY":px})
    kwargs={"previous":old} if "previous" in inspect.signature(flows.statistics).parameters else {}
    new=px.iloc[3:].drop(weeks[6])
    merged=flows.statistics(panel,{"USDJPY":new,"DXY":new},**kwargs)
    fx=lambda row:row["series"]["Japan"]["fx_pct"]
    out["G6-12"]={"lost_prefix_fx":sum(fx(x) is not None and fx(y) is None for x,y in zip(old[:4],merged[:4])),
                  "lost_prefix_dxy":sum(r["dxy"] is None for r in merged[:3]),
                  "unexpected_internal_fills":sum(fx(merged[i]) is not None for i in (6,7))+int(merged[6]["dxy"] is not None),
                  "overlap_rebased_consistently":all(abs(x["dxy"]-y["dxy"])<1e-8 for x,y in zip(old[7:],merged[7:]))}


if __name__=="__main__":
    for test in (ledger,hourly,flat,dependence,scan,flow):
        test()
    print(json.dumps(out,indent=2))
