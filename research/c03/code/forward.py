"""Daily release calendar, as-of regimes and read-only lookups in the locked table."""
from __future__ import annotations

from collections import defaultdict
import csv
from datetime import UTC, date, datetime, timedelta
from itertools import groupby
import json
import multiprocessing
from multiprocessing.connection import wait
from pathlib import Path
from statistics import median
import sys
import time

import numpy as np

from c03io import CODE, iso, read, require, when
from calendar_data import calendar_events
from design import BANKS, COUNTRY, CUTOFF, EVENTS, ROOT, assets, move_unit, scale
from state import DAY, EMPTY, Series, States, minus_years, scale_asof, sec, tape, utc

DAYS = 14
DEADLINE = 125


def reference_snapshot(cache, as_of):
    """Store short policy histories and one completed VIX state for offline fallback."""
    with (cache / "rates.csv").open(encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["asset"].endswith("_POLICY") and
                as_of-timedelta(days=222) <= when(r["obs_utc"]) <= as_of]
    paths = {cc: [] for cc in COUNTRY}
    for r in sorted(rows, key=lambda x: (x["asset"], x["obs_utc"])):
        day = when(r["obs_utc"])
        segments = paths[r["asset"][:2]]
        x = float(r["cycle_value"] or r["value"])
        if segments and when(segments[-1][1])+timedelta(days=1) == day and segments[-1][2] == x:
            segments[-1][1] = iso(day)
        else:
            segments.append([iso(day), iso(day), x])
    with (cache / "markets.csv").open(encoding="utf-8-sig") as f:
        closes = sorted((when(r["obs_utc"]), float(r["value"])) for r in csv.DictReader(f)
                        if r["asset"] == "VIX" and when(r["obs_utc"]) < as_of)
    require(len(closes) >= 252, "Missing VIX history")
    return dict(as_of=iso(as_of), policy_segments=paths, vix=closes[-1][1],
                vix_as_of=iso(closes[-1][0]), vix_median_252=median([v for d, v in closes[-252:]]))


def unfold(snapshot):
    book = {}
    for cc, segments in snapshot["policy_segments"].items():
        pairs = []
        for first, last, value in segments:
            pairs.extend((t, value) for t in range(sec(first), sec(last)+1, DAY))
        book[cc+"_POLICY"] = Series.make(pairs)
    return book


def feed_task(key, as_of, conn):
    """A slow provider cannot hold the entire refresh open."""
    try:
        if key == "calendar":
            from calendar_data import LIVE_STATUS
            payload = (calendar_events(as_of,DAYS), LIVE_STATUS.copy())
        elif key == "policy":
            from rates import refresh_policy
            payload = [{k: row[k] for k in ("asset", "obs_utc", "value", "cycle_value")}
                       for row in refresh_policy(as_of) if row["asset"].endswith("_POLICY")]
        elif key == "vix":
            from markets import recent_vix
            payload = recent_vix(as_of)
        else:
            raise ValueError("Unknown feed")
        conn.send(("ok", payload))
    except Exception as exc:
        print(f"{key} unavailable ({type(exc).__name__})", file=sys.stderr)
        conn.send(("error", None))
    finally:
        conn.close()


def feeds(as_of, offline, budget=DEADLINE):
    keys = ("calendar", "policy", "vix")
    status = {k: "offline" if offline else "timeout" for k in keys}
    data = {}
    if not offline:
        ctx = multiprocessing.get_context("spawn")
        deadline = time.monotonic() + budget
        jobs = {}
        for key in keys:
            recv, send = ctx.Pipe(duplex=False)
            p = ctx.Process(target=feed_task, args=(key, as_of, send))
            p.start()
            jobs[recv] = (p, key)
            send.close()
        pending = set(jobs)
        try:
            while pending and time.monotonic() < deadline:
                for conn in wait(pending, timeout=max(0., deadline-time.monotonic())):
                    p, key = jobs[conn]
                    try:
                        status[key], body = conn.recv()
                        if status[key] == "ok":
                            if key == "calendar":
                                body, detail = body
                                status["calendar_sources"] = detail
                                if any(d["status"] == "unavailable" for d in detail.values()):
                                    status["calendar"] = "partial"
                            data[key] = body
                    except EOFError:
                        status[key] = "error"
                    pending.remove(conn)
        finally:
            for conn, (p, _) in jobs.items():
                conn.close()
                p.join(.3)
                if p.is_alive():
                    p.terminate()
                    p.join(1.)
                if p.is_alive():
                    p.kill()
                    p.join(1.)
    if "calendar" not in data:
        data["calendar"] = calendar_events(as_of, DAYS, offline=True)
    return data, status


