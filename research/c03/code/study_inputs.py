"""Prepare locked analysis inputs and independently audit endpoint clocks.

All price values are excluded from the timestamp audit. Only the policy history
and VIX supply values to the separate, univariate registry of current states.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from datetime import timedelta
from pathlib import Path
import random

from c03io import CODE, read, require, save_json, when, write
from design import (COUNTRY, CUTOFF, EVENTS, HORIZONS, SEED, SPILL, START, assets, registered)
from forward import reference_snapshot, regimes
from state import DAY, sec, utc


def check_tag(tag, observed, expected, detail="", status=None):
    if not status:
        status = "PASS" if observed == expected else "FAIL"
    return dict(check=tag, status=status, observed=observed, expected=expected, detail=detail)


def save_checks(path, checks):
    write(path, checks)
    failures = [r["check"] for r in checks if r["status"] == "FAIL"]
    require(not failures, "Failed checks " + str(failures))


def market_meta(cache, out):
    rows = sorted(read(cache/"markets_meta.csv") + read(cache/"rates_meta.csv"), key=lambda r: r["asset"])
    names = {a for e in EVENTS for a in assets(e)} | {c+"_POLICY" for c in COUNTRY}
    require(len(rows) == len(names) == 87 and {r["asset"] for r in rows} == names, "Market metadata grid")
    write(out/"series.csv", rows)
    snapshot = reference_snapshot(cache, when(CUTOFF))
    save_json(out/"regime_snapshot.json", snapshot)
    return rows


def audit_clocks(cache, out, releases, meta):
    calendar = defaultdict(list)
    for file in ("markets.csv", "rates.csv"):
        with (cache/file).open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                calendar[row["asset"]].append(sec(row["obs_utc"]))
    for r in meta:
        a = r["asset"]
        marks = calendar[a]
        marks.sort()
        require(len(marks) == len(set(marks)) == int(r["n"]), f"Timestamp count {a}")
        if marks:
            require((sec(r["first_utc"]),sec(r["last_utc"])) == (marks[0],marks[-1]), f"Endpoints {a}")
            require(marks[-1] <= sec(CUTOFF), f"Future mark {a}")
    audit = []
    tracked = Counter()
    for release in releases:
        e = release["event"]
        t = sec(release["release_utc"])
        for asset in assets(e):
            obs = calendar[asset]
            i, j = bisect_left(obs, t) - 1, bisect_right(obs, t)
            seen = j != i+1
            pre = obs[i] if i >= 0 else None
            post = obs[j] if j < len(obs) else None
            reason = "ok"
            if not obs:
                reason = "no_series"
            elif pre is None or post is None:
                reason = "missing_flank"
            elif max(t-pre, post-t) > 7*DAY:
                reason = "flank_too_old"
            elif any(obs[k+1]-obs[k] > 7*DAY for k in range(i, j)):
                reason = "closure"
            valid = reason == "ok"
            values = {}
            for h, n in HORIZONS.items():
                end = j+n
                use = valid and end < len(obs) and all(obs[k+1] - obs[k] <= 7*DAY for k in range(j,end))
                values[h+"_utc"] = utc(obs[end]) if use else ""
                if use:
                    tracked[h] += 1
                    require(pre < t < post <= obs[end], "Timestamp order")
            tracked["pairs"] += 1
            tracked["ties"] += int(seen)
            if not valid:
                tracked[reason] += 1
                continue
            audit.append(dict(event=e, release_utc=release["release_utc"], asset=asset,
                              clock_basis=release["clock_basis"], pre_utc=utc(pre), **values,
                              pre_gap_minutes=round((t-pre)/60, 2), first_lag_minutes=round((post-t)/60, 2),
                              exact_tie_skipped=int(seen)))
    # Nearest distinct event days first, then country and cross-market examples.
    result = {}
    ordered = sorted(audit, key=lambda r: (min(r["pre_gap_minutes"], r["first_lag_minutes"]),
                                          r["event"], r["release_utc"], r["asset"]))
    dates = set()
    def select(row, why):
        key = row["event"], row["release_utc"], row["asset"]
        result.setdefault(key, dict(selection=why, **row))
    for row in ordered:
        if row["release_utc"][:10] not in dates:
            select(row, "nearest_clock")
            dates.add(row["release_utc"][:10])
            if len(dates) == 20:
                break
    for e in EVENTS:
        panel = [r for r in ordered if r["event"] == e]
        if panel:
            select(panel[0], "target_example")
    for e, pair in (("US_FED","JP_FX"),("US_FED","US_2Y"),("US_FED","VIX"),("US_FED","JP_EQ"),
                    ("EA_ECB","EA_2Y"),("GB_BOE","GB_2Y"),("JP_BOJ","JP_EQ"),("US_NFP","DXY"),
                    ("US_CPI","AU_2Y"),("US_CORE_CPI","KR_EQ"),("US_RETAIL","BRENT")):
        group = [r for r in ordered if r["event"] == e and r["asset"] == pair and r["D20_utc"]]
        if group:
            select(max(group, key=lambda r:r["release_utc"]), "cross_clock")
    for r in [x for x in ordered if x["exact_tie_skipped"]][:10]:
        select(r, "tie")
    write(out/"timing_audit.csv", list(result.values()))
    return tracked, len(dates)


def assemble(cache, out):
    spec = registered()
    rejects = read(cache/"asia"/"exclusions.csv")
    write(out/"asia_archive_exclusions.csv", rejects)
    meta = market_meta(cache, out)
    snapshot = reference_snapshot(cache, when(CUTOFF))
    tz = when(CUTOFF).replace(hour=0, minute=0, second=0) + timedelta(days=1)
    state = regimes(snapshot, {}, tz)
    ledger = read(out/"events.csv")
    releases = [r for r in ledger if r["sample"] != "warmup"]
    total = len(releases)
    pre = [r for r in releases if r["timing"] == "pre_release"]
    strict = sum(bool(r["surprise"]) for r in pre)
    coverage = read(out/"coverage.csv")
    timed = sum(int(r["releases"]) for r in coverage)
    pairs = sum(int(r["paired"]) for r in coverage)
    rows = [check_tag("registration", len(coverage), spec["event_types"], "Frozen grid and SHA-256 compared"),
            check_tag("timed_observations", timed, total),
            check_tag("primary_pairs", pairs, sum(bool(r["surprise"]) for r in releases)),
            check_tag("strict_pairs", strict, sum(int(r["strict"]) for r in coverage)),
            check_tag("distinct_releases", len({(r["event"],r["release_local_date"]) for r in releases}), total),
            check_tag("actual_release_clocks", sum(when(START)<=when(r["release_utc"])<=when(CUTOFF)
                                                 for r in releases), total),
            check_tag("pre_release_clock_chain", sum(
                when(r["repo_created_utc"]) <= when(r["capture_utc"]) and
                when(r["capture_utc"]).replace(microsecond=0) <= when(r["commit_utc"]) and
                when(r["release_utc"])-timedelta(days=7) <= min(when(r["capture_utc"]),when(r["commit_utc"])) and
                max(when(r["capture_utc"]),when(r["commit_utc"])) < when(r["release_utc"]) and
                r["quote_actual_field"] in {"absent","blank"} for r in pre), len(pre)),
            check_tag("missing_dates_excluded",len(read(out/"excluded_events.csv")),"excluded",
                      "Untimed events in all years, including warm-up", "INFO"),
            check_tag("emergency_or_reset_surveys",sum(
                bool(r["consensus"]) and (r["unscheduled"]=="1" or r["archive_status"] in
                   {"target_switch","no_rate_target","instrument_reset_no_comparable_poll"}) for r in releases),0),
            check_tag("us_first_vintages",len(read(out/"us_first_prints.csv")),1057,
                      "Includes warm-up. Use BLS 1st column for CES vs differencing ALFRED levels."),
            check_tag("series_metadata",len(meta),87),
            check_tag("pre_refresh_policy_cycles",sum(bool(s["policy"]) for s in state.values()),17),
            check_tag("vix_previous_close",state["US"]["vix_stale_days"],0),
            check_tag("cftc_recomputed",len(read(out/"positioning.csv")),20,"Futures only, two participant categories"),
            check_tag("c02_archives",len(read(cache/"research/c02/consensus/sources.csv")),250)]
    # These checks compare calendar and release vintages only, without market outcomes.
    hist = [r for r in ledger if r["archive_status"] == "published_poll"]
    flash = [r for r in ledger if r["event"]=="EA_HICP"]
    rows.extend([
        check_tag("missing_lockdown_prints",sum(r["event"]=="IN_CPI" and
            r["release_local_date"][:7] in ("2020-05","2020-06") for r in releases),0,
            "MoSPI withheld April and May headline CPI. The 5.84% calendar item was a March revision."),
        check_tag("excluded_revision",sum(r["reason"]=="prior_revision_no_new_all_india_cpi" for r in rejects),1),
        check_tag("no_duplicate_supplements",len(hist),len(read(CODE/"published_polls.csv")),
                  "Dated poll transcriptions. Later retrieval never qualifies an article as a strict capture."),
        check_tag("poll_provenance",sum(
            bool(r["article_url"]) and r["archive_commit_utc"] == "" and
            (r["quote_source"]!="published_polls.csv" or r["timing"]=="retrospective") and
            when(r["archive_capture_utc"])>when(CUTOFF) for r in hist), len(hist)),
        check_tag("euro_flash_vintages",sum(bool(r["secondary_actual_url"]) or
                  r["actual_basis"]=="archived_agency_release" for r in flash),216,
                  "2009 onward. Includes Eurostat releases cited by the ECB."),
        check_tag("only_non_numeric_target_without_actual",sum(
            not r["actual"] and (r["event"]!="JP_BOJ" or r["archive_status"]!="no_rate_target")
            for r in releases),0),
        check_tag("strict_pairs_development",sum(r["sample"]=="development" for r in pre),len(pre),
                  "Insufficient early timestamps for an independent trading validation", "INFO"),
        check_tag("strict_quotes_with_multiple_values",sum(int(r["distinct_pre_values"])>1 for r in pre),
                  len(pre),"Latest eligible quote used without reference to accuracy","INFO"),
        check_tag("strict_vs_archive_overlap",sum(bool(r["pre_minus_archive"]) for r in pre),len(pre),
                  "Both eligible and historical quotes available", "INFO"),
        check_tag("strict_vs_archive_disagreements",sum(
            r["pre_minus_archive"] not in ("","0") for r in pre),sum(bool(r["pre_minus_archive"]) for r in pre),
                  "Check the two non-independent panels separately", "INFO"),
        check_tag("all_yield_slots",sum(int(r["n"])>0 for r in meta if r["asset"].endswith(("_2Y","_10Y"))),
                  34,"Actual front tenors in series.csv","INFO")])
    confirmed={"nz_early_edition_matches": 2, "D7G7_snapshot_differences":0,"D7NN_snapshot_differences":0,
               "D7NN_snapshot_missing":0, "D7G7_snapshot_missing":0}
    for x in read(cache/"g10"/"evidence_checks.csv"):
        k=x["check"]
        if k.startswith("archive_"):
            continue
        rows.append(check_tag("g10_"+k,int(x["n"]),confirmed.get(k,"measured"),
                    "Includes warm-up. Preserve first reported pay and unemployment through revisions.",
                    None if k in confirmed else "INFO"))
    tracked, dates = audit_clocks(cache,out,releases,meta)
    rows.append(check_tag("nearest_mark_audit",dates,20,"Distinct dates, independent bisection. No price values."))
    for key in ("pairs","D0","D1","D5","D20","ties","no_series","flank_too_old","missing_flank","closure"):
        rows.append(check_tag("timing_"+key,tracked[key],"measured","Primary observed endpoints across all targets","INFO"))
    rows.extend(read(cache/"markets_checks.csv"))
    rows.extend(read(cache/"rates_checks.csv"))
    save_checks(out/"input_checks.csv", rows)
    return tracked
