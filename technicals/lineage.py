"""Sovereign A51 input lineage. Only window summaries leave the private vault.

Keep one prior panel in the same sealed cache as the inputs. To isolate a
revision, hold the earlier edition's endpoint and studies fixed, replace
only the changed observations in the named window and repeat the states.
"""
from collections import defaultdict
import gzip
import hashlib
import json
import re
import zlib

import pandas as pd

from hybrid.audit_output import require
from hybrid.official_yields import BOE_FITTED, BOE_PAR, TREASURY_PROVIDER
from . import chart_archive as charts
from . import indicator_retention as retained
from .feeds import ECB_CURVE, SLOPES
from .indicators import CATALOG, latest
from .publish import encoded
from .sovereign_tail import BUNDESBANK, NATIVE
from .yield_feed import BONDS

SOVEREIGN = set(BONDS) | set(ECB_CURVE) | SLOPES
SOURCES = {NATIVE: "Investing benchmark", TREASURY_PROVIDER: "US Treasury par curve",
           BOE_PAR: "BoE published par", BOE_FITTED: "BoE fitted par",
           "Japan MOF 15:00 JST constant-maturity JGB curve": "Japan MOF JGB",
           "RBA F2 interpolated Australian government closing yield": "RBA F2",
           BUNDESBANK: "Bundesbank midday fixing"}
ECB, UNKNOWN = "ECB AAA zero coupon", "Source unverified"
TITLES = set(SOURCES.values()) | {ECB, UNKNOWN}
STUDIES = {s["id"] for s in CATALOG}
WINDOWS = {"ALL": None, **charts.HORIZONS}


def identifier(value):
    return hashlib.sha256(encoded(value)).hexdigest()[:20]


def snapshot(stamp):
    return retained.snapshot(stamp[:10], stamp if len(stamp) > 10 else None)


def _inputs(root, asset, rows):
    """Keep provider text inside the vault. Label each weekly close by the
    closing session, and include all contributing daily sources for candles.
    """
    source = root / "states" / f"{asset}.csv"
    names = {}
    if asset in BONDS and source.exists():
        df = pd.read_csv(source, index_col="date")
        if "source" in df:
            names = df["source"].map(SOURCES).fillna(UNKNOWN).to_dict()
    default = (ECB if asset in ECB_CURVE else SOURCES[TREASURY_PROVIDER] if asset in SLOPES
               else UNKNOWN if source.exists() else SOURCES[NATIVE])
    return _dated(rows, lambda r: names.get(r[0], default))


def _dated(rows, provider):
    daily, weekly = {}, {}
    grouped = defaultdict(list)
    for row in rows["D"]:
        stamp, *values = row
        name = provider(row)
        daily[stamp] = [*values, [name], stamp]
        grouped[pd.Timestamp(stamp).to_period("W-FRI")].append((stamp, name))
    for stamp, *values in rows["W"]:
        sessions = grouped[pd.Timestamp(stamp).to_period("W-FRI")]
        used = sessions[-1:] if None in values else sessions
        weekly[stamp] = [*values, sorted({name for _,name in used}), sessions[-1][0]]
    return {"D": daily, "W": weekly}


def _coverage(asset, frame, panel, start):
    window = {day: row for day, row in panel.items() if day >= start}
    if not window:
        return None
    full = sum(None not in row[:4] for row in window.values())
    return dict(first=min(window), last=max(window), session=window[max(window)][5],
                full=full, close_only=len(window)-full,
                sources=sorted({name for row in window.values() for name in row[4]}),
                vintage=identifier([asset, frame, window]))


def _states(asset, frame, panel):
    bars = pd.DataFrame.from_dict({day:row[:4] for day,row in panel.items()}, orient="index",
                                  columns=["open", "high", "low", "close"], dtype=float).sort_index()
    bars.index = pd.to_datetime(bars.index)
    bars.attrs.update(asset=asset, asset_class="Rates")
    return {key:cell["state"] for key,cell in latest(bars, frame).items()}


def _impact(asset, frame, old, current, states, edits):
    """Counterfactual at the previous observed bar. Do not append new bars."""
    replay = dict(old)
    for day in edits:
        if day in current:
            replay[day] = current[day]
        else:
            replay.pop(day)
    if max(old) not in replay:
        return None
    next_states = _states(asset, frame, replay)
    comparable = {k for k in states if states[k] is not None and next_states[k] is not None}
    return dict(matched=len(comparable), changed=sorted(k for k in comparable if next_states[k] != states[k]),
                availability=sorted(k for k in states if (states[k] is None) != (next_states[k] is None)))