def regimes(snapshot, live, as_of):
    from markets import last_vix_close
    reference = unfold(snapshot)
    actual = tape(live.get("policy", []), end=sec(as_of))
    state = States(reference)
    states_live = States(actual)
    v = sorted((t, float(x)) for t, x in live.get("vix", []) if t < as_of)
    expected = last_vix_close(as_of - timedelta(microseconds=1))
    if len(v) >= 252 and v[-1][0] >= when(snapshot["vix_as_of"]):
        require(len({d for d, _ in v}) == len(v) and all(np.isfinite(x) and x > 0 for _, x in v),
                "Bad VIX history")
        last, level = v[-1]
        mid = median(x for t, x in v[-252:])
        source = "daily"
    else:
        last, level = when(snapshot["vix_as_of"]), snapshot["vix"]
        mid = snapshot["vix_median_252"]
        source = "study_snapshot"
    require(last < as_of and last <= expected, "Future VIX close")
    age = (expected.date()-last.date()).days
    risk = ("vix_high" if level > mid else "vix_low") if as_of-last <= timedelta(days=7) else None
    risk_state = dict(vix=round(level, 4), vix_as_of=iso(last), vix_median_252=round(mid, 4), vix_regime=risk,
                      vix_source=source, vix_stale_days=age, vix_expected_as_of=iso(expected))
    combined = {}
    for cc in COUNTRY:
        old = state.snapshot(cc, sec(as_of))
        new = states_live.snapshot(cc, sec(as_of))
        use_new = bool(new["policy"] and (new["policy_as_of"] or "") >= (old["policy_as_of"] or ""))
        info = new if use_new else old
        cycle = info["policy"] or None
        info.update(risk_state)
        info.update(policy=cycle, policy_source="daily" if use_new else "study_snapshot",
                    policy_stale_days=(as_of.date() - when(info["policy_as_of"]).date()).days-1
                        if info["policy_as_of"] else None,
                    joint=(cycle+"_"+risk) if cycle and risk else None)
        combined[cc] = info
    return combined


