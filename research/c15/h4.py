"""Post-scan execution and overlap checks for the four-hour stretch reversal."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.model import external
from research.c13.outcomes import Outcomes, day_num, iso, read
from research.c14 import prices, sample
from technicals.attention import _h4_expiry
from technicals.feeds import assets

from . import analysis, diagnostics, prepare
from .combined import later_bar
from .shuffle import DRAWS

FOCUS = 11801
TARGET = "gt25"


def episodes(starts, exits):
    """Connected components of overlapping exposures, including their endpoints."""
    if len(starts) != len(exits) or not starts.is_monotonic_increasing or (starts > exits).any():
        raise ValueError("Unordered or reversed intervals")
    return (starts > exits.cummax().shift(fill_value="")).cumsum()


def morning_possible(bar, expiry):
    """Does any 06:07–06:40 Singapore build intersect [bar, expiry)?"""
    stamp = bar.tz_convert("Asia/Singapore")
    start = stamp.normalize() + pd.Timedelta(hours=6, minutes=7)
    if stamp > start + pd.Timedelta(minutes=33):
        start += pd.Timedelta(days=1)
    return max(stamp, start) < expiry


def timing(tape, row):
    """Original risk is strictly prior to the bar's session. No synthetic H4 re-entry."""
    i = tape.days.searchsorted(day_num(row.entry_date))
    last = i + 1 + max(HORIZONS)
    if (i < 1 or last >= len(tape.days) or iso(tape.days[i]) != row.entry_date or tape.units != "%"
            or tape.segment[i-1] != tape.segment[last] or not np.all(np.isfinite(tape.sd[i-1:i+2]))
            or not np.isclose(tape.sd[i-1], row.sd60, rtol=1e-7, atol=1e-10)):
        raise ValueError("Unreconciled H4 entry, horizon or risk")
    if iso(tape.days[i+1])[:4] != row.entry_date[:4]:
        raise ValueError("Cannot reuse a market-year draw for a shifted start")
    implied = [tape.values[i+h] / (1. + getattr(row, f"r{h}") / 100.) for h in HORIZONS]
    if not np.allclose(implied, implied[0], rtol=1e-7, atol=0.):
        raise ValueError("Archive and daily endpoints disagree")
    out = dict(exit10=iso(tape.days[i+10]), next_date=iso(tape.days[i+1]))
    for h in HORIZONS:
        scale = np.sqrt(h)
        out[f"bar{h}"] = getattr(row, f"r{h}") / (row.sd60 * scale)
        for name, lag in (("close", 0), ("next", 1)):
            move = tape.moves(i+lag, i+lag+h) / scale
            out[f"{name}{h}"] = move / tape.sd[i+lag]
            out[f"{name}_fixed{h}"] = move / row.sd60
        # Shorter holding period for attribution only. Express the residual
        # in the original horizon units, without annualising the shorter path.
        out[f"residual{h}"] = tape.moves(i+1, i+h) / (row.sd60 * scale)
    return out


def populations(root):
    c13 = root / "c13"
    catalog = sample.reference(c13).xs(2, level="h")
    focal = catalog.loc[FOCUS]
    keys = ["tab", "metric", "signal", "direction", "role", "unit"]
    bands = catalog.loc[catalog[keys].eq(focal[keys]).all(axis=1), "band"]
    if focal.metric != "H4.stretch200" or focal.direction != -1 or focal.band != "60-75":
        raise ValueError("Different C13 edition")
    events = pd.concat(chunk[chunk.cell.isin(bands.index)] for chunk in pd.read_csv(
        c13 / "events.csv", index_col="event", chunksize=100000))
    events = events[events.entry_date >= str(prepare.FIRST)].sort_values(["entry_date", "bar_utc"]).copy()
    tags = pd.read_csv(root / "c14/tags.csv.gz", usecols=["event", "known_date"], index_col="event")
    dated = events[events.score >= 60]
    if (not dated.entry_date.equals(tags.loc[dated.index, "known_date"])
            or not events.obs_date.equals(events.entry_date) or not events.bar_utc.str[:10].equals(events.entry_date)):
        raise ValueError("Different information date")
    states = pd.read_csv(root / "markets.csv", index_col="date").vix
    events["state"] = events.entry_date.map(states)
    if events.state.isna().any():
        raise ValueError("Missing VIX classification")
    for h in HORIZONS:
        events[f"bar{h}"] = events[f"r{h}"] / (events.sd60 * np.sqrt(h))
    return events, bands


def cases(events, root):
    rows = events[(events.cell == FOCUS) & (events.state == TARGET)].copy()
    catalog = sample.read(root / "c13", "mapping.csv", "map")
    tapes = Outcomes(prices.load(root / "tapes"))
    sectors = assets()
    results = []
    for row in rows.itertuples():
        info = catalog.loc[row.map]
        name = info.outcome.removeprefix("tech:")
        if later_bar(name, row.bar_utc, row.entry_date, info.source):
            raise ValueError("Daily close precedes H4 signal")
        bar = pd.Timestamp(row.bar_utc)
        possible = morning_possible(bar, _h4_expiry(name, bar))
        results.append(dict(event=row.Index, market=name, sector=sectors[name][0], bar_utc=row.bar_utc,
                            entry_date=row.entry_date, morning_possible=possible, **timing(tapes.single(info.outcome), row)))
    table = pd.DataFrame(results)
    table["episode"] = episodes(table.entry_date, table.exit10)
    rows["contract"] = pd.read_csv(root / "scratch/contract_index.csv", index_col="event").contract.loc[rows.index]
    rows["day"] = sample.days(rows.entry_date)
    return rows, table


