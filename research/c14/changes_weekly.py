"""Rebuild the weekly-change field omitted from the C13 event archive.

C11 gives transitions/extremes precedence over moves. The archived signal
therefore cannot by itself identify *all* two-sigma weekly readings. Replay
the same prefix scorers, matching the exact alert, without using outcomes.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from importlib import import_module
import os
from pathlib import Path

import pandas as pd

from attention.forward import metric
from research.c13.model import Replay, external
from .prices import AS_OF, _market_map, clip, spots

SOURCES = ("analogs", "countries", "technicals", "trend", "feeds")
NATIVE = ("FLIP", "SURGE", "DROP")


def alerts(c13, tabs=None):
    """Read identifying fields only. Do not condition on a forward return."""
    table = pd.read_csv(c13 / "forward_table.csv",
                        usecols=["cell", "tab", "metric", "signal", "as_of"]).drop_duplicates()
    if set(table.as_of) != {AS_OF} or not table.cell.is_unique:
        raise ValueError("Mismatched C13 edition")
    maps = pd.read_csv(c13 / "mapping.csv", usecols=["map", "id"], keep_default_na=False)
    cases = pd.read_csv(c13 / "events.csv", keep_default_na=False, dtype={"bar_utc": str},
                        usecols=["event", "cell", "map", "obs_date", "bar_utc", "score"])
    if (not cases.event.is_unique or not cases.cell.isin(table.cell).all()
            or not cases["map"].isin(maps["map"]).all()):
        raise ValueError("C13 alert missing a cell or outcome, or repeated")
    if tabs:
        table = table[table.tab.isin(tabs)]
    return cases.merge(table, on="cell", validate="m:1").merge(maps, on="map", validate="m:1")


class Weekly(Replay):
    """Collect derived classifications only. One signal can have several outcomes."""

    def target(self, cases):
        self.wanted = defaultdict(list)
        self.found = {}
        for r in cases.itertuples(index=False):
            if r.signal not in NATIVE:
                key = (r.tab, r.id, r.metric, r.signal, r.obs_date, r.bar_utc, r.score)
                self.wanted[key].append(r.event)

    def emit(self, row, target, **_):
        key = (row["tab"], row["id"], metric(row), row["signal"], str(row["obs_date"]),
               row["x"].get("bar_end_utc", ""), row["score"])
        for event in self.wanted.get(key, ()):
            is_big = int(abs(row["chg_1w_sd"] or 0) >= 2)
            if self.found.setdefault(event, is_big) != is_big:
                raise ValueError("Ambiguous C13 identification")


def _countries(ctx):
    # Rebuild only the signal. Mapped-country outcome prices are already fixed.
    from research.c13 import countries

    rows, public, specs, snapshot = countries._edition(ctx)
    ids = {key[1] for key in ctx.wanted}
    for key, row in rows.items():
        if ("|".join(key) not in ids or key not in public
                or countries._duplicate(key, public, snapshot)):
            continue
        for signal, _ in countries.signals(row, public[key], specs.get(key, {}), ctx.as_of):
            ctx.emit(signal, None)


def _technicals(ctx):
    """Score only archived endpoints. Each indicator and rank keeps its full prefix."""
    from research.c13 import technicals as tech

    ends = defaultdict(list)
    for _, asset, name, _, obs, stamp, _ in ctx.wanted:
        frame = name.partition(".")[0]
        ends[asset, frame].append(stamp if frame == "H4" else obs)
    for (asset, frame), targets in sorted(ends.items()):
        if asset not in ctx.bars:
            continue
        daily, observed = ctx.bars[asset], None
        if frame == "D":
            bars = daily
            active = bars.index.isin(pd.to_datetime(targets))
        elif frame == "W":
            bars = tech.data.weekly_bars(daily, ctx.as_of)
            bars.attrs.update(daily.attrs)
            closes = daily.index.to_series().resample("W-FRI").last().loc[bars.index]
            observed = closes.dt.date.to_numpy()
            active = pd.DatetimeIndex(closes).isin(pd.to_datetime(targets))
        elif frame == "H4":
            if asset not in ctx.hourly:
                continue
            end = pd.Timestamp(ctx.as_of + " 17:00", tz=tech.NY).tz_convert("UTC")
            fx = tech.h4.ticker(asset).endswith("=X")
            hours = tech.h4._finished_hours(ctx.hourly[asset], end, fx)
            bars = tech.h4.four_hour(hours, end, fx=fx)
            active = bars.index.isin(pd.to_datetime(targets, utc=True))
        else:
            raise ValueError("Unexpected Technicals frame")
        for _, signal in tech._rows(asset, frame, bars, observed=observed, verified=active):
            ctx.emit(signal, None)


def build(c13, work, source):
    """Use C13's input layout and C14's shared tape cache outside git."""
    from research.c13 import prices, technical_prices

    work = external(work)
    os.environ["ATTENTION_REPLAY"] = "1"
    ctx = Weekly(work / "inputs", work / "cache", AS_OF)
    tabs = ("scanner", "moves") if source == "feeds" else (source,)
    ctx.target(alerts(c13, tabs))
    if source == "countries":
        _countries(ctx)
    else:
        prices.analogs(ctx)
        if source != "analogs":
            table = _market_map(c13)
            technical_prices.rates(ctx)
            technical_prices.exchanges(ctx)
            spots(ctx, table)
            if source == "feeds":
                prices.supplement(ctx)
            clip(ctx, table)
        if source == "technicals":
            _technicals(ctx)
        else:
            import_module("research.c13." + source).replay(ctx)
    out = work / "weekly"
    out.mkdir(exist_ok=True)
    data = pd.Series(ctx.found, name="big", dtype=int).rename_axis("event").sort_index()
    data.to_csv(out / f"{source}.csv")
    print(source, "weekly field matched", len(data), "/", sum(map(len, ctx.wanted.values())),
          "including", int(data.sum()), "large changes", flush=True)
    if ctx.missing:
        print("Sources wanted:", sorted(ctx.missing), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--c13", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--source", choices=SOURCES, action="append")
    args = p.parse_args()
    for source in args.source or SOURCES:
        build(args.c13, args.work, source)