def attach_public_calendar(rows, as_of):
    """Append dated, public poll counts without relabelling them as Git-timed quotes."""
    index = {(r["event"], r["release_date"]): r for r in rows}
    for r in rows:
        r["clock_capture_utc"] = None
        r["clock_alternatives"] = []
        r["reported_market_pricing"] = []
        r["issuer_confirmation"] = []
        r["reported_polls"] = []
    for pin in read(CODE / "pricing_evidence.csv"):
        row = index.get((pin["event"], pin["release_date"]))
        if row is not None and when(pin["reviewed_utc"]) <= as_of:
            require(when(pin["published_utc"]) <= when(pin["reviewed_utc"]), "Market evidence clock")
            row["reported_market_pricing"].append(dict(
                target=pin["target"], change_bp=int(pin["change_bp"]),
                market_priced_share=float(pin["market_priced_share"]), provider=pin["provider"],
                published_utc=pin["published_utc"], reviewed_utc=pin["reviewed_utc"],
                basis=pin["basis"], source=pin["url"]))
    for pin in read(CODE / "forward_clocks.csv"):
        row = index.get((pin["event"], pin["release_date"]))
        if row is None or when(pin["capture_utc"]) > as_of:
            continue
        if not pin["basis"].startswith("issuer_"):
            row["clock_alternatives"].append({k: pin[k] or None for k in (
                "provider","basis","source_url","capture_utc","proposed_release_utc","proposed_conference_utc")})
        if pin["basis"].startswith("issuer_"):
            row["issuer_confirmation"].append({k: pin[k] or None for k in (
                "provider","basis","source_url","capture_utc","proposed_release_utc","proposed_conference_utc")})
            if (pin["basis"] == "issuer_standard" and pin["proposed_release_utc"] and row["release_utc"] is None
                    and row["event"] == "PH_BSP"):
                row["release_utc"] = pin["proposed_release_utc"]
                row["indicative_utc"] = []
            if pin["proposed_release_utc"] and pin["proposed_release_utc"] == row["release_utc"]:
                row.update(clock_basis=pin["basis"], clock_source=pin["source_url"],
                           clock_commit_utc=None, clock_sha256=None, clock_capture_utc=pin["capture_utc"],
                           status="scheduled" if pin["basis"] == "issuer_exact" else "standard_time")
                if pin["proposed_conference_utc"]:
                    row.update(press_conference_utc=pin["proposed_conference_utc"],
                               conference_source=pin["source_url"])
    for pin in read(CODE / "forward_polls.csv"):
        row = index.get((pin["event"], pin["release_date"]))
        if row is None or when(pin["capture_utc"]) > as_of:
            continue
        if pin["published_utc"]:
            require(when(pin["published_utc"]) <= when(pin["capture_utc"]), "Publication after capture")
        if "superseded_snapshot" in pin["caveat"]:
            continue
        earliest = when(row["release_utc"] or row["release_date"]+"T00:00:00Z")
        if when(pin["capture_utc"]) >= earliest:
            continue
        poll = {k: v or None for k,v in pin.items() if k not in ("event","release_date","unit","caveat")}
        poll.update(rate_pct=float(pin["rate_pct"]), indicative_change_bp=int(pin["indicative_change_bp"]),
                    agree=int(pin["agree"]) if pin["agree"] else None,
                    sample=int(pin["sample"]) if pin["sample"] else None, flags=pin["caveat"].split("|"))
        row["reported_polls"].append(poll)
    for row in rows:
        candidates = sorted(row["reported_polls"], key=lambda p: (-(p["sample"] or 0), p["provider"]))
        if not candidates:
            continue
        best = candidates[0]
        # Prioritize a named panel over an unattributed reported majority.
        if row["consensus"] is None or (row["consensus_timing"] == "secondary_majority" and
                                        best["sample"] and row["consensus"] == best["rate_pct"]):
            row.update(consensus=best["rate_pct"], consensus_provider=best["provider"],
                       capture_utc=best["capture_utc"], capture_basis=best["channel"],
                       consensus_timing="reported_poll" if best["sample"] else "long_lead_calendar",
                       consensus_source=best["source_url"], consensus_sha256=None,
                       consensus_commit_utc=None, consensus_locator=None, consensus_event_utc=None,
                       consensus_repo_created_utc=None, consensus_period=None)
    end = as_of+timedelta(days=DAYS)
    return sorted([r for r in rows if not r["release_utc"] or as_of<=when(r["release_utc"])<end],
                  key=lambda r:(r["release_utc"] or next(iter(r["indicative_utc"]),r["release_date"]), r["event"]))


def numeric(row, key):
    return float(row[key]) if row is not None and row.get(key) not in ("", None) else None


def summary(cell):
    if cell is None:
        return None
    return dict(regime=cell["regime"], n=int(cell["n"]), nonzero=int(cell["n_nonzero"]),
                slope_1sd=numeric(cell, "slope_1sd"), t_hac=numeric(cell, "t_hac"),
                r2=numeric(cell, "r2"), max_x_weight=numeric(cell, "max_x_weight"),
                n_raw=int(cell["n_raw"]), n_raw_nonzero=int(cell["n_raw_nonzero"]),
                slope_step=numeric(cell,"slope_step"), t_step_hac=numeric(cell,"t_step_hac"),
                n_at_consensus=int(cell["n_at_consensus"]),
                mean_abs_at_consensus=numeric(cell,"mean_abs_at_consensus"))


