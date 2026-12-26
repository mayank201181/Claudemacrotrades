"""Weekly changes in the fidelity and agreement of the Asset tab's default matches, and the matches that agree now.

Read only the verified, unrestricted chart books. Keep the exact displayed
ranks at the reference close. Reconstruct earlier weekly searches from the
same rebased history used by the chart, cut off before each reference.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
from statistics import median

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from attention.score import report, score, validate_forward, write_report
from . import packed, paths, publish

WINDOW = 120
FORWARD = paths.LOOK
TOP = 5
WEEKS = 156
MIN_PRIOR = 52
BLOCK = 10


@dataclass(frozen=True)
class Match:
    refs: tuple[int, ...]
    distance: float
    dispersion: float
    up: int = 0    # how many of the five were higher after 60 sessions
    down: int = 0
    move: float = 0.0    # median of the five 60-session moves, in daily sigma
    strength: float | None = None  # average 60-session move against the spread of the paths


def _leads(tape):
    """Pre-compute just the vol-scaled paths used for this one selector."""
    v = tape.values[:, 0]
    x = np.full((len(v), WINDOW + 1), np.nan)
    windows = np.lib.stride_tricks.sliding_window_view(v, WINDOW + 1)
    x[WINDOW:] = (windows[:, ::-1] - v[WINDOW:, None]) * tape.multiplier[WINDOW:]
    # No lead-in can contain a break, even with an intact 60-session risk window.
    x[WINDOW:][tape.segment[WINDOW:] != tape.segment[:-WINDOW]] = np.nan
    return x


def _means(leads):
    return leads[:, 1:].reshape(len(leads), WINDOW // BLOCK, BLOCK).mean(axis=2)


def _candidates(leads, means, eligible, t, stop):
    """Keep every possible winner, including ties. Only exact distances decide ranks."""
    # Sum of squared differences >= block size times squared difference of means.
    lower = BLOCK * cdist(means[t:t + 1], means[:stop], "sqeuclidean")[0]
    lower[~eligible[:stop]] = np.inf
    # Each chosen endpoint can block at most one of these double-spaced
    # seeds. At least one seed is still available before choosing rank five.
    seeds = paths.best(lower, 2 * paths.SPACING, TOP)
    if len(seeds) < TOP:
        return None
    radius = np.sqrt(cdist(leads[t:t + 1], leads[seeds], "sqeuclidean").max())
    # Any contender's coordinates are within radius of the query. Allow for
    # rounding even when large, nearly identical paths have a tiny distance.
    margin = 1e-10 * max(1., np.max(np.abs(leads[t])), radius)
    return np.flatnonzero(lower <= (radius + margin) ** 2)


def _search(leads, eligible, t, means=None):
    """Exact RMS search for a prior reference t. All tails end before t - WINDOW."""
    stop = t - WINDOW - FORWARD
    if stop <= WINDOW or not np.isfinite(leads[t, 0]):
        return None
    # For short histories, a full search costs less than the lower-bound pass.
    keep = _candidates(leads, means, eligible, t, stop) if means is not None and stop >= 1500 else None
    if keep is None:
        squared = cdist(leads[t:t + 1], leads[:stop], "sqeuclidean")[0]
        squared[~eligible[:stop]] = np.inf
    else:
        squared = np.full(stop, np.inf)
        squared[keep] = cdist(leads[t:t + 1], leads[keep], "sqeuclidean")[0]
    refs = paths.best(squared, paths.SPACING, TOP)
    if len(refs) == TOP:
        return refs, float(np.sqrt(squared[refs[0]] / (WINDOW + 1)))


def _match(tape, refs, distance):
    # The five historical continuations are already complete by the start
    # of the reference. Measure their spread at every offset through +60.
    v = tape.values[:, 0]
    moves = v[refs[:, None] + np.arange(1, FORWARD + 1)] - v[refs, None]
    moves = moves * tape.multiplier[refs]
    dispersion = float(np.sqrt(np.mean(np.var(moves, axis=0))))
    end = moves[:, -1]
    strength = float(abs(np.mean(end)) / dispersion) if dispersion > 1e-9 else None
    return Match(tuple(refs.tolist()), distance, dispersion, int((end > 0).sum()), int((end < 0).sum()),
                 float(np.median(end)), strength)


def _usual(tape):
    """Percent of all this market's 60-session windows that rose, and that fell. The odds to hold five of five against."""
    v = tape.values[:, 0]
    move = (v[FORWARD:] - v[:-FORWARD])[tape.segment[FORWARD:] == tape.segment[:-FORWARD]]
    return 100 * float(np.mean(move > 0)), 100 * float(np.mean(move < 0))


