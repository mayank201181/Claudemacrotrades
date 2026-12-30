"""Read-only audit of the C09 deliverables from a checkout. Standard library, no raw market data."""
from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
from fractions import Fraction
from functools import lru_cache
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median, quantiles
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
ROWS = 11_350_976
CUT = date.fromisoformat("2026-12-16")
BRIEFS = {
    "C09_confirm_top3_turning_point_leads.md": "2f4a663479391a4d985e6c4a3ad5fd96bdb4084329100e5ad2bfbfc2e82e7794",
    "C09_addendum_odds_map.md": "e9ecb5e1900e4d857700dff693c8d94bff72945d4c211cdf6a8d814e65a31bce",
}
ERAS = ("pre2000", "2000_17", "2018plus")
REGIMES = ("bull", "bear", "hiking", "cutting", "pause", "high_vix", "low_vix")


def equal(x, y):
    if x == y:
        return
    assert math.isclose(float(x), float(y), abs_tol=2e-10, rel_tol=2e-12), (x, y)


def rows(name):
    with (ROOT / (name + ".csv")).open(newline="") as source:
        header = next(csv.reader(source))
        assert len(set(header)) == len(header)
        for fields in csv.reader(source):
            yield dict(zip(header, fields, strict=True))


def keyed(name, *keys):
    result = {}
    for r in rows(name):
        key = tuple(r[k] for k in keys) if len(keys) > 1 else r[keys[0]]
        assert key not in result, (name, key)
        result[key] = r
    return result


def read(name):
    return json.loads((ROOT / (name + ".json")).read_text())


@lru_cache(None)
def sha(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def from_git(revision, name):
    assert re.fullmatch("[0-9a-f]{40}", revision)
    with subprocess.Popen(["git", "show", f"{revision}:research/c09/{name}"],
                          cwd=REPO, stdout=subprocess.PIPE) as process:
        result = hashlib.file_digest(process.stdout, "sha256").hexdigest()
        assert process.wait() == 0
    return result


def check_map(proof, revision=None):
    for name, expected in proof.items():
        path = ROOT / name
        assert path.resolve().is_relative_to(ROOT) and not path.is_symlink()
        assert sha(path) == expected, name
        if revision:
            assert from_git(revision, name) == expected, (revision, name)


def check_seals(history):
    for path, expected in BRIEFS.items():
        assert sha(REPO / "astra_tasks" / path) == expected
    previous, prior_commit = None, None
    for name in ("analysis_start", "analysis_start_v2", "primary_receipt", "grid_receipt",
                 "discovery_receipt", "shortlist_receipt"):
        receipt = read(name)
        now = datetime.fromisoformat(receipt["utc"])
        assert previous is None or now >= previous
        assert datetime.fromisoformat(receipt["committed_utc"]) <= now
        commit = receipt["commit"]
        if history and prior_commit:
            subprocess.run(["git", "merge-base", "--is-ancestor", prior_commit, commit], cwd=REPO, check=True)
        check_map(receipt["sha256"], commit if history else None)
        previous, prior_commit = now, commit
    grid = read("grid")
    check_map(grid["sha256"])
    check_map(read("manifest_b")["protocol_sha256"])
    check_map(read("corrections_b")["kernel"])
    proof = read("opening")
    assert proof["commit"] == prior_commit and proof["shortlist_recorded"] == receipt["utc"]
    assert proof["discovery_receipt"] == sha(ROOT / "discovery_receipt.json")
    assert proof["shortlist_sha256"] == sha(ROOT / "shortlist.csv") == (ROOT / "shortlist.sha256").read_text().split()[0]
    check_map(proof["code"], proof["runner"] if history else None)
    started = datetime.fromisoformat(proof["utc"])
    assert previous < started
    closed = read("opening_receipt")
    assert closed["opened_sha256"] == sha(ROOT / "opening.json")
    for item in ("A3", "A4", "B_questions", "B_projections"):
        phase = closed["phases"][item]
        start, finish = map(datetime.fromisoformat, (phase["start"], phase["end"]))
        assert started <= start <= finish
        started = finish
        check_map(phase["sha256"])
    assert started <= datetime.fromisoformat(closed["closed"])
    if history:
        for a, b in ((prior_commit, proof["runner"]), (proof["runner"], "HEAD")):
            subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=REPO, check=True)
    print("Verified both task hashes, six seals, the opening code and the four closed phases.")


def allocation():
    g = read("grid")
    assert g["cells"] == ROWS and len(g["batches"]) == 16
    info = read("manifest_b")["economies"]
    for name, r in info.items():
        b = hashlib.sha256(("C09|" + name).encode("ascii")).digest()[0]
        assert r == {"first_byte": b, "sample": "HOLDOUT" if b % 2 else "DISCOVERY"}
        assert (name in g["discovery"]) == (b % 2 == 0)
        assert (name in g["reserved"]) == (b % 2 == 1)
    for name in ("signals", "common_signals", "targets"):
        for row in rows(name):
            assert row["economy"] in g["discovery"]
            assert row.get("instrument") not in {"AUDUSD", "USDJPY", "EURUSD"}
    pools = {"even": set(g["discovery"]) - {"USA", "WLD"}, "odd": set(g["reserved"]) - {"EMU"}}
    assert (len(pools["even"]), len(pools["odd"])) == (13, 16)
    candidates = list(rows("shortlist"))
    assert len(candidates) == len({r["cell"] for r in candidates}) == 20
    assert [q["id"] for q in candidates] == [f"Q{i:02}" for i in range(1, 21)]
    countries = defaultdict(set)
    for row in rows("transfer_markets"):
        if row["sample"] in pools:
            countries[row["id"], row["sample"]].add(row["economy"])
    for q in candidates:
        for sample, markets in pools.items():
            assert countries[q["id"], sample] == markets
    for role in ("odd", "early", "AUD", "JPY"):
        panels = [r for r in rows("holdout_surface") if r["role"] == role]
        assert sum(int(r["questions"]) for r in panels) == ROWS - len(candidates)
        for r in panels:
            flow = [int(r[k]) for k in ("questions", "counterpart", "covered", "episodes_observed",
                    "episodes_10_multi_5_blocks_5", "rankable_positive_with_support", "also_positive")]
            assert flow == sorted(flow, reverse=True)
            if flow[-2]:
                equal(flow[-1] / flow[-2], r["same_sign_share"])
    print("Allocation, market coverage and unshortlisted denominators agree.")


def plus_one(null, hurdle):
    return (1 + sum(float(x) + 1e-12 >= float(hurdle) for x in null)) / 1001


def original_three():
    results = keyed("results", "lead")
    assert set(results) == {"L1", "L2", "L3"}
    shifted = list(rows("null_top3"))
    assert [int(r["draw"]) for r in shifted] == list(range(1, 1001))
    selected = read("selection")
    equal(plus_one([r["sum3"] for r in shifted], selected["sum3"]), selected["joint_p"])
    proof, check = read("replay_selection_seal"), read("rotation_check")
    assert not check["pilot"] and check["differences"] == 0
    assert check["audit_sha256"] == sha(ROOT/"audit_rotations.py")
    assert check["selected_rows_sha256"] == proof["private_sha256"]["top.csv"]
    assert check["shifted_inputs_sha256"] == proof["shifted_inputs_sha256"]
    assert check["displacement_count"] == proof["draws"] == len(shifted)
    checks = keyed("rotation_check", "period")
    assert set(checks) == set(proof["matched_events_by_period"])
    for period, r in checks.items():
        assert int(r["period_rows"]) == selected["candidates"]
        assert int(r["cases"]) == proof["matched_events_by_period"][period]
        assert int(r["assignments"]) == len(shifted)*int(r["cases"])
        assert int(r["shifts"]) == len(shifted)*int(r["period_rows"])
        assert 0 <= int(r["positive_lifts"]) <= int(r["draws_with_events"]) <= int(r["shifts"])
        assert 0 <= int(r["false_filter_passes"]) <= int(r["draws_with_alarms"]) <= int(r["shifts"])
    assert sum(int(r["assignments"]) for r in checks.values()) == check["dated_assignments"] == 69_920_000
    assert sum(int(r["shifts"]) for r in checks.values()) == check["shifts"] == 14_840_000
    assert check["all_rows_with_identity"] == check["shifts"]+proof["period_rows"]
    print("Full C08 shift and assignment counts reconcile to the sealed replay digests.")
    assigned = [r for t in ("untouched", "crosscountry") for r in rows(t) if r["label_test"] == "True"]
    assert sorted(r["lead"] for r in assigned) == sorted(results)
    for k, r in results.items():
        group = [e for e in rows("episodes") if e["lead"] == k]
        n = len(group)
        fired = [e for e in group if e["hit"] == "1"]
        releases = {e["release"] for e in fired}
        assert all(30 <= int(e["days"]) <= 270 for e in fired)
        assert len(releases) == len(fired) == int(r["n_distinct_releases"]) == int(r["hits"])
        assert n == int(r["n_episodes"]) and sum(int(e["events"]) for e in group) == int(r["n_events"])
        equal(len(fired)/n, r["hit_rate"])
        equal(sum(float(e["matched"]) for e in group)/n, r["matched"])
        rank = "score_" + k[-1]
        p = plus_one((d[rank] for d in shifted), selected[k]["score"])
        equal(p, r["selection_rank_p"])
        sample = next(t for t in assigned if t["lead"] == k)
        assert sample["sample"] == r["transfer_sample"] == ("early" if k == "L2" else "pooled")
        for v in ("n_episodes", "n_events", "hits", "matched", "hit_rate", "lift_pp", "n_time_blocks"):
            equal(r["transfer_" + v], sample[v])
        assert p >= .05 and float(r["rw_p"]) < .1 and float(sample["lift_pp"]) <= 0
        assert r["legacy_label"] == "NO EDGE" and r["retrospective_grade"] == "C"
        assert 2 * int(r["agree"]) > int(r["neighbours"]) >= 5
        for period in ERAS:
            start = "b_" + period + "_"
            assert int(r[start + "n_episodes"]) >= 2 and int(r[start + "multiyear"]) >= 1
            assert float(r[start + "lift_pp"]) > 1e-10
    forwards = keyed("forward", "lead", "leg", "sessions")
    assert len(forwards) == 15
    for row in forwards.values():
        assert int(row["n_alarms"]) == int(row["n_alarm_hits"]) + int(row["n_false_alarms"])
        assert int(row["n_matched"]) + int(row["n_unmatched"]) == int(row["n_eligible"])
        equal(float(row["matched_median"]) - float(row["control_median"]), row["median_delta"])
        equal(100 * (float(row["matched_directional_share"]) - float(row["control_directional_share"])),
              row["directional_delta_pp"])
    traces = keyed("alarm_dates", "lead", "first_release")
    for k in results:
        alarms = [r for (lead, _), r in traces.items() if lead == k]
        sample = next(r for r in forwards.values() if r["lead"] == k)
        totals = Counter(a["alarm"] for a in alarms)
        assert len(alarms) == int(sample["n_fresh"])
        assert sum(int(a["turns"]) for a in alarms) == int(sample["n_turns"])
        assert totals["no_phase"] == int(sample["n_no_phase"])
        assert totals["incomplete"] == int(sample["n_no_support_after_phase"])
        assert totals["hit"] == int(sample["n_alarm_hits"])
        assert totals["false"] == int(sample["n_false_alarms"])
        pairs = [(e["release"], e["event"]) for e in rows("episodes") if e["lead"] == k and e["release"]]
        rebuilt = [(d, t) for a in alarms if a["a2_assigned_releases"] for d, t in
                   zip(a["a2_assigned_releases"].split("|"), a["a2_assigned_events"].split("|"), strict=True)]
        assert sorted(pairs) == sorted(rebuilt)
        direct = [(a["first_release"], a["first_target"]) for a in alarms if a["alarm"] == "hit"]
        exact = set(direct) & set(pairs)
        assert len(exact) == sum(int(a["a2_identical_pair"]) for a in alarms)
        assert len(exact) == {"L1": 20, "L2": 11, "L3": 10}[k]
        assert sum(a["a2_role"] == "anchor" for a in alarms) == len(
            {t for _, t in direct} & {t for _, t in pairs})
        for a in alarms:
            if a["alarm"] == "hit":
                lag = (date.fromisoformat(a["first_target"])-date.fromisoformat(a["first_release"])).days
                assert lag == int(a["lag_days"]) and 30 <= lag <= 270
                assert a["first_target"] <= a["known"] <= CUT.isoformat()
            else:
                assert not a["first_target"] and not a["lag_days"] and not a["known"]
    print("All three event-grade records, 137 first alarms and 15 forward rows reconcile.")


def assess():
    roster = keyed("shortlist", "id")
    hold = keyed("holdout", "id")
    table = keyed("odds_map", "id")
    now = keyed("odds_now", "id")
    splits = keyed("odds_splits", "id", "sample")
    scores = keyed("odds_comparisons", "id", "sample")
    by_market = keyed("transfer_markets", "id", "sample", "economy")
    assert set(hold) == set(roster) == set(table) == set(now)
    assert list(table) == sorted(table, key=lambda i: (table[i]["grade"], int(roster[i]["discovery_rank"])))
    review = keyed("redteam_b", "id")
    for rank, k in enumerate(table, start=1):
        row, sealed, result, flag = table[k], roster[k], hold[k], now[k]
        assert int(row["rank"]) == int(flag["rank"]) == int(result["map_rank"]) == rank
        assert row["condition"] == flag["condition"] == result["condition"]
        assert row["cell"] == flag["cell"] == result["cell"] == sealed["cell"]
        assert row["horizon_sessions"] == sealed["horizon"]
        assert row["direction"] == ("up" if sealed["target_sign"] == "1" else "down")
        for name in ("base", "matched", "hits", "n_episodes", "n_events", "hit_rate", "lift_pp",
                     "placebo_p", "bh_q", "rw_p", "selection_p", "neighbours", "agree"):
            equal(sealed[name], row[name])
        for label in ERAS + REGIMES:
            split = splits[k, label]
            for field in ("hits", "n_episodes", "hit_rate", "matched", "lift_pp"):
                equal(row[label + "_" + field], split[field])
        for label in ("discovery", "even", "odd", "early"):
            total = scores[k, label]
            parts = [x for (q, s, _), x in by_market.items() if q == k and s == label]
            for field in ("n_events", "n_base", "base_hits", "expected", "hits", "n_episodes", "multiyear"):
                equal(sum(float(x[field]) for x in parts), total[field])
            if label == "discovery":
                continue
            for field in ("hits", "n_episodes", "hit_rate", "matched", "lift_pp"):
                equal(result[label + "_" + field], total[field])
                equal(row[label + "_" + field], total[field])
        odd = scores[k, "odd"]
        assert odd["grade_sample"] == "True" and int(odd["n_episodes"]) >= 10
        assert int(odd["multiyear"]) >= 5 and int(odd["n_time_blocks"]) >= 5
        assert float(row["selection_p"]) >= .05 and float(row["lift_pp"]) >= 10
        assert 2 * int(row["agree"]) > int(row["neighbours"]) >= 5
        for era in ERAS:
            period = splits[k, era]
            assert float(period["lift_pp"]) > 1e-10
            assert int(period["multiyear"]) >= 1 and int(period["n_episodes"]) >= 2
        # All locked candidates meet the era and majority checks. None passed selection.
        expected_grade = "B" if float(odd["lift_pp"]) > 1e-10 else "C"
        assert expected_grade == row["grade"] == flag["grade"] == result["grade"]
        assert (expected_grade == "B") == (row["holdout_pass"] == "True")
        assert flag["partial_month"] == "True" and date.fromisoformat(flag["as_of"]) == CUT
        assert int(flag["target_age_days"]) == (CUT - date.fromisoformat(flag["target_date"])).days
        if flag["status"] in ("inactive", "unknown"):
            assert not flag["analogue_n"] and not flag["analogue_lift_pp"]
            assert flag["switched_on"] == ("" if flag["status"] == "unknown" else "False")
        else:
            assert flag["switched_on"] == "True" and int(flag["target_age_sessions"]) <= 1
            if flag["status"] == "fresh":
                equal(flag["analogue_lift_pp"], row["lift_pp"])
            else:
                for field in ("n", "hits", "share", "matched", "lift_pp"):
                    equal(flag["analogue_" + field], review[k][flag["status"] + "_" + field])
    pm = (ROOT / "leads_for_pm.md").read_text()
    displayed = re.findall(r"\[(Q\d+)\]\(odds_map.md#q\d+\)", pm)
    assert displayed == list(table)[:15]
    print("Grade and rank, all era and regime comparisons, snapshot and top 15 agree.")

def known_dates():
    snapshot, calendar = keyed("odds_now", "id"), keyed("month_end", "id")
    assert list(snapshot) == list(calendar)
    last = date(2026, 12, 31)
    for q, r in calendar.items():
        now = snapshot[q]
        assert now["as_of"] == r["as_of"] == str(CUT) and r["calendar_end"] == str(last)
        assert r["status_asof"] == now["status"] and r["active_in_november"] == now["prior_active"]
        assert r["release_side_asof"] == now["releases_met"] == r["release_side_at_end"]
        assert r["required_per_leg"] == now["min_assessments"]
        assert r["earliest"] < r["latest"] <= str(CUT)
        assert (last-date.fromisoformat(r["latest"])).days >= 30
        for stem in ("leg1_", "leg2_"):
            assert r[stem+"reports_asof"] == now[stem+"reports"]
            assert r[stem+"turn_asof"] == now[stem+"qualifying_turn"]
            assert r[stem+"last_assessment_asof"] == now[stem+"latest_assessment"] <= str(CUT)
            if r[stem+"turn_at_end"]:
                assert r["earliest"] <= r[stem+"turn_at_end"] <= r["latest"]
        if r["conditional_category"] == "fresh":
            assert r["release_side_at_end"] == "True" and r["active_in_november"] == "False"
            assert r["stale_without_updates"] == "False"
            assert (last-date.fromisoformat(r["previous_retained"])).days > int(now["spacing_days"])
    assert [q for q in calendar if calendar[q]["conditional_category"] == "fresh"] == ["Q09", "Q13", "Q04"]
    assert calendar["Q09"]["leg1_later_opposite_at_end"] == "2026-11-18"
    print("The conditional month-end table uses only dates already known at the cut.")