def _windows(asset, frame, panel, previous, same_kernel):
    old = previous["inputs"].get(frame, {}) if previous else {}
    # An incomplete week can retreat while the daily tape advances. Never
    # borrow its lost endpoint or discard the other frame's revision check.
    if old and max(old) > max(panel):
        old = {}
    cutoff = max(old) if old else None
    # Revisions include corrected values, source/coverage switches, removals
    # and historical additions. Pure appends do not qualify.
    changed = sorted(d for d in old.keys() | panel.keys() if cutoff and d <= cutoff and old.get(d) != panel.get(d))
    if changed and same_kernel:
        # The previous state must also reproduce under today's installation.
        same_kernel = _states(asset, frame, old) == previous["states"][frame]
    effects, windows = {}, {}
    for name, months in WINDOWS.items():
        start = str((pd.Timestamp(max(panel)) - pd.DateOffset(months=months)).date()) if months else ""
        if start and min(panel) > start:  # same available horizons as the asset chart
            continue
        edits = tuple(d for d in changed if d >= start)
        if edits and same_kernel and edits not in effects:
            effects[edits] = _impact(asset, frame, old, panel, previous["states"][frame], edits)
        windows[name] = dict(now=_coverage(asset, frame, panel, start),
                             prior=_coverage(asset, frame, old, start),
                             first_change=edits[0] if edits else None, effect=effects.get(edits))
    return windows


def _read(path, asset):
    try:
        if path.is_symlink():
            return None
        with gzip.open(path, "rb") as f:
            checksum, record = json.loads(f.read(12_000_000))
        if checksum != identifier(record) or record["asset"] != asset:
            return None
        snapshot(record["stamp"])
        return record
    except (KeyError, ValueError, TypeError, OSError, EOFError, zlib.error, RecursionError):
        return None


def _held(root, asset, meta, card):
    # Old retained cards predate the lineage cache. Restore only the chart
    # sealed with this exact card, never whatever happens to be on disk.
    key = [retained.spec_hash(asset), asset, meta["barType"], meta["daily"],
           meta["weekly"], meta["weeklySession"], card]
    proof = charts.digest(charts.json_bytes(key))
    rows = charts.restore_native(root / "chart-rate-history" / f"{asset}.json.gz", proof)
    if not rows["D"] or rows["D"][-1][0] != meta["daily"] or (
            rows["W"][-1][0] if rows["W"] else None) != meta["weekly"]:
        return {}
    return _dated(rows, lambda r: SOURCES[NATIVE] if None not in r else UNKNOWN)


def describe(root, meta, frames, card, build, pending):
    asset = meta["id"]
    held = bool(meta.get("retained"))
    stamp = build
    path = root / "indicator-lineage" / f"{asset}.json.gz"
    if path.parent.is_symlink():
        raise ValueError("Invalid private lineage directory")
    previous = _read(path, asset)
    kernel = retained.spec_hash(asset)[:20]
    if held:
        original = retained.read_record(root / "indicator-history" / f"{asset}.json", asset)
        stamp = original["snapshot_utc"] or original["as_of"]
        if (previous and previous["stamp"] == stamp and previous["proof"] == identifier(card)
                and previous["kernel"] == kernel):
            return previous["report"]
        inputs = _held(root, asset, meta, card)
        previous = None
    else:
        inputs = _inputs(root, asset, {k:charts.native_rows(v) for k,v in frames.items()})
    save = not held
    if previous:
        if previous["stamp"] == stamp and previous["inputs"] == inputs and previous["kernel"] == kernel:
            return previous["report"]
        if not retained.earlier(snapshot(previous["stamp"]), snapshot(stamp)):
            previous, save = None, False
        elif max(previous["inputs"]["D"]) > max(inputs["D"]):
            save = False  # retain the latest verified daily card during a rollback
    same = previous is not None and previous["kernel"] == kernel
    windows = {tf:_windows(asset, tf, rows, previous, same) for tf,rows in inputs.items() if rows}
    report = dict(stamp=stamp, kernel=kernel, previous=previous["stamp"] if previous else None,
                  previous_kernel=previous["kernel"] if previous else None, windows=windows)
    if save:
        states = {tf:{sid:row[tf][1] for sid,row in card.items()} for tf in inputs}
        record = dict(asset=asset, stamp=stamp, kernel=kernel, proof=identifier(card),
                      inputs=inputs, states=states, report=report)
        pending[path] = gzip.compress(encoded([identifier(record), record]), compresslevel=3, mtime=0)
    return report