def _agree(now, stats):
    """All five periods went the same way, with paths closer together than this market's median week."""
    usual = _typical(stats, "dispersion")
    same = now.up == TOP or now.down == TOP
    return same and now.strength is not None and usual is not None and now.dispersion < usual


def _typical(stats, metric):
    """Median of the prior weeks, without the current one."""
    return median(values) if (values := [vs[metric] for _, vs in stats[:-1] if vs[metric] is not None]) else None


def _agreed(x):
    """The market's own odds stand beside the count: five rises mean less where most such spells are rises."""
    way = "rose" if x["up"] else "fell"
    return (f"{TOP} of {TOP} {way} over the next {FORWARD} sessions, normally {x['usual']:.0f}% of the time; median "
            f"{x['move']:+.1f}σ, spread {x['spread']:.2f} vs {x['usual_spread']:.2f}σ median ({x['n']} prior weeks)")


def _weekly(tape, current):
    """Calendar weeks ending on the latest observation's weekday. Never fill a missing week."""
    leads = _leads(tape)
    means = _means(leads)
    eligible = tape.headroom(WINDOW) >= FORWARD
    dates = tape.dates.to_numpy(dtype="datetime64[D]")
    # The extra comparison one week before the history supplies its first turnover.
    grid = dates[-1] - np.arange(WEEKS + 1, 0, -1) * 7
    points = []
    for target, t in zip(grid, dates.searchsorted(grid, side="right") - 1):
        if t < 0 or dates[t] <= target - 7:
            points.append((str(target), None))
            continue
        selection = _search(leads, eligible, t, means)
        points.append((str(dates[t]), _match(tape, *selection) if selection else None))
    refs = np.array([i for i, _, _ in current])
    points.append((str(dates[-1]), _match(tape, refs, current[0][1])))
    return points


def _new(now, prior):
    """A sliding match date need not be a new episode. Half-spacing ensures unique pairs."""
    return [i for i in now.refs if all(abs(i - j) >= paths.SPACING / 2 for j in prior.refs)]


def _metrics(points):
    for (_, prior), (day, now) in zip(points, points[1:]):
        yield day, dict(distance=now.distance if now else None,
                        dispersion=now.dispersion if now else None,
                        agreement=now.strength if now else None,
                        turnover=len(_new(now, prior)) if now and prior else None)


def _reason(metric, value, typical, row):
    if metric == "turnover":
        comparison = f"{value} of {TOP} new episodes vs {row['x']['prior_date']}, median {typical:g}"
    else:
        detail = "Closest 120-session gap" if metric == "distance" else "Five paths through +60, spread"
        comparison = f"{detail} {value:.2f} vs {typical:.2f}σ median"
    move, weeks = max(((row['chg_1w_sd'], 1), (row['chg_1m_sd'], 4)), key=lambda m: abs(m[0] or 0))
    change = f", {move:+.1f} sd in {weeks}w" if move is not None else ""
    return f"{comparison} ({row['x']['n']} prior weeks){change}"


def _age(item, day, cutoff):
    """Count distinct missed closes on the publisher clock, including 24/7 markets."""
    if day == item["expected"]:
        return 0
    from .daily import clock
    symbol = item["symbol"]
    _, due = clock(symbol)
    start = pd.Timestamp(day, tz="UTC")
    times = pd.date_range(start, pd.Timestamp(cutoff).tz_convert("UTC"), freq="12h")
    dates = {due(symbol, t) for t in times}
    dates.add(item["expected"])
    return sum(day < d <= item["expected"] for d in dates)