def run_history():
    support = keyed("run_support", "id", "status")
    snapshot = keyed("odds_now", "id")
    assert len(support) == 60
    records = defaultdict(list)
    with gzip.open(ROOT/"flag_history.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            records[r["id"], r["status"]].append(r)
    observed = Counter()
    for (q, status), counts in support.items():
        sample = []
        for row in records[q, status]:
            assert row["cell"] == snapshot[q]["cell"]
            start, d = map(date.fromisoformat, (row["run_start"], row["decision"]))
            assert start <= d < CUT
            assert int(row["month_number"]) == 12*(d.year-start.year)+d.month-start.month+1
            assert (start != d) == (status == "continuing")
            if row["measured"] == "False":
                assert not row["hit"] and not row["match_n"] and not row["prior_open"]
                continue
            assert row["measured"] == "True" and d < date.fromisoformat(row["end"]) <= CUT
            assert int(row["hit"]) <= int(row["match_hits"]) <= int(row["match_n"])
            assert row["prior_end"] == (sample[-1]["end"] if sample else "")
            assert row["prior_decision"] == (sample[-1]["decision"] if sample else "")
            assert row["prior_open"] == str(row["prior_end"] > row["decision"])
            sample.append(row)
        runs = Counter(x["run_start"] for x in sample)
        expected = math.fsum(int(x["match_hits"])/int(x["match_n"]) for x in sample)
        n, hits = len(sample), sum(int(x["hit"]) for x in sample)
        assert n == int(counts["measured"]) and hits == int(counts["hits"])
        assert len(records[q, status])-n == int(counts["unmeasured"])
        assert len(runs) == int(counts["runs"]) and max(runs.values(), default=0) == int(counts["one_run_max"])
        assert sum(r["prior_open"] == "True" for r in sample) == int(counts["prior_open"])
        equal(expected, counts["expected"])
        observed[status] += n
        flag = snapshot[q]
        if flag["status"] == status:
            start = date.fromisoformat(flag["run_start"])
            age = 12*(CUT.year-start.year)+CUT.month-start.month+1
            assert age == int(flag["run_month_number"])
            assert n == int(flag["analogue_n"]) and hits == int(flag["analogue_hits"])
            equal(expected/n, flag["analogue_matched"])
            assert len(runs) == int(flag["analogue_runs"])
            assert int(counts["prior_open"]) == int(flag["analogue_prior_open"])
            assert runs[flag["run_start"]] == int(flag["analogue_current_run"])
            aged = {r["run_start"] for r in sample if int(r["month_number"]) >= age}
            assert len(aged) == int(flag["analogue_runs_reaching_age"])
    assert observed == {"fresh": 486, "continuing": 3327, "cooldown": 139}
    assert sum(map(len, records.values())) == 4192
    print("Active US samples, run ages and open horizons reconcile on all 4,192 historical flags.")


def repeat_checks():
    ledger = defaultdict(dict)
    with gzip.open(ROOT/"flag_history.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            assert r["decision"] not in ledger[r["id"]]
            ledger[r["id"]][r["decision"]] = r
    for s in rows("odds_now"):
        if s["status"] in ("continuing", "cooldown"):
            assert s["as_of"] == CUT.isoformat()
            ledger[s["id"]][s["as_of"]] = dict(
                decision=s["as_of"], status=s["status"], run_start=s["run_start"],
                turn_1=s["leg1_qualifying_turn"], turn_2=s["leg2_qualifying_turn"],
                measured="False", hit="", match_n="", match_hits="")
    with gzip.open(ROOT/"repeat_history.csv.gz", "rt") as f:
        records = list(csv.DictReader(f))
    detail = {(r["id"], r["decision"]): r for r in records}
    assert len(detail) == len(records) == 3472
    totals = keyed("repeat_support", "id", "status")
    reference = keyed("run_support", "id", "status")
    lifts = keyed("redteam_b", "id")
    labels = ("same_turns", "new_turn", "pending", "ended", "unknown",
              "after_fresh", "after_continuing", "after_cooldown")
    assert set(totals) == {k for k in reference if k[1] in ("continuing", "cooldown")}
    groups = defaultdict(list)
    for q, observations in ledger.items():
        days = sorted(observations)
        for i, d in enumerate(days):
            current = observations[d]
            sample = "snapshot" if d == CUT.isoformat() else "history"
            status = current["status"]
            if status == "fresh" or (sample == "history" and current["measured"] != "True"):
                continue
            assert i > 0
            previous = observations[days[i-1]]
            check = detail.pop((q, d))
            assert check["sample"] == sample and check["previous"] == days[i-1]
            for key in ("status", "run_start", "turn_1", "turn_2", "hit", "match_n", "match_hits"):
                assert check[key] == current[key]
            for key in ("status", "turn_1", "turn_2", "end"):
                assert check["previous_"+key] == previous[key]
            changed = [k for k in ("1", "2") if current["turn_"+k] != previous["turn_"+k]]
            assert check["changed_legs"] == "|".join(changed)
            assert check["turns"] == ("new_turn" if changed else "same_turns")
            what = "unknown" if not previous["end"] else "ended" if d >= previous["end"] else "pending"
            assert check["prior_result"] == what
            if sample == "snapshot":
                assert not check["contribution_pp"]
                continue
            groups[q, status].append(check)
    assert not detail and sum(map(len, groups.values())) == 3466
    for key, t in totals.items():
        q, status = key
        n = len(groups[key])
        assert n == int(t["n"]) == int(reference[key]["measured"])
        assert t["runs"] == reference[key]["runs"]
        pieces = defaultdict(list)
        for r in groups[key]:
            delta = 100*(int(r["hit"])-int(r["match_hits"])/int(r["match_n"]))/n
            equal(delta, r["contribution_pp"])
            for tag in (r["turns"], r["prior_result"], "after_"+r["previous_status"]):
                pieces[tag].append(delta)
        for tag in labels:
            assert len(pieces[tag]) == int(t[tag])
            equal(math.fsum(pieces[tag]) if n else "", t[tag+"_pp"])
        equal(math.fsum(float(r["contribution_pp"]) for r in groups[key]) if n else "", t["lift_pp"])
        if n:
            equal(t["lift_pp"], lifts[q][status+"_lift_pp"])
    print("Previous active turns, endpoints and contributions agree for 3,466 repeats and six current flags.")


def neighbours():
    from statistics import median
    groups = defaultdict(list)
    members = keyed("neighbour_cells", "cell")
    summary = keyed("neighbour_support", "id")
    assert len(members) == 2932 and len(summary) == 23
    for r in members.values():
        n = int(r["n"])
        assert n > 0 and int(r["hits"]) <= n
        equal(int(r["hits"])/n, r["hit_rate"])
        equal(100*(float(r["hit_rate"])-float(r["matched"])), r["lift_pp"])
        equal(int(r["overlap_dates"])/int(r["union_dates"]), r["date_jaccard"])
        assert r["positive"] == str(float(r["lift_pp"]) > 1e-10)
        if r["anchor"] == "False" and r["measurable"] == "True":
            groups[r["id"]].append(r)
    assert groups.keys() == summary.keys()
    mapped = keyed("odds_map", "id")
    for key, rows_in_group in groups.items():
        s = summary[key]
        chosen = members[s["cell"]]
        assert chosen["anchor"] == "True" and chosen["id"] == key
        assert len(rows_in_group) == int(s["neighbours"])
        assert sum(r["positive"] == "True" for r in rows_in_group) == int(s["positive"])
        assert len({r["calendar_sha256"] for r in rows_in_group}) == int(s["distinct_neighbour_calendars"])
        assert sum(r["calendar_sha256"] == chosen["calendar_sha256"] for r in rows_in_group) == int(
            s["identical_to_selected"])
        equal(median(float(r["lift_pp"]) for r in rows_in_group), s["median_pp"])
        if key in mapped:
            assert mapped[key]["neighbours"] == s["neighbours"] and mapped[key]["agree"] == s["positive"]
            equal(mapped[key]["lift_pp"], chosen["lift_pp"])
    print("All 23 discovery neighbourhoods reconcile with their 2,932 constituent rows.")


def horizon_overlap():
    counts = keyed("horizon_counts", "id")
    dated = keyed("horizon_paths", "id", "decision")
    cells = keyed("neighbour_cells", "cell")
    original = keyed("shortlist", "id")
    endpoints = ("21", "63", "126")
    assert counts.keys() == original.keys() and len(dated) == 488
    missing = set()
    totals = Counter()
    for q, row in counts.items():
        h = row["selected"]
        assert h == original[q]["horizon"] and row["cell_"+h] == original[q]["cell"]
        cases = [v for (i, _), v in dated.items() if q == i]
        assert len(cases) == int(row["any_n"])
        assert h == max(endpoints, key=lambda t: float(row["lift_pp_"+t]))
        for t in endpoints:
            cell = cells[row["cell_"+t]]
            assert cell["id"] == q and cell["horizon"] == t
            for k in ("n", "hits", "matched", "lift_pp"):
                assert cell[k] == row[k+"_"+t]
            events = [r for r in cases if r["end_"+t]]
            assert len(events) == int(cell["n"])
            assert sum(int(r["hit_"+t]) for r in events) == int(cell["hits"])
            for r in events:
                assert r["sign_"+t] in ("-1", "1")
                assert r["hit_"+t] == str(int(r["sign_"+t] == original[q]["target_sign"]))
                assert r["decision"] < r["end_"+t] <= CUT.isoformat()
        common = [r for r in cases if all(r["end_"+t] for t in endpoints)]
        missing.update((q, r["decision"]) for r in cases if r not in common)
        assert len(common) == int(row["complete_n"])
        chosen = [r for r in common if r["hit_"+h] == "1"]
        assert len(chosen) == int(row["selected_hits_complete"])
        wins = Counter(sum(int(r["hit_"+t]) for t in endpoints) for r in chosen)
        assert [wins[j] for j in (1, 2, 3)] == [int(row[col]) for col in
                                             ("hit_selected_only", "hit_selected_and_one", "hit_all")]
        totals.update(wins)
    assert totals == {1: 61, 2: 103, 3: 216}
    assert missing == {("Q07", "1971-06-30"), ("Q16", "2026-09-30"), ("Q20", "2026-07-31")}
    print("The 60 original horizon cells share 485 fully observed question-date pairs.")


def reuse():
    groups = keyed("neighbour_support", "id")
    distributions = keyed("distributions", "batch", "mode")
    table = keyed("sample_reuse", "batch", "question", "mode", "scope")
    assert len(table) == 74
    for (batch, q, mode, scope), r in table.items():
        count, hits = int(r["cells"]), int(r["positive"])
        assert int(r["calendars"]) <= count
        for name in ("clock", "matched"):
            unique, k = int(r[name+"_unique"]), int(r[name+"_positive"])
            assert 0 < unique <= count and k <= min(hits, unique)
            if q:
                assert 2*k > unique >= 5
                assert count-unique >= int(r[name+"_same_as_anchor"])
        if q:
            assert r["cells"] == groups[q]["neighbours"] and r["positive"] == groups[q]["positive"]
            assert r["calendars"] == groups[q]["distinct_neighbour_calendars"]
        else:
            dist = distributions[batch, mode]
            n, tag = ("cells", "all_n") if scope == "attempted" else (scope, scope)
            assert r["cells"] == dist[n] and r["positive"] == dist[tag+"_n_positive"]
            if mode == "forward":
                assert count == 2*int(r["pairs"])
                assert int(r["pairs"]) == sum(int(r[x]) for x in ("one", "neither", "both"))
                assert hits == int(r["one"]) + 2*int(r["both"])
    assert int(table["0", "", "both", "rankable"]["matched_unique"]) == 3_778_695
    print("Clock and matched-record reuse checks preserve all 23 neighbourhood majorities.")


def record_identity():
    """Validate equality counts and the composition of each recorded discovery trio."""
    labels = ("counts", "members", "complete", "design")
    base = keyed("sample_reuse", "batch", "question", "mode", "scope")
    details = keyed("record_identity", "batch", "question", "mode", "scope")
    sizes = keyed("distributions", "batch", "mode")
    for (batch, q, mode, scope), d in details.items():
        old = base.pop((batch, q, mode, "attempted" if scope == "nonempty" else scope))
        assert old["matched_unique"] == d["counts"] and old["matched_positive"] == d["counts_positive"]
        assert d["positive"] == old["positive"]
        assert d["cells"] == (sizes[batch, mode]["with_episodes"] if scope == "nonempty" else old["cells"])
        if q:
            assert all(int(d[k+"_positive"])*2 > int(d[k]) >= 5 for k in labels)
            assert old["matched_same_as_anchor"] == d["counts_anchor_copies"]
        for tag in ("", "_positive"):
            vals = [int(d[k+tag]) for k in labels]
            assert vals == sorted(vals) and vals[-1] <= int(d["cells" if not tag else "positive"])
    assert not base
    assert [int(details["0", "", "both", "rankable"][k]) for k in labels] == [3778695, 3779016, 3864108, 3907311]
    shifts = keyed("null_top3_b", "draw")
    ties = keyed("replay_null_draws", "draw")
    groups = keyed("leader_identity", "draw")
    assert groups.keys() == shifts.keys() == ties.keys() and len(groups) == 1001
    for i, v in groups.items():
        assert v["with_ties"] == ties[i]["cells_at_or_above_third"]
        n = []
        for j in range(1, 4):
            assert v[f"cell_{j}"] == shifts[i][f"cell_{j}"]
            n.append(int(v[f"n{j}"]))
        assert 0 <= int(v["intersection"]) <= min(n) and max(n) <= int(v["union"]) <= sum(n)
        for prefix, limit in (("", 3), ("ties_", int(v["with_ties"]))):
            counts = [int(v[prefix+k]) for k in ("target", *labels)]
            assert counts == sorted(counts) and 1 <= counts[0] <= counts[-1] <= limit
        assert all(int(v[k]) <= int(v["ties_"+k]) for k in ("target", *labels))
    x = groups.pop("0")
    assert [int(x[k]) for k in ("n1", "n2", "n3", "union", "intersection", "design", "ties_design",
                               "with_ties", "target", "ties_target")] == [18, 18, 15, 18, 15, 2, 2, 4, 1, 1]
    assert sum(int(v["design"]) < 3 for v in groups.values()) == 246
    assert sum(int(v["members"]) < 3 for v in groups.values()) == 261
    assert sum(int(v["target"]) == 1 for v in groups.values()) == 68
    successes = [i for i in groups if float(shifts[i]["sum3"]) >= float(shifts["0"]["sum3"])-1e-12]
    assert len(successes) == 311 and sum(int(groups[i]["design"]) < 3 for i in successes) == 105
    print("All 1,001 ranked trios reconcile. The observed three use 18 distinct dates and two designs.")


def publication_dates():
    dates = keyed("turn_attribution", "id", "decision")
    now = keyed("odds_now", "id")
    expected = {(x["id"], x["decision"]): x for x in rows("odds_episodes") if x["sample"] == "discovery"}
    assert len(expected) == 486 and set(dates) == set(expected) | {(k, str(CUT)) for k in now}
    totals = Counter()
    for (key, day), r in dates.items():
        is_cut = day == str(CUT)
        flags = now[key]
        code = "snapshot" if is_cut else "discovery"
        assert r["sample"] == code and r["status"] == (flags["status"] if is_cut else "fresh")
        inside = recent = opposed = False
        for leg in ("1", "2"):
            turn = r["turn_" + leg]
            reference = flags["leg" + leg + "_qualifying_turn"] if is_cut else expected[key, day]["turn_" + leg]
            assert turn == reference
            if not turn:
                continue
            assert r["earliest"] <= turn <= r["latest"] < day
            admissible = r["opposite_in_window_" + leg]
            new = r["opposite_too_recent_" + leg]
            if admissible:
                assert turn < admissible <= r["latest"]
                inside = True
            if new:
                assert r["latest"] < new <= day
                recent = True
            assert turn <= r["last_nonzero_" + leg] <= day
            opposed |= int(r["side_" + leg]) != int(r["last_side_" + leg])
        assert r["opposite_inside"] == str(inside) and r["recent_only"] == str(recent and not inside)
        assert r["last_sign_opposite"] == str(opposed)
        if is_cut:
            assert str(inside or recent) == flags["later_opposite_turn"]
            assert str(opposed) == flags["latest_turn_still_opposite"]
        else:
            totals.update(dict(inside=int(inside), recent_only=int(recent and not inside), last=int(opposed)))
    assert totals == dict(inside=81, recent_only=44, last=112)
    print("Publication assignments and reversals agree on 486 US onsets and 20 snapshot rows.")


def check_quartiles(mapped, group, prefix, field, *, empirical):
    """Read back the two published quartile conventions from individual US rows."""
    ordered = sorted(float(r[field]) for r in group)
    n = len(ordered)
    if not n:
        assert prefix == "false_move" and mapped["id"] == "Q11"
        values = [""] * 3
    elif empirical:
        # The two indices coincide except at an exact multiple of one quarter.
        values = [(ordered[(n*k-1)//4] + ordered[n*k//4])/2 for k in (1, 2, 3)]
    else:
        values = quantiles(ordered, method="inclusive")
    for suffix, value in zip(("p25", "median", "p75"), values, strict=True):
        equal(value, mapped[prefix+"_"+suffix])


def paths():
    roster = keyed("shortlist", "id")
    pooled = keyed("odds_comparisons", "id", "sample")
    missed = keyed("failure_paths", "id", "sample", "economy", "decision")
    baseline = keyed("failures", "id", "sample", "economy", "decision")
    assert set(missed) == set(baseline)
    stats, assigned, prior = defaultdict(list), set(), {}
    seen = set()
    for r in rows("odds_episodes"):
        id_, sample, market = r["id"], r["sample"], r["economy"]
        key = id_, sample, market
        name = (*key, r["decision"])
        q = roster[id_]
        t, start, end = [date.fromisoformat(r[k]) for k in ("decision", "entry", "end")]
        assert name not in seen and t < start < end <= CUT and (start - t).days <= 7
        seen.add(name)
        min_days, max_days = int(q["from_days"]), int(q["to_days"])
        if key in prior:
            assert (t - prior[key]).days > max(270, max_days - min_days)
        prior[key] = t
        assert r["cell"] == q["cell"] and r["horizon"] == q["horizon"]
        sign = int(q["target_sign"]) * (-1 if sample == "JPY" else 1)
        assert sign == int(r["sign"])
        age = []
        for i in (1, 2):
            release = r[f"turn_{i}"]
            assert bool(release) == (i == 1 or q["second"] != "")
            if release:
                unique = (*key, i, release)
                assert unique not in assigned
                assigned.add(unique)
                age.append((t - date.fromisoformat(release)).days)
        assert min(age) == int(r["age_days"]) and min_days <= min(age) and max(age) <= max_days
        won = sign * float(r["change"]) > 0
        assert won == (r["hit"] == "True")
        assert won == (name not in missed) == (not r["reason"])
        assert int(r["time_block"]) == (t - date(1900, 1, 1)).days // 270
        if r["first_favourable"]:
            when = date.fromisoformat(r["first_favourable"])
            assert start < when <= end
            assert min(age) + (when - t).days == int(r["release_to_first"])
        if not won:
            assert r["reason"] == baseline[name]["reason"]
            assert r["end"] == missed[name]["end"] and r["entry"] == missed[name]["entry"]
            equal(r["change"], missed[name]["raw_pct"])
        stats[id_, sample].append(r)
    for k, total in pooled.items():
        records = stats[k]
        assert len(records) == int(total["n_episodes"])
        assert sum(r["hit"] == "True" for r in records) == int(total["hits"])
        assert len(set(r["decision"] for r in records)) == int(total["n_dates"])
        assert len(set(r["time_block"] for r in records)) == int(total["n_time_blocks"])
        equal(math.fsum(float(r["matched"]) for r in records), total["expected"])
    for q, mapped in keyed("odds_map", "id").items():
        records = stats[q, "discovery"]
        hit = [r for r in records if r["hit"] == "True"]
        miss = [r for r in records if r["hit"] == "False"]
        descriptions = [missed[q, "discovery", "USA", r["decision"]] for r in miss]
        assert mapped["failure_file"] == "failure_paths.csv"
        assert mapped["failed_episodes"] == " | ".join(
            f"{r['decision']} to {r['end']}. {r['description']}" for r in descriptions)
        for label, group in (("hit", hit), ("miss", miss)):
            contribution = math.fsum(float(r["change"]) for r in group)/len(records)
            equal(contribution, mapped[label+"_contribution_pct"])
        equal(math.fsum(float(r["change"]) for r in records)/len(records), mapped["move_mean"])
        assert int(mapped["n_false"]) == len(miss)
        equal(len(miss)/len(records), mapped["false_share"])
        check_quartiles(mapped, records, "move", "change", empirical=True)
        check_quartiles(mapped, miss, "false_move", "change", empirical=True)
        check_quartiles(mapped, hit, "hit_move", "change", empirical=False)
        check_quartiles(mapped, records, "turn_age_days", "age_days", empirical=False)
        check_quartiles(mapped, hit, "decision_to_first_days", "days_to_first", empirical=False)
        check_quartiles(mapped, hit, "turn_to_first_days", "release_to_first", empirical=False)
        adverse = [float(r["adverse_extreme"])*int(r["sign"]) for r in hit]
        positive = [float(r["favourable_extreme"])*int(r["sign"]) for r in miss]
        equal(median(adverse), mapped["hit_opposite_move_median"])
        assert sum(v != 0 for v in adverse) == int(mapped["hits_with_opposite_close"])
        assert sum(v != 0 for v in positive) == int(mapped["misses_with_favourable_close"])
        if positive:
            equal(median(positive), mapped["miss_favourable_move_median"])
        else:
            assert q == "Q11" and not mapped["miss_favourable_move_median"]
    assert len(seen) == 8906 and len(missed) == 3920 and set(missed) <= seen
    print(f"{len(seen):,} episode records and {len(missed):,} misses reconcile with no reused release per leg.")


def verify_components(tape, table):
    pieces = keyed("transfer_components", "id", "partition", "group")
    assert len(pieces) == 20 * (5 + 6 + 6)
    timed = defaultdict(list)
    for (q, d), r in tape.items():
        if r["same_us_date"] == "True":
            bucket = "same_hit" if r["us_hit"] == "True" else "same_miss"
        elif r["same_turns_us"]:
            bucket = "same_turn"
        else:
            bucket = "near" if int(r["gap_days"]) <= int(r["spacing_days"]) else "far"
        timed[q, bucket].append(r)
    total = Counter()
    major = []
    for q, m in table.items():
        for partition in ("timing", "us_status", "us_evidence"):
            group = [p for (key, axis, _), p in pieces.items() if key == q and axis == partition]
            assert all(p["grade"] == m["grade"] for p in group)
            for attr, field in (
                ("dates", "odd_n_dates"),
                ("observations", "odd_n_episodes"),
                ("pooled_pp", "odd_lift_pp"),
                ("equal_block_pp", "odd_equal_time_lift_pp"),
            ):
                equal(math.fsum(float(p[attr]) for p in group), m[field])
            for p in group:
                total[p["group"]] += int(p["observations"])
                if partition != "timing":
                    continue
                dates = timed[q, p["group"]]
                assert len(dates) == int(p["dates"]) and sum(int(r["held_n"]) for r in dates) == int(
                    p["observations"]
                )
                for k in ("pooled", "equal_block"):
                    equal(math.fsum(float(r[k + "_contribution_pp"]) for r in dates), p[k + "_pp"])
        shared = pieces[q, "us_status", "shared"]
        assert int(shared["observations"]) == int(m["odd_same_us_date_n"])
        for field in ("pooled_pp", "equal_block_pp"):
            equal(
                sum(float(pieces[q, "timing", side][field]) for side in ("same_hit", "same_miss")),
                shared[field],
            )
        if m["grade"] == "B" and float(shared["pooled_pp"]) <= float(m["odd_lift_pp"]) / 2:
            major.append(q)
    assert sorted(major) == ["Q02", "Q08"]
    assert [total[k] for k in ("shared", "off", "continuing", "cooldown", "unmeasured", "no_record")] == [
        3213,
        619,
        354,
        90,
        36,
        26,
    ]
    assert total["absent"] == 115
    for q, reason, n, pp in (
        ("Q03", "absent", 101, 10.2),
        ("Q11", "absent", 14, 2.3),
        ("Q09", "archive", 138, 12.5),
    ):
        r = pieces[q, "us_evidence", reason]
        assert int(r["observations"]) == n and round(float(r["pooled_pp"]), 1) == pp


def timing():
    tape = keyed("transfer_dates", "id", "decision")
    table = keyed("odds_map", "id")
    us, held, blocks = defaultdict(dict), defaultdict(list), Counter()
    for episode in rows("odds_episodes"):
        q, day = episode["id"], episode["decision"]
        if episode["sample"] == "discovery":
            us[q][day] = episode
        if episode["sample"] == "odd":
            held[q, day].append(episode)
            blocks[q, episode["time_block"]] += 1
    assert len(tape) == 933 and set(tape) == set(held)
    counts = defaultdict(Counter)
    parts = defaultdict(list)
    for (q, day), r in tape.items():
        group = held[q, day]
        assert len(group) == int(r["held_n"])
        assert int(r["block_n"]) == blocks[q, r["time_block"]]
        assert all(all(x[k] == r[k] for k in ("cell", "turn_1", "turn_2", "time_block")) for x in group)
        gap, closest = min((abs((date.fromisoformat(t)-date.fromisoformat(day)).days), t) for t in us[q])
        same = [t for t, a in us[q].items() if (a["turn_1"], a["turn_2"]) == (r["turn_1"], r["turn_2"])]
        assert len(same) <= 1 and r["same_turns_us"] == (same[0] if same else "")
        assert int(r["gap_days"]) == gap and r["closest_us"] == closest
        spacing = max(270, int(table[q]["to_days"]) - int(table[q]["from_days"]))
        assert int(r["spacing_days"]) == spacing and r["within_spacing"] == str(gap <= spacing)
        assert r["same_us_date"] == str(day in us[q])
        if day in us[q]:
            assert same == [day] and r["us_hit"] == us[q][day]["hit"]
            equal(r["us_matched"], us[q][day]["matched"])
            equal(r["us_change_pct"], us[q][day]["change"])
        else:
            assert not (r["us_matched"] or r["us_change_pct"] or r["us_hit"])
        n = len(group)
        counts[q].update(odd_same_us_date_n=n*int(gap == 0), odd_same_turns_n=n*len(same),
                         odd_within_spacing_n=n*int(gap <= spacing), odd_outside_spacing_n=n*int(gap > spacing))
        hits, expectation = sum(x["hit"] == "True" for x in group), math.fsum(float(x["matched"]) for x in group)
        assert hits == int(r["held_hits"])
        equal(expectation, r["held_expected"])
        equal(100*(hits-expectation)/int(table[q]["odd_n_episodes"]), r["pooled_contribution_pp"])
        equal(100*(hits-expectation)/(int(table[q]["odd_n_time_blocks"])*int(r["block_n"])),
              r["equal_block_contribution_pp"])
        parts[q].append(r)
    for q, m in table.items():
        for key, count in counts[q].items():
            assert count == int(m[key])
        equal(math.fsum(float(r["pooled_contribution_pp"]) for r in parts[q]), m["odd_lift_pp"])
        equal(math.fsum(float(r["equal_block_contribution_pp"]) for r in parts[q]), m["odd_equal_time_lift_pp"])
    assert sum(x["odd_same_turns_n"] for x in counts.values()) == 3780
    assert sum(x["odd_outside_spacing_n"] for x in counts.values()) == 327
    verify_components(tape, table)
    print("All 933 question-date totals, release links and both geographic weights reconcile.")


def body_hash(path):
    h = hashlib.sha256()
    lines = -1
    with gzip.open(path, "rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
            lines += block.count(b"\n")
    return h.hexdigest(), lines


def strict_count():
    counts = keyed("matched_exact", "batch", "scope")
    ties = keyed("matched_boundary", "cell")
    log = keyed("sweep_log", "batch")
    assert len(ties) == 453
    assert Counter(int(r["binary64_ulp"]) for r in ties.values()) == {-2: 5, -1: 135, 0: 304, 1: 8, 2: 1}
    lower = [r for r in ties.values() if int(r["binary64_ulp"]) < 0]
    assert Counter(r["mode"] for r in lower) == {"event": 2, "forward": 138}
    assert all(2 <= int(r["n"]) <= 9 and r["rankable"] == "0" for r in lower)
    for cell, r in ties.items():
        b = log[r["batch"]]
        assert int(b["first_cell"]) <= int(cell) < int(b["cumulative_cells"])
        assert r["exact_p"] == "1/20"
        assert (r["rankable"] == "1") == (int(r["n"]) >= 10 and int(r["multiyear"]) >= 5)
    for (batch, scope), r in counts.items():
        sample = [v for v in ties.values() if batch in ("0", v["batch"])
                  and (scope in ("all", v["mode"]) or scope == "rankable" and v["rankable"] == "1")]
        assert int(r["exactly_05"]) == len(sample)
        if scope == "all":
            assert int(r["sealed_minus_strict"]) == sum(int(x["binary64_ulp"]) < 0 for x in sample)
            assert int(r["strict_below_05"]) + int(r["sealed_minus_strict"]) == int(r["sealed_float_below_05"])
            if batch != "0":
                assert r["sealed_float_below_05"] == log[batch]["matched_05"]
        if batch != "0":
            assert log[batch]["cells" if scope == "all" else scope] == r["cells"]
        else:
            parts = [row for (b, s), row in counts.items() if s == scope and b != "0"]
            for name in ("cells", "strict_below_05", "exactly_05", "possible_below_05", "bh_10_first_cut_possible"):
                assert int(r[name]) == sum(int(x[name]) for x in parts)
            assert abs(float(r["expected_below_05"])-math.fsum(float(x["expected_below_05"]) for x in parts)) < 1e-7
    total = counts["0", "all"]
    assert int(total["cells"]) == ROWS and int(total["strict_below_05"]) == 158_498
    assert int(total["sealed_float_below_05"]) == read("corrections_b")["matched_05"]
    assert int(counts["0", "rankable"]["strict_below_05"]) == 96_231
    print("158,498 strict matched tails, 453 exact ties, 140 original nominal overcounts, none rankable.")


def selection_composition():
    """Decode the published three places in each rotation directly from the roster."""
    mix = keyed("selection_mix", "target")
    targets = keyed("targets", "target")
    assert mix.keys() == targets.keys() and len(mix) == 786
    for code, t in targets.items():
        r = mix[code]
        assert all(r[k] == t[k] for k in t)
        assert 0 <= int(r["within_matched"]) <= int(r["within_n"]) <= int(r["rankable"]) <= int(r["cells"])
        assert bool(r["mean_matched"]) == (int(r["rankable"]) > 0)
        assert int(r["shifted_slots_with_ties"]) >= int(r["shifted_slots"])
    saved = list(rows("null_top3_b"))
    picks = sorted({int(r[f"cell_{i}"]) for r in saved for i in (1, 2, 3)}, reverse=True)
    menu = keyed("menus", "menu", "slot")
    ids = {}
    with gzip.open(ROOT / "grid.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            first = int(r["first_cell"])
            while picks and picks[-1] < first + int(r["size"]):
                cell = picks.pop()
                assert cell >= first
                ids[cell] = menu[r["menu"], str(cell - first)]["target"]
            if not picks:
                break
    assert not picks
    ranks = [Counter() for _ in range(3)]
    original = Counter()
    equity = Counter()
    draws = Counter()
    for row in saved:
        codes = [ids[int(row[f"cell_{i}"])] for i in (1, 2, 3)]
        if row["kind"] == "observed":
            original.update(codes)
            continue
        for k, c in enumerate(codes):
            ranks[k][c] += 1
        draws.update(set(codes))
        flags = [
            targets[c]["sign"]
            for c in codes
            if targets[c]["mode"] == "forward" and targets[c]["family"] == "equity"
        ]
        assert set(flags) <= {"-1"}
        equity[len(flags)] += 1
    assert equity == {0: 235, 1: 327, 2: 288, 3: 150}
    for code, r in mix.items():
        assert [rank[code] for rank in ranks] == [
            int(r["shifted_" + key]) for key in ("first", "second", "third")
        ]
        assert sum(rank[code] for rank in ranks) == int(r["shifted_slots"])
        assert int(r["shifted_draws"]) == draws[code] and int(r["observed_slots"]) == original[code]

    def count(field, data):
        return sum(int(r[field]) for r in data)

    support = keyed("selection_support", "batch", "scope")
    for scope in ("all", "event", "forward"):
        data = [r for r in mix.values() if scope == "all" or r["mode"] == scope]
        assert count("rankable", data) == int(support["0", scope]["rankable"])
        assert count("within_matched", data) == int(support["0", scope]["within_matched"])
        assert count("rankable", data) - count("within_n", data) == int(support["0", scope]["above_all_hits"])
    ties = [r for r in rows("leader_identity") if r["draw"] != "0"]
    assert count("shifted_slots_with_ties", mix.values()) == count("with_ties", ties) == 3134
    assert count("shifted_rankable", mix.values()) == 4276146204
    for code, t in targets.items():
        if t["sign"] != "1":
            continue
        opposite = mix[str(int(code) + 1)]
        assert opposite["sign"] == "-1"
        for k in ("family", "instrument", "economy", "horizon", "cells", "rankable", "shifted_rankable"):
            assert mix[code][k] == opposite[k]
    for side, base, capacity, slots, inclusive in [("-1", 32.72, 397393, 1353, 1431), ("1", 67.28, 17, 0, 0)]:
        group = [
            r for r in mix.values() if r["family"] == "equity" and r["mode"] == "forward" and r["sign"] == side
        ]
        assert count("shifted_rankable", group) == 626561061 and count("rankable", group) == 632480
        assert count("within_matched", group) == capacity
        assert count("shifted_slots", group) == slots and count("shifted_slots_with_ties", group) == inclusive
        weighted = sum(float(r["mean_matched"] or 0) * int(r["rankable"]) for r in group)
        assert round(100 * weighted / count("rankable", group), 2) == base
    print("Every top-three target and all 786 counts agree. All 1,353 shifted equity slots point down.")


def score_range():
    limits = keyed("selection_limits", "id")
    totals = keyed("selection_support", "batch", "scope")
    maxima = sorted(float(r["rank_1"]) for r in rows("null_top3_b") if r["kind"] == "shifted")
    assert len(maxima) == 1000
    boundary = maxima[-50]
    data = {r["id"]: r for r in rows("neighbour_cells") if r["anchor"] == "True"}
    assert len(limits) == 23 and set(limits) == set(data)
    for k, r in limits.items():
        n, hits = int(r["n"]), int(r["hits"])
        lo, hi = int(r["smallest_matched_count"]), int(r["largest_matched_count"])
        expect = float(r["expected"])
        assert 0 <= lo <= hits <= hi <= n
        for field in ("cell", "n", "hits"):
            assert r[field] == data[k][field]
        equal(boundary, r["threshold_maximum"])
        equal(expect / n, data[k]["matched"])
        for h, field in [(hits, "score"), (n, "all_hits_ceiling"), (hi, "matched_ceiling")]:
            equal((h-expect)/(n+10), r[field])
        need = int(r["necessary_hits"])
        assert (need-1-expect)/(n+10) <= boundary + 1e-12 < (need-expect)/(n+10)
        assert r["within_n"] == str(need <= n) and r["within_matched"] == str(need <= hi)
    categories = ("above_all_hits", "within_n_but_beyond_matched", "within_matched")
    for (batch, scope), r in totals.items():
        assert int(r["rankable"]) == sum(int(r[k]) for k in categories)
        equal(r["threshold_maximum"], boundary)
        if batch == "0" and scope != "locked":
            for k in ("rankable", *categories):
                assert int(r[k]) == sum(int(x[k]) for (b, s), x in totals.items() if b != "0" and s == scope)
    assert int(totals["0", "all"]["rankable"]) == read("corrections_b")["rankable"]
    mapped = [r for q, r in limits.items() if q.startswith("Q")]
    assert sum(r["within_n"] == "False" for r in mapped) == 9
    assert sum(r["within_matched"] == "True" for r in mapped) == 9
    assert [int(totals["0", "locked"][k]) for k in categories] == [9, 2, 9]
    print("The 50th largest shifted maximum and all fixed-count bounds reconcile.")


def dated_replay():
    """Tie the full date and vector audits to the fixed discovery batches."""
    stage = read("engine_inputs")
    assert stage["grid_receipt"] == sha(ROOT/"grid_receipt.json")
    assert stage["blocks"] == 172 and stage["draws"] == 2000
    for key in ("input_sha256", "weights_sha256"):
        assert stage[key] in (ROOT/"replay_binary.py").read_text()
    for subset, filename in (("dates", "matching.csv"), ("vectors", "vector_check.csv")):
        proof = read("draw_check")[subset]
        assert proof["start"] < proof["end"] and sha(ROOT/filename) == proof["sha256"]
        check_map(proof["code"])
    counts = {r["batch"]: r for r in rows("replay_null_counts")}
    vectors = list(rows("vector_check"))
    batches, selected = [], []
    for r in rows("matching"):
        n = int(r["episodes"])
        assert n == sum(int(r[k]) for k in ("whole_pool", "same_sign", "variable"))
        assert int(r["date_assignments"]) == 1000*n
        assert int(r["sets"]) == 1000*int(r["nonempty"])
        assert 0 <= int(r["tail_count"]) <= int(r["sets"])
        assert 0 <= int(r["simulated_hits"]) <= 1000*n
        assert int(r["whole_pool"]) <= float(r["expected_case_overlap"]) <= n
        assert 0 <= int(r["observed_case_overlap_sum"]) <= 1000*n
        (batches if r["id"] == "batch" else selected).append(r)
    for r, v, s in zip(batches, vectors, rows("sweep_log"), strict=True):
        key = r["batch"]
        assert key == v["batch"] == s["batch"]
        assert r["cells"] == s["cells"] == v["cells"]
        assert r["nonempty"] == s["nonempty"] and v["rankable"] == s["rankable"]
        assert r["episodes"] == v["episode_records"]
        assert v["rotation_defined"] == counts[key]["rotations"]
        assert v["state_defined"] == counts[key]["states"]
        for name, factor in (("rotation", 1000), ("state", 1000), ("bootstrap", 2000)):
            assert int(v[name+"_defined"]) + int(v[name+"_missing"]) == factor*int(s["cells"])
            assert 0 <= float(v[name+"_max_gap"]) < 1e-12
    assert sum(int(r["date_assignments"]) for r in batches) == 97_547_904_000
    assert sum(int(r["sets"]) for r in batches) == 10_693_082_000
    boots = read("archive_audit")["bootstrap_replay"]["bootstrap_statistics"]
    assert sum(int(v["bootstrap_defined"]) for v in vectors) == boots
    gaps = keyed("spacing", "id")
    assert len(gaps) == 23
    for q in rows("primary"):
        case = gaps[q["lead"]]
        assert int(case["dates"]) == int(q["controls"])+int(q["n_episodes"])
        assert int(case["spacing_days"]) == 270 and case["episodes"] == q["n_episodes"]
    for case in gaps.values():
        denominator = int(case["total_sets"])
        spaced, disjoint = int(case["sets_spaced"]), int(case["sets_without_cases"])
        assert 0 < spaced <= denominator and 0 <= disjoint < denominator
        assert (disjoint == 0) == (int(case["min_case_overlap"]) > 0)
        equal(spaced/denominator, case["share_spaced"])
        equal(disjoint/denominator, case["share_without_cases"])
    assert sum(1000*int(gaps[r["id"]]["sets_spaced"]) < int(gaps[r["id"]]["total_sets"])
               for r in selected) == 17
    assert sum(int(gaps[r["id"]]["sets_without_cases"]) == 0 for r in selected) == 7
    for r, q in zip(selected, rows("shortlist"), strict=True):
        assert (r["id"], r["cell"], r["episodes"]) == (q["id"], q["cell"], q["n_episodes"])
        case = gaps[r["id"]]
        assert case["episodes"] == r["episodes"]
        assert int(case["spacing_days"]) == max(270, int(q["to_days"])-int(q["from_days"]))
        equal(case["expected_case_overlap"], r["expected_case_overlap"])
        assert int(r["whole_pool"]) == int(q["n_episodes"])-int(q["free"])
        assert int(r["release_uses"]) == int(r["episodes"])*(1 + int(q["confirm"] != "-1"))
    assert [sum(int(r[k]) for r in selected) for k in ("whole_pool", "same_sign", "variable")] == [8, 6, 472]
    print("Dated assignments and all three full simulation comparisons agree by batch.")


def release_replay():
    from urllib.parse import urlsplit
    with gzip.open(ROOT/"release_inputs.csv.gz", "rt") as f:
        issues = list(csv.DictReader(f))
    assert len(issues) == len({r["file"] for r in issues}) == 2445
    allowed = {"alfred.stlouisfed.org", "fred.stlouisfed.org", "www.eia.gov", "raw.githubusercontent.com"}
    assert all(urlsplit(r["url"]).hostname in allowed and r["url"].startswith("https://")
               and re.fullmatch(r"[a-f0-9]{64}", r["sha256"]) for r in issues)
    clocks = {(r["signal"], r["discovery_start"][:4]): r
              for name in ("signals", "common_signals") for r in rows(name)}
    checks = list(rows("release_check"))
    assert len(checks) == 33 and len({r["series"] for r in checks}) == 19
    for r in checks:
        source = clocks[r["signal"], r["start"]]
        assert source["series"] == r["series"] and r["assessments"] == source["n"]
        assert int(r["checked"]) + int(r["original_only"]) == int(r["assessments"])
        assert int(r["differences"]) == 0
    assert sum(int(r["checked"]) for r in checks) == 13294
    gaps = {(r["signal"], r["available"]): r for r in rows("release_gaps")}
    assert len(gaps) == 254 and {r["series"] for r in gaps.values()} == {"claims", "continuing"}
    assigned = Counter((r["signal_"+s], r["turn_"+s]) for r in rows("turn_attribution")
                       if r["sample"] == "discovery" for s in ("1", "2") if r["turn_"+s])
    for key, r in gaps.items():
        assert int(r["selected_uses"]) == assigned[key]
    assert sum(assigned[key] for key in gaps) == 9
    assert sum(int(r["selected_turn_uses_checked"]) for r in checks) == 253
    print("Original release coverage and the nine claims uses needing the C08 archive reconcile.")


def joint_prefixes():
    data = list(rows("joint_prefix"))
    stamp = read("joint_prefix")
    assert stamp["code"] == sha(ROOT/"joint_prefix.py")
    assert stamp["sha256"] == sha(ROOT/"joint_prefix.csv")
    assert not stamp["pilot"] and stamp["start"] < stamp["end"]
    keys = {(r["anchor"], r["driver"], r["tenor"], r["start"]) for r in data}
    assert len(keys) == len(data) == 48
    assert Counter(r["sources"] for r in data) == {"1": 40, "2": 8}
    for r in data:
        rates = r["driver"] in ("US2Y", "US10Y")
        assert (r["sources"] == "2") == rates and (not rates or r["start"] == "1976")
        assert int(r["differences"]) == 0 and r["first_difference"] == ""
        assert r["first"] <= r["last"] <= CUT.isoformat()
        assert 12*int(r["releases"]) <= int(r["monthly_rows"]) <= 24*int(r["releases"])
        assert rates or (r["lag_over_one_day"] == "0" and r["withheld"] == "0")
    for field, n in (("releases", 21796), ("monthly_rows", 509856),
                     ("rows_compared", 122490720), ("differences", 0)):
        assert sum(int(r[field]) for r in data) == stamp[field] == n
    count = sum(int(r["monthly_rows"])*int(r["sources"]) for r in data)
    assert count == stamp["ledger_rows"] == sum(int(r["n"]) for k in ("joint_sources", "joint_1976_sources")
                                               for r in rows(k)) == 621600
    assert sum(int(r["lag_over_one_day"]) for r in data) == 1204
    assert sum(int(r["withheld"]) for r in data) == 4
    print("All 21,796 joint-market cutoffs reconcile to both source summaries.")


def fuel_history():
    fuel = keyed("fuel_history", "available")
    assert len(fuel) == 415
    with gzip.open(ROOT/"discovery_clocks.csv.gz", "rt") as f:
        signed = {date.fromisoformat(r["available"]).isoformat(): r
                  for r in csv.DictReader(f) if r["signal"]=="2379"}
    assert signed.keys() == fuel.keys()
    for k, r in fuel.items():
        assert date.fromisoformat(signed[k]["month"]) == date.fromisoformat(r["reference"])
        assert signed[k]["direction"] == r["direction"]
        assert int(r["prefix_reprinted"]) <= int(r["workbook_prefix"]) <= int(r["weeks"])
        assert bool(r["asof_sign"]) == (r["prefix_reprinted"] == r["workbook_prefix"])
        assert r["asof_sign"] in ("", r["direction"])
        assert (signed[k]["eligible"] == "1") == (r["workbook_prefix"] == "0")
    assert sum(bool(r["asof_sign"]) for r in fuel.values()) == 178
    assert {k for k,r in fuel.items() if r["workbook_sign"] != r["direction"]} == {"2017-01-05", "2017-02-01"}
    used = {k:r["decision"] for k,r in fuel.items() if r["decision"]}
    assert len(used) == 23
    assert used == {r["turn"]:r["decision"] for r in rows("release_evidence") if r["signal"]=="2379"}
    assert sum(fuel[k]["asof_sign"]=="1" for k in used) == 14
    assert all(fuel[k]["workbook_sign"]==fuel[k]["direction"]=="1" for k in used)
    assert fuel["2012-05-02"]["prefix_reprinted"] == fuel["2012-05-02"]["workbook_prefix"] == "31"
    assert fuel["2020-09-02"]["changed_by_then"] == "22"
    assert fuel["2026-11-04"]["weeks"] == "62" and fuel["2026-11-04"]["changed_by_then"] == "0"
    print("Archived EIA comparisons confirm 178 complete assessment signs, including 13 Q16 uses and the cut.")


def curve_replay():
    """Check release provenance and the dated coverage of actual US inputs."""
    with gzip.open(ROOT/"curve_inputs.csv.gz", "rt") as f:
        source = list(csv.DictReader(f))
    assert len(source) == len({r["url"] for r in source}) == 1897+252
    assert sum(r["asof"].endswith("-07") for r in source) == 1897
    for r in source:
        assert r["url"].startswith("https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+
                                   r["series"]+"&vintage_date="+r["asof"]+"&cosd=")
        assert re.fullmatch(r"[a-f0-9]{64}", r["sha256"])
        assert 7 <= date.fromisoformat(r["asof"]).day <= 14 and 0 <= int(r["months"]) <= 7
    board = keyed("h15_issues", "scheduled")
    assert len(board) == 238
    for d, r in board.items():
        assert r["url"] == "https://www.federalreserve.gov/releases/h15/"+r["file"][4:12]+"/"
        assert (r["by_day_7"] == "1") == (r["published"] <= d)
        assert all(re.fullmatch(r"[a-f0-9]{64}", r[k]) for k in ("raw_sha256", "table_sha256"))
    data = list(rows("curve_vintages"))
    assert len(data) == len({(r["signal"], r["available"]) for r in data}) == 1738
    for key, count, equal_count in (("spread", 441, 441), ("paired", 1020, 952), ("with_board", 1065, 997)):
        assert sum(r[key+"_months"] == "7" for r in data) == count
        assert sum(r[key+"_equal"] == "7" for r in data) == equal_count
        assert all(r[key+"_sign"] == ("1" if r[key+"_months"] == "7" else "") for r in data)
    for r in data:
        if r["paired_months"] != r["with_board_months"]:
            assert r["paired_months"] == "6" and r["with_board_months"] == "7"
            assert board[r["available"]]["by_day_7"] == "1"
        if r["onset_uses"] != "0" or r["cut_uses"] != "0":
            assert r["with_board_months"] in ("7", "")
    l2 = [r for r in data if r["series"] == "curve2"]
    for key, expected, n in (
        ("l2_assigned", {e["release"] for e in rows("episodes") if e["lead"] == "L2" and e["release"]}, 10),
        ("l2_first", {e["first_release"] for e in rows("alarm_dates") if e["lead"] == "L2"}, 16),
    ):
        found = [r for r in l2 if r[key] == "1"]
        assert {r["available"] for r in found} == expected
        assert sum(r["with_board_sign"] == "1" for r in found) == n
    assert all(r["direction"] == "0" for r in l2 if r["with_board_months"] == "6")
    print("The 2,149 ALFRED captures and 238 Board issues reconcile to all three spread ledgers.")


def spread_history():
    data = keyed("spread_history", "signal", "available")
    assert len(data) == 1738
    for r in rows("curve_vintages"):
        x = data[r["signal"], r["available"]]
        assert all(x[k] == r[k] for k in r.keys() & x.keys())
        assert (int(x["margin_sum_bp"]) > 0) == (x["direction"] != "0")
        if r["available"] < "1996-12-07":
            assert x["export_2004_equal"] == "7" and x["export_2004"] == r["direction"]
    cols = ("export_2004", "h15_month", "h15_daily_legs", "treasury_daily_legs", "h15_daily_spread")
    for name, coverage, matches in (
        ("curve2", (332,600,600,437,600), (332,600,600,437,590)),
        ("curve3m", (265,533,533,437,533), (265,533,533,437,527)),
        ("baa", (337,483,363,0,363), (337,483,362,0,361))
    ):
        part = [v for v in data.values() if v["series"] == name]
        for col, n, hits in zip(cols, coverage, matches, strict=True):
            present = [v for v in part if v[col]]
            assert len(present) == n and sum(v[col] == v["direction"] for v in present) == hits
            assert all(v[col] in ("-1","0","1") and 0 <= int(v[col+"_equal"]) <= 7 for v in present)
            assert all(bool(v[col]) == bool(v[col+"_equal"]) for v in part)
    early = [r for (_, t), r in data.items() if t < "1996-12-07"]
    assert len(early) == 655 and sum(int(r["onset_uses"]) for r in early) == 29
    assert [sum(int(r[k]) for r in early) for k in ("l2_first","l2_assigned")] == [13,6]
    tight = {t for (k,t),r in data.items() if k == "1932" and r["l2_assigned"] == r["margin_sum_bp"] == "1"}
    assert len(tight) == 6
    tied = {t for t in tight if data["1932",t]["h15_daily_spread"] == "0"}
    assert tied == {"1977-06-07","1979-05-07","2002-07-07"}
    assert all(data["1932",t]["l2_first"] == "1" for t in tied)
    q06 = {t for (k,t),r in data.items() if k == "1932" and r["onset_uses"] == "1" and r["h15_daily_spread"] == "0"}
    assert q06 == {"1977-06-07","1979-05-07","2019-05-07"}
    q18 = keyed("odds_now", "id")["Q18"]
    x, y = [data["1968",q18[key]] for key in ("leg1_qualifying_turn","leg1_opposite_since")]
    assert x["margin_sum_bp"] == x["cut_uses"] == "1" and x["direction"] == "-1" and y["direction"] == "1"
    assert all(x[field] == "-1" and y[field] == "1" for field in cols[1:])
    end = date.fromisoformat(keyed("month_end", "id")["Q18"]["calendar_end"])
    assert (end-date.fromisoformat(q18["leg1_qualifying_turn"])).days == 450
    docs = keyed("spread_documents", "source", "issue")
    assert len(docs) == 5 and all(re.fullmatch("[a-f0-9]{64}", r["sha256"]) for r in docs.values())
    for name in ("GS10","GS3M"):
        for t in ("1996-12-03","1997-08-29"):
            assert docs[name,t]["url"] == ("https://alfred.stlouisfed.org/graph/alfredgraph.csv?"
                                           f"id={name}&vintage_date={t}&cosd=1996-03-01&coed=1996-09-01")
    assert docs["h15-19961007.html","1996-10-07"]["url"] == "https://www.federalreserve.gov/releases/h15/19961007/"
    print("All 655 early monthly spread assessments agree with the 2004 export. Their issue dates remain open.")


def survey_replay():
    with gzip.open(ROOT/"survey_inputs.csv.gz", "rt") as f:
        files = list(csv.DictReader(f))
    assert Counter(r["stage"] for r in files) == {"scheduled": 1136, "decision": 47}
    assert len(files) == len({r["url"] for r in files})
    for r in files:
        assert r["url"].startswith("https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+
                                   r["series"]+"&vintage_date="+r["asof"]+"&cosd=")
        assert r["url"].endswith("&coed="+r["reference"])
        assert r["last_in_file"] <= r["reference"] < r["asof"] <= CUT.isoformat()
        assert re.fullmatch(r"[a-f0-9]{64}", r["sha256"])
    checks = keyed("survey_vintages", "id", "scheduled")
    assert len(checks) == 4023
    assert Counter(r["status"] for r in checks.values()) == {
        "prior": 2747, "incomplete": 43, "same": 1131, "absent": 51, "additional": 51}
    for rec in checks.values():
        if rec["status"] in ("prior", "incomplete"):
            assert rec["asof_sign"] == ""
        else:
            assert (rec["asof_sign"] == rec["sealed_sign"]) == (rec["status"] == "same")
    uses = keyed("survey_uses", "id", "decision")
    assert len(uses) == 141
    original = keyed("turn_attribution", "id", "decision")
    for key, r in uses.items():
        assigned = original[key]
        assert assigned["turn_1"] == r["scheduled"] and assigned["side_1"] == r["sealed_sign"]
        assert checks[r["id"], r["scheduled"]]["asof_sign"] == r["asof_sign"]
        group = [x for (q, d), x in checks.items() if q == r["id"] and r["earliest"] <= d <= r["latest"]]
        assert len(group) == int(r["assessments"]) == int(assigned["reports_1"])
        seen = sorted(x["scheduled"] for x in group if x["asof_sign"] == r["sealed_sign"])
        assert "|".join(seen) == r["same_side_dates"]
        assert sum(bool(x["asof_sign"]) for x in group) == int(r["checks"])
        assert r["none_in_complete_window"] == (str(int(not seen)) if len(group) == int(r["checks"]) else "")
    hours = [r for (q, _), r in uses.items() if q == "Q03"]
    assert len(hours) == 23 and sum(r["asof_sign"] == "-1" for r in hours) == 13
    assert sum(r["decision_vintage_sign"] == "-1" for r in hours) == 14
    assert sum(int(r["none_in_complete_window"]) for r in hours) == 7
    assert uses["Q11", "2022-04-29"]["none_in_complete_window"] == "1"
    assert uses["Q13", "2026-12-16"]["asof_sign"] == "-1"
    print("Six vintage checks cover 4,023 assessments, 138 historical assignments and three at the cut.")


def revision_checks():
    """Reconstruct the switch dates and timing from the signed release ledger."""
    paths = keyed("revision_path", "id", "decision")
    uses = {
        (r["id"], r["decision"]): r
        for r in rows("survey_uses")
        if r["id"] in {"Q01", "Q03", "Q11"} and r["status"] != "prior" and r["sample"] == "discovery"
    }
    assert paths.keys() == uses.keys() and len(paths) == 31
    with gzip.open(ROOT / "flag_history.csv.gz", "rt") as f:
        ends = {(r["id"], r["decision"]): r["end"] for r in csv.DictReader(f) if r["status"] == "fresh"}
    with gzip.open(ROOT / "revision_editions.csv.gz", "rt") as f:
        issues = list(csv.DictReader(f))
    assert len(issues) == len({x["url"] for x in issues})
    main, trace, initial = set(), set(), set()
    for x in issues:
        assert re.fullmatch(r"[a-f0-9]{64}", x["sha256"])
        assert x["url"].startswith(
            "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="
            + x["series"]
            + "&vintage_date="
            + x["asof"]
            + "&cosd="
        )
        assert x["last"] <= x["asof"] <= str(CUT)
        if x["role"] == "trace":
            trace.add((x["series"], x["asof"], x["last"]))
        elif x["role"] == "initial":
            assert x["series"] == "AWHMAN"
            initial.add(x["asof"])
        else:
            main.add((x["series"], x["asof"]))
    assert (len(main), len(trace), len(initial), len(issues)) == (630, 75, 232, 937)
    hours_reports = keyed("hours_reports", "reference")
    originals = {r["reference"]:r for r in rows("survey_vintages") if r["id"] == "Q03"}
    assert len(hours_reports) == 676 and originals.keys() == hours_reports.keys()
    for ref, r in hours_reports.items():
        original = originals[ref]
        assert r["scheduled"] == original["scheduled"] and r["decisions"] == original["decision_dates"]
        assert r["sealed"] == original["sealed_sign"] and r["on_schedule"] == original["asof_sign"]
        assert (r["retained"] != "") == (r["available"] == "19")
        if r["first_record"]:
            assert r["first_record"] in initial or ("AWHMAN", r["first_record"]) in main
            if r["retained"]:
                assert r["first_record"] <= r["scheduled"]
        if r["decisions"]:
            assert paths["Q03", r["decisions"]]["initial_date"] == r["first_record"]
    assert {ref for ref,r in hours_reports.items() if not r["retained"]} == {"2025-09-01","2025-10-01"}
    for kind, wanted in (("retained",(48,6,9)),("on_schedule",(60,13,16))):
        same = sum(r[kind] == r["sealed"] != "0" for r in hours_reports.values())
        assigned = sum(r[kind] == "-1" for r in hours_reports.values() if r["decisions"])
        within = sum(any(r[kind] == "-1" and u["earliest"] <= r["scheduled"] <= u["latest"]
                         for r in hours_reports.values()) for u in uses.values() if u["id"]=="Q03")
        assert (same,assigned,within) == wanted
    with gzip.open(ROOT / "revision_signs.csv.gz", "rt") as f:
        by_key = defaultdict(dict)
        covered = set()
        for r in csv.DictReader(f):
            key = r["id"], r["decision"]
            use, d = uses[key], r["asof"]
            assert d not in by_key[key] and use["reference"] <= d <= str(CUT)
            assert r["sign"] in ("", "-1", "0", "1")
            by_key[key][d] = r["sign"]
            if d in (use["scheduled"], use["decision"]):
                assert use[r["source"]] == d and r["source"] in ("scheduled", "decision")
            elif r["source"] == "trace":
                covered.add((use["series"], d, use["reference"]))
            else:
                assert r["source"] == "calendar" and (use["series"], d) in main
    assert covered == trace and by_key.keys() == paths.keys()
    for key, p in paths.items():
        use, signs = uses[key], by_key[key]
        assert (
            p["reference"] == use["reference"] and p["scheduled"] == use["scheduled"] and p["end"] == ends[key]
        )
        assert p["assigned"] == use["sealed_sign"] and p["same_side_dates"] == use["same_side_dates"]
        assert p["on_schedule"] == signs[p["scheduled"]] == use["asof_sign"]
        assert p["at_decision"] == signs[p["decision"]] == use["decision_vintage_sign"]
        assert p["at_end"] == signs[p["end"]] and p["at_cut"] == signs[str(CUT)] == p["assigned"]
        assert all(d in signs for s, d in main if s == use["series"] and d >= p["reference"])
        valid = sorted(d for d in signs if signs[d])
        assert len(valid) == int(p["observations"]) and p["initial_date"] == valid[0]
        assert p["initial"] == signs[valid[0]]
        assert all(d < valid[0] for d in signs if not signs[d])
        changed = []
        for a, b in zip(valid, valid[1:]):
            if signs[a] != signs[b]:
                assert (date.fromisoformat(b) - date.fromisoformat(a)).days == 1
                changed.append(b)
        assert "|".join(changed) == p["switch_dates"] and int(p["switches"]) == len(changed)
        assert p["seen_through_cut_from"] == (changed[-1] if changed else valid[0])
        seen = [d for d in valid if signs[d] == p["assigned"]]
        first = min(d for d in seen if d >= p["scheduled"])
        assert p["first_seen"] == seen[0] and first == p["first_from_schedule"]
        assert (
            int(p["days_from_schedule"])
            == (date.fromisoformat(first) - date.fromisoformat(p["scheduled"])).days
        )
        expect = next(
            s
            for s, d in (
                ("scheduled", p["scheduled"]),
                ("by_decision", p["decision"]),
                ("by_end", p["end"]),
                ("later", str(CUT)),
            )
            if first <= d
        )
        assert p["first_stage"] == expect
    hours = [p for p in paths.values() if p["id"] == "Q03"]
    assert Counter(p["first_stage"] for p in hours) == {
        "scheduled": 13,
        "by_decision": 1,
        "by_end": 1,
        "later": 8,
    }
    assert sum(p["first_seen"] > p["end"] for p in hours) == 7
    assert paths["Q11","2022-04-29"]["first_seen"] == "2023-01-12"
    assert paths["Q03","2002-11-29"]["first_seen"] == "2002-09-06"
    assert sum(int(r["switches"]) for r in paths.values()) == 62
    assert sum(p["switches"] == "0" for p in hours) == 4
    with gzip.open(ROOT / "lift_by_date.csv.gz", "rt") as f:
        late = sum(
            float(r["total_pp"])
            for r in csv.DictReader(f)
            if r["id"] == "Q03" and r["pool"] == "all" and paths["Q03", r["date"]]["first_stage"] == "later"
        )
    assert round(late, 1) == 16.0
    print(
        "Reconciled all 31 factory and survey turns. Eight hours assignments stayed absent through the endpoint."
    )


def survey_history():
    """One report per month and complete as-of histories can yield different signs."""
    with gzip.open(ROOT/"survey_reports.csv.gz", "rt") as f:
        reports = list(csv.DictReader(f))
    assert len({r["url"] for r in reports}) == len(reports) == 275
    dated = set()
    for r in reports:
        assert re.fullmatch("[a-f0-9]{64}", r["sha256"])
        if r["series"] == "BCICP":
            assert r["url"].startswith("https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI,4.0/")
            continue
        assert r["url"].startswith("https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+
                                   r["series"]+"&vintage_date="+r["asof"]+"&cosd=")
        assert r["url"].endswith("&coed="+r["reference"])
        if r["available"] == "1":
            dated.add((r["series"],r["reference"]))
    assert Counter(k for k,d in dated) == {"GACDFSA066MSFRBPHI":139, "NOCDFSA066MSFRBPHI":77}
    original = keyed("survey_vintages","id","scheduled")
    with gzip.open(ROOT/"survey_history.csv.gz","rt") as f:
        data = list(csv.DictReader(f))
    panel = {(r["id"],r["source"],r["scheduled"]): r for r in data}
    assert len(data) == len(panel) == 2013
    shared = ("reference","sealed_sign","asof_sign","onset_uses","cut_uses")
    for (q,s,t),r in panel.items():
        assert all(r[k] == original[q,t][k] for k in shared)
        if r["last_report"]:
            assert r["reference"] <= r["last_report"] <= t
        if s == "saved_ALFRED":
            assert (original[q,t]["series"],r["reference"]) in dated
        if q in ("Q01","Q11") and s != "FF":
            assert panel[q,"FF",t]["possible"] == r["possible"]
    for q,s,n,agree,uncertain in (("Q08","OECD_4.0",643,643,0),("Q01","FF",221,206,0),
                                  ("Q11","FF",233,206,0),("Q13","Investing",121,104,14),
                                  ("Q13","saved_ALFRED",55,49,3)):
        v = [r for (a,b,t),r in panel.items() if (q,s) == (a,b)]
        assert (len(v),sum(r["sealed_sign"] == r["possible"] for r in v),
                sum("|" in r["possible"] for r in v)) == (n,agree,uncertain)
    uses = keyed("survey_uses","id","decision")
    for q,d in (("Q01","2011-12-30"),("Q11","2008-01-31"),("Q11","2022-04-29")):
        window = uses[q,d]
        signs = [r["possible"] for (a,b,t),r in panel.items()
                 if (a,b) == (q,"FF") and window["earliest"] <= t <= window["latest"]]
        assert len(signs) == int(window["assessments"]) == 5 and "1" not in signs
    now = keyed("odds_now","id")
    annotations = {q:r["leg1_saved_report_sign"] for q,r in now.items() if r["leg1_saved_report_sign"]}
    assert annotations == {"Q01":"1","Q11":"1","Q13":"0"}
    for q,v in annotations.items():
        assert panel[q,"saved_ALFRED",now[q]["leg1_qualifying_turn"]]["possible"] == v
    assert now["Q13"]["status"] == "inactive" and now["Q13"]["leg1_release_status"] == "archive"
    for s in ("Investing","saved_ALFRED"):
        assert min(r["reference"] for (q,b,t),r in panel.items()
                   if (q,b) == ("Q13",s) and r["states_after"] == "1") == "2026-04-01"
    for s in ("asof_2026-11-07","asof_2026-12-16","saved_ALFRED"):
        window = uses["Q13","2026-12-16"]
        signs = [r["possible"] for (q,b,t),r in panel.items()
                 if (q,b) == ("Q13",s) and window["earliest"] <= t <= window["latest"]]
        assert len(signs) == 8 and signs.count("-1") == int(s != "saved_ALFRED")
    print("Stored survey reports and full histories compared at the original cut. Q13 depends on the history.")


def ism_replay():
    manifest = keyed("ism_inputs", "file")
    assert set(manifest) == {"fedstl.dat", "fedstl.idx"}
    for filename, source in manifest.items():
        assert source["url"].startswith("https://raw.githubusercontent.com/progtologist/gretl/")
        assert source["url"].endswith("/bcih/"+filename) and re.fullmatch(r"[a-f0-9]{64}", source["sha256"])
    tape = keyed("ism_timing", "signal", "scheduled")
    assert len(tape) == 2739
    totals = {"L1": (939, 787, 780, 232, 226), "864": (588, 450, 446, 135, 135),
              "1445": (608, 454, 454, 234, 234), "1554": (604, 454, 448, 134, 134)}
    for name, expected in totals.items():
        check = [r for (s, _), r in tape.items() if s == name]
        old = [r for r in check if r["snapshot_months"] == "7"]
        dated = [r for r in check if r["calendar_dated"] == "7"]
        assert (len(check), len(old), sum(int(r["snapshot_agreement"]) for r in old),
                len(dated), sum(int(r["calendar_agreement"]) for r in dated)) == expected
        for r in dated:
            gap = (date.fromisoformat(r["scheduled"])-date.fromisoformat(r["calendar_publication"])).days
            assert gap == int(r["extra_days"]) >= 0
    for label, table, k in (("l1_first", "alarm_dates", "first_release"), ("l1_hit", "episodes", "release")):
        assert {d for (s, d), r in tape.items() if r[label] == "1"} == {
            r[k] for r in rows(table) if r["lead"] == "L1" and r[k]}
    hits = [r for r in tape.values() if r["l1_hit"] == "1" and r["calendar_dated"] == "7"]
    assert len(hits) == 6 and all(r["calendar_agreement"] == "1" for r in hits)
    assert sorted(int(r["extra_days"]) for r in hits) == [0, 2, 10, 31, 31, 33]
    observed = Counter()
    for r in rows("turn_attribution"):
        for j in ("1", "2"):
            key = (r["signal_"+j], r["turn_"+j])
            if key[0] in totals and key[1]:
                src = tape[key]
                assert r["side_"+j] == src["direction"]
                label = "onset_uses" if r["sample"] == "discovery" else "cut_uses"
                assert r["id"] in src[label].split("|")
                observed[label] += 1
    assert observed == {"onset_uses": 125, "cut_uses": 6}
    print("The 2,739 manufacturing assessments reconcile to the L1 calendars and 125 map uses.")


def pmi_replay():
    """Check the pre-2008 survey splice against the frozen dates and published archive signs."""
    documents = keyed("pmi_documents", "file")
    assert Counter(v["role"] for v in documents.values()) == {
        "method": 4, "components": 1, "headline": 18, "exclude": 2}
    editions = []
    for name, r in documents.items():
        assert re.fullmatch("[0-9a-f]{64}", r["sha256"])
        if name.endswith(".idx"):
            pair = documents[name[:-3]+"dat"]
            assert pair["role"] == r["role"] and pair["url"] == r["url"][:-3]+"dat"
            if r["role"] == "headline":
                editions.append("fed_"+date.fromisoformat(name[:10]).strftime("%Y%m"))
    assert len(set(editions)) == 9 and editions == sorted(editions)
    original = {r["reference"]: r for r in rows("ism_timing")
                if r["signal"] == "L1" and "2001" <= r["reference"] < "2008"}
    panel = keyed("pmi_formula", "reference")
    assert len(panel) == 84 and panel.keys() == original.keys()
    for d, r in panel.items():
        assert all(r[k] == original[d][k] for k in ("direction", "scheduled", "l1_first", "l1_hit"))
        assert (r["fed2014_prior_fits"], r["fed2014_equal_fits"]) == ("0", "1")
        assert r["direction"] in r["fed2014_equal_signs"].split("|") or d < "2001-07"
        if d <= "2001-08-01":
            assert (r["bbe_prior_fits"], r["bbe_equal_fits"]) == ("1", "0")
            assert r["bbe"] in r["bbe_prior_signs"].split("|")
        else:
            assert all(not v for name, v in r.items() if name.startswith("bbe"))
    assert Counter(r["same_0709_0806"] for r in panel.values()) == {"": 5, "0": 78, "1": 1}
    assert [sum(bool(r[k]) for r in panel.values()) for k in editions] == [44,56,58,63,66,70,79,84,84]
    assert [sum(r[k] != r["direction"] for r in panel.values() if r[k]) for k in editions] == [5,6,6,5,7,7,9,2,2]
    assert {d for d, r in panel.items() if r["l1_hit"] == "1"} == {
        "2001-07-01", "2003-06-01", "2005-08-01", "2007-03-01"}
    for month, old, new in (("05", "1", "0"), ("07", "0", "1")):
        r = panel["2001-"+month+"-01"]
        assert r["direction"] == new and r["bbe"] == old
        assert [r[k] for k in editions] == [old]*7+[new]*2
        assert r["bbe_prior_signs"] == r["fed2014_prior_signs"] == old
    for d, n, hits in (("2003-06-01", 7, 5), ("2005-08-01", 6, 6), ("2007-03-01", 1, 1)):
        r = panel[d]
        signs = [r[k] for k in editions[:7] if r[k]]
        assert (len(signs), signs.count("1"), signs.count("0")) == (n, hits, n-hits)
        assert r["fed_200806"] == r["fed_200811"] == "1"
    assert all(panel["2003-01-01"][k] == "1" for k in editions)
    assert [k for k in editions if panel["2003-07-01"][k] == "1"] == ["fed_200509", "fed_200511"]
    manufacturing_charts(documents, panel)
    print("Four L1 assignments checked against nine archived manufacturing histories and two weight schedules.")


def manufacturing_charts(documents, panel):
    """Reconcile the vintage chart comparisons, including omitted and indeterminate points."""
    release = keyed("ism_timing", "signal", "reference")
    tape = keyed("pmi_chart_signs", "signal", "reference")
    charts = keyed("pmi_charts", "issue", "signal")
    assert len(tape) == 996 and len(charts) == 12
    for key, r in tape.items():
        assert all(r[k] == release[key][k] for k in r.keys() & release[key].keys())
        if key[0] == "L1" and key[1] in panel:
            assert r["bbe"] == panel[key[1]]["bbe"]
    for (issue, signal), src in charts.items():
        assert documents[src["file"]]["role"] == "method" and src["file"].endswith(".pdf")
        assert .98 < float(src["correlation_2014"]) <= 1
        assert int(src["vertices"])-int(src["poppler_vertices"]) in (0, 1)
        values = [r for (s, _), r in tape.items() if s == signal and r[issue]]
        counts = Counter(r[issue] for r in values)
        assert counts.keys() <= {"-1", "0", "1", "gap", "unclear"}
        assert all(src["first"] <= r["reference"][:7] <= src["last"] for r in values)
        assert int(src["assessments"]) == len(values)
        assert int(src["gaps"]) == counts["gap"] and int(src["unclear"]) == counts["unclear"]
        assert int(src["resolved"]) == len(values)-counts["gap"]-counts["unclear"]
        assert int(src["agree"]) == sum(r[issue] == r["direction"] for r in values)
    assert [sum(int(v[k]) for v in charts.values()) for k in
            ("vertices", "poppler_vertices", "assessments", "gaps", "unclear", "resolved", "agree")] == [
                1636, 1635, 1293, 46, 41, 1206, 1168]
    for issue, hits, first in (("nov02", (3,5), (9,12)), ("may03", (3,5), (10,13)),
                               ("aug08", (3,3), (4,4)), ("bbe", (10,11), (24,26))):
        for flag, counts in (("l1_hit", hits), ("l1_first", first)):
            spans = [r[issue] for r in tape.values() if r[flag] == "1" and r[issue]]
            assert (spans.count("1"), len(spans)) == counts
    for issue in ("nov02", "may03"):
        for earlier, original in (("1984-12", "1985-01"), ("2001-05", "2001-07")):
            assert tape["L1", earlier+"-01"][issue] == "1" and tape["L1", original+"-01"][issue] == "0"
    assert tape["L1", "2002-12-01"]["may03"] == "1" and tape["L1", "2003-01-01"]["may03"] == "0"
    assert (tape["1554", "2007-08-01"]["aug08"], tape["1554", "2007-09-01"]["aug08"]) == ("-1", "0")
    for ref in ("2000-05-01", "2001-03-01"):
        obs = tape["1445", ref]
        assert obs["onset_uses"] == "Q16" and obs["nov02"] == obs["direction"] == "-1" and obs["may03"] == "0"


def ip_replay():
    """Tie both G.17 and ALFRED issue dates back to the unchanged IP assessments."""
    files = keyed("realtime_sources", "file")
    vintages = {Path(k).stem for k in files if k.startswith("vintages/")}
    assert len(vintages) == 1227
    months = keyed("ip_months", "reference")
    assert len(months) == 658 and len({x["board"] for x in months.values()}) == 657
    for k, (ref, r) in enumerate(sorted(months.items()), 1972*12+1):
        assert ref == date(k//12, k%12+1, 1).isoformat()
        assert ref < r["board"] <= CUT.isoformat() and r["alfred"] in vintages
        assert int(r["stamp_gap"]) == (date.fromisoformat(r["alfred"])-date.fromisoformat(r["board"])).days
        assert int(r["stamp_gap"]) == int(ref == "1985-11-01")
        if r["same_pair"] == "1":
            assert float(r["absolute_change_gap_pp"]) == 0
        assert 0 <= float(r["absolute_change_gap_pp"]) < 0.1
    assert sum(int(r["same_pair"]) for r in months.values()) == 488
    assert sum(int(r["same_change_tenth_pp"]) for r in months.values()) == 638
    assert {d for d, r in months.items() if r["overlaps_at_printed_precision"] == "0"} == {
        "1994-10-01", "1995-10-01"}
    signs = keyed("ip_signs", "id", "scheduled")
    assert Counter(q for q, _ in signs) == {"Q10": 606, "Q12": 640}
    assert {(q, d, r["mirror_direction"]) for (q, d), r in signs.items() if r["same"] == "0"} == {
        ("Q10", "1994-03-15", "-1"), ("Q10", "1994-05-16", "1"), ("Q12", "1995-10-17", "1")}
    for (q, d), r in signs.items():
        src = months[r["reference"]]
        assert (src["board"], src["alfred"]) == (d, r["alfred"])
        assert (r["direction"] == r["mirror_direction"]) == (r["same"] == "1")
        if r["same"] == "0":
            assert r["direction"] == "0"
        if r["map_use"] or r["l3_assigned"] == "1" or r["l3_first"] == "1":
            assert d == r["alfred"] and r["direction"] == r["mirror_direction"] == "-1"
    expected = {(r["id"], r["turn_1"]): r["sample"] for r in rows("turn_attribution")
                if r["id"] in ("Q10", "Q12") and r["turn_1"]}
    assert {k: r["map_use"] for k, r in signs.items() if r["map_use"]} == expected
    assert Counter(expected.values()) == {"discovery": 45, "snapshot": 2}
    q12 = {d for q, d in signs if q == "Q12"}
    anchors = {r["release"] for r in rows("episodes") if r["lead"] == "L3" and r["release"]}
    first = {r["first_release"] for r in rows("alarm_dates") if r["lead"] == "L3"}
    assert {d for d in q12 if signs["Q12", d]["l3_assigned"] == "1"} == anchors and len(anchors) == 13
    assert {d for d in q12 if signs["Q12", d]["l3_first"] == "1"} == first & q12
    assert len(first & q12) == 32 and len(first) == 61
    print("Two IP archives agree on 1,243 of 1,246 assessments, including every assigned monthly turn.")


def assigned_releases():
    data = keyed("release_evidence", "id", "decision", "leg")
    trace = keyed("turn_attribution", "id", "decision")
    now = keyed("odds_now", "id")
    questions = keyed("odds_map", "id")
    assert len(data) == 594 and len(trace) == 506
    counts = defaultdict(Counter)
    surveys = keyed("survey_uses", "id", "decision")
    gaps = keyed("release_gaps", "signal", "available")
    ism = keyed("ism_timing", "signal", "scheduled")
    spread = keyed("curve_vintages", "signal", "available")
    ip = keyed("ip_signs", "signal", "scheduled")
    priority = ["absent", "unverified", "market", "calendar", "archive"]
    for (q, d), r in trace.items():
        checks = []
        for i in "12":
            if not r["signal_"+i]:
                continue
            leg = data.pop((q, d, i))
            for k in ("signal", "turn", "side"):
                assert leg[k] == r[k+"_"+i]
            assert leg["original_quality"] == r["quality_"+i] and r["sample"] == leg["sample"]
            status, src, code = leg["status"], leg["source"], leg["signal"]
            key = code, leg["turn"]
            checks.append(leg)
            if r["sample"] == "snapshot":
                for k in ("status", "method"):
                    assert leg[k] == now[q]["leg"+i+"_release_"+k]
            if not leg["turn"]:
                assert r["sample"] == "snapshot" and status == "no_turn" and not leg["method"]
            elif src == "survey_uses.csv":
                s = surveys[q, d]
                assert s["scheduled"] == leg["turn"] and code == s["signal"]
                assert status == ("archive" if s["asof_sign"] == leg["side"] else
                                  "absent" if s["asof_sign"] else "unverified")
                for k in ("none_in_complete_window", "decision_vintage_sign"):
                    assert leg[k] == s[k]
            elif src == "ip_signs.csv":
                assert status == "archive" and ip[key]["mirror_direction"] == leg["side"]
            elif src == "curve_vintages.csv":
                assert status == ("archive" if spread[key]["with_board_sign"] == "1" else "unverified")
            elif src == "ism_timing.csv":
                s = ism[key]
                assert status == ("archive" if s["archived_months"] == "7" else
                                  "calendar" if s["calendar_dated"] == "7" else "unverified")
                assert (leg["older_export_conflict"] == "1") == (s["snapshot_agreement"] == "0")
            elif src == "joint_prefix.csv":
                assert status == "market" and code in ("3029", "3073")
            else:
                assert code in ("1893", "1894", "2378", "2379")
                assert (src == "release_gaps.csv") == (key in gaps)
                expected = leg["original_quality"] == "True" and key not in gaps
                assert status == ("archive" if expected else "unverified")
        if r["sample"] == "discovery":
            status = min((x["status"] for x in checks), key=priority.index)
            counts[q][status] += 1
            for k in ("none_in_complete_window", "older_export_conflict"):
                counts[q][k] += int(any(x[k] == "1" for x in checks))
    assert not data and counts.keys() == questions.keys()
    assert sum(counts.values(), Counter()) == dict(archive=156, calendar=32, market=48, unverified=239,
                                                   absent=11, none_in_complete_window=8, older_export_conflict=2)
    for q, rec in questions.items():
        assert sum(counts[q][k] for k in priority) == int(rec["n_episodes"])
        for k in priority+["none_in_complete_window", "older_export_conflict"]:
            assert int(rec["n_release_"+k]) == counts[q][k]
    print("Release evidence covers every required input to 486 US onsets and 20 readings at the cut.")


def fed_replay():
    statements = keyed("fed_statements", "published")
    assert len(statements) == 93 and list(statements) == sorted(statements)
    assert Counter(r["direction"] for r in statements.values()) == {"1": 53, "-1": 40}
    assert next(iter(statements)) == "1994-02-04" and max(statements) == "2026-12-09"
    entries = [r for r in rows("odds_episodes") if r["sample"] == "discovery"]
    timing = Counter()
    for stamp, r in statements.items():
        gap = (date.fromisoformat(r["effective"])-date.fromisoformat(stamp)).days
        assert gap in (0, 1)
        timing["next"] += gap
        for k in ("statement", "board_table"):
            assert r[k].startswith("https://www.federalreserve.gov/")
        for k in ("statement_sha256", "board_sha256"):
            assert re.fullmatch("[0-9a-f]{64}", r[k])
        assert stamp.replace("-", "") in r["statement"]
        assert r["phase"] == ("hiking" if r["direction"] == "1" else "cutting")
        times = [r[k] for k in ("explicit_time_et", "feds_table_et", "jk_et") if r[k]]
        assert times and all(re.fullmatch(r"\d\d:\d\d", t) for t in times)
        timing["differences"] += len(set(times)) > 1
        timing["overlap"] += len(times) > 1
        uses = [e for e in entries if e["decision"] == stamp]
        assert int(r["us_onsets"]) == len(uses)
        if r["month_end"] == "1":
            assert all(t <= "14:15" for t in times) and len(set(times)) == 1
            assert all(e["fed"] == r["phase"] for e in uses)
            timing["coincide"] += 1
            timing["onsets"] += len(uses)
            if r["prior_day"] != r["phase"]:
                timing["changed"] += len(uses)
        else:
            assert not uses
    assert timing == dict(next=33, differences=4, overlap=64, coincide=9, onsets=17, changed=5)
    assert Counter(r["fed"] for r in entries) == dict(unknown=157, hiking=116, cutting=90, pause=123)
    assert all(r["fed_phase"] == "hiking" for r in rows("odds_now"))
    print("All 93 Fed notices have dated times, including nine month-ends with 17 onsets.")


def primary_counts():
    """Recombine the three disjoint types of sets into the registered exact law."""
    tables = keyed("primary_counts", "lead", "hits")
    spacing = keyed("spacing", "id")
    shares = {"L1": (75.31, 94.68, .0548), "L2": (70.38, 95.29, .1784), "L3": (43.86, 82.36, 1.8873)}
    for r in rows("primary"):
        lead, n, hits = r["lead"], int(r["n_episodes"]), int(r["hits"])
        cells = [tables.pop((lead, str(j))) for j in range(n + 1)]
        for j, row in enumerate(cells):
            parts = [int(row[s]) for s in ("repeats_release", "distinct_close", "spaced")]
            assert min(parts) >= 0 and sum(parts) == int(row["total"])
            assert j >= 2 or parts[0] == 0
        total = sum(int(x["total"]) for x in cells)
        tail = sum(int(x["total"]) for x in cells[hits:])
        assert total == int(spacing[lead]["total_sets"])
        assert sum(int(x["spaced"]) for x in cells) == int(spacing[lead]["sets_spaced"])
        assert int(cells[hits]["spaced"]) >= 1
        equal(tail/total, r["placebo_p"])
        equal(sum(j*int(x["total"]) for j,x in enumerate(cells))/(n*total), r["matched"])
        assert (round(100*sum(int(x["repeats_release"]) for x in cells)/total, 2),
                round(100*sum(int(x["repeats_release"]) for x in cells[hits:])/tail, 2),
                round(100*sum(int(x["spaced"]) for x in cells[hits:])/tail, 4)) == shares[lead]
    assert not tables
    print("All 66 exact placebo counts reconcile to the original three matched rates and tails.")


def event_marks():
    """Link comparisons back to all eligible L2/L3 dates and their locked representatives."""
    files = {Path(r["file"]).stem: r["file"][:3] for r in rows("path_files")}
    files["SP500"] = "SPX"
    events = keyed("event_marks", "lead", "event", "source")
    counts = Counter((l, r["check"]) for (l, _, _), r in events.items())
    assert counts == {("L2", "same"): 43, ("L2", "missing"): 1,
                      ("L3", "same"): 42, ("L3", "lookback"): 4,
                      ("L3", "cancelled"): 2, ("L3", "earlier"): 1}
    linked = defaultdict(set)
    agrees = set()
    for (lead, event, source), r in events.items():
        assert files[source] == {"L2": "SPX", "L3": "DXY"}[lead]
        assert r["start"] < event <= r["known"]
        linked[lead, r["anchor"]].add(event)
        status = r["check"]
        if status == "same":
            agrees.add((lead, event))
        assert (int(r["missing"]) > 0) == (status in ("missing", "lookback"))
        assert 0 <= int(r["missing"]) < int(r["required"])
        if lead == "L2":
            assert r["start"] < r["breach"] <= r["trough"] < event == r["known"]
            assert not any(r[k] for k in ("weekdays", "conflict", "fixed_sigma", "peak_gap_bp"))
            continue
        assert int(r["weekdays"]) in (21, 42, 63)
        assert float(r["original_reversal"]) >= 1
        assert r["fixed_sigma"] == ("same" if status == "lookback" else status)
        if status == "lookback":
            assert not r["archive_reversal"]
        else:
            assert (float(r["archive_reversal"]) >= 1) == (status != "cancelled")
        if status == "cancelled":
            assert (r["anchor"], event, r["conflict"]) == ("2014-10-03", "2015-01-23", "2015-01-26")
            assert -25.3 < float(r["peak_gap_bp"]) < -25
            assert float(r["archive_at_conflict"]) <= 0 < float(r["original_at_conflict"]) < 1
        elif status == "earlier":
            assert r["anchor"] == event == "2024-11-22" and r["conflict"] == "2024-11-29"
            assert r["known"] == "2024-12-05" and round(float(r["peak_gap_bp"]), 2) == 5.58
            assert round(float(r["original_at_conflict"]), 3) == .997
            assert round(float(r["archive_at_conflict"]), 3) == 1.030
        else:
            assert not any(r[k] for k in ("conflict", "original_at_conflict", "archive_at_conflict"))
    for e in rows("episodes"):
        if e["lead"] in ("L2", "L3"):
            days = linked.pop((e["lead"], e["event"]))
            assert len(days) == int(e["events"]) and min(days) == e["event"] and max(days) == e["cluster_end"]
            assert (e["lead"], e["event"]) in agrees
    assert not linked
    assert {(l, d) for l, d, _ in events} - agrees == {("L3", "2015-01-23")}
    print("Fixed windows corroborate all 20 SPX and 16 DXY anchors. One DXY recognition date differs by source.")


def market_paths():
    """Reconcile every fixed US entry, horizon, sign, first mark and comparison receipt."""
    files = list(rows("path_files"))
    assert len({f["url"] for f in files}) == len(files) == 7
    for f in files:
        assert re.fullmatch(r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/[a-f0-9]{40}/.+\.csv", f["url"])
        assert re.fullmatch("[0-9a-f]{64}", f["sha256"])
    codes = {Path(f["file"]).stem: f["file"][:3] for f in files}
    codes.update(SP500="SPX", NASDAQ100="NDX")
    cases = {(r["id"], r["decision"]): r for r in rows("odds_episodes") if r["sample"] == "discovery"}
    with gzip.open(ROOT / "path_checks.csv.gz", "rt") as f:
        checks = list(csv.DictReader(f))
    assert len(checks) == 709 and sum(int(r["marks"]) for r in checks) == 44389
    assert {r["source"] for r in checks} == set(codes)
    seen, maximum, changes = defaultdict(set), defaultdict(float), {}
    for r in checks:
        key = (r["id"], r["decision"])
        old = cases[key]
        assert r["market"] == codes[r["source"]] == old["market"]
        assert old["entry"] == r["entry"] and old["end"] == r["end"]
        assert int(r["marks"]) == int(old["horizon"]) + 1
        assert r["sign"] == r["other_sign"]
        assert int(r["sign"]) == int(float(old["change"]) > 0) - int(float(old["change"]) < 0)
        assert r["first"] == old["first_favourable"]
        for d, n in (("first", "session"), ("other_first", "other_session")):
            assert bool(r[d]) == bool(r[n])
            if r[d]:
                assert r["entry"] < r[d] <= r["end"] and 0 < int(r[n]) < int(r["marks"])
        if r["first"] != r["other_first"]:
            assert r["source"] == "NASDAQ100" and old["hit"] == "True"
            changes[key] = (int(r["session"]), int(r["other_session"]))
        assert r["source"] not in seen[key]
        seen[key].add(r["source"])
        assert all(0 <= float(r[col]) < 2 for col in ("change_gap_pp", "best_gap_pp", "worst_gap_pp"))
        maximum[key] = max(maximum[key], float(r["change_gap_pp"]))
    assert len(cases) == 486 and seen.keys() == cases.keys()
    assert sum(int(old["horizon"])+1 for old in cases.values()) == 29130
    assert changes == {("Q08", "2004-05-28"): (4, 1), ("Q12", "1989-07-31"): (97, 1),
                       ("Q15", "2003-12-31"): (22, 34)}
    assert len([v for v in maximum.values() if v > .10]) == 12
    misses = [v for k, v in maximum.items() if cases[k]["hit"] == "False"]
    assert len(misses) == 105 and sum(v > .10 for v in misses) == 3
    assert round(max(misses), 3) == .368 and round(max(maximum.values()), 3) == 1.634
    reversals(cases, checks)
    print("All 486 US paths have comparison marks. No terminal sign changes. Three first dates differ.")


def miss_accounts(losses):
    """Check the explanatory notes independently of all endpoint calculations."""
    cites = keyed("failure_context", "id", "decision")
    assert cites.keys() == losses.keys()
    sections = dict(re.findall(r"^### (Q\d\d)\n(.*?)(?=^### |\Z)", (ROOT/"odds_map.md").read_text(), re.M | re.S))
    sources, windows = {}, {}
    assert sum(s.count("[Fed · ") for s in sections.values()) == 105
    for key, r in cites.items():
        original = losses[key]
        assert all(original[k] == r[k] for k in ("entry", "end", "market"))
        stamp = r["archive_date"]
        assert r["entry"] <= stamp <= str(CUT)
        assert (date.fromisoformat(stamp)-date.fromisoformat(r["end"])).days <= 30
        token = stamp.replace("-", "")
        url = r["url"]
        assert url.startswith("https://www.federalreserve.gov/")
        assert url.removeprefix("https://www.federalreserve.gov/") in {
            f"monetarypolicy/files/fomcropa{token}.pdf", f"fomc/MINUTES/{token[:4]}/{token}min.htm",
            f"fomc/minutes/{token}.htm", f"monetarypolicy/fomcminutes{token}.htm",
        }
        assert r["account"] == ("Record of Policy Actions" if url.endswith(".pdf") else "FOMC minutes")
        assert re.fullmatch(r"[a-f0-9]{64}", r["sha256"])
        assert sources.setdefault(url, r["sha256"]) == r["sha256"]
        note = r["context"]
        assert 3 <= len(r["locator"].split()) <= 12 and note.endswith(".") and len(note.split()) <= 22
        text = f"{note} [Fed · {stamp[:7]}]({url})"
        assert windows.setdefault((r["entry"], r["end"]), text) == text
        line = f"| {r['decision']} | {r['end']} | {original['description']} | {text} |"
        assert sections[r["id"]].count(line) == 1
    assert len(sources) == len(set(sources.values())) == 89 and len(windows) == 99
    assert sum(url.endswith(".pdf") for url in sources) == 18
    assert sum(r["archive_date"] > r["end"] for r in cites.values()) == 30


def reversals(cases, checks):
    """Reconcile the path chronology to the public US release, including the final-day reversals."""
    review = {r["date"]: ("bull" if r["spx_bull"] == "1" else "bear") for r in rows("state_review")
              if r["partial"] == "0" and r["spx_bull"]}
    policy = {r["published"]: ("hike" if r["direction"] == "1" else "cut") for r in rows("fed_statements")}
    losses = {(r["id"], r["decision"]): r for r in rows("failure_paths") if r["sample"] == "discovery"}
    assert len(losses) == 105
    miss_accounts(losses)
    paths, duration_changes, best_changes = {}, set(), set()
    for r in checks:
        key = r["id"], r["decision"]
        won = cases[key]["hit"] == "True"
        horizon = int(cases[key]["horizon"])
        for prefix in ("", "other_"):
            n = int(r[prefix+"favourable_count"])
            begin, best, last, final = (r[prefix+f] for f in ("first", "best_date", "last", "reversal"))
            assert (n > 0) == bool(begin) == bool(best) == bool(last) == bool(r[prefix+"last_session"])
            assert won == (last == r["end"]) and bool(final) == (not won and n > 0)
            if begin:
                first_n, last_n = (int(r[prefix+f]) for f in ("session", "last_session"))
                assert r["entry"] < begin <= best <= last <= r["end"]
                assert 0 < n <= last_n-first_n+1 and first_n <= last_n <= horizon
                assert (last_n == horizon) == won and (last_n == horizon-1) == (final == r["end"])
                assert not final or last < final <= r["end"]
        assert r["last"] == r["other_last"] and r["reversal"] == r["other_reversal"]
        n = int(r["favourable_count"])
        assert (2*n > horizon) == (2*int(r["other_favourable_count"]) > horizon)
        if r["favourable_count"] != r["other_favourable_count"]:
            duration_changes.add(key)
        if r["best_date"] != r["other_best_date"]:
            best_changes.add(key)
        summary = (2*n > horizon, n, r["best_date"], r["last"], r["reversal"])
        assert paths.setdefault(key, summary) == summary
    assert best_changes == {("Q06", "2013-09-30")}
    assert len(duration_changes) == 16 and len(duration_changes & losses.keys()) == 4
    assert sum(v[0] for k,v in paths.items() if k not in losses) == 302
    assert sum(paths[k][0] for k in losses) == 15
    for k, r in losses.items():
        _, count, best, last, reversal = paths[k]
        assert (count, best, last, reversal) == (int(r["favourable_closes"]), r["best_date"],
                                                 r["last_favourable"], r["final_reversal"])
        a, b = r["entry"], r["end"]
        dates = [d for d in review if a < d <= b and review[d] != cases[k]["trend"]]
        assert r["spx_other_month_end"] == min(dates, default="")
        assert r["spx_other_trend"] == review.get(r["spx_other_month_end"], "")
        assert r["fed_changes"] == "|".join(f"{d} {policy[d]}" for d in sorted(policy) if a < d <= b)
    assert sum(r["final_reversal"] == r["end"] for r in losses.values()) == 9
    assert sum(bool(r["fed_changes"]) for r in losses.values()) == 33
    assert sum(bool(r["spx_other_trend"]) for r in losses.values()) == 23
    assert sorted(v[1] for k,v in paths.items() if k[0] == "Q09" and k in losses) == [0, 0, 1, 7, 7]
    assert sum(v[0] for k,v in paths.items() if k[0] == "Q09" and k not in losses) == 15
    assert losses["Q09","2000-11-30"]["fed_changes"] == "2001-01-03 cut"


def market_replay():
    sources = keyed("market_inputs", "file")
    assert len(sources) == 43 and "methodology.pdf" in sources
    for name, r in sources.items():
        assert re.fullmatch("[0-9a-f]{64}", r["sha256"])
        if name == "methodology.pdf":
            assert r["url"].startswith("https://cdn.cboe.com/")
        else:
            assert r["url"].startswith("https://fred.stlouisfed.org/graph/fredgraph.csv?id="+r["series"]+"&")
            assert r["first"] <= r["last"] <= str(CUT) and int(r["observations"]) > 0
    dates = keyed("state_review", "date")
    assert len(dates) == len({d[:7] for d in dates}) == 684 and max(dates) == str(CUT)
    items = keyed("odds_map", "id")
    us = {(r["id"], r["decision"]): r for r in rows("odds_episodes") if r["sample"] == "discovery"}
    assert len(us) == 486 and len({d for _, d in us}) == 318
    uses = defaultdict(list)
    for (key, stamp), e in us.items():
        r = dates[stamp]
        assert r["fed"] == e["fed"] and {"1": "bull", "0": "bear"}[r["spx_bull"]] == e["trend"]
        assert {"1": "high", "0": "low", "": "unknown"}[r["vix_high"]] == e["vix"]
        state = items[key]["state"]
        if state in ("slope_pos", "dd10", "high_rv", "bull", "bear"):
            field = {"slope_pos": "slope_pos", "bear": "spx_bull"}.get(state, "spx_"+state)
            assert r[field] == str(int(state != "bear"))
        if state == "above_ma" and e["market"] == "NDX":
            assert r["ndx_above_ma"] == "1"
        uses[stamp].append(key)
    conflicts = {"1995-10-31": "1", "2024-09-30": "7"}
    buckets = defaultdict(Counter)
    for d, r in dates.items():
        names = sorted(uses[d])
        assert r["partial"] == str(int(d == str(CUT)))
        assert int(r["n_onsets"]) == len(names) and r["onsets"] == "|".join(names)
        start = r["vix_window_first"]
        assert bool(start) == bool(r["vix_high"])
        kind = ("missing" if not start else "prelaunch" if d < "2003-09-22"
                else "mixed" if start < "2003-09-22" else "postlaunch")
        assert r["vix_history"] == kind
        if r["fred_vix_same_dates"]:
            assert r["vix_high"] == r["fred_vix_same_dates"]
        if d in conflicts:
            assert r["vix_extra_dates"] == conflicts[d]
            assert r["fred_vix_high"] == "1" and r["fred_vix_same_dates"] == "0"
        for key in names:
            buckets[key][kind] += 1
            buckets[key]["high_prelaunch"] += kind == "prelaunch" and r["vix_high"] == "1"
            buckets[key]["calendar_conflict"] += d in conflicts
    for key, counts in buckets.items():
        for label in ("prelaunch", "mixed", "postlaunch", "missing", "high_prelaunch", "calendar_conflict"):
            assert int(items[key]["n_vix_"+label]) == counts[label]
        assert counts["missing"] + sum(int(items[key][k+"_vix_n_episodes"]) for k in ("high", "low")) == int(items[key]["n_episodes"])
    assert sum(buckets.values(), Counter()) == dict(prelaunch=132, mixed=6, postlaunch=225, missing=123,
                                                   high_prelaunch=26, calendar_conflict=5)
    for field, n in (("spx_bull", 111), ("spx_dd10", 120), ("spx_high_rv", 108), ("ndx_above_ma", 483),
                     ("vix_high", 431), ("slope_pos", 607), ("slope_close", 607), ("slope_available", 607)):
        pairs = {d: r for d, r in dates.items() if r[field] and r["fred_"+field]}
        other = {"vix_high": set(conflicts), "ndx_above_ma": {"2003-02-28"}}.get(field, set())
        assert len(pairs) == n and {d for d, r in pairs.items() if r[field] != r["fred_"+field]} == other
    assert sum(bool(r["fred_vix_same_dates"]) for r in dates.values()) == 398
    assert not dates[str(CUT)]["fred_vix_high"] and dates[str(CUT)]["vix_high"] == "1"
    coverage = keyed("endpoint_audit", "symbol", "horizon")
    assert len(coverage) == 12
    assert [sum(int(r[k]) for r in coverage.values()) for k in
            ("measured", "checked", "different", "mapped", "mapped_checked", "mapped_different")] == [
                7148, 5450, 2, 254, 142, 0]
    assert coverage["NDX", "21"]["disagreement_dates"] == "1994-11-30|2003-01-31"
    mapped = keyed("endpoint_uses", "id", "decision")
    assert set(mapped) == {k for k, r in us.items() if r["market"] in ("NDX", "SPX")}
    for key, r in mapped.items():
        e = us[key]
        assert (r["symbol"], r["horizon"], r["entry"], r["end"]) == (e["market"], e["horizon"], e["entry"], e["end"])
        assert (e["sign"] == r["direction"]) == (e["hit"] == "True")
        assert bool(r["comparison"]) == bool(r["absolute_gap_pp"])
        if r["comparison"]:
            assert r["comparison"] == r["direction"] and float(r["absolute_gap_pp"]) >= 0
    for key, r in coverage.items():
        subset = [e for e in mapped.values() if (e["symbol"], e["horizon"]) == key]
        assert len(subset) == int(r["mapped"])
        assert sum(bool(e["comparison"]) for e in subset) == int(r["mapped_checked"])
    print("All 684 US state dates reconciled. On original endpoints, 142/142 comparable mapped uses agree.")


def slope_replay():
    """Check observation dates, dated evidence and previous-state coverage in the signed panel."""
    with gzip.open(ROOT/"slope_inputs.csv.gz", "rt") as f:
        source = list(csv.DictReader(f))
    assert len(source) == len({r["url"] for r in source}) == len({r["name"] for r in source})
    assert Counter(r["source"] for r in source) == {
        "Board": 451, "ALFRED DGS10": 450, "ALFRED DGS2": 450, "ALFRED T10Y2Y": 156,
        "Treasury": 6, "timing": 2}
    board = {}
    snapshots = set()
    for item in source:
        assert re.fullmatch("[a-f0-9]{64}", item["sha256"])
        url = item["url"]
        if item["source"] == "Board":
            assert url == "https://www.federalreserve.gov/releases/h15/"+item["name"][4:12]+"/"
            assert re.fullmatch("[a-f0-9]{64}", item["table_sha256"])
            assert item["last"] < item["issue"] and item["issue"] not in board
            board[item["issue"]] = item
        elif item["source"].startswith("ALFRED"):
            code = item["source"].split()[1]
            assert url.startswith(f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={code}&vintage_date="
                                  +item["issue"]+"&cosd=")
            assert item["last"] <= item["issue"]
            snapshots.add((code, item["issue"]))
        else:
            assert url.startswith(("https://home.treasury.gov/", "https://www.federalreserve.gov/"))
    assert sum(int(r["observations"]) for r in board.values()) == 2148
    assert sum(int(r["observations"]) for r in source if r["source"] == "Treasury") == 9245
    states = keyed("state_review", "date")
    data = keyed("slope_review", "date")
    assert len(data) == 607 and list(data) == [k for k, r in states.items() if r["slope_pos"]]
    uses, prior = defaultdict(list), defaultdict(list)
    for r in rows("turn_attribution"):
        if r["state"] == "slope_pos":
            uses[r["decision"]].append(r["id"])
            prior[r["prior"]].append(r["id"])
    last = False
    need, mismatches = set(), set()
    counts = Counter()
    for d, r in data.items():
        assert r["close"] == states[d]["slope_close"] < r["scheduled"] == states[d]["slope_available"] <= d
        assert r["positive"] == states[d]["slope_pos"] and r["partial"] == states[d]["partial"]
        assert r["uses"] == "|".join(sorted(uses[d])) and r["prior_for"] == "|".join(sorted(prior[d]))
        assert r["treasury_equal"] == ("1" if r["close"] >= "1990" else "")
        support = []
        if r["weekly_issue"]:
            issue = board[r["weekly_issue"]]
            assert issue["first"] <= r["close"] <= issue["last"] and r["weekly_equal"] == "1"
            assert (r["weekly_at_decision"] == "1") == (r["weekly_issue"] <= d)
            if r["weekly_issue"] <= d:
                support.append("weekly")
        if r["prior_week_issue"]:
            assert board[r["prior_week_issue"]]["last"] == r["prior_week_last"] < r["prior_week_issue"] <= d
        if d >= "2005-06-28":
            delay = (date.fromisoformat(r["pair_close_seen"])-date.fromisoformat(d)).days
            assert delay == int(r["pair_wait_days"]) and 0 <= delay <= 7 and r["pair_equal_when_seen"] == "1"
            assert (r["pair_at_decision"] == "1") == (delay == 0) == (r["pair_last"] == r["close"])
            for code in ("DGS2", "DGS10"):
                for add in range(delay+1):
                    need.add((code, date.fromordinal(date.fromisoformat(d).toordinal()+add).isoformat()))
            if delay == 0:
                support.append("components")
            if r["pair_last_positive"] != r["positive"]:
                assert delay > 0 and not uses[d]
                mismatches.add(d)
        if d >= "2014-01-27":
            assert r["spread_at_decision"] == r["spread_equal"] == "1" and r["spread_positive"] == r["positive"]
            need.add(("T10Y2Y", d))
            support.append("spread")
        assert r["exact_sources"] == "|".join(support)
        assert r["exact_this_and_prior"] == (str(int(last and bool(support))) if uses[d] else "")
        if d != str(CUT):
            for q in uses[d]:
                counts[q] += 1
                counts[q+"_this"] += bool(support)
                counts[q+"_both"] += int(r["exact_this_and_prior"])
        last = bool(support)
    assert need == snapshots
    assert mismatches == {"2005-12-30", "2006-03-31", "2006-06-30", "2006-07-31"}
    assert counts == dict(Q12=22, Q12_this=8, Q12_both=6, Q15=25, Q15_this=9, Q15_both=8,
                          Q20=17, Q20_this=6, Q20_both=5)
    assert data["1998-07-31"]["prior_week_positive"] == "0" and data["1998-07-31"]["weekly_issue"] == "1998-08-03"
    assert data["2005-12-30"]["prior_for"] == "Q12|Q15"
    assert data[str(CUT)]["exact_sources"] == "components|spread" and data[str(CUT)]["exact_this_and_prior"] == "1"
    print("Daily curve support across 64 historical uses reconciled. Both dates are documented for 19.")


def phase_replay():
    """Reconcile each dated use of the control label against the source chronology."""
    history = keyed("phase_review", "date")
    states = keyed("state_review", "date")
    need = defaultdict(lambda: defaultdict(list))
    for name, kind, key, clock, phase, sample in (
        ("episodes", "primary", "lead", "event", "phase", "all"),
        ("alarm_dates", "first_alarm", "lead", "first_release", "prior_phase", None),
        ("odds_episodes", "onsets", "id", "decision", "phase", "discovery"),
    ):
        for r in rows(name):
            if sample and r["sample"] != sample:
                continue
            d = r[clock]
            assert history[d]["phase"] == r[phase]
            need[d][kind].append(r[key])
    assert len(history) == 871 and history.keys() == set(states) | set(need)
    checks = defaultdict(Counter)
    flipped = defaultdict(list)
    for stamp, r in history.items():
        assert (date.fromisoformat(stamp)-date.fromisoformat(r["asof"])).days == 1
        assert (r["decision"] == "1") == (stamp in states)
        assert (r["partial"] == "1") == (stamp == str(CUT))
        if stamp in states:
            assert r["onsets"] == states[stamp]["onsets"]
        which = r["phase"][:-1]
        assert (r["reconstructed"] == "1") == (r["asof"] >= "1970-07-01")
        if r["reconstructed"] == "1":
            assert r["prior_reference"] < r["reference"] <= r["available"] <= r["asof"]
            assert r["prior_reference"] <= r["prior_available"] <= r["available"]
            assert (date.fromisoformat(r["asof"])-date.fromisoformat(r["available"])).days == int(r["age_days"])
            assert 0 <= int(r["age_days"]) <= (10 if which == "EQ" else 75)
        if which in ("CLI", "IP"):
            x, y = [date.fromisoformat(r[k]) for k in ("reference", "prior_reference")]
            assert 12*(x.year-y.year)+x.month-y.month == 3
            assert r["same_issue_available"] <= r["asof"] and r["same_issue_direction"] in ("-1", "0", "1")
            assert (r["same_issue_agrees"] == "1") == (r["same_issue_direction"] == ("1" if r["phase"][-1] == "+" else "-1"))
        else:
            assert which in ("", "EQ") and not r["same_issue_direction"]
        for role in ("primary", "first_alarm", "onsets"):
            names = need[stamp][role]
            assert r[role] == "|".join(sorted(names))
            for name in names:
                checks[role][which] += 1
                if r["same_issue_agrees"] == "0":
                    checks[role][which+"_different"] += 1
                    checks[role]["ties"] += r["same_issue_direction"] == "0"
                    flipped[role, name].append(stamp)
    assert checks["onsets"] == dict(CLI=251, IP=227, EQ=8, CLI_different=34, IP_different=27, ties=6)
    assert checks["primary"]["CLI_different"] == checks["primary"]["IP_different"] == 2
    assert checks["first_alarm"]["CLI_different"] == 9 and checks["first_alarm"]["IP_different"] == 11
    assert flipped["onsets", "Q09"] == ["1979-04-30", "2023-05-31"]
    assert history[str(CUT)]["phase"] == "CLI+" and history[str(CUT)]["same_issue_direction"] == "1"
    assert all(r["prior_day_phase"] == "CLI+" for r in rows("odds_now"))
    print("All published US phase uses reconcile. 61 of 478 macro labels are sensitive to the print convention.")


def claim_inputs():
    """Tie secondary-calendar evidence and single-vintage checks to the frozen assignments."""
    with gzip.open(ROOT / "claims_issues.csv.gz", "rt") as f:
        issues = list(csv.DictReader(f))
    assert len(issues) == len(set(r["url"] for r in issues)) == 316
    for r in issues:
        assert re.fullmatch("[0-9a-f]{64}", r["sha256"])
        url = r["url"]
        assert url.startswith("https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=")
        assert url.split("id=")[1].split("&")[0] in ("ICSA", "CCSA")
        stamp, low, high = [date.fromisoformat(q.split("=")[1]) for q in url.split("&")[1:]]
        assert low <= high < stamp <= CUT
    recovered = Counter()
    uses = 0
    for a, b in zip(rows("release_gaps"), rows("claims_gaps"), strict=True):
        assert all(a[k] == b[k] for k in ("signal", "reference", "available"))
        assert a["archive_issues"] == b["missing_from_alfred"] and a["selected_uses"] == b["uses"]
        assert int(a["signed_turn"]) == abs(int(b["side"]))
        if b["evidence"] == "calendar":
            assert b["uncovered"] == "0" and int(b["combinations_checked"]) > 0
            recovered[b["signal"]] += 1
            uses += int(b["uses"])
        else:
            assert b["evidence"] == "original_only" and int(b["uncovered"]) > 0
            assert b["combinations_checked"] == "0"
    assert recovered == {"1893": 43, "1894": 41} and uses == 2
    cases = [(r["id"], r["decision"], r["turn_1"]) for r in rows("turn_attribution")
             if r["sample"] == "discovery" and r["signal_1"] in ("1893", "1894")]
    audit = list(rows("claims_audit"))
    assert len(audit) == 87 and cases == [(r["id"], r["decision"], r["turn"]) for r in audit]
    assert Counter(r["first_print_evidence"] for r in audit) == dict(
        alfred=26, revised_prefix=52, original_only=7, calendar=2)
    dated = []
    for r in audit:
        assert r["sealed_sign"] == "-1" and r["turn"] < r["decision"]
        if r["earliest_snapshot"] > r["turn"]:
            assert r["earliest_snapshot"] > r["decision"]
            assert not r["decision_sign"] and r["scheduled_checked"] == r["decision_checked"] == "0"
            continue
        assert r["earliest_snapshot"] == r["turn"] and r["assessments"] == r["decision_checked"]
        unavailable = list(filter(None, r["incomplete_issues"].split("|")))
        assert int(r["scheduled_checked"]) + len(unavailable) == int(r["assessments"])
        for field, source in (("snapshot_sign", "scheduled_support"), ("decision_sign", "decision_support")):
            assert (r[field] == "-1") == (r["turn"] in r[source].split("|"))
        dated.append(r)
    assert len(dated) == 29 and len({(r["series"], r["turn"]) for r in dated}) == 22
    assert sum(int(r["scheduled_checked"]) for r in dated) == 223
    assert sum(int(r["decision_checked"]) for r in dated) == 224
    for name, totals in [("Q02", (10, 6, 7, 6)), ("Q05", (8, 7, 7, 5)), ("Q14", (11, 8, 10, 6))]:
        sample = [r for r in dated if r["id"] == name]
        assert all(r["snapshot_sign"] == r["decision_sign"] for r in sample)
        assert all(r["scheduled_support"] == r["decision_support"] for r in sample)
        assert (len(sample), sum(r["decision_sign"] == "-1" for r in sample),
                sum(bool(r["decision_support"]) for r in sample),
                sum(r["revised_sign"] == "-1" for r in sample)) == totals


def permit_inputs():
    """Verify the vintage comparison against the 22 original assignments and the two recent turns."""
    docs = list(rows("permit_documents"))
    assert Counter(r["source"] for r in docs) == dict(Greenbook=152, Supplement=156, ALFRED=27)
    assert len(set(r["url"] for r in docs)) == 335
    staff = defaultdict(list)
    total = 0
    for r in docs:
        assert re.fullmatch("[0-9a-f]{64}", r["sha256"])
        if r["source"] == "ALFRED":
            assert r["url"].startswith("https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=PERMIT&")
            assert f"vintage_date={r['issue']}" in r["url"]
            continue
        assert r["url"].startswith("https://www.federalreserve.gov/monetarypolicy/files/")
        if not r["months"]:
            assert not any(r[k] for k in ("columns", "page", "layout"))
            continue
        total += 1
        assert int(r["page"]) > 0 and r["layout"] in ("vertical", "thousands", "millions")
        for m, c in zip(r["months"].split("|"), r["columns"].split("|"), strict=True):
            t = date.fromisoformat(m+"-01")
            assert c and str(t) < r["issue"]
            staff[t.year*12+t.month].append(r["issue"])
    assert (total, len(staff), sum(map(len, staff.values()))) == (139, 139, 296)
    cases = [r for r in rows("odds_episodes") if r["id"] == "Q09" and r["sample"] == "discovery"]
    check = list(rows("permit_audit"))
    assert len(check) == 24 and len(cases) == 22
    assert [(r["decision"], r["scheduled"]) for r in check[:22]] == [(r["decision"], r["turn_1"]) for r in cases]
    current = keyed("odds_now", "id")["Q09"]
    assert [r["scheduled"] for r in check[-2:]] == [current["leg1_qualifying_turn"], current["leg1_latest_turn"]]
    need, distant, revised, uncertain = set(), [], [], Counter()
    for r in check:
        d = date.fromisoformat(r["decision"])
        for k, a in (("scheduled", "age_days"), ("calendar_date", "calendar_age_days")):
            assert (d-date.fromisoformat(r[k])).days == int(r[a])
        if r["original_first_print"] == "1":
            assert r["scheduled"] == r["calendar_date"] and r["assigned_sign"] == r["same_issue_sign"]
            if r["assigned_sign"] != r["decision_issue_sign"]:
                revised.append(d)
            continue
        assert r["aug1999_snapshot_sign"] == r["gretl_snapshot_sign"] == r["cut_history_sign"] == "1"
        if int(r["calendar_age_days"]) > 270:
            distant.append(d)
        ref = date.fromisoformat(r["reference"]+"-01")
        k = ref.year*12+ref.month
        need.update(j for gap in (0, 12) for j in range(k-6-gap, k+1-gap))
        for name, cutoff in (("schedule", r["scheduled"]), ("decision", r["decision"])):
            count = sum(all(any(t <= cutoff for t in staff.get(i, [])) for i in (j, j-12))
                        for j in range(k-6, k+1))
            assert count == int(r["staff_pairs_by_"+name])
            assert (count < 7) == (r["staff_range_by_"+name] == "incomplete")
        status = r["staff_range_by_decision"]
        uncertain[status] += 1
        if status != "incomplete":
            low, high = [[float(r[f"staff_{i}_{s}_pp"]) for i in ("minus2", "minus1", "plus1", "plus2")]
                         for s in ("low", "high")]
            assert all(a <= b for a, b in zip(low, high))
            assert status == ("supports_trough" if min(low) > 0 else "inconsistent" if min(high) < 0 else "unresolved")
            if status == "inconsistent":
                assert str(d) == "1990-08-31" and (round(low[2], 2), round(high[2], 2)) == (-3.64, -.65)
    assert len(need) == 145 and set(staff) <= need
    assert distant == [date(1984, 5, 31), date(1987, 10, 30)] and revised == [date(2004, 5, 28)]
    assert uncertain == dict(supports_trough=2, unresolved=5, inconsistent=1, incomplete=3)
    assert sum(r["cut_history_sign"] != r["assigned_sign"] for r in check) == 4
    print("All 22 permit assignments, the current reversal and upturn agree with the coverage and date ledger.")


def permit_path_checks():
    """Check every archived Q09 assessment, including the quiet months either side of the cut."""
    from datetime import timedelta

    with gzip.open(ROOT/"permit_editions.csv.gz", "rt") as src:
        documents = list(csv.DictReader(src))
    with gzip.open(ROOT/"release_inputs.csv.gz", "rt") as src:
        pins = {Path(r["file"]).stem for r in csv.DictReader(src) if r["file"].startswith("PERMIT/")}
    uses = {r["scheduled"]: r for r in rows("permit_audit") if r["original_first_print"] == "1"}
    dates = pins | {r["decision"] for r in uses.values()}
    assert len(uses) == 13 and len(pins) == 643 and len(dates) == 654
    assert [r["issue"] for r in documents] == sorted(dates)
    assert len({r["sha256"] for r in documents}) == len(dates)
    for r in documents:
        d, last = map(date.fromisoformat, (r["issue"], r["last"]))
        assert int(r["release"]) == (str(d) in pins) and re.fullmatch("[0-9a-f]{64}", r["sha256"])
        assert int(r["months"]) == 12*(last.year-1998)+last.month
        end = min(d.replace(day=1)-timedelta(days=1), date(2026, 10, 1)).replace(day=1)
        assert last <= end and last.day == 1
        url = "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=PERMIT"
        assert r["url"] == f"{url}&vintage_date={d}&cosd=1998-01-01&coed={end}"
    tape = []
    with gzip.open(ROOT/"discovery_clocks.csv.gz", "rt") as src:
        for row in src:
            if row.startswith("2378,"):
                _, k, d, sign, flag = row.strip().split(",")
                if flag == "1":
                    tape.append((str(date.fromisoformat(d)), str(date.fromisoformat(k)), sign))
    checks = keyed("permit_assessments", "scheduled")
    assert [(t, r["reference"], r["frozen"]) for t, r in checks.items()] == tape
    assert Counter(r["frozen"] for r in checks.values()) == {"1": 36, "-1": 37, "0": 245}
    paths = defaultdict(list)
    for r in rows("permit_changes"):
        assert r["asof"] in dates and r["sign"] in ("-1", "0", "1")
        paths[r["scheduled"]].append(r)
    assert paths.keys() == {t for t, r in checks.items() if r["frozen"] != "0" or
                            "1" in (r["in_cut"], r["in_december_end"])}
    assert uses.keys() == {t for t, r in checks.items() if r["assigned"]}
    rounding = Counter()
    for t, r in checks.items():
        age = (CUT-date.fromisoformat(t)).days
        assert t in pins and int(r["age_days"]) == age
        assert int(r["in_cut"]) == (30 <= age <= 270)
        assert int(r["in_december_end"]) == (30 <= age+15 <= 270)
        if t in uses:
            previous = uses[t]
            for old, new in (("sample", "assigned"), ("decision", "decision"), ("assigned_sign", "frozen"),
                             ("same_issue_sign", "on_issue"), ("decision_issue_sign", "at_decision"),
                             ("cut_history_sign", "at_cut")):
                assert previous[old] == r[new]
        else:
            assert not r["decision"] and not r["at_decision"]
        for kind, name in (("frozen", "frozen"), ("issue", "on_issue"), ("cut", "at_cut")):
            gap, low = r[kind+"_gap_pp"], r[kind+"_lower_pp"]
            if r["frozen"] == "0":
                assert gap == low == ""
            else:
                assert float(low) <= float(gap)
                assert (float(gap) > 0) == (r[name] == r["frozen"])
                if kind == "frozen" and float(low) > 0:
                    rounding[r[name]] += 1
        if t not in paths:
            continue
        changes = paths[t]
        assert changes[0]["asof"] == t and changes[0]["sign"] == r["on_issue"]
        assert changes[-1]["asof"] == str(CUT) and changes[-1]["sign"] == r["at_cut"]
        assert changes[0]["changed"] == "0"
        assert all(z["reference"] == r["reference"] for z in changes)
        if r["decision"]:
            assert [z["sign"] for z in changes if z["asof"] == r["decision"]] == [r["at_decision"]]
        for a, b in zip(changes, changes[1:]):
            assert a["asof"] < b["asof"] and int(b["changed"]) == (a["sign"] != b["sign"])
            assert b["changed"] == "1" or b["asof"] in (r["decision"], str(CUT))
    assert rounding == {"1": 36, "-1": 35}
    signed = [r for r in checks.values() if r["frozen"] != "0"]
    assert [sum(r[k] == r["frozen"] for r in signed) for k in ("on_issue", "at_cut")] == [62, 50]
    assert [r["scheduled"] for r in signed if float(r["frozen_lower_pp"]) <= 0] == [
        "2008-10-17", "2014-11-19"]
    assigned_changes = {t: [r["asof"] for r in paths[t] if r["changed"] == "1"] for t in uses}
    assert {k: v for k, v in assigned_changes.items() if v} == {
        "2004-04-16": ["2004-05-18"], "2008-07-17": ["2010-05-18"], "2011-07-19": ["2012-05-16"],
        "2019-07-17": ["2021-05-18", "2023-05-17", "2025-05-16"]}
    for field, count in (("in_cut", 7), ("in_december_end", 8)):
        recent = [r for r in checks.values() if r[field] == "1"]
        assert len(recent) == count
        assert [r["scheduled"] for r in recent if r["frozen"] == "1"] == ["2026-04-29", "2026-08-18"]
        assert all(float(r["frozen_lower_pp"]) > 0 for r in recent if r["frozen"] != "0")
        for field_name in ("on_issue", "at_cut"):
            assert [int(r[field_name]) for r in recent] == [1, -1, 0, 0, 1, 0, 0, -1][:count]
    print("Verified 318 dated permits assessments against the Q09 clock and 654 ALFRED editions.")


def overseas_phase_replay():
    """Use the public schedule to cross-check prior-day counts on every interval."""
    from bisect import bisect_left, bisect_right
    from datetime import timedelta
    scope = set(read("grid")["discovery"])-{"USA"}
    assert len(scope) == 14 and "WLD" in scope
    day = timedelta(days=1)
    with gzip.open(ROOT/"market_signs.csv.gz", "rt") as f:
        next(f)
        dates = sorted(date.fromisoformat(d)-day for d in {s.split(",", 2)[1] for s in f})
    assert len(dates) == 1187
    start = {cc: date(1900, 1, 1) for cc in scope}
    uses, days, missing, activity = (Counter() for _ in range(4))
    with gzip.open(ROOT/"international_phase.csv.gz", "rt", newline="") as f:
        for r in csv.DictReader(f):
            first, last = (date.fromisoformat(r[k]) for k in ("start", "end"))
            cc, state, label = r["economy"], r["evidence"], r["phase"]
            assert start[cc] == first <= last and int(r["days"]) == (last-first).days+1
            start[cc] = last+day
            assert (state == "blank") == (not label)
            assert (state == "unverified") == bool(r["unverified"])
            if state in ("agree", "reverse", "tie", "unverified"):
                assert date.fromisoformat(r["publication"]) <= first
                assert (last-date.fromisoformat(r["publication"])).days <= 75
            else:
                assert not r["publication"] and state in ("market", "policy", "blank")
            n = int(r["schedule_dates"])
            if cc == "WLD":
                assert n == 0
                continue
            assert n == bisect_right(dates, last)-bisect_left(dates, first)
            uses[state] += n
            days[state] += int(r["days"])
            if state == "unverified":
                missing[r["unverified"]] += n
            elif state in ("agree", "reverse", "tie"):
                assert label[:-1] in ("CLI", "IP") and label[-1] in ("+", "-")
                activity[label[:-1], state] += n
    assert set(start.values()) == {CUT+day}
    assert uses == dict(blank=8523, market=1857, policy=1804, unverified=244, agree=2531, reverse=458, tie=14)
    assert sum(days.values())-days["blank"] == 210337 and days["unverified"] == 7451
    assert missing == dict(IP_MYS=140, PMI_IND=1, PMI_NLD=3, PMI_TWN=100)
    assert (activity["CLI", "agree"], activity["CLI", "reverse"], activity["CLI", "tie"]) == (2102, 434, 14)
    print("Overseas discovery phases agree with the schedule. 244 of 6,908 dated labels have incomplete evidence.")


def shift_support():
    """Check the two signed calendar inventories and the actual leader uses."""
    series = {(r["signal"], r["discovery_start"][:4]): r
              for name in ("signals", "common_signals") for r in rows(name)}
    stats, covered = defaultdict(Counter), Counter()
    with gzip.open(ROOT/"shift_audit.csv.gz", "rt", newline="") as f:
        for r in csv.DictReader(f):
            stage = r["stage"]
            n = int(r["n"])
            t = stats[stage]
            if stage == "B":
                s = series.pop((r["signal"], r["start"]))
                assert r["series"] == s["series"] and r["n"] == s["n"]
                assert int(r["turns"]) == int(s["up"]) + int(s["down"])
                if n < 48:
                    assert r["rankable"] == r["ever_rankable_shifted"] == "0"
                if r["turns"] == "0":
                    t["empty_rankable"] += int(r["rankable"])
            else:
                assert stage == "A1"
            if n < 48:
                assert not r["questions"] and r["leaders"] == "0"
                t["short"] += 1
            else:
                assert int(r["min_reference"]) >= int(r["min_gap"]) >= 24
                assert int(r["min_publication"]) >= 23
                assert 1 <= int(r["patterns"]) <= int(r["offsets"]) <= n-47
                for name in ("n", "turns", "sub24_months", "sub24_turns", "leaders", "leaders_sub24"):
                    t[name] += int(r[name])
                t["long"] += 1
                if r["questions"]:
                    covered.update(r["questions"].split("|"))
    assert not series and covered == Counter(["L1", "L2", "L3"] + [f"Q{i:02d}" for i in range(1, 21)]
                                            + ["Q06", "Q07", "Q11", "Q16"])
    assert stats["A1"] == dict(short=63, long=91, n=39491, turns=6974, sub24_months=988, sub24_turns=227,
                               leaders=3000, leaders_sub24=2)
    assert stats["B"] == dict(short=296, long=5642, n=2351685, turns=232946, sub24_months=8860, sub24_turns=1196,
                              leaders=4026, leaders_sub24=0, empty_rankable=12502)
    print("All 6,092 release histories reconcile. No short history entered a top three.")


def publication_prefixes():
    """Connect all repeated as-of calculations to the two original inventories."""
    proof = read("prefix_receipt")
    assert not proof["sample"] and proof["clocks"] == 5938 and proof["inherited"] == 175
    assert proof["code"] == sha(ROOT/"audit_prefix.py")
    assert proof["summary_sha256"] == sha(ROOT/"prefix_check.csv")
    raw = gzip.decompress((ROOT/"prefix_clocks.csv.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == proof["clocks_sha256"]
    assert datetime.fromisoformat(proof["start"]) < datetime.fromisoformat(proof["end"])
    catalog = {(r["signal"], r["discovery_start"][:4]): r
               for name in ("signals", "common_signals") for r in rows(name)}
    groups, total = defaultdict(Counter), Counter()
    assert len(catalog) == proof["clocks"]
    for r in csv.DictReader(raw.decode().splitlines()):
        s = catalog.pop((r["signal"], r["start"]))
        assert [r[k] for k in ("series", "source", "transform", "rule", "assessments")] == [
            s[k] for k in ("series", "origin", "transform", "rule", "n")]
        assert s["economy"] == "USA" or hashlib.sha256(("C09|"+s["economy"]).encode()).digest()[0] % 2 == 0
        values = {k: int(r[k]) for k in proof["totals"]}
        assert not r["first_difference"] and values["changed_prefixes"] == values["missing_dates"] == 0
        if r["inherited"] == "1":
            assert not any(values.values()) and r["rule"] == "C08"
            total["inherited"] += 1
            total["original"] += int(r["assessments"])
        else:
            assert r["inherited"] == "0" and values["issues"] > 0
            assert int(r["assessments"]) == values["with_assessment"] <= values["issues"]
            n = int(r["assessments"])
            assert n*(n+1)//2 <= values["prior_and_new"] <= n*values["issues"]
            if values["reordered"]:
                assert values["reordered"] == values["issues"] == 83
                assert r["series"] in {"EMPLOYMENT_USA", "INVENTORIES_USA", "ORDERS_USA",
                                       "PRODUCTION_USA", "SUPPLIERS_USA"}
        total.update(values)
        key = r["inherited"], r["source"], r["start"], r["rule"]
        groups[key].update(dict(values, clocks=1, assessments=int(r["assessments"])))
    assert not catalog and total["inherited"] == proof["inherited"] and total["original"] == 44547
    assert {k: total[k] for k in proof["totals"]} == proof["totals"] == dict(
        issues=2495312, with_assessment=2315264, prior_and_new=587451060, reordered=30710,
        changed_prefixes=0, missing_dates=0)
    for r in rows("prefix_check"):
        summary = groups.pop((r["inherited"], r["source"], r["start"], r["rule"]))
        assert all(int(r[k]) == v for k, v in summary.items())
    assert not groups
    print("Every earlier assessment agreed across 2,495,312 as-of calculations on 5,763 constructed clocks.")


def inherited_replay():
    """Identify the records checked against inputs, as distinct from the original calendar."""
    data = keyed("inherited_check", "signal", "start")
    assert len(data) == 175 and len({r["series"] for r in data.values()}) == 84
    with gzip.open(ROOT/"prefix_clocks.csv.gz", "rt") as f:
        assert data.keys() == {(r["signal"], r["start"]) for r in csv.DictReader(f) if r["inherited"] == "1"}
    registers = {(r["signal"], r["discovery_start"][:4]): r for name in ("signals", "common_signals") for r in rows(name)}
    original = keyed("release_check", "signal", "start")
    for k, r in data.items():
        m = registers[k]
        assert all(m[x] == r[y] for x, y in (("series", "series"), ("verified", "flagged"), ("n", "assessments"),
                                             ("up", "up"), ("down", "down")))
        n, full, dates, only = [int(r[x]) for x in ("assessments", "from_inputs", "only_schedule", "signed_calendar_only")]
        assert n == full+dates+only and min(full, dates, only) >= 0
        if r["route"] == "release_check":
            historic = original.pop(k)
            assert historic["checked"] == r["from_inputs"] and historic["original_only"] == r["signed_calendar_only"]
        elif r["route"] == "monthly_dates":
            assert n == dates
        elif r["route"] == "signed_calendar":
            assert n == only
        else:
            assert r["route"] in ("postings", "country", "metals", "shipping", "macro_inputs") and n == full
    assert not original
    assert [sum(int(r[k]) for r in data.values()) for k in
            ("assessments", "from_inputs", "only_schedule", "signed_calendar_only")] == [44547, 39673, 1024, 3850]
    with gzip.open(ROOT/"inherited_inputs.csv.gz", "rt") as f:
        files = list(csv.DictReader(f))
    assert len(files) == len({r["file"] for r in files}) == len({r["url"] for r in files}) == 240
    for r in files:
        assert r["url"].startswith(("https://raw.githubusercontent.com/", "https://api.github.com/"))
        assert re.fullmatch("[a-f0-9]{64}", r["sha256"])
        if r["issue"]:
            assert r["issue"] <= str(CUT) and 0 <= int(r["added"]) <= int(r["sa_rows"])
    for country, captures in (("FR", 68), ("GB", 69), ("NL", 18), ("US", 69)):
        q = [r for r in files if r["file"].startswith("indeed/"+country+"_")]
        assert len(q) == captures and sum(int(r["added"]) for r in q) == 2499
    print("Of 44,547 inherited records, 39,673 agree with underlying inputs, 1,024 have timing checks only.")


def cut_availability():
    """Trace each blank status to its missing publication or assessment dates."""
    subprocess.run([sys.executable, "-I", "-W", "error", str(ROOT/"cut_coverage.py"), "--check"],
                   check=True, stdout=subprocess.PIPE)
    calendar = keyed("cut_coverage", "signal", "month")
    assert len(calendar) == 175 and sum(bool(r["assessment"]) for r in calendar.values()) == 52
    now = keyed("odds_now", "id")
    missing = {q for q in now if now[q]["coverage_detail"]}
    assert missing == {q for q in now if now[q]["status"] == "unknown"} == {
        "Q02", "Q05", "Q07", "Q11", "Q14", "Q15", "Q20"}
    for q in missing:
        r = now[q]
        assert not r["switched_on"]
        for code, name in (("leg1", r["leg1_signal_id"]), ("leg2", r["leg2_signal_id"].split(".")[0])):
            if not name or (name, "2026-11") not in calendar:
                continue
            stamps = [r["assessment"] for (s, m), r in calendar.items() if s == name and r["assessment"]]
            assert max(stamps) == r[code+"_latest_assessment"]
            n = sum(r["earliest_release"] <= t <= r["latest_release"] for t in stamps)
            assert n == int(float(r[code+"_reports"]))
            if name in ("1893", "1894"):
                assert n == 4 and "2025 bases" in r["coverage_detail"]
                assert calendar[name, "2026-11"]["year_ago_gap"] == "2025-09|2025-10"
            elif name == "2474":
                assert n == 6 and "4 December" in r["coverage_detail"]
            else:
                assert "8 October" in r["coverage_detail"]
                assert max(stamps) == "2026-10-08" and r[code+"_stale"] == "True"
    print("Seven unknown readings traced to claims, survey or Sahm calendars. No missing release filled.")


def unemployment_replay():
    """Keep derivable Sahm inputs separate from publication of the indicator."""
    with gzip.open(ROOT/"sahm_history.csv.gz", "rt") as f:
        series = list(csv.DictReader(f))
    assert len(series) == len({r["url"] for r in series}) == 683
    direct = {r["reference"]: r for r in rows("survey_vintages") if r["id"] == "Q15"}
    uses = keyed("survey_uses", "id", "decision")
    questions = {(r["decision"], r["turn"]): r["status"] for r in rows("release_evidence")
                 if r["id"] == "Q15" and r["sample"] == "discovery"}
    assert len(direct) == 670 and len(questions) == 25
    assert Counter(r["agrees"] for r in series) == {"": 14, "0": 6, "1": 663}
    gaps = [r["reference"] for r in series if r["agrees"] == "0"]
    assert gaps == ["1970-12-01", "1972-12-01", "1976-12-01", "1977-12-01", "1981-12-01", "2021-03-01"]
    for i, r in enumerate(series):
        t = date(1970+i//12, i%12+1, 1)
        a = date(1970+(i-14)//12, (i-14)%12+1, 1)
        assert str(t) == r["reference"] < r["scheduled"] <= str(CUT)
        assert r["url"] == ("https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=UNRATE"
                             f"&vintage_date={r['scheduled']}&cosd={a}&coed={t}")
        assert re.fullmatch("[a-f0-9]{64}", r["sha256"])
        assert r["source_present"] == str(int(str(t) != "2025-10-01"))
        assert r["missing"] == ("" if r["agrees"] else "2025-10-01")
        assert r["observations"] == ("15" if r["agrees"] else "14")
        if r["clock_1970"] == "1":
            v = direct.pop(str(t))
            assert r["scheduled"] == v["scheduled"] and r["original_direction"] == v["sealed_sign"]
            assert r["decision"] == v["decision_dates"]
            assert r["official_issue"] == str(int(bool(v["asof_sign"])))
            if r["reconstructed_direction"]:
                assert r["reconstructed_direction"] == v["sealed_sign"]
                assert int(r["equal_inputs"]) == sum(int(s["agrees"]) for s in series[i-6:i+1])
            else:
                assert not r["equal_inputs"] and str(t) >= "2026-05-01"
        else:
            assert not r["reconstructed_direction"] and not r["decision"]
        if r["decision"]:
            v = uses["Q15", r["decision"]]
            assert v["scheduled"] == r["scheduled"] and v["reference"] == str(t)
            assert r["equal_inputs"] == "7" and r["reconstructed_direction"] == "1"
            method = questions.pop((r["decision"], r["scheduled"]))
            assert method == ("archive" if r["official_issue"] == "1" else "unverified")
    assert not questions and not direct
    assert sum(int(r["official_issue"]) for r in series) == 81
    assert sum(bool(r["reconstructed_direction"]) for r in series) == 663
    assert sum(r["clock_1976"] == "1" and bool(r["reconstructed_direction"]) for r in series) == 591
    print("All seven inputs and turn signs reconcile at each of the 25 Q15 assignments.")


def alarm_replay():
    """Compare the published A4 samples, per-alarm changes and control directions."""
    subprocess.run([sys.executable, "-I", "-W", "error", str(ROOT/"alarm_windows.py"), "--check"],
                   check=True, stdout=subprocess.PIPE)
    dates = keyed("alarm_dates", "lead", "first_release")
    summary = keyed("alarm_support", "leg", "sessions")
    actual = keyed("forward", "leg", "sessions")
    counts = Counter()
    measured = {}
    dropped = []
    assert actual.keys() == summary.keys() and len(summary) == 15
    with gzip.open(ROOT/"alarm_windows.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            counts[r["role"]] += 1
            if r["role"] == "control" or r["fresh"] == "1":
                k = (r["leg"], r["sessions"], r["release"])
                assert k not in measured
                measured[k] = r
            pair = r["lead"], r["release"]
            assert (pair in dates) == (r["fresh"] == "1")
            if pair in dates:
                a = dates[pair]
                assert (a["first_target"], a["known"], a["alarm"]) == (r["target"], r["known"], r["alarm"])
                if r["role"] == "insufficient":
                    dropped.append((r["leg"], r["sessions"], r["release"]))
            if r["role"] in ("control", "case"):
                assert r["eligible"] == "1" and r["phase"]
                assert r["from_date"] <= r["first"] < r["end"] <= str(CUT)
                assert r["release"] < r["first"]
    assert counts.total() == 13035 and counts["case"] == 427 and counts["control"] == 2337
    assert dropped == ([("SPX_RV63", "126", d) for d in ("2012-05-07", "2023-05-07")]
                       + [("DXY", h, "1972-12-01") for h in ("21", "63", "126")])
    for key, r in summary.items():
        observed = actual[key]
        assert all(r[k] == observed[k] for k in r if k.startswith("n_"))
        h, f = int(r["matched_hits"]), int(r["n_false_matched"])
        equal(int(r["hits_in_direction"])+int(r["false_in_direction"]), int(r["in_direction"]))
        equal(float(r["hits_expected"])+float(r["false_expected"]), float(r["control_expected"]))
        equal((int(r["in_direction"])-float(r["control_expected"]))*100/(h+f), observed["directional_delta_pp"])
        assert 0 <= int(r["known_by_end"]) <= int(r["target_by_end"]) <= h
    for leg, horizon, expected in (("US2Y", "126", [17, 12, 0, 9, 6]), ("SP500TR", "63", [9, 3, 3, 4, 9]),
                                   ("SPX_RV63", "126", [15, 8, 8, 1, 8]), ("DXY", "63", [14, 1, 1, 3, 11]),
                                   ("DXY", "126", [14, 8, 7, 3, 12])):
        r = summary[leg, horizon]
        assert [int(r[k]) for k in ("matched_hits", "target_by_end", "known_by_end",
                                    "hits_in_direction", "false_in_direction")] == expected
    alarm_changes(actual, measured)
    print("13,035 release windows, 427 matched case uses and 2,337 control uses reconcile to A4.")


def alarm_changes(actual, measured):
    """Reproduce directional rates and first-fire quartiles without raw quotes."""
    tr = keyed("alarm_tr", "file")
    assert len(tr) == 2
    for name, r in tr.items():
        assert re.fullmatch(r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/[0-9a-f]{40}/.+\.csv", r["url"])
        assert re.fullmatch("[0-9a-f]{64}", r["sha256"])
        assert name == "TR-"+hashlib.sha256(r["url"].encode()).hexdigest()[:12]+".csv"
        assert r["first"] == "1988-01-04" and r["last"] <= str(CUT) and int(r["days"]) >= 9341
    fires = keyed("alarm_moves", "leg", "sessions", "release")
    sequences = keyed("alarm_sequences", "leg", "release")
    assert len(sequences) == 213 and sum(int(s["complete"]) for s in sequences.values()) == 141
    for (leg, day), path in sequences.items():
        for col in ("21", "63", "126"):
            point = fires[leg, col, day]
            assert (point["lead"], point["alarm"]) == (path["lead"], path["alarm"])
            letter = {"missing": "M", "insufficient": "U"}.get(point["role"])
            assert (letter or ("Y" if point["in_direction"] == "1" else "N")) == path["s"+col]
        assert int(path["complete"]) == all(path["s"+k] in ("Y","N") for k in ("21","63","126"))
    with gzip.open(ROOT/"alarm_control_signs.csv.gz", "rt") as f:
        controls = {(r["leg"], r["sessions"], r["release"]): r for r in csv.DictReader(f)}
    assert len(fires) == 639 and len(controls) == 2337 and set(measured) == fires.keys() | controls.keys()
    pools, samples = defaultdict(list), defaultdict(list)
    comparisons, aligned = Counter(), Counter()
    disputes = []
    for key, row in measured.items():
        leg, horizon, release = key
        base = actual[leg, horizon]
        is_control = row["role"] == "control"
        x = (controls if is_control else fires)[key]
        assert all(row[k] == x[k] for k in x.keys() & row.keys())
        assert x["unit"] == base["unit"]
        sign = 1 if base["expected_direction"] == "up" else -1
        if not row["first"]:
            assert not is_control and not any(x[k] for k in ("move", "comparisons", "agree", "in_direction"))
            continue
        sample = "control" if is_control else "alarm"
        ck = leg, horizon, sample
        assert 1 <= int(x["comparisons"]) <= 3 and float(x["max_difference"]) >= 0
        comparisons[ck] += int(x["comparisons"])
        aligned[ck] += int(x["agree"])
        if is_control:
            assert x["move_sign"] in ("-1", "0", "1")
            pools[leg, horizon, release[5:7], row["phase"]].append(sign*int(x["move_sign"]) > 0)
            for group in ("", "false_"):
                weight = Fraction(row[group+"weight"])
                if weight:
                    samples[leg, horizon, group+"control"].append((int(x["move_sign"]), weight))
            if x["agree"] != x["comparisons"]:
                disputes.append(key)
                assert x["move_sign"] == "1" and x["agree"] == "0" and x["comparisons"] == "2"
                assert row["weight"] == "1/13" and row["false_weight"] == "0"
                equal(x["disputed_move"], .1006945678)
                assert sorted(round(float(t.split()[-1]), 3) for t in x["alternatives"].split(" | ")) == [-.313, -.311]
            else:
                assert not x["disputed_move"] and not x["alternatives"]
        else:
            assert x["agree"] == x["comparisons"] and x["direction"] == base["expected_direction"]
            value = float(x["move"])
            assert int(x["in_direction"]) == int(value*sign > 0)
            for group in ("all", "eligible", "matched", "false", "false_matched"):
                if "matched" in group and row["role"] != "case":
                    continue
                if "false" in group and row["alarm"] != "false":
                    continue
                assert row["eligible"] == "1"
                samples[leg, horizon, group].append((value, 1))
    assert disputes == [("DXY", "21", "2012-03-16")]
    for (leg, horizon, release), x in fires.items():
        if x["role"] == "case":
            days = pools[leg, horizon, release[5:7], x["phase"]]
            assert len(days) == int(x["matched_controls"]) and sum(days) == int(x["controls_in_direction"])
        else:
            assert not x["matched_controls"] and not x["controls_in_direction"]
    assert len(samples) == 7*15
    for (leg, horizon, group), sample in samples.items():
        base = actual[leg, horizon]
        sign = 1 if base["expected_direction"] == "up" else -1
        assert len(sample) == int(base["n_"+group])
        mass = sum(w for x, w in sample)
        for k, s in (("positive", 1), ("directional", sign)):
            equal(sum(w for x, w in sample if s*x > 0)/mass, base[group+"_"+k+"_share"])
        if "control" not in group:
            ordered = sorted(x for x, _ in sample)
            for i, name in enumerate(("p25", "median", "p75"), 1):
                a, rem = divmod(len(ordered)*i, 4)
                q = ordered[a] if rem else (ordered[a]+ordered[a-1])/2
                equal(q, base[group+"_"+name])
    assert comparisons.total() == 3685 and aligned.total() == 3683
    for r in rows("alarm_archives"):
        key = r["leg"], r["sessions"], r["sample"]
        base = actual[key[:2]]
        assert r["total"] == base["n_control" if key[-1] == "control" else "n_all"]
        assert 0 <= int(r["agree"]) <= int(r["covered"]) <= int(r["total"])
        comparisons[key] -= int(r["covered"])
        aligned[key] -= int(r["agree"])
    assert not any(comparisons.values()) and not any(aligned.values())
    for leg, horizon, n, wins in [("SP500TR", "63", 3, 0), ("SP500TR", "126", 5, 1),
                                   ("SPX_RV63", "63", 4, 0), ("DXY", "126", 7, 1)]:
        known = [x for (g, h, _), x in fires.items() if (g, h) == (leg, horizon) and x["role"] == "case"
                 and x["known"] and x["known"] <= x["end"]]
        assert len(known) == n and sum(int(x["in_direction"]) for x in known) == wins


def regime_checks():
    """Check support and weights for every published trend, policy and volatility split."""
    cases = keyed("regime_cases", "id", "regime", "decision")
    support = keyed("regime_support", "id", "regime")
    totals = keyed("regime_weights", "id", "axis")
    splits = keyed("odds_splits", "id", "sample")
    tables = defaultdict(dict)
    with gzip.open(ROOT/"control_dates.csv.gz", "rt") as src:
        for r in csv.DictReader(src):
            tables[r["id"]][r["date"]] = r
    assert len(cases) == 1178 and len(support) == 140 and len(totals) == 60
    fields = ("neither_pp", "turn_only_pp", "state_only_pp", "repeat_pp")
    axes = dict(trend=("bull", "bear"), fed=("hiking", "cutting", "pause"), vix=("high_vix", "low_vix"))
    for name, table in tables.items():
        all_cases = [r for r in table.values() if r["status"] == "fresh"]
        n = len(all_cases)
        for axis, regimes in axes.items():
            check = totals[name, axis]
            unknown = [r for r in all_cases if r[axis] == "unknown"]
            assert int(check["n"]) == n and int(check["known"]) == n-len(unknown)
            missing = sum(int(r["hit"])-int(r["all_hits"])/int(r["all_n"]) for r in unknown)
            equal(100*missing/n, check["unknown_pp"])
            full = splits[name, "all"]["lift_pp"]
            equal(full, check["original_pp"])
            equal(full, sum(float(check[k]) for k in ("within_pp", "mix_pp", "unknown_pp")))
            weighted = 0
            for kind in regimes:
                s, b = support[name, kind], splits[name, kind]
                assert s["axis"] == axis and int(s["all_cases"]) == n
                assert (s["episodes"], s["hits"], s["spare"]) == (b["n_episodes"], b["hits"], b["free"])
                members = [r for r in all_cases if r[axis] == kind]
                m = len(members)
                assert m == int(b["n_episodes"])
                original = sum(int(r["hit"])-int(r["all_hits"])/int(r["all_n"]) for r in members)
                equal(s["original_weighted_pp"], 100*original/n)
                equal(s["original_weighted_pp"], float(s["within_weighted_pp"])+float(s["mix_weighted_pp"]))
                equal(s["within_weighted_pp"], m*float(b["lift_pp"] or 0)/n)
                weighted += float(s["within_weighted_pp"])
                if not m:
                    assert not any(s[k] for k in (*fields, "opposite_trend_pp", "lift_pp"))
                    continue
                equal(s["lift_pp"], b["lift_pp"])
                parts = Counter()
                for a in members:
                    t = a["date"]
                    row = cases[name, kind, t]
                    assert all(row[k] == a[k] for k in ("hit", "trend", "fed", "vix", "phase"))
                    group = [r for d, r in table.items() if d[5:7] == t[5:7] and r["phase"] == a["phase"]
                             and r[axis] == kind]
                    outside = [r for r in group if r["status"] != "fresh"]
                    assert row["other_dates"] == "|".join(r["date"] for r in outside)
                    assert row["different_dates"] == "|".join(r["date"] for r in outside if r["hit"] != a["hit"])
                    for chunk, count, hits in ((group, "pool_n", "pool_hits"),
                                               ([r for r in group if r["status"] == "fresh"], "cases", "case_hits")):
                        assert (len(chunk), sum(int(r["hit"]) for r in chunk)) == (int(row[count]), int(row[hits]))
                    assert len(outside) == int(row["spare"])
                    assert int(row["variable"]) == bool(outside and len({r["hit"] for r in group}) == 2)
                    assert int(row["both_spare_signs"]) == (len({r["hit"] for r in outside}) == 2)
                    values = Counter()
                    for r in outside:
                        gap = 100*(int(a["hit"])-int(r["hit"]))/(len(group)*m)
                        values[fields[int(r["releases"])+2*int(r["state"])]] += gap
                        if r["trend"] != a["trend"]:
                            values["opposite_trend_pp"] += gap
                    equal(row["contribution_pp"], sum(values[key] for key in fields))
                    for key in (*fields, "opposite_trend_pp"):
                        equal(values[key], row[key])
                        parts[key] += values[key]
                    parts.update({k: int(row[k]) for k in ("variable", "both_spare_signs")})
                for key in (*fields, "opposite_trend_pp", "variable", "both_spare_signs"):
                    equal(parts[key], s[key])
                equal(sum(parts[k] for k in fields), b["lift_pp"])
            equal(weighted, check["within_pp"])
    print("Every weight and comparison date agrees across 140 US regime splits and 1,178 case uses.")


def timing_checks():
    """Check exact multiplicities and original hit-date reuse without the calendar recurrence."""
    data = defaultdict(lambda: defaultdict(list))
    with gzip.open(ROOT/"control_dates.csv.gz", "rt") as source:
        for r in csv.DictReader(source):
            if int(r["all_cases"]):
                data[r["id"]][r["phase"], r["date"][5:7]].append(r)
    counts = keyed("timing_counts", "id", "hits")
    summary = keyed("timing_summary", "id")
    spacing = keyed("spacing", "id")
    questions = keyed("shortlist", "id")
    assert data.keys() == summary.keys() == questions.keys() and len(data) == 20
    assert len(counts) == sum(1+int(r["n_episodes"]) for r in questions.values()) == 506
    for name, q in questions.items():
        # Three coefficients per bin count all sets, sets using no observed
        # winning dates, and the total uses of the observed winning dates.
        law = [(1, 1, 0)]
        fixed = []
        for group in data[name].values():
            k = sum(r["status"] == "fresh" for r in group)
            winners = sum(int(r["hit"]) for r in group)
            misses = len(group)-winners
            observed = sum(int(r["hit"]) for r in group if r["status"] == "fresh")
            if k == len(group):
                fixed.extend(r["date"] for r in group)
            update = [[0, 0, 0] for _ in range(len(law)+k)]
            for h in range(k+1):
                ways = math.comb(winners, h)*math.comb(misses, k-h)
                none = math.comb(winners-observed, h)*math.comb(misses, k-h)
                use = (observed*math.comb(winners-1, h-1)*math.comb(misses, k-h)
                       if observed and h else 0)
                for i, (total, clear, previous) in enumerate(law):
                    update[i+h][0] += total*ways
                    update[i+h][1] += clear*none
                    update[i+h][2] += previous*ways+total*use
            law = update
        if name == "Q09":
            assert sorted(fixed) == ["1971-11-30", "1973-04-30"]
        result = summary[name]
        assert (result["market"], result["sessions"], result["episodes"], result["observed_hits"]) == (
            q["market"], q["horizon"], q["n_episodes"], q["hits"])
        assert len(law) == int(q["n_episodes"])+1
        hist = [counts[name, str(i)] for i in range(len(law))]
        for row, expected in zip(hist, law, strict=True):
            assert [int(row[k]) for k in ("total", "no_original_hit", "original_hit_uses")] == expected
            parts = [int(row[k]) for k in ("pending", "completed_close", "spaced")]
            assert min(parts) >= 0 and sum(parts) == expected[0]
        assert sum(int(r["spaced"]) for r in hist) == int(spacing[name]["sets_spaced"])
        assert int(hist[int(q["hits"])]["spaced"]) >= 1
        for prefix, group in (("all", hist), ("tail", hist[int(q["hits"]):])):
            n = sum(int(r["total"]) for r in group)
            assert n > 0 and n == int(result[prefix+"_sets"])
            for key in ("pending", "completed_close", "spaced", "no_original_hit"):
                equal(100*sum(int(r[key]) for r in group)/n, result[prefix+"_"+key+"_pct"])
            equal(sum(int(r["original_hit_uses"]) for r in group)/n, result[prefix+"_original_hits_mean"])
        assert result["all_sets"] == spacing[name]["total_sets"]
        assert math.isclose(int(result["tail_sets"])/int(result["all_sets"]), float(q["placebo_p"]),
                            abs_tol=1e-15, rel_tol=1e-11)
    print("Reconciled all 506 bins to the original US placebo probabilities and dates reused.")


def control_replay():
    """Check published US match pools, including dates outside the original cases."""
    subprocess.run([sys.executable, "-I", "-W", "error", str(ROOT/"control_dates.py"), "--check"],
                   check=True, stdout=subprocess.PIPE)
    support = keyed("control_support", "id")
    parts = keyed("transition_support", "id", "prior_state")
    original = keyed("redteam_b", "id")
    assert len(support) == 20 and len(parts) == 37 and support.keys() == original.keys()
    for pool, total in (("all", [478, 472, 448]), ("same_state", [462, 442, 398]),
                        ("same_transition", [365, 312, 254])):
        assert [sum(int(r[pool+"_"+k]) for r in support.values())
                for k in ("free", "variable", "both_outside_cases")] == total
    for i, r in original.items():
        subset = [v for (q, p), v in parts.items() if q == i]
        assert sum(int(x["cases"]) for x in subset) == int(r["n"])
        for pool, k in (("all", "lift_pp"), ("same_state", "in_state_lift_pp"),
                        ("same_transition", "same_transition_lift_pp")):
            equal(math.fsum(float(x[pool+"_contribution_pp"]) for x in subset), r[k])
    assert [sum(int(r[k]) for (q, p), r in parts.items() if p == "0")
            for k in ("cases", "free", "variable", "both_outside_cases")] == [178, 68, 36, 7]
    timing = {(r["id"], r["decision"]): r for r in rows("turn_attribution") if r["sample"] == "discovery"}
    with gzip.open(ROOT/"control_dates.csv.gz", "rt") as f:
        panel = list(csv.DictReader(f))
    assert len(panel) == len({(r["id"], r["date"]) for r in panel}) == 10734
    assert len({r["date"] for r in panel}) == 669
    alt, active, varied = [], [], []
    for r in panel:
        if r["status"] == "fresh":
            a = timing.pop((r["id"], r["date"]))
            assert r["prior_state"] == a["prior_state_code"] and r["state"] == r["releases"] == "1"
        if r["id"] == "Q09" and r["prior_state"] == "0" and r["state"] == "1" and int(r["same_transition_cases"]):
            if r["status"] != "fresh":
                alt.append((r["date"], r["hit"]))
                continue
            assert a["unchanged"] == "True" and a["recent_only"] == "False"
            if int(r["same_transition_n"]) > int(r["same_transition_cases"]):
                active.append(r["date"])
            if float(r["same_transition_contribution_pp"]) != 0:
                assert a["quality_1"] == "False"
                varied.append(r["date"])
    assert not timing and alt == [("1973-08-31", "0"), ("1973-11-30", "0")]
    assert varied == ["1981-08-31", "1990-08-31"] and active == varied + ["2000-11-30"]
    equal(parts["Q09", "0"]["same_transition_contribution_pp"], 100/33)
    print("Recovered all 235 split comparisons and 486 onsets. Only 36 of 178 state entries can vary in the tighter match.")


def archive(full):
    check = read("archive_audit")
    blocks = check["bootstrap_replay"]
    assert check["cells"] == ROWS and check["comparisons"] == 18*ROWS
    assert len(check["outside_precision"]) == 18 and not any(check["outside_precision"].values())
    assert check["audit_script_sha256"] == sha(ROOT / "audit_archive.py")
    assert blocks["script"] == sha(ROOT / "replay_blocks.py")
    assert blocks["bootstrap_statistics"] == blocks["t_defined"]*2000
    assert check["tie_rounding_ppm"] == 85 and blocks["draws"] == 2000
    correction = read("corrections_b")
    equal(check["min_q"], correction["minimum_bh"])
    equal(check["above_95"], correction["deflated_95"])
    for field in ("minimum_rw_p", "spa_p"):
        equal(blocks[field], correction["common_bootstrap"][field])
    index = list(rows("archive"))
    assert index[0]["file"] == "sweep.csv.gz" and int(index[0]["rows"]) == ROWS
    end = 0
    for i, part in enumerate(index):
        path = ROOT / part["file"]
        assert sha(path) == part["sha256"] and path.stat().st_size == int(part["compressed_bytes"])
        assert int(part["first_cell"]) == end
        assert int(part["last_cell"]) == end + int(part["rows"]) - 1
        if i:
            end += int(part["rows"])
        if full:
            assert body_hash(path) == (part["csv_sha256"], int(part["rows"]))
    assert end == ROWS
    log = list(rows("sweep_log"))
    reference = read("corrections_b")
    total = 0
    for batch, r in enumerate(log, 1):
        assert batch == int(r["batch"]) and total == int(r["first_cell"])
        total += int(r["cells"])
        assert total == int(r["cumulative_cells"])
        assert int(r["event"]) + int(r["forward"]) == int(r["cells"])
    assert len(log) == 16 and total == ROWS
    for k in ("cells", "nonempty", "measurable", "better", "rankable", "rankable_better",
              "matched_05", "bh_10", "rw_10", "selection_05", "selection_and_rw", "all_three"):
        assert sum(int(r[k]) for r in log) == reference[k], k
    b = list(rows("null_top3_b"))
    assert len(b) == 1001 and b[0]["kind"] == "observed"
    equal(plus_one([r["sum3"] for r in b[1:]], b[0]["sum3"]), reference["selection"]["joint_p"])
    equal(plus_one([r["rank_1"] for r in b[1:]], b[0]["rank_1"]), reference["minimum_selection"])
    print("Archive index, compressed hashes, batch totals and joint p agree.")
    if full:
        print(f"Expanded and hashed all {ROWS:,} main rows and their aligned inference records.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--git", action="store_true", help="Also compare sealed files with the named Git commits")
    parser.add_argument("--full", action="store_true", help="Also decompress and hash every published discovery row")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    check_seals(args.git)
    allocation()
    original_three()
    primary_counts()
    assess()
    known_dates()
    run_history()
    repeat_checks()
    subprocess.run([sys.executable, "-I", "-W", "error", str(ROOT/"calendar_overlap.py")], check=True)
    neighbours()
    horizon_overlap()
    reuse()
    record_identity()
    publication_dates()
    paths()
    timing()
    dated_replay()
    release_replay()
    fuel_history()
    joint_prefixes()
    curve_replay()
    spread_history()
    survey_replay()
    revision_checks()
    survey_history()
    ism_replay()
    pmi_replay()
    ip_replay()
    assigned_releases()
    claim_inputs()
    permit_inputs()
    permit_path_checks()
    fed_replay()
    market_replay()
    event_marks()
    market_paths()
    slope_replay()
    phase_replay()
    overseas_phase_replay()
    shift_support()
    publication_prefixes()
    inherited_replay()
    unemployment_replay()
    cut_availability()
    alarm_replay()
    control_replay()
    timing_checks()
    regime_checks()
    archive(args.full)
    strict_count()
    score_range()
    selection_composition()
    print("All public checks passed, without opening or computing any holdout outcomes.")


if __name__ == "__main__":
    main()
