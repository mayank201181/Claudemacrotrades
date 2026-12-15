"""Independent E6 replay on the C05 public TL1 capture, without publishing bars.

Use research/c05/reconciliation/collect_tl1.py in the research PR to acquire
the cache, then run from the root with the same --cache and --labels arguments.

    PYTHONPATH=. python tests/technicals/c05_context_replay.py --cache DIR --labels FILE

Only the candidate call at the bottom uses production code. The reference
uses plain lists for dated events and integer weights for all quantiles.
"""
import argparse
from bisect import bisect_left, bisect_right, insort
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.trendlabels import state_context

GRID = list(itertools.product((-1, 1), ("low", "middle", "high"), (5, 20)))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def profile(item):
    if item["cls"] != "fx":
        return item["cls"]
    if item["asia_fx"]:
        return "asia_fx"
    return "em_fx" if item["asset"] in {"USDMXN", "USDBRL", "USDZAR"} else "g10_fx"


def history(frame, fx):
    """Walk only the prefix available at the close, using sorted prior extension values."""
    dates = [d.date().isoformat() for d in frame.index]
    closes = frame.close.tolist()
    tr = [None]
    for prev, high, low in zip(closes, frame.high.fillna(frame.close).tolist()[1:],
                               frame.low.fillna(frame.close).tolist()[1:]):
        tr.append(max(prev, high) - min(prev, low))
    short, bucket = None, None
    reference, past = [], {}
    events = {k: defaultdict(list) for k in GRID}
    for i in range(20, len(closes)):
        atr = sum(tr[i-19:i+1]) / 20
        extension = (closes[i] - sum(closes[i-19:i+1]) / 20) / atr if atr > 0 else None
        if i >= 34:
            delta = sum(closes[i-4:i+1]) / 5 - sum(closes[i-34:i+1]) / 35
            threshold = atr / (2 if fx else 4)
            if short is None:
                short = -1 if delta < 0 else 1
            elif abs(delta) > threshold:
                short = -1 if delta < 0 else 1
        bucket = None
        if extension is not None:
            if len(reference) >= 252:
                p = (bisect_left(reference, extension) + bisect_right(reference, extension)) / (2*len(reference))
                bucket = "low" if p < 1/3 else "high" if p > 2/3 else "middle"
                for horizon in (5, 20):
                    if i + horizon < len(dates):
                        value = (closes[i+horizon] - closes[i]) / atr
                        events[short, bucket, horizon][dates[i]].append((dates[i+horizon], value))
            insort(reference, extension)
            past[i] = extension
        if i-1260 in past:
            reference.remove(past.pop(i-1260))
    return events, short, bucket


def selected(members, key, cutoff, histories):
    calendar = defaultdict(list)
    for name in members:
        for date, events in histories[name][0][key].items():
            for end, value in events:
                if end <= cutoff:
                    calendar[date].append((end, name, value))
    clusters, names = [], set()
    next_date = ""
    for start in sorted(calendar):
        if start >= next_date:
            records = calendar[start]
            clusters.append([x[2] for x in records])
            names.update(x[1] for x in records)
            next_date = max(x[0] for x in records)
    return clusters, len(names)


