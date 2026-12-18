"""Post-scan checks on two Hybrid reversals, including C11 screen eligibility.

Run after the C15 daily controls, permutations and both Hybrid leg grids.
Keep the archived events fixed. A one-close delay changes only execution.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from attention.hybrid import correl_driven, normalized
from research.c13 import hybrid
from research.c13.model import external
from research.c13.outcomes import Outcomes, day_num, iso, read
from research.c14 import conditions, prices, sample

from . import analysis, diagnostics, h4, prepare
from .shuffle import DRAWS

FOCUS = ((11260, 54, "i5"), (11234, 49, "e2"))
GROUP = ("tab", "metric", "signal", "direction", "role", "unit")
VOL = {"VIX", "OVX", "VXN"}  # All volatility indices in these two sets of pairs.


def choose(rows, test):
    if test == "all":
        return rows, rows.iloc[:0]
    flags = conditions.tests(rows[conditions.FLAGS].to_numpy(dtype=np.int8), exact=test.startswith("e"))
    mask = flags[:, conditions.TESTS.index(test[1:])]
    return rows[mask == 1], rows[mask == 0]


def populations(root, labels):
    """Join C13 outcomes to C14 by event, independent of the scan binaries."""
    catalog = sample.reference(root / "c13").xs(2, level="h")
    groups = {}
    for focus, _, _ in FOCUS:
        fields = catalog[list(GROUP)]
        matching = fields.eq(fields.loc[focus]).all(axis=1) & catalog.band.ne("<60")
        groups[focus] = catalog.loc[matching, "band"]
    keys = pd.concat(groups.values()).index
    events = pd.concat(g[g.cell.isin(keys)] for g in pd.read_csv(
        root / "c13/events.csv", index_col="event", chunksize=100000))
    events = events[events.entry_date >= str(prepare.FIRST)].sort_values("entry_date", kind="stable")
    events["cell"] = events.cell.astype(int)
    tags = pd.read_csv(root / "c14/tags.csv.gz", index_col="event",
                       usecols=["event", "known_date", *conditions.FLAGS])
    events = events.join(tags, validate="1:1")
    events["contract"] = pd.read_csv(root / "scratch/contract_index.csv", index_col="event").contract
    events["day"] = sample.days(events.entry_date)
    for family in ("ratesvol", "fxvol"):
        events[family] = events.known_date.map(labels[family])
    for h in HORIZONS:
        events[f"recorded{h}"] = events[f"r{h}"] / (events.sd60 * np.sqrt(h))
    if events[["contract", "known_date", "fxvol", "ratesvol"]].isna().any().any():
        raise ValueError("Missing clock or permutation key")
    return events, groups


def adjacent(root, parent, bands, family, part, catalyst):
    """Other terciles, higher bands, inclusive and exact definitions and complements."""
    folder = root / "results/grid" / part
    review = pd.read_csv(folder / "review.csv.gz")
    review = review[review.series.isin(bands.index)]
    null = pd.read_csv(folder / "null.csv.gz").set_index(["series", "cut", "arm"], verify_integrity=True)
    cuts = prepare.cuts()
    for cut, state in cuts.loc[cuts.family == family, "label"].items():
        for series, band in bands.items():
            rows = parent[(parent.cell == series) & parent[family].eq(state)]
            for test in ("all", "i" + catalyst, "e" + catalyst):
                yes, no = choose(rows, test)
                s = h4.stats(yes, "recorded")
                comp = no.recorded5.dropna()
                s.update(without_n5=len(comp), without_dates5=no.loc[comp.index].entry_date.nunique(),
                         without_median5=comp.median() if len(comp) else np.nan,
                         total_n5=rows.r5.count(), post2015_n5=yes.loc[yes.entry_date >= "2016"].r5.count())
                actual = review[(review.series == series) & (review.cut == cut) & (review.test == test)]
                actual = actual.set_index("h")
                thin = s["n2"] < 20 or s["dates2"] < 10
                if actual.empty != thin:
                    raise ValueError("Different thin population")
                for h in HORIZONS:
                    s[f"read{h}"] = "thin" if thin else actual.at[h, "read"]
                    if not thin:
                        for name in ("n", "dates", "median", "date_median", "first_median", "second_median"):
                            np.testing.assert_allclose(s[name + str(h)], actual.at[h, name], atol=1e-9)
                if not thin:
                    np.testing.assert_allclose(s["without_median5"], actual.at[5, "without_median"], atol=1e-9)
                    if "thin" not in set(actual["read"]):
                        result = null.loc[series, cut, actual.at[5, "arm"]]
                        s["shuffle_pct"] = 100 * result.beats / result.draws
                        s["shuffle5_pct"] = 100 * result.beats5 / result.draws
                yield dict(series=series, band=band, cut=cut, state=state, test=test, **s)


def targets(maps, pairs):
    """Match the raw Hybrid names to their particular C13 tapes."""
    aliases = {"CPER": "COPPER", "NKY": "N225", "RUT": "RTY"}
    options = maps[maps.tab.eq("hybrid") & maps.role.ne("joint") & maps.id.isin(pairs)]
    lookup = {}
    for pair, key in options[["id", "outcome"]].drop_duplicates().itertuples(index=False, name=None):
        symbol = key.split(":")[-1]
        candidates = [s for s in pair.split("__")
                      if s.removesuffix("_FUT") == symbol or s == aliases.get(symbol)]
        if len(candidates) != 1 or lookup.setdefault(candidates[0], key) != key:
            raise ValueError(f"Ambiguous Hybrid market in {pair}")
    return lookup


def live_checks(record):
    """Necessary C11 conditions before shortlist, ranking, freshness and any peer proof."""
    vol = any(record[k] in VOL for k in ("a", "b"))
    correlation = bool(correl_driven(record))
    return dict(tenor=record["tenor"], related=record["related"], vol_leg=vol,
                correl_driven=correlation, passes_screen=correlation and not vol and not record["related"])


def screen(frame, maps, ctx):
    """Recover dj and dex by re-running only the C13 pair-dates represented.

    The score floor does not change the winners at or above 60. The recorded
    mapping fixes whether a contract was placed in the related list.
    """
    keys = targets(maps, frame.pair.unique())
    assets = {s: hybrid._asset(s, ctx.prices[k], ctx.units[k] == "bp", ctx.sources[k])
              for s, k in keys.items()}
    first, dates, *_ = hybrid._calendar(ctx.as_of)
    result = {}
    for pair, rows in frame.groupby("pair"):
        symbols = pair.split("__")
        floors = np.full((2, len(dates)), 101.)
        floors[:, rows.day.to_numpy() - first] = 60.
        records = list(hybrid._pair(symbols, [assets[s] for s in symbols], ctx.as_of, floors))
        for row in rows.itertuples():
            leg = row.role[-1]
            match = [r for r in records if r["end"] == row.obs_date and r["score"] == row.score
                     and r["slot"] == row.day-first and keys[r[leg]] == row.asset
                     and r[leg + "dir"] == "up" and normalized(r)["signal"] == row.signal]
            if len(match) != 1:
                raise ValueError(f"Cannot reconstruct the archived contract for event {row.Index}")
            if " / " in row.note:
                raise ValueError("Ambiguous related status in mapping")
            result[row.Index] = live_checks(dict(match[0], related="related" in row.note))
    return pd.DataFrame.from_dict(result, orient="index")


def path(tape, row):
    i = tape.days.searchsorted(day_num(row.entry_date))
    if (i + 11 >= len(tape.days) or iso(tape.days[i]) != row.entry_date
            or tape.segment[i] != tape.segment[i+11] or not np.isfinite(tape.sd[i+1])
            or not np.isclose(tape.sd[i], row.sd60, rtol=1e-7, atol=1e-10)):
        raise ValueError("Unreconciled risk or daily path")
    next_day = iso(tape.days[i+1])
    if row.entry_date[:4] != next_day[:4]:
        raise ValueError("Delayed start cannot reuse the same market-year permutation")
    out = dict(next_date=next_day, exit10=iso(tape.days[i+10]))
    for h in HORIZONS:
        np.testing.assert_allclose(tape.moves(i, i+h), getattr(row, f"r{h}"), atol=1e-8, rtol=1e-7)
        out[f"next{h}"] = tape.moves(i+1, i+1+h) / (tape.sd[i+1] * np.sqrt(h))
        out[f"residual{h}"] = tape.moves(i+1, i+h) / (row.sd60 * np.sqrt(h))
    return out


def cases(root, frame):
    maps = sample.read(root / "c13", "mapping.csv", "map")
    ctx = prices.load(root / "tapes")
    tapes = Outcomes(ctx)
    frame = frame.join(maps[["outcome", "role", "note", "id"]], on="map")
    frame = frame.rename(columns={"outcome": "asset", "id": "pair"})
    frame["signal"] = frame.cell.map(sample.reference(root / "c13").xs(2, level="h").signal)
    live = screen(frame, maps, ctx)
    paths = pd.DataFrame([path(tapes.single(row.asset), row) for row in frame.itertuples()], index=frame.index)
    peers = pd.read_csv(root / "c14/peers.csv.gz", index_col="event", usecols=["event", "lead", "cross_date", "focal"])
    calendar = pd.read_csv(root / "c14/schedule.csv.gz", index_col="event",
                           usecols=["event", "data_name", "data_date"])
    frame = frame.join([live, paths, peers, calendar])
    leaders = frame[frame.c5 == 1]
    if not (leaders.asset.eq(leaders.focal) & leaders.cross_date.le(leaders.known_date)).all():
        raise ValueError("Unmatched peer")
    frame["screen_same_day"] = frame.passes_screen & frame.entry_date.eq(frame.obs_date)
    frame["episode"] = frame.groupby("cell").apply(
        lambda g: h4.episodes(g.entry_date, g.exit10), include_groups=False).droplevel(0)
    frame["energy"] = frame.asset.isin(["tech:WTI", "tech:BRENT", "tech:NATGAS", "tech:USO"])
    frame["slope"] = frame.asset.isin(["tech:US2Y30Y", "tech:US5Y30Y"])
    keep = ["cell", "pair", "asset", "role", "tenor", "obs_date", "known_date", "entry_date", "next_date",
            "exit10", "episode", "lead", "cross_date", "data_name", "data_date", "energy", "slope",
            "related", "vol_leg", "correl_driven", "passes_screen", "screen_same_day"]
    return frame[keep + [k + str(h) for k in ("recorded", "next", "residual") for h in HORIZONS]]


def timing(cal, parent, selected, rows, cut):
    """Fix the signal, parent reference and simulated tickets across entry variants."""
    daily, same, _ = cal.reference(parent, cut)
    lower, upper = np.nanpercentile(same, [25, 75], axis=0)
    reference = np.nanpercentile(daily, [25, 50, 75], axis=0)
    ids = cal.index.get_indexer(pd.MultiIndex.from_frame(selected[["contract", "day"]]))
    if np.min(ids) < 0 or rows.index.tolist() != selected.index.tolist():
        raise ValueError("Unmatched permutation keys")
    sims = cal.simulate(selected, cal.draws[ids])
    for name in ("recorded", "next", "residual"):
        s = h4.stats(rows, name, "entry_date" if name == "recorded" else "next_date")
        values = rows[f"{name}5"]
        s.update(negative_mean5=values[values < 0].mean(), positive_mean5=values[values > 0].mean(),
                 best5=values.max(), episodes=rows.episode.nunique(),
                 episode_median5=values.groupby(rows.episode).median().median())
        if name != "residual":
            obs = np.array([s[f"median{h}"] for h in HORIZONS])
            s.update(diagnostics.shuffled(sims, obs, reference))
            s["shuffle_pct"] = 100 * s["beats"] / DRAWS
            s["shuffle5_pct"] = 100 * s["beats5"] / DRAWS
            for j, h in enumerate(HORIZONS):
                s[f"read{h}"] = read(s[f"n{h}"], obs[j], 1, reference[0, j], reference[2, j])
                s[f"q25_h{h}"] = reference[0, j]
                s[f"state_q25_h{h}"] = lower[j]
                s[f"state_read{h}"] = read(s[f"n{h}"], obs[j], 1, lower[j], upper[j])
        yield dict(entry=name, **s)


def build(root):
    root = external(root)
    labels, cuts = prepare.labels(root), prepare.cuts()
    frame, bands = populations(root, labels)
    cal = diagnostics.Calendar(root, labels)
    neighbors, picks, parents = [], [], {}
    for key, cut, test in FOCUS:
        family, state = cuts.loc[cut, ["family", "label"]]
        parents[key] = frame[(frame.cell == key) & frame[family].eq(state)]
        part = "leg_b" if key == 11260 else "leg_a"
        neighbors.extend(adjacent(root, frame, bands[key], family, part, test[1:]))
        picks.append(choose(parents[key], test)[0])
    rows = cases(root, pd.concat(picks))
    variants = []
    for (key, cut, test), selected in zip(FOCUS, picks, strict=True):
        results = list(timing(cal, parents[key], selected, rows.loc[selected.index], cuts.loc[cut]))
        actual, = [s for s in neighbors if (s["series"], s["cut"], s["test"]) == (key, cut, test)]
        for field in ("shuffle_pct", "shuffle5_pct", *(f"median{h}" for h in HORIZONS)):
            np.testing.assert_allclose(results[0][field], actual[field])
        variants.extend(dict(series=key, cut=cut, test=test, **s) for s in results)
    out = root / "results/hybrid_checks"
    out.mkdir(exist_ok=True)
    analysis.save(rows.rename_axis("event").reset_index().rename(columns={"cell": "series"}), out / "cases.csv")
    analysis.save(pd.DataFrame(variants), out / "timing.csv")
    analysis.save(pd.DataFrame(neighbors), out / "neighbors.csv")
    print(rows.groupby("cell")[["passes_screen", "screen_same_day"]].sum())
    print(pd.DataFrame(variants)[["series", "entry", "median5", "dates5", "episodes", "shuffle_pct"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    build(**vars(parser.parse_args()))
