"""Post-run audit of the produced files. No market history, joins or refits."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import timedelta
import json
import math
from pathlib import Path

from c03io import read, require, when
from design import FIELDS, ROOT, assets, cells, digest, registered, REGIMES
from study_inputs import check_tag, save_checks


def same(a, b):
    return math.isclose(float(a), float(b), rel_tol=2e-9, abs_tol=2e-9)


def f(row, key):
    return float(row[key]) if row[key] else None


def family_size(rows, split):
    # Sort the written two-sided p values. Undefined tests use their slot at 1.
    n = len(rows)
    values = [f(row, split+"_p") for row in rows]
    ranked = sorted((1. if p is None else p, i) for i,p in enumerate(values))
    best = 1.
    tested = 0
    for j in range(n-1, -1, -1):
        p, i = ranked[j]
        best = min(best, p*n/(j+1))
        q = f(rows[i], split+"_q")
        if values[i] is None:
            require(q is None, "Untestable p has q")
            continue
        tested += 1
        require(same(q, best), f"Wrong {split} q, index {i}")
    return tested


def check_gates(r):
    a, b = f(r,"is_p"), f(r,"oos_p")
    n, m = int(r["is_n"]),int(r["oos_n"])
    require(n + m == int(r["drift_n"]), "Split count")
    if n+m:
        for key in ("extend_share","aligned_mean"):
            weighted = n*(f(r,"is_"+key) or 0.) + m*(f(r,"oos_"+key) or 0.)
            require(same(weighted/(n+m),r[key]), "Mean pooling")
    for prefix, size in (("is_",n),("oos_",m)):
        require(size>=8 or r[prefix+"p"]=="", "Tiny sample tested")
        matched = int(r[prefix+"matched_n"])
        require(0 <= matched <= size, "Illegal match count")
        if size:
            require(same(matched/size,r[prefix+"matched_share"]), "Coverage fraction")
        if r[prefix+"placebo_p"]:
            count = 2000*float(r[prefix+"placebo_p"])
            require(same(count,round(count)) and 1<=round(count)<=2000, "Placebo denominator")
    dev = f(r,"is_aligned_mean") or 0.
    test = f(r,"oos_aligned_mean") or 0.
    direct = a is not None and b is not None and dev*test > 0
    matched = int(r["oos_matched_n"])
    tail = f(r,"oos_placebo_p")
    control = (matched >= 8 and 5*matched >= 4*m and dev*(f(r,"oos_matched_mean") or 0.)>0
               and tail is not None and tail < .05)
    require(int(r["holdout_same_sign"]) == int(direct), "Direction flag")
    require(int(r["beats_placebo"]) == int(control), "Control flag")
    label = ("TRADABLE DRIFT" if direct and float(r["oos_q"]) < .1 and control
             else "WATCH" if direct and max(a,b)<.10 else "NONE")
    require(label == r["label"], f"Invalid decision {r['event']} {r['regime']} {r['asset']}")
    require(r["panel"] != "pre_only" or int(r["n_raw"])==int(r["n_raw_pre"]), "Loose quote in strict row")


def table(path):
    spec = registered()
    drift = []
    d0 = {}
    labels = Counter()
    seen = set()
    endpoints = Counter()
    changes = defaultdict(dict)
    with path.open(encoding="utf-8-sig",newline="") as stream:
        for r, cell in zip(csv.DictReader(stream),cells(),strict=True):
            key = tuple(r[k] for k in FIELDS)
            require(key == tuple(str(k) for k in cell), "Candidate record mismatch " + str(key))
            require(key[:4] not in seen, "Duplicate primary key")
            seen.add(key[:4])
            labels[r["label"]] += 1
            for k in ("n","n_raw"):
                require(int(r[k+"_nonzero"]) == int(r[k+"_pos"])+int(r[k+"_neg"]), "Sign partition")
            require(int(r["event_n"]) >= int(r["n_raw"]) >= int(r["n"]) >= 0, "Impossible counts")
            require(int(r["n_raw"]) == int(r["n_raw_nonzero"])+int(r["n_at_consensus"]), "Zero partition")
            if r["panel"] == "pre_only":
                require(r["n"]==r["n_pre"] and r["n_raw"]==r["n_raw_pre"], "Strict sample mismatch")
            for val in ("hit_rate","r2","r2_step","same_sign_share","hit_rate_raw","same_sign_share_raw",
                        "max_x_weight","max_step_weight","extend_share","is_q","oos_q"):
                require(not r[val] or 0 <= float(r[val]) <= 1, "Out-of-bounds " + val)
            if r["regime"] == "all":
                endpoints[r["window"]] += int(r["event_n"])
            if r["stratum"] in ("all","last_3y","prior_3y"):
                changes[(r["event"],r["asset"],r["window"],r["panel"])][r["stratum"]] = (
                    f(r,"slope_1sd"), f(r,"slope_step"), f(r,"delta_3y_slope_1sd"), f(r,"delta_3y_slope_step"))
            if r["window"]=="D0":
                d0[r["event"],r["asset"],r["regime"]] = r
            if r["window"]=="DRIFT_1_5":
                check_gates(r)
                drift.append(r)
            else:
                require(r["label"]=="DESCRIPTIVE" and not r["oos_q"] and not r["is_p"], "Non-drift label")
    for key, g in changes.items():
        for j in (0,1):
            recent, earlier, delta = g["last_3y"][j],g["prior_3y"][j],g["all"][j+2]
            if recent is None or earlier is None:
                require(delta is None,"Inferred a missing delta")
            else:
                require(same(recent-earlier,delta), "Delta " + str(key))
    checks=[check_tag("final_grid",len(seen),spec["candidates"]),
            check_tag("descriptive_only",labels["DESCRIPTIVE"],spec["candidates"]-spec["drift_family"]),
            check_tag("drift_family",len(drift),spec["drift_family"]),
            check_tag("gate_labels",sum(labels[k] for k in ("NONE","WATCH","TRADABLE DRIFT")),len(drift)),
            check_tag("change_groups",len(changes),spec["candidates"]//len(REGIMES))]
    for split in ("is","oos"):
        n = family_size(drift,split)
        checks.append(check_tag("bh_"+split,len(drift),spec["drift_family"],
                                f"Verified every adjusted p, including {n} defined values"))
    for k in ("NONE","WATCH","TRADABLE DRIFT"):
        checks.append(check_tag("gate_"+k.replace(" ","_").lower(), labels[k],"count","All panels","INFO"))
    return checks, d0, drift, endpoints


def calendar(path, d0, drift):
    payload = json.loads(path.read_bytes())
    t = when(payload["as_of"])
    end = when(payload["through_utc_exclusive"])
    require(t+timedelta(days=14)==end, "Calendar horizon")
    dates, total, exact, quotes = set(),0,0,0
    for rec in payload["events"]:
        e = rec["event"]
        group = (e,rec["release_date"])
        require(group not in dates, "Duplicate target in calendar")
        dates.add(group)
        require(when(rec["as_of"])==t, "Calendar version")
        if rec["release_utc"]:
            d = when(rec["release_utc"])
            require(t <= d < end, "Calendar bounds")
            exact += 1
        else:
            require(t.date().isoformat() <= rec["release_date"] <= end.date().isoformat(), "Date bounds")
        if rec["consensus"] is not None:
            quotes += 1
            require(when(rec["capture_utc"]) <= t, "Future capture")
        if rec["consensus_timing"]=="pre_release":
            require(rec["release_utc"] and d-timedelta(days=7) <= when(rec["capture_utc"]) < d
                    and d-timedelta(days=7) <= when(rec["consensus_commit_utc"]) <= t <= d
                    and when(rec["consensus_repo_created_utc"])<=when(rec["capture_utc"])
                    and when(rec["capture_utc"]).replace(microsecond=0)<=when(rec["consensus_commit_utc"])
                    and when(rec["consensus_event_utc"])==d, "Ineligible pre-release quote")
        require((rec["release_utc"] is None)==rec["date_only"],"Missing date-only flag")
        for extra in ("consensus_alternatives","issuer_confirmation","clock_alternatives",
                      "poll_history","reported_polls","reported_market_pricing"):
            for row in rec[extra]:
                require(when(row.get("capture_utc") or row.get("reviewed_utc"))<=t,"Future report")
        require(set(rec["assets"])==set(assets(e)),"Wrong forward assets")
        regime = rec["current_regime"]
        expected = [(r["asset"],r["regime"]) for r in drift if r["event"]==e and r["label"]=="TRADABLE DRIFT"]
        require(expected==[(r["asset"],r["regime"]) for r in rec["tradable_drift"]],"Missing drift")
        for a, m in rec["assets"].items():
            total += 1
            x = rec["eligible_joint"]
            v = f(d0[e,a,x],"slope_1sd") if x and rec["surprise_1sd"] else None
            require(v==m["expected_move_1sd"],"Swapped joint estimate")
            buckets = (x,regime["policy"],None if regime["vix_stale_days"] else regime["vix_regime"],"all")
            k = next((b for b in buckets if b and int(d0[e,a,b]["n"])>=12 and
                      int(d0[e,a,b]["n_nonzero"])>=5 and d0[e,a,b]["slope_1sd"]),None)
            if not rec["surprise_1sd"]:
                k = None
            require(m["working_regime"]==k, "Wrong fallback")
            require(m["working_move_1sd"]==(f(d0[e,a,k],"slope_1sd") if k else None),"Wrong working estimate")
    n = len(payload["events"])
    return [check_tag("upcoming_unique",len(dates),payload["event_count"]),
            check_tag("upcoming_assets",total,sum(len(list(assets(r["event"]))) for r in payload["events"])),
            check_tag("upcoming_quotes",quotes,n,"Available at forward cutoff","INFO"),
            check_tag("upcoming_timed",exact,n,"Exact or indicated clock in release_utc","INFO")]


def verify(root):
    lock = json.loads((root/"seal.json").read_bytes())
    proof = json.loads((root/"receipt.json").read_bytes())
    checks = read(root/"input_checks.csv")+read(root/"development_checks.csv")
    for files in (lock["methods"],lock["study_files"],lock["source_code"],proof["sha256"]):
        for k, sha in files.items():
            require(digest(root/k)==sha,"Sealed file mismatch "+k)
    require(proof["seal_sha256"]==digest(root/"seal.json"),"Seal file mismatch")
    for name in ("development_drift.csv","development_checks.csv"):
        require(lock["development"][name]==digest(root/name), "Development file mismatch "+name)
    if (root/"holdout.started.json").exists():
        witness = json.loads((root/"holdout.started.json").read_bytes())
        require(all(proof[k]==v for k,v in witness.items()), "Holdout witness changed")
    require(proof["run_type"]=="study" and proof["registration"]==lock["registration"], "Run type")
    from schema import render
    require((root/"upcoming.schema.json").read_text()==render(), "Calendar contract changed")
    require(when(proof["registered_utc"])<=when(lock["development_start_utc"])<=
            when(lock["development_end_utc"])<=when(proof["started_utc"])<=when(proof["ended_utc"]),
            "Study clock order")
    checks.append(check_tag("locks_and_order","verified","verified","Registration, inputs, test code and output"))
    final,d0,drifts,endpoints = table(root/"reaction_table.csv")
    checks.extend(final)
    observed = {r["check"]: r["observed"] for r in checks}
    for h in ("D0","D1","D5","D20"):
        checks.append(check_tag("endpoint_counts_"+h,endpoints[h],int(observed["timing_"+h])))
    for row, saved in zip(drifts, read(root/"development_drift.csv"),strict=True):
        for k, v in saved.items():
            col = k if k in ("event","asset","regime") else "is_"+k
            require(row[col]==v,"Development changed at " + col)
    checks.append(check_tag("preserved_development",len(drifts),proof["drift_family"]))
    checks.extend(calendar(root/"upcoming.json",d0,drifts))
    if (root/"refresh_receipt.json").exists():
        timing = json.loads((root/"refresh_receipt.json").read_bytes())
        require(timing["input_hashes"]==proof["sha256"] and
                timing["schema_sha256"]==digest(root/"upcoming.schema.json"), "Refresh dependency mismatch")
        published = timing["sha256"]==digest(root/"upcoming.json")
        if published:
            require(when(timing["as_of"])>=when(proof["ended_utc"]),"Calendar precedes table")
        checks.append(check_tag("original_forward_snapshot",int(published),1,
                                "A daily refresh is expected to replace the original snapshot","INFO"))
        for variant in ("live","offline"):
            n=timing[variant+"_seconds"]
            checks.append(check_tag("original_refresh_"+variant+"_seconds",n,"<300",
                                    "Wall time including interpreter start","PASS" if 0<n<300 else "FAIL"))
        checks.append(check_tag("refresh_same_clock",timing["equal_events_excluding_feed_names"],
                       timing["live_event_count"],"Equality excluding source-status fields. Changes shown in refresh_receipt.json",
                       "INFO"))
    save_checks(root/"checks.csv",checks)
    print("Verified",len(checks),"checks and coverage disclosures")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    a = p.parse_args()
    verify(a.root)