def stats(clusters, direction):
    """Exact integer mass per date shared by all members. Bootstrap one draw at a time."""
    n = len(clusters)
    unit = math.lcm(*map(len, clusters))
    triples = sorted((v, j, unit // len(day)) for j, day in enumerate(clusters) for v in day)
    values = np.array([t[0] for t in triples])
    dates = np.array([t[1] for t in triples])
    weights = np.array([t[2] for t in triples], dtype=np.int64)
    signs = values * direction > 0
    mass = n * unit

    def q(cdf, fraction):
        a = cdf.searchsorted(mass * fraction, side="left")
        b = cdf.searchsorted(mass * fraction, side="right")
        return (values[a] + values[b]) / 2

    def pct(w):
        return 100 * w[signs].sum() / mass

    rng = np.random.default_rng(20261215)
    samples = []
    for _ in range(1000):
        starts = rng.integers(n, size=math.ceil(n/5))
        draw = np.concatenate([np.arange(i, i+5) for i in starts])[:n] % n
        counts = np.bincount(draw, minlength=n)
        draw_weights = weights * counts[dates]
        samples.append((q(draw_weights.cumsum(), 0.5), pct(draw_weights)))
    ci = np.percentile(samples, [5, 95], axis=0)
    cdf = weights.cumsum()
    return dict(p25_atr=q(cdf, 0.25), median_atr=q(cdf, 0.5), p75_atr=q(cdf, 0.75),
                hit_pct=pct(weights), median_ci90_atr=ci[:, 0], hit_ci90_pct=ci[:, 1])


def run(cache, labels):
    published = json.loads(labels.read_bytes())
    meta = json.loads((cache / "manifest.json").read_bytes())
    rows = {row["asset"]: row for row in published["rows"]}
    frames, classes, behind = {}, {}, {}
    for name, row in rows.items():
        path = cache / f"{name}.csv"
        assert digest(path) == meta[name]["sha256"], name
        frames[name] = pd.read_csv(path, parse_dates=["date"], index_col="date", float_precision="round_trip")
        classes[name], behind[name] = profile(row), row["sessions_behind"]
    clock = published["generated_utc"]
    result = state_context.build_context(frames, classes, clock, sessions_behind=behind)
    json.dumps(result, allow_nan=False)
    histories = {a: history(f, rows[a]["cls"] == "fx") for a, f in frames.items()}
    counts = Counter()
    errors = defaultdict(float)
    assert len(result["rows"]) == len(rows)
    for row in result["rows"] + list(result["pools"].values()):
        assert row["as_of"] == clock
        if "asset" in row:
            name = row["asset"]
            members = [name]
            scope = "asset"
            assert row["n_bars"] == len(frames[name])
            assert (row["short"], row["tercile"]) == histories[name][1:], name
            assert row["last_bar_date"] == rows[name]["last_date"], name
            assert row["sessions_behind"] == behind[name]
            assert row["short"] == rows[name]["history"][-1]["s"], name
            assert row["pool_key"] == classes[name] + "@" + row["last_bar_date"]
            assert row["pool_key"] in result["pools"]
        else:
            members = sorted(a for a in rows if classes[a] == row["cls"])
            scope = "class"
            assert row["n_members"] == len(members)
            assert row["sessions_behind"] == max(behind[a] for a in members
                                                  if rows[a]["last_date"] == row["last_bar_date"])
        for cell, key in zip(row["cells"], GRID, strict=True):
            assert (cell["short"], cell["tercile"], cell["horizon"]) == key
            assert all(cell[x] == row[x] for x in ("as_of", "last_bar_date", "sessions_behind"))
            assert cell["label"] == "CONTEXT ONLY" and cell["verdict"] == "A58/C01: no tradable edge"
            clusters, n_assets = selected(members, key, row["last_bar_date"], histories)
            expected = dict(n=len(clusters), n_moves=sum(map(len, clusters)), n_assets=n_assets)
            assert cell["status"] == ("too few" if len(clusters) < 40 else "ok")
            counts[f"{scope}.{key[-1]}.{cell['status']}"] += 1
            if len(clusters) >= 40:
                expected.update(stats(clusters, key[0]))
            else:
                assert all(k not in cell for k in ("median_atr", "p25_atr", "p75_atr", "hit_pct",
                                                  "median_ci90_atr", "hit_ci90_pct"))
            for metric, target in expected.items():
                error = float(np.max(np.abs(np.asarray(cell[metric]) - target)))
                errors[metric] = max(errors[metric], error)
                assert error <= 5.001e-7, (members, key, metric, error)
    return dict(as_of=clock, reference="Independent TL1 and E6 replay of public TL1 capture",
                definitions_sha256=result["definitions_sha256"], source_manifest_sha256=digest(cache / "manifest.json"),
                labels_sha256=digest(labels), candidate_sha256=digest(Path(state_context.__file__)),
                verifier_sha256=digest(Path(__file__)), n_assets=len(rows), n_pools=len(result["pools"]),
                n_cells=sum(counts.values()), cells=dict(sorted(counts.items())), max_abs_diff=dict(errors),
                tolerance="Half a displayed unit at six decimal places plus a floating-point allowance",
                verdict="All checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    opts = parser.parse_args()
    print(json.dumps(run(opts.cache, opts.labels), indent=2, sort_keys=True))