def asset_rows(index, item, book):
    symbol = item["symbol"]
    if not item.get("packed") or symbol in publish.CREDIT or symbol == "BASKET":
        return []
    group = book["groups"].get(str(WINDOW), {}).get("vol", {}).get(str(FORWARD), {})
    if len(group.get("refs", [])) != TOP:
        return []
    unit, = book["units"]
    dates = publish.dates(book["dates"])
    levels = packed.decode(book["history"], symbol, unit, len(dates))
    tape = paths.Tape.make(pd.DataFrame({symbol: levels}, index=dates), {symbol: unit})
    points = _weekly(tape, group["refs"])
    previous_day, previous = points[-2]
    day, latest = points[-1]
    stats = list(_metrics(points))
    age = _age(item, day, index["cutoff"])
    slots = index["clocks"][item["clock"]]
    extra = dict(instrument=symbol, win=str(WINDOW), method="vol", forward=str(FORWARD))
    if len(slots) > 1:
        extra["stale_after"] = datetime.fromtimestamp(slots[1][0], timezone.utc).isoformat()
    # Owner 26 Dec 2026: an analog matters when the past paths agree. Such a row stands for its market, so that
    # a reading on the matches themselves cannot take its place.
    metrics = (("agreement", "Past paths agree"),) if _agree(latest, stats) else (
        ("distance", "Match distance"), ("turnover", "Episode turnover"), ("dispersion", "Path disagreement"))
    out = []
    for metric, name in metrics:
        history = [(stamp, vs[metric]) for stamp, vs in stats[:-1]]
        value = stats[-1][1][metric]
        row = score(value, history, tab="analogs", item_id=symbol, label=f"{symbol} · {name}",
                    obs_date=day, as_of=index["as_of"], age=age,
                    stale=day < item["expected"], lags=(1, 4), min_n=MIN_PRIOR,
                    signal=f"{TOP} OF {TOP} {'ROSE' if latest.up else 'FELL'}" if metric == "agreement" else None,
                    x=dict(extra, metric=metric))
        if not row or not row["signal"]:
            continue
        typical = median(x for _, x in history if x is not None)
        row["x"].update(value=round(value, 6), median=round(typical, 6))
        if previous:
            row["x"].update(prior_date=previous_day,
                            new_dates=[str(dates[i]) for i in _new(latest, previous)],
                            changed_dates=len(set(latest.refs) - set(previous.refs)))
        if metric == "agreement":
            row["x"].update(up=latest.up, usual=round(_usual(tape)[0 if latest.up else 1], 1), move=round(latest.move, 6),
                            spread=round(latest.dispersion, 6), usual_spread=round(_typical(stats, "dispersion"), 6))
            row["reason"] = _agreed(row["x"])
        else:
            row["reason"] = _reason(metric, value, typical, row)
        out.append(row)
    return out


def build(folder, index):
    rows = []
    for item in index["universe"]:
        if item.get("packed"):
            raw = (folder / "assets" / (item["symbol"] + ".json")).read_bytes()
            publish.require(sha256(raw).hexdigest() == item["rev"], "Mixed build")
            book = json.loads(raw)["data"]
            rows.extend(asset_rows(index, item, book))
    return report(rows, index["as_of"], built_at=index["cutoff"])


def check(folder, index, raw):
    """Re-rank every eligible asset to catch omissions, a wrong count or extra fields."""
    def unique(pairs):
        obj = dict(pairs)
        publish.require(len(obj) == len(pairs), "Duplicate attention field")
        return obj

    doc = json.loads(raw, object_pairs_hook=unique)
    # A newer monthly table must not invalidate a previous verified edition.
    # Recompute the C11 fields independently and validate any aggregate payload.
    expected = build(folder, index)
    if "extra_changes" not in doc:  # Pre-C14 releases have only the C11 shortlist.
        expected.pop("extra_changes", None)
    for edition in (doc, expected):
        for row in edition["rows"]:
            validate_forward(row, edition["as_of"])
            row.pop("fwd", None)
    publish.require(publish.encode(doc) == publish.encode(expected), "Inconsistent attention rows")


def attach(edition, out):
    """Produce a separately verified candidate. Leave the normal publication intact on failure."""
    edition, out = Path(edition).resolve(), Path(out).resolve()
    if out.exists() or out.is_relative_to(edition):
        raise ValueError("Choose a new directory outside the original edition")
    publish.verify(edition)
    index = json.loads((edition / "index.json").read_bytes())
    doc = build(edition, index)
    shutil.copytree(edition, out)
    write_report(out / "attention.json", doc)
    index["attention"] = sha256((out / "attention.json").read_bytes()).hexdigest()
    del index["build_id"]
    index["build_id"] = sha256(publish.encode(index)).hexdigest()[:24]
    (out / "index.json").write_bytes(publish.encode(index))
    publish.verify(out)
    print(f"Analogs attention {doc['as_of']} · {doc['count']} flagged assets")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    attach(args.edition, args.out)
