"""Apply the existing C15 date permutations to the post-2015 method comparison.

Unlike a C13 cell, the combined diagnostic mixes long and short calls. For
each cohort and horizon, give every eligible start of every contributing
outcome-year one unit of reference mass. Split that unit between +r and -r
in proportion to that outcome-year's mature long and short calls. Thus a
busy year cannot duplicate its calendar. Interpolate at weight midpoints,
using the usual C13 linear quantiles when all votes have the same sign.

In the 500 permutations each actual event keeps its exact sign, contract,
year and maturity mask. Source dates and draws are shared across methods.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from research.c13.model import external
from research.c14.sample import days
from . import combo_checks as checks
from .combined import HORIZONS, METHODS
from .controls import DAILY
from .prepare import TICKET
from .shuffle import DRAWS, MISSING

OUTPUT = "matched_shuffle.csv"
STATS = ("n", "dates", "hit_pct", "median", "date_median", "first_n", "first_median", "second_median")


def cohorts(post, methods):
    """Return one sign per underlying entry, with zero for excluded observations."""
    book = {name: methods[name].loc[post.index] for name in METHODS}
    common = np.logical_and.reduce([g.direction.ne(0) for g in book.values()])
    floor = np.minimum.reduce([g.score for name, g in book.items() if name != "count"])
    for name, g in book.items():
        masks = {"own": True, "common": common,
                 "common60": common & (floor >= 60), "common75": common & (floor >= 75)}
        for level in ((1,) if name == "count" else (60, 75)):
            masks[f"score{level}"] = g.score.ge(level)
            masks[f"net{level}"] = g.signed_score.abs().ge(level)
        for signal in ("agree", "disagree"):
            masks[signal + "75"] = post.signal75.eq(signal)
        for label, keep in masks.items():
            yield name, label, np.where(keep, g.direction, 0).astype(np.int8)


class Reference:
    """Sort the signed starts just once per horizon for all six methods."""

    def __init__(self, contract, returns):
        valid = np.isfinite(returns)
        keys, values = contract[valid], returns[valid]
        self.counts = np.bincount(keys, minlength=int(contract.max()) + 1)
        both = np.r_[values, -values]
        order = np.argsort(both, kind="stable")
        self.returns = both[order]
        self.key = np.r_[2 * keys, 2 * keys + 1][order]

    def quartiles(self, contract, side):
        counts = np.bincount(2 * contract + (side < 0), minlength=2 * len(self.counts)).reshape(-1, 2)
        total = counts.sum(axis=1)
        if np.any((total > 0) & (self.counts == 0)):
            raise ValueError("Missing daily reference for a contributing contract")
        n = self.counts[total > 0].sum()
        fractions = counts / np.maximum(1, total[:, None])
        weights = fractions.ravel()[self.key]
        use = weights > 0
        w = weights[use]
        # At unit weights, positions are 0.5, 1.5, ..., n-0.5.
        position = np.cumsum(w) - w * .5
        q = .5 + (n - 1) * np.array([.25, .5, .75])
        return n, np.interp(q, position, self.returns[use])


def calendars(scratch, post):
    """Resolve C13 path IDs to the same contract-year and day tickets as the main grid."""
    index = pd.read_csv(scratch / "contract_index.csv", index_col="event")
    contract = index.loc[post.index, "contract"].to_numpy()
    date = days(post.entry_date)
    tickets = np.fromfile(scratch / "tickets.bin", dtype=TICKET)
    keys = pd.MultiIndex.from_arrays([tickets["contract"], tickets["day"]])
    row = keys.get_indexer(pd.MultiIndex.from_arrays([contract, date]))
    if (row < 0).any():
        raise ValueError("Missing date permutation ticket")
    draws = np.memmap(scratch / "draws.bin", mode="r", dtype="<u4").reshape(len(tickets), DRAWS)[row]
    daily = np.memmap(scratch / "daily.bin", mode="r", dtype=DAILY)
    if ((draws == MISSING).any() or (draws >= len(daily)).any() or
            (daily["contract"][draws] != contract[:, None]).any()):
        raise ValueError("Missing or mismatched contract-year draws")
    # Compress the large daily tape to the outcome-years actually in play.
    ids, codes = np.unique(contract, return_inverse=True)
    lo = daily["contract"].searchsorted(ids)
    hi = daily["contract"].searchsorted(ids, side="right")
    if (hi == lo).any():
        raise ValueError("Missing daily calendar")
    positions = np.concatenate([np.arange(a, b) for a, b in zip(lo, hi, strict=True)])
    calendar = np.repeat(np.arange(len(ids)), hi - lo)
    return codes, date, daily, draws, calendar, positions


def observed(x, date):
    """Split on each group's middle entry date, including all ties in the second half."""
    split = np.partition(date, len(x) // 2)[len(x) // 2]
    first = date < split
    per_date = pd.Series(x, index=date).groupby(level=0).median()
    return dict(n=len(x), dates=len(per_date), hit_pct=100 * (x > 0).mean(), median=np.median(x),
                date_median=per_date.median(), first_n=first.sum(),
                first_median=np.median(x[first]) if first.any() else np.nan,
                second_median=np.median(x[~first]))


def common_gap(medians, bounds):
    """C13 minimum displacement, zero if any horizon points the other way."""
    d = medians - bounds[:, 1]
    same = (d > 0).all(axis=-1) | (d < 0).all(axis=-1)
    return np.where(same, abs(d).min(axis=-1), 0.)


def reads(medians, bounds):
    outside = (medians < bounds[:, 0]) | (medians > bounds[:, 2])
    return np.where(outside, np.sign(medians), 0)


def classify(stats, bounds, simulated):
    """Use strict two-tailed comparisons. Even a high percentile alone does not qualify."""
    med = np.array([s["median"] for s in stats])
    date_med = np.array([s["date_median"] for s in stats])
    thin = np.array([s["n"] < 20 or s["dates"] < 10 for s in stats])
    halves = [(s["first_median"] * s["median"] > 0 and s["second_median"] * s["median"] > 0)
              for s in stats]
    labels = {1: "continuation", -1: "reversal", 0: "nothing"}

    def consensus(values):
        if thin.any():
            return "thin"
        return labels[values[0]] if (values == values[0]).all() else "mixed"

    signed = reads(med, bounds)
    gap = float(common_gap(med, bounds))
    gaps = common_gap(simulated, bounds)
    beats = (gaps < gap).sum()
    per_h = (abs(simulated - bounds[:, 1]) < abs(med - bounds[:, 1])).sum(axis=0)
    consistent = abs(reads(simulated, bounds).sum(axis=1)) == len(HORIZONS)
    dates20 = all(s["dates"] >= 20 for s in stats)
    observed_read = consensus(signed)
    good = (observed_read in ("continuation", "reversal") and dates20 and all(halves)
            and len(gaps) == DRAWS and beats * 100 > 95 * DRAWS)
    result = dict(consistent=observed_read, date_read=consensus(reads(date_med, bounds)),
                  both_halves=all(halves), dates20=dates20, draws=len(gaps), gap=gap, beats=beats,
                  shuffle_pct=100 * beats / len(gaps), null_consistent=consistent.sum(),
                  null_as_strong=(consistent & (gaps >= gap)).sum(),
                  assessment="worth a look" if good else "chance level")
    for i, h in enumerate(HORIZONS):
        result.update({f"{key}{h}": val for key, val in stats[i].items()})
        result[f"read{h}"] = "thin" if thin[i] else labels[signed[i]]
        result[f"halves{h}"] = halves[i]
        result[f"beats{h}"] = per_h[i]
        result[f"shuffle{h}_pct"] = 100 * per_h[i] / len(gaps)
        result[f"base_q25_h{h}"], result[f"base_median{h}"], result[f"base_q75_h{h}"] = bounds[i]
    return result


def replay(scratch, post, selections):
    contracts, dates, daily, draws, calendar, positions = calendars(scratch, post)
    # Identical signed samples share a simulation even if their labels differ.
    samples, rows = {}, []
    for method, label, sides in selections:
        if sides.shape != (len(post),) or not np.isin(sides, [-1, 0, 1]).all():
            raise ValueError("Invalid signal panel")
        key = sides.astype(np.int8).tobytes()
        if key not in samples:
            samples[key] = (len(samples) + 1, sides, [], [], [])
        rows.append((method, label, samples[key][0]))

    for i, h in enumerate(HORIZONS):
        raw = post[f"r{h}"].to_numpy() / (post.sd60.to_numpy() * np.sqrt(h))
        valid = np.isfinite(raw)
        values = daily["paths"][:, i, 0]
        reference = Reference(calendar, values[positions])
        paths = values[draws.T]
        if not np.isfinite(paths[:, valid]).all():
            raise ValueError("Truncated daily draw")
        for _, sides, stats, bounds, null in samples.values():
            ids = np.flatnonzero(valid & (sides != 0))
            if not len(ids):
                raise ValueError("No mature signed observations")
            side = sides[ids]
            item = observed(raw[ids] * side, dates[ids])
            item["base_n"], q = reference.quartiles(contracts[ids], side)
            stats.append(item)
            bounds.append(q)
            trial = np.take(paths, ids, axis=1)
            trial *= side
            null.append(np.median(trial, axis=1, overwrite_input=True))
    results = {idx: classify(stats, np.asarray(bounds), np.stack(null, axis=1))
               for idx, _, stats, bounds, null in samples.values()}
    return pd.DataFrame(dict(method=m, selection=label, sample_id=idx, **results[idx])
                        for m, label, idx in rows)


def reconcile(frame, out):
    """Do not attach a null to a different descriptive sample."""
    matched = pd.read_csv(out / "matched.csv")
    groups = pd.read_csv(out / "agreement.csv")
    high = groups[groups.field.eq("signal75") & groups.level.isin(["agree", "disagree"])]
    expected = pd.concat([matched, high.assign(selection=high.level + "75")])
    index = ["method", "selection"]
    observed = frame.set_index(index, verify_integrity=True).sort_index()
    for h in HORIZONS:
        lookup = expected[expected.h == h].set_index(index, verify_integrity=True).sort_index()
        if (not observed.index.equals(lookup.index) or
                not np.allclose(observed[[f"{k}{h}" for k in STATS]], lookup[list(STATS)],
                                rtol=1e-9, atol=1e-12, equal_nan=True)):
            raise ValueError(f"Mismatch to {h}-session descriptive sample")


def build(root):
    root = external(root)
    combo, out = root / "combo", root / "results" / "combined_checks"
    fields = [checks.ANCHOR, *checks.PATH, *checks.EXCURSIONS, "metric", "score", "signed_score", "direction"]
    anchors, methods = checks.panels(pd.read_csv(combo / "events.csv.gz", usecols=fields),
                                     pd.read_csv(combo / "votes.csv.gz", index_col=checks.ANCHOR),
                                     pd.read_csv(combo / "locks.csv.gz", index_col="event"))
    post = anchors[(anchors.n_tabs >= 2) & (anchors["sample"] == "post")]
    result = replay(root / "scratch", post, cohorts(post, methods))
    reconcile(result, out)
    result.to_csv(out / OUTPUT, index=False, float_format="%.10g", lineterminator="\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    table = build(**vars(parser.parse_args()))
    print(len(table), "labels on", table.sample_id.nunique(), "distinct signed samples")
    print(table.loc[table.selection.eq("common"), ["method", "n5", "dates5", "shuffle_pct",
                    "shuffle5_pct", "both_halves", "consistent", "assessment"]].to_string(index=False))