def remember(pending):
    """Only called after all public file guards pass. Never write private inputs inside Git."""
    for path, payload in pending.items():
        charts.private_dir(path.parent)
        charts.atomic_bytes(path, payload)


def digest_fields(meta, report):
    """A bounded delta for section 4 without another set of shard requests."""
    day = report["windows"].get("D", {}).get("ALL")
    if not day or not day["first_change"] or meta.get("retained") or meta["status"] != "fresh":
        return {}
    effect = day["effect"]
    item = dict(first=day["first_change"], prior=day["prior"]["session"])
    if effect:
        item.update(matched=effect["matched"], changed=len(effect["changed"]), availability=len(effect["availability"]))
    return {"input_change":item}


def _token(text):
    return isinstance(text, str) and re.fullmatch("[0-9a-f]{20}", text)


def _check_counts(row, end, frame):
    require(type(row) is dict and set(row) == {"first","last","session","full","close_only","sources","vintage"}
            and _token(row["vintage"]), "invalid lineage coverage")
    first, last = retained.day(row["first"]), retained.day(row["last"])
    require(type(row["sources"]) is list and row["sources"] and all(s in TITLES for s in row["sources"])
            and row["sources"] == sorted(set(row["sources"])), "invalid lineage source")
    step = 1 if frame == "D" else 7
    session = retained.day(row["session"])
    require(first <= last and session <= end and 0 <= (last-session).days < step
            and (step == 1 or first.weekday() == last.weekday() == 4)
            and all(type(row[k]) is int and row[k] >= 0 for k in ("full","close_only"))
            and 0 < row["full"] + row["close_only"] <= 1 + (last-first).days//step, "lineage dates/counts")


def audit(report, meta, build):
    """A checksum binds the report to this build. Independently enforce a
    closed output schema, including all text, dates and nested arrays.
    """
    require(type(report) is dict and set(report) == {"stamp","previous","kernel","previous_kernel","windows"}
            and identifier(report) == meta["lineage_id"] and _token(report["kernel"]), "lineage identity")
    current = snapshot(report["stamp"])
    prior = report["previous"]
    require(retained.earlier(current, snapshot(build)) if meta.get("retained") else report["stamp"] == build,
            "lineage vintage and build")
    require((prior is None and report["previous_kernel"] is None)
            or (prior and retained.earlier(snapshot(prior), current) and _token(report["previous_kernel"])),
            "lineage previous edition")
    ends = {"D": meta["daily"], "W": meta["weekly"]}
    windows = report["windows"]
    require(type(windows) is dict and (set(windows) == {tf for tf,d in ends.items() if d}
            or (meta.get("retained") and not windows)), "lineage frames")
    for tf, views in windows.items():
        require(type(views) is dict and "ALL" in views and set(views) <= WINDOWS.keys(), "lineage horizons")
        for name, w in views.items():
            require(type(w) is dict and set(w) == {"now","prior","first_change","effect"}, "lineage window")
            _check_counts(w["now"], current[0], tf)
            session = ends[tf] if tf == "D" else meta["weeklySession"]
            require(w["now"]["last"] == ends[tf] and w["now"]["session"] == session, "lineage endpoint mismatch")
            if months := WINDOWS[name]:
                start = (pd.Timestamp(ends[tf]) - pd.DateOffset(months=months)).date().isoformat()
                require(views["ALL"]["now"]["first"] <= start <= w["now"]["first"], "lineage horizon mismatch")
            old = w["prior"]
            if old is not None:
                require(prior and old["last"] <= ends[tf] and (not months or old["first"] >= start),
                        "lineage prior endpoint")
                _check_counts(old, snapshot(prior)[0], tf)
            changed = w["first_change"]
            if changed is not None:
                require(old and min(w["now"]["first"], old["first"]) <= str(retained.day(changed)) <= old["last"],
                        "lineage change outside overlap")
            effect = w["effect"]
            if effect is not None:
                require(changed and report["kernel"] == report["previous_kernel"] and type(effect) is dict and
                        set(effect) == {"matched","changed","availability"}, "lineage state check")
                for k in ("changed","availability"):
                    ids = effect[k]
                    require(type(ids) is list and ids == sorted(set(ids)) and set(ids) <= STUDIES, "lineage study IDs")
                require(type(effect["matched"]) is int and not set(effect["changed"]) & set(effect["availability"])
                        and len(effect["changed"]) <= effect["matched"] <= len(STUDIES)-len(effect["availability"]),
                        "lineage state count")
    summary = {"input_change":meta["input_change"]} if "input_change" in meta else {}
    require(encoded(summary) == encoded(digest_fields(meta, report)), "lineage digest differs from the card")