def usable(cell):
    return (cell is not None and int(cell["n"]) >= 12 and int(cell["n_nonzero"]) >= 5
            and numeric(cell, "slope_1sd") is not None)


def sensitivity(panel, regime, sd, vol_is_stale=False):
    sequence = [regime["joint"], regime["policy"], regime["vix_regime"], "all"]
    if vol_is_stale:
        sequence[0] = sequence[2] = None
    joint, policy, vol, pooled = [panel.get(n) for n in sequence]
    active = next((r for r in (joint, policy, vol, pooled) if usable(r)), None)
    strict = panel.get("pre_only/" + sequence[0]) if sequence[0] else None
    reason = ("missing_sd" if sd is None else "zero_sd" if sd == 0 else
              "insufficient_support" if active is None else None)
    if reason is not None:
        active = None
    return dict(expected_move_1sd=numeric(joint, "slope_1sd") if sd else None,
                working_move_1sd=numeric(active, "slope_1sd"),
                working_regime=active["regime"] if active is not None else None,
                working_n=int(active["n"]) if active is not None else None,
                working_nonzero=int(active["n_nonzero"]) if active is not None else None,
                working_max_x_weight=numeric(active, "max_x_weight"), working_t_hac=numeric(active, "t_hac"),
                working_r2=numeric(active, "r2"), working_hit_rate=numeric(active, "hit_rate"),
                working_residual_sd=numeric(active, "residual_sd"), unavailable_reason=reason,
                joint=summary(joint), policy=summary(policy), vix=summary(vol), pooled=summary(pooled),
                strict_joint=summary(strict), strict_pooled=summary(panel["pre_only/all"]),
                last_3y=summary(panel["last_3y"]), prior_3y=summary(panel["prior_3y"]),
                pooled_n_raw=int(pooled["n_raw"]), pooled_nonzero_raw=int(pooled["n_raw_nonzero"]),
                pooled_move_per_step=numeric(pooled, "slope_step"),
                pooled_event_n=int(pooled["event_n"]), pooled_mean_abs_event=numeric(pooled, "mean_abs_event"),
                n_at_consensus=int(pooled["n_at_consensus"]),
                mean_abs_at_consensus=numeric(pooled, "mean_abs_at_consensus"))


def full_history(path, targets, as_of):
    history = defaultdict(list)
    last = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            e = row["event"]
            if e not in targets:
                continue
            d = when(row["release_utc"])
            if not d < as_of or d > when(CUTOFF):
                continue
            last[e] = max(last.get(e, d), d)
            if row["surprise"] == "":
                continue
            shock = float(row["surprise"])
            history[e, "primary"].append((d, shock))
            if row["timing"] == "pre_release":
                history[e, "pre_only"].append((d, shock))
    for a in history.values():
        a.sort()
    return history, last


def size(history, as_of):
    n, sd = scale_asof(as_of, history)
    return dict(sd_3y=sd, n=n, nonzero=sum(x != 0 for _, x in history[-n:]) if n else 0,
                last_pair_utc=iso(history[-1][0]) if history else None)


def table_index(path, targets):
    d0 = defaultdict(dict)
    alerts = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            e, asset = r["event"], r["asset"]
            if e not in targets:
                continue
            if r["window"] == "D0":
                require(r["label"] == "DESCRIPTIVE" and r["regime"] not in d0[e,asset], "D0 key")
                d0[e, asset][r["regime"]] = r
            if r["label"] == "TRADABLE DRIFT":
                require(r["window"] == "DRIFT_1_5", "Drift horizon")
                alerts[e].append(dict(asset=asset, regime=r["regime"], panel=r["panel"], stratum=r["stratum"],
                    label=r["label"], window="DRIFT_1_5",
                    direction=r["direction"], unit=r["move_unit"], is_n=int(r["is_n"]), oos_n=int(r["oos_n"]),
                    is_mean=numeric(r,"is_aligned_mean"), oos_mean=numeric(r,"oos_aligned_mean"),
                    oos_q=numeric(r,"oos_q"), oos_placebo_p=numeric(r,"oos_placebo_p")))
    for e in targets:
        for a in assets(e):
            require(len(d0[e,a]) == 32, f"Missing benchmark rows for {e}, {a}")
    return d0, alerts


