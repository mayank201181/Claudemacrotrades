"""Offline research driver after one public load. Run with python -m asiaflows.scan_replay.

Nothing here runs in the four daily builds. The optional output is aggregate
Markdown only. No daily flow, price or individual forecast series is saved.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import hashlib
from itertools import product
import json
from pathlib import Path
import re
import time

import numpy as np

from . import build, history as h, scan

SEED = 20261227
PILOT = ("kr_foreign_kospi", "jp_nonres_bonds")
REVISION = "948cf7002893fae78eb02cc4581be2a71729d8e7"
GRID = tuple(scan.Rule(*args) for args in product((65, 70, 75), (20, 30, 50), (1, 2, 3)))
EPOCH = h.ordinal("1900-01-01")


def inputs(revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Expected a full public edition commit")
    url = build.PREV_URL.replace("/asiaflows-data/", "/" + revision + "/")
    state = build._parse_previous(h.fetch(url))
    edition = json.loads(h.fetch(url.replace("_state.json", ".json")))
    if state["built_at"] != edition["built_at"]:
        raise ValueError("Mismatched editions")
    now = datetime.fromisoformat(edition["built_at"])
    return edition, state, h.load_markets(now)


def prepare(edition, state, markets, pilot):
    panels = {p["id"]: p for p in edition["series"]}
    studies = {}
    for spec in build.SERIES:
        key = spec["id"]
        if pilot and key not in PILOT:
            continue
        ref, ccy = h.REFERENCE[key], spec["ccy"]
        ix, fx = markets.indices.get(ref), markets.currencies.get(ccy)
        for name, tape in ((ref, ix), (ccy, fx)):
            if tape is None:
                print(f"Missing market for {key}: {name}")
        try:
            flow = h.live_flows(spec, panels[key], state, markets.conversions)
        except (KeyError, ValueError) as exc:
            print(f"Missing flows for {key} ({type(exc).__name__})")
            continue
        studies[key] = [h.Study(flow, w, spec["freq"] == "weekly", ix, fx, h.COST[ref])
                        for w in h.WINDOWS[spec["freq"]]]
    if not studies:
        raise ValueError("No usable flows")
    return studies


def fingerprint(studies):
    digest = hashlib.sha256()
    for key, windows in sorted(studies.items()):
        digest.update(key.encode())
        for s in sorted(windows, key=lambda s: s.length):
            for a in (s.flow.days, s.gate, s.amount, s.size, s.pair):
                digest.update(a.tobytes())
            for asset, moves in sorted(s.moves.items()):
                digest.update(asset.encode())
                for m in moves[1:]:
                    for a in (m.start, m.end, m.available, m.value):
                        digest.update(a.tobytes())
    return digest.hexdigest()


def rotation(trial, cut):
    """One calendar permutation per trial, shared even by different calendars."""
    rng = np.random.default_rng(SEED + trial)
    turns = rng.integers(1, 4, size=(cut - EPOCH) // 364 + 2)

    def shift(days):
        year, within = np.divmod(days - EPOCH, 364)
        return EPOCH + year * 364 + (within + turns[year] * 91) % 364
    return shift


def replay(studies, cut, trial=None):
    shift = None if trial is None else rotation(trial, cut)
    rows = []
    grid = {rule: [] for rule in GRID} if trial is None else {}
    for key, look in scan.looks(studies, cut, shift=shift):
        rows.extend(look.score(key, look.flags()))
        for rule in grid:
            grid[rule].extend(look.score(key, look.flags(rule)))
    return rows, grid


def _trial_batch(studies, cut, trials):
    stats = []
    for trial in trials:
        rows, _ = replay(studies, cut, trial)
        stats.append(scan.record(rows))
    return stats


def rotations(studies, cut, workers):
    if workers == 1:
        return _trial_batch(studies, cut, range(200))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(_trial_batch, studies, cut, range(i, 200, workers)) for i in range(workers)]
        return [x for job in jobs for x in job.result()]


def intervals(rows, fields):
    """Resample entire active calendar weeks. Recompute each per-row mean."""
    _, group = np.unique([r.week for r in rows], return_inverse=True)
    if not len(rows) or group.max() == 0:
        return [None] * len(fields)
    n = np.bincount(group)
    rng = np.random.default_rng(SEED)
    draws = rng.integers(len(n), size=(2000, len(n)))
    totals = n[draws].sum(axis=1)
    result = []
    for values in fields:
        sums = np.bincount(group, weights=values)
        result.append(np.quantile(sums[draws].sum(axis=1) / totals, [.025, .975]))
    return result


def bracket(bounds, digits=2):
    return "" if bounds is None else f" [{bounds[0]:+.{digits}f}, {bounds[1]:+.{digits}f}]"


def summary(label, rows):
    stats = scan.tally(rows)
    sample = [r for r in rows if r.value is not None]
    n = stats["n"]
    if not n:
        return f"| {label} | 0 / 0 | 0 | — | — | — | — | — | — | — |"
    values = np.asarray([r.value for r in sample])
    gap = 100 * ((values > 0) - np.asarray([r.normal for r in sample]))
    edge, mean = intervals(sample, [gap, values])
    worst = sample[values.argmin()]
    return (f"| {label} | {stats['hits']} / {n} | {stats['weeks']} | {100*stats['hits']/n:.2f} "
            f"| {100*stats['normal']:.2f} | {gap.mean():+.2f}{bracket(edge)} "
            f"| {100*stats['usual_hits']/n:.2f} | {np.median(values):+.3f} "
            f"| {values.mean():+.3f}{bracket(mean, 3)} | {worst.value:+.3f} ({h.iso(worst.known)}) |")


def table(heading):
    return [f"| {heading} | Hits / scored | Weeks | Right % | Normal % | Excess pp [95%] | Usual % "
            "| Median | Mean [95%] | Worst (release) |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]


def breakdown(rows):
    yield "All", rows
    for field, groups in [
        ("market", ("Index", "Yield", "Currency")), ("flow", tuple(h.REFERENCE)),
        ("window", ("1d", "5d", "20d", "60d", "1w", "4w", "13w")), ("horizon", (2, 5)),
        ("floor", (1, 2, 3)), ("side", ("Buying", "Selling")),
    ]:
        for group in groups:
            label = {"floor": f"Floor {group}x", "horizon": f"Next {group}", "flow": f"`{group}`"}.get(field, group)
            yield label, [r for r in rows if getattr(r, field) == group]
    for title, lo, hi in (("Through 2012", 1, 2013), ("2013–19", 2013, 2020),
                          ("2020–23", 2020, 2024), ("2024 onwards", 2024, 9999)):
        yield title, [r for r in rows if lo <= int(h.iso(r.known)[:4]) < hi]


def comparison(label, rows, field):
    pairs = [r for r in rows if r.value is not None and getattr(r, field) is not None]
    if not pairs:
        return f"| {label} | 0 | 0 | — | — | — |"
    hits = np.array([100. * (r.value > 0) for r in pairs])
    control = np.array([100. * getattr(r, field) for r in pairs])
    delta = hits - control
    ci, = intervals(pairs, [delta])
    return (f"| {label} | {len(pairs)} | {len({r.week for r in pairs})} | {hits.mean():.2f} | "
            f"{control.mean():.2f} | {delta.mean():+.2f}{bracket(ci)} |")


def rotation_table(observed, trials):
    lines = ["| List | Measure | Observed | Shift mean | Shift 2.5–97.5% | At least observed / valid |",
             "| --- | --- | ---: | ---: | ---: | ---: |"]
    for tier in ("main", "thin"):
        for name, measure in [
            ("Scored rows", lambda s: s["n"]), ("Weeks", lambda s: s["weeks"]),
            ("Right %", lambda s: 100 * s["hits"] / s["n"]), ("Normal %", lambda s: 100 * s["normal"]),
            ("Excess pp", lambda s: 100 * (s["hits"] / s["n"] - s["normal"])),
        ]:
            if not observed[tier]["n"]:
                continue
            actual = measure(observed[tier])
            values = np.asarray([measure(trial[tier]) for trial in trials if trial[tier]["n"] or
                                 name in ("Scored rows", "Weeks")])
            if not len(values):
                continue
            low, high = np.quantile(values, [.025, .975])
            lines.append(f"| {tier.title()} | {name} | {actual:.2f} | {values.mean():.2f} | "
                         f"{low:.2f} to {high:.2f} | {sum(values >= actual)} / {len(values)} |")
    return lines


def report(rows, grid, trials):
    lines = []
    for tier in ("main", "thin"):
        sample = [r for r in rows if r.tier == tier]
        unscored = sum(r.value is None for r in sample)
        lines += [f"### {tier.title()} list", "",
                  f"{len(sample):,} first rows issued. {unscored} lacked a complete, available outcome.", "",
                  *table("Split"), *(summary(label, group) for label, group in breakdown(sample)), ""]
    lines += ["### Same-date and matched controls", "",
              "| List and comparison | Pairs | Weeks | Right % | Control % | Difference pp [95%] |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for tier in ("main", "thin"):
        sample = [r for r in rows if r.tier == tier]
        lines.append(comparison(tier.title() + " vs usual direction", sample, "usual_hit"))
        lines.append(comparison(tier.title() + " vs ordinary flows", sample, "matched_hit"))
    lines += ["", "### Calendar shifts", "", *rotation_table(scan.record(rows), trials), "",
              "### All 27 fixed settings", "", *table("Share / minimum / floor")]
    for rule, sample in grid.items():
        lines.append(summary(f"{rule.share}% / {rule.minimum} / {rule.floor}x", sample))
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--revision", default=REVISION)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    start = time.monotonic()
    edition, state, markets = inputs(args.revision)
    cut = h.ordinal(edition["today_sgt"])
    studies = prepare(edition, state, markets, args.pilot)
    print(edition["built_at"], "flows", len(studies), "windows", sum(map(len, studies.values())))
    print("Inputs", fingerprint(studies))
    print("Markets", sorted(markets.indices), sorted(markets.currencies))
    print("Sources", markets.fx_sources)
    print(f"Prepared in {time.monotonic()-start:.1f}s", flush=True)
    rows, grid = replay(studies, cut)
    print(f"Scored all settings in {time.monotonic()-start:.1f}s. Starting 200 shifts.", flush=True)
    trials = rotations(studies, cut, args.workers)
    result = report(rows, grid, trials)
    if args.report:
        args.report.write_text(result)
    else:
        print(result)
    print(scan.record(rows))
    print(f"Finished in {time.monotonic()-start:.1f}s")


if __name__ == "__main__":
    main()