def stats(frame, name, day="entry_date"):
    result = {}
    for h in HORIZONS:
        series = frame[[day, name + str(h)]].dropna().set_index(day).sort_index().iloc[:, 0]
        n = len(series)
        half = series.index[n//2] if n else ""
        result[f"n{h}"] = n
        result[f"dates{h}"] = series.index.nunique()
        result[f"median{h}"] = series.median()
        result[f"date_median{h}"] = series.groupby(level=0).median().median()
        result[f"first_median{h}"] = series[series.index < half].median()
        result[f"second_median{h}"] = series[series.index >= half].median()
        if h == 5:
            result.update(up5=int((series > 0).sum()), down5=int((series < 0).sum()),
                          mean5=series.mean(), worst5=series.min(),
                          up_median5=series[series > 0].median(), down_median5=series[series < 0].median())
    return result


def variants(rows, table, root):
    # Reuse the same market-year reference and permutations. All dates have
    # 10d endpoints, distinct contracts and both possible starts in one year.
    if rows.contract.duplicated().any() or rows.r10.isna().any():
        raise ValueError("Changed maturity or market-year support")
    cal = diagnostics.Calendar(root, prepare.labels(root))
    base, _, _ = cal.reference(rows, prepare.cuts().loc[1])
    reference = np.nanpercentile(base, [25, 50, 75], axis=0)
    ids = cal.index.get_indexer(pd.MultiIndex.from_frame(rows[["contract", "day"]]))
    if np.min(ids) < 0:
        raise ValueError("Unmatched market date")
    sim = cal.simulate(rows, cal.draws[ids])
    for name in ("bar", "close", "close_fixed", "next", "next_fixed", "residual"):
        day = "next_date" if name.startswith("next") or name == "residual" else "entry_date"
        s = stats(table, name, day)
        if name != "residual":
            obs = np.array([s[f"median{h}"] for h in HORIZONS])
            s.update(diagnostics.shuffled(sim, obs, reference))
            s["shuffle_pct"] = 100 * s["beats"] / DRAWS
            for j, h in enumerate(HORIZONS):
                s[f"read{h}"] = read(s[f"n{h}"], obs[j], -1, reference[0, j], reference[2, j])
        yield dict(entry=name, **s)


def adjacent(root, events, bands):
    """Reconcile eligible samples with the unconditional arms and nulls."""
    folder = root / "results/grid/technicals"
    review = pd.read_csv(folder / "review.csv.gz")
    cuts = prepare.cuts()
    codes = {r.label: r.Index for r in cuts[cuts.family == "vix"].itertuples()}
    review = review[review.series.isin(bands.index) & review.cut.isin(codes.values()) & review.test.eq("all")]
    null = pd.read_csv(folder / "null.csv.gz").set_index(["series", "cut", "arm"], verify_integrity=True)
    for key, band in bands.items():
        for state, cut in codes.items():
            sub = events[(events.cell == key) & (events.state == state)]
            s = stats(sub, "bar")
            ref = review[(review.series == key) & (review.cut == cut)].set_index("h")
            if s["n2"] >= 20 and s["dates2"] >= 10:
                for h in HORIZONS:
                    for k in ("n", "dates", "median", "first_median", "second_median", "date_median"):
                        np.testing.assert_allclose(s[f"{k}{h}"], ref.at[h, k], atol=1e-9)
                    s[f"read{h}"] = ref.at[h, "read"]
                if "thin" not in set(ref["read"]):
                    test = null.loc[(key, cut, 1)]
                    s["shuffle_pct"] = 100 * test.beats / test.draws
                    s["shuffle5_pct"] = 100 * test.beats5 / test.draws
            yield dict(series=key, cut=cut, band=band, vix=state, **s)


def build(root):
    root = external(root)
    out = root / "results/h4"
    out.mkdir(exist_ok=True)
    events, bands = populations(root)
    rows, table = cases(events, root)
    timing_table = pd.DataFrame(variants(rows, table, root))
    neighbors = pd.DataFrame(adjacent(root, events, bands))
    original = neighbors[(neighbors.series == FOCUS) & (neighbors.vix == TARGET)].iloc[0]
    for k in ("shuffle_pct", *(f"median{h}" for h in HORIZONS)):
        np.testing.assert_allclose(timing_table.at[0, k], original[k])
    analysis.save(table, out / "cases.csv")
    analysis.save(timing_table, out / "timing.csv")
    analysis.save(neighbors, out / "neighbors.csv")
    print(timing_table[["entry", "median2", "median5", "median10", "shuffle_pct", "up5"]].to_string(index=False))
    print("Maximum morning overlap", sum(table.morning_possible), "of", len(table))
    print("Overlapping 10d groups", table.episode.nunique())
    print(table.groupby("episode")[["bar2", "bar5", "bar10"]].median().median())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    build(**vars(parser.parse_args()))