def publish(root, as_of, offline=False, loaded=None):
    """No return calculation. Read only locked coefficients and pre-existing event shocks."""
    require(as_of >= when(CUTOFF), "As-of predates locked research inputs")
    snapshot = json.loads((root / "regime_snapshot.json").read_bytes())
    live, status = feeds(as_of, offline) if loaded is None else loaded
    dated = attach_public_calendar(live["calendar"], as_of)
    regime = regimes(snapshot, live, as_of)
    targets = {r["event"] for r in dated}
    require(targets <= set(EVENTS), "Unregistered forward series")
    metadata = {r["asset"]: r for r in read(root / "series.csv")}
    history, last = full_history(root / "events.csv", targets, as_of)
    d0, alerts = table_index(root / "reaction_table.csv", targets)
    combined = []
    horizon = as_of + timedelta(days=DAYS)
    for r in dated:
        e, cc = r["event"], r["event"][:2]
        t = when(r["release_utc"]) if r["release_utc"] else None
        day = date.fromisoformat(r["release_date"])
        require(as_of <= t < horizon if t else as_of.date() <= day <= horizon.date(), "Horizon")
        if r["consensus"] is not None:
            capture = when(r["capture_utc"])
            require(capture <= as_of and (t is None or capture < t), "Consensus cutoff")
        s = size(history[e,"primary"], as_of)
        strict = size(history[e,"pre_only"], as_of)
        unit, step = scale(e)
        here = regime[cc]
        stale = here["vix_stale_days"] > 0
        keys = {"all", here["policy"]}
        if not stale:
            keys.update([here["joint"], here["vix_regime"]])
        # The trailing and era indicators are fixed study intervals. Only the
        # continuing state buckets and pooled samples describe the new event.
        signals = [dict(x, matches_state=x["stratum"] in keys,
                        strict_quote_available=r["consensus_timing"] == "pre_release")
                   for x in alerts[e]]
        mapped = {}
        for asset in assets(e):
            m = metadata[asset]
            mapped[asset] = dict(unit=move_unit(asset), tenor=m["tenor"] or None,
                history_last_utc=m["last_utc"] or None,
                **sensitivity(d0[e, asset], here, s["sd_3y"], stale))
        coincident = [q["event"] for q in dated if t and q is not r and q["release_utc"] == r["release_utc"]]
        combined.append(dict(**r, event_name=EVENTS[e], country=cc, as_of=iso(as_of),
            study_cutoff_utc=CUTOFF, scale_start_utc=iso(minus_years(as_of)),
            quote_age_hours=round((as_of-when(r["capture_utc"])).total_seconds()/3600,2) if r["capture_utc"] else None,
            date_only=(r["release_utc"] is None),
            simultaneous=coincident, consensus_unit="percent" if unit in ("bp","pp") else unit,
            surprise_unit=unit, step=step, surprise_1sd=s["sd_3y"], scale_n=s["n"],
            scale_nonzero=s["nonzero"], scale_last_pair_utc=s["last_pair_utc"],
            last_release_utc=iso(last[e]) if e in last else None, strict_scale=strict,
            current_regime=here, eligible_joint=here["joint"] if not stale else None,
            assets=mapped, tradable_drift=signals))
    return dict(schema_version=1, as_of=iso(as_of), through_utc_exclusive=iso(horizon),
                study_cutoff_utc=CUTOFF, scale_start_utc=iso(minus_years(as_of)),
                scale_input_cutoff_utc=CUTOFF, scale_as_of=iso(as_of), window="D0", shock_sd=1,
                fx_quote="USD_per_local_unit", label="DESCRIPTIVE", calendar_days=DAYS,
                calendar_seed_last_date=max(r["release_date"] for r in read(CODE / "calendar_schedule.csv")),
                feed_status=status, event_count=len(combined), events=combined)
