"""History health transitions, computed while both accepted indexes are in memory.

Publish only dates, counts and fixed codes. The Jobs receipt alone cannot
distinguish a recovery plus a new outage from two unchanged counts.
"""
import json
import os
import re
from collections import defaultdict
from datetime import UTC, date, datetime
from pathlib import Path

from .diagnostics import PUBLISHERS

SOURCES = set(PUBLISHERS.values()) | {"other"}


def _stamp(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Missing timezone")
    return stamp.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _session(stamp):
    # Use the writer's completed NY close, including holidays and DST.
    from .engine import schedule
    return schedule("FX", True, datetime.fromisoformat(stamp))[0]


def _due(row):
    # A scheduled pause may hold the effective close through several raw
    # sessions. The index records the publisher's clock at each edition.
    if "release" in row:
        return date.fromisoformat(row["release"]["due"])
    from scripts.freshness import prior_close
    day = date.fromisoformat(row["expected"])
    if type(row["normal_lag"]) is not int or not 0 <= row["normal_lag"] <= 400:
        raise ValueError("Invalid publication allowance")
    for _ in range(row["normal_lag"]):
        day = prior_close(day, row["calendar"], "daily")
    return day


def _snapshot(index):
    rows = index["series"]
    if (sum("failure_code" in r for r in rows) != index["failed_count"]
            or sum(r["stale"] > 0 for r in rows) != index["stale_count"]):
        raise ValueError("Incomplete receipt")
    # Same cardinality alone does not establish the same universe.
    identity, due, affected = {}, defaultdict(dict), defaultdict(set)
    for r in rows:
        key = r["id"]
        if key in identity or type(r["stale"]) is not int or r["stale"] < 0:
            raise ValueError("Invalid series")
        identity[key] = tuple(r[k] for k in ("source", "symbol", "unit", "calendar", "cadence"))
        source = PUBLISHERS.get(r["source"], "other")
        due[source][key] = _due(r)
        if "failure_code" in r or (r["cadence"] != "print" and r["stale"]):
            affected[source].add(key)
    return identity, due, affected


def compare(previous, index):
    ids, due, after = _snapshot(index)
    current = dict(asof=index["asof"], at=_stamp(index["generated"]), n=len(ids),
                   affected=sum(map(len, after.values())))
    if not previous["series"]:
        return dict(current, state="baseline")
    old_ids, old_due, before = _snapshot(previous)
    if ids != old_ids:
        return dict(current, state="universe")
    if previous["asof"] != current["asof"]:
        return dict(current, state="window")
    # Per-source [prior, current, intersection]. A changed deadline for one
    # publisher must not invalidate transitions for unrelated publishers.
    sources = {}
    for source in sorted(due):
        a, b = before[source], after[source]
        overlap = len(a & b) if due[source] == old_due[source] else None
        if a or b or overlap is None:
            sources[source] = [len(a), len(b), overlap]
    return dict(current, state="matched", prior=_stamp(previous["generated"]),
                before=sum(map(len, before.values())), sources=sources)


def valid(doc, now):
    """Strict public boundary, also applied when retaining previous windows."""
    try:
        keys = {"asof", "at", "n", "affected", "state"}
        n, at, day = doc["n"], doc["at"], doc["asof"]

        def count(x):
            return type(x) is int and 0 <= x <= n

        if not (count(n) and 0 < n < 10**6 and count(doc["affected"])
                and _stamp(at) == at and datetime.fromisoformat(at) <= now and _session(at) == day):
            return False
        if doc["state"] != "matched":
            return set(doc) == keys and doc["state"] in ("universe", "window", "baseline")
        prior, sources = doc["prior"], doc["sources"]
        if not (set(doc) == keys | {"prior", "before", "sources"} and count(doc["before"])
                and _stamp(prior) == prior and prior < at and _session(prior) == day
                and type(sources) is dict and sources.keys() <= SOURCES):
            return False
        old = new = union = 0
        for row in sources.values():
            a, b, both = row
            if not (type(row) is list and count(a) and count(b)
                    and (both is None or (count(both) and both <= min(a, b)))):
                return False
            old += a
            new += b
            union += max(a, b) if both is None else a + b - both
        return union <= n and old == doc["before"] and new == doc["affected"]
    except (ValueError, TypeError, KeyError, OverflowError, IndexError):
        return False


def _path(index):
    run = os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
    if not re.fullmatch(r"[1-9]\d*-[1-9]\d*", run) or run != index["run"]:
        raise ValueError("Different History run")
    return Path(os.environ["RUNNER_TEMP"]) / f"history-coverage-{run}.json"


def stage(previous, index):
    """After index acceptance, hand counts to the read-only Seasonality step."""
    try:
        path = _path(index)
        doc = compare(previous, index)
        if valid(doc, datetime.now(UTC)):
            path.write_text(json.dumps(doc), encoding="ascii")
    except Exception:  # Optional diagnostics must never change the Actions receipt.
        return


def attach(meta, index):
    try:
        doc = json.loads(_path(index).read_text(encoding="ascii"))
        if (valid(doc, datetime.fromisoformat(meta["generated"]))
                and doc["at"] == _stamp(index["generated"]) and doc["asof"] == meta["asof"]
                and doc["n"] == meta["coverage"]["index"] and meta["history_run"] == index["run"]):
            meta["history_coverage"] = doc
    except Exception:  # No sidecar for older, demo or mismatched editions.
        return


def accept(tab, run, job, step, meta, now):
    """Join the two public receipts only for the exact same successful attempt."""
    try:
        if (job["run_id"], job["run_attempt"]) != (run["id"], run["run_attempt"]):
            return
        start = _stamp(run["run_started_at"])
        end = _stamp(step["completed_at"])
        if not start <= end <= _stamp(run["updated_at"]) <= _stamp(now.isoformat()) or _session(end) < tab["as_of"]:
            return
        tab["accepted_utc"] = end
        doc = meta["history_coverage"]
        if not (meta["history_run"] == f"{run['id']}-{run['run_attempt']}" and valid(doc, now)
                and start <= doc["at"] <= end <= _stamp(meta["generated"]) <= _stamp(run["updated_at"])
                and meta["asof"] == tab["as_of"] == doc["asof"]
                and meta["coverage"]["index"] == tab["rows"] == doc["n"]
                and tab["affected"] == doc["affected"]):
            return
        if doc["state"] == "matched":
            current = {s: v[1] for s, v in doc["sources"].items() if v[1]}
            top = sorted(current, key=lambda s: (-current[s], s))[:3]
            if {s: current[s] for s in top} != tab["top_sources"]:
                return
        tab["coverage"] = doc
    except (TypeError, ValueError, KeyError, OverflowError):
        return


def remember(tab, previous, now):
    """Retain three comparable pairs. Repeated watchdog checks are not releases."""
    try:
        checked = datetime.fromisoformat(previous["checked_utc"])
        if checked > now:
            return
        old, = [r for r in previous["tabs"] if r.get("branch") == "history"]
        candidates = [old.get("coverage"), *old.get("previous_windows", [])[:3]]
        latest = tab.get("coverage", {}).get("at")
        pairs = {r["at"]: r for r in candidates if valid(r, checked) and r["state"] == "matched"
                 and (not latest or r["at"] < latest)}
        if pairs:
            tab["previous_windows"] = [pairs[t] for t in sorted(pairs, reverse=True)[:3]]
        # An API outage must not turn the previous date into a current receipt.
        if not tab.get("as_of"):
            last = old if old.get("as_of") else old.get("last_accepted", {})
            day, at = last.get("as_of"), last.get("accepted_utc")
            if (at and _stamp(at) == at and datetime.fromisoformat(at) <= checked
                    and date.fromisoformat(day).isoformat() == day <= _session(at)):
                tab["last_accepted"] = dict(as_of=day, accepted_utc=at)
    except (TypeError, AttributeError, ValueError, KeyError, OverflowError):
        return
