"""Attribution of the two overlapping low-rate-volatility reversals.

The ledger has one row per C13 path. A pm27 or equal37 flag means the method
pointed down and met that inclusive pair. Use the method's own band as well.
Returns are in the original yield or slope quote, so a positive move reverses
a downward signal. No new cell is searched or promoted here.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from research.c13.model import external
from research.c14 import calendar_events, prices
from . import query
from .combined import HORIZONS, TABS

CUT = 52
PAIRS = {"i2+7": "27", "i3+7": "37"}
METHOD = {"positioning": "pm", "equal": "equal"}
PATH = ["entry_date", "known_date", "asset", "map", "signal", "n_tabs", "orientation",
        "sd60", "r2", "r5", "r10", "c1", "c2"]


def overlap(events, regime):
    """Match by original path, including observations unique to either method."""
    state = events.known_date.map(regime)
    if state.isna().any():
        raise ValueError("Missing observation date")
    rows = events[(events.n_tabs >= 2) & (events.unit == "bp") & (state == "bottom")]
    book = {label: rows[rows.metric == name].set_index("source_event", verify_integrity=True).sort_index()
            for name, label in METHOD.items()}
    frame = book["pm"][PATH].copy()
    if not frame.equals(book["equal"][PATH]):
        raise ValueError("The two methods use different clocks, paths or common calendar flags")
    selected = pd.Series(False, index=frame.index)
    for method, group in book.items():
        for key in ("direction", "band", "score", "signed_score", "c3", "c7"):
            frame[f"{method}_{key}"] = group[key]
        for pair in PAIRS.values():
            flag = method + pair
            frame[flag] = group.direction.eq(-1) & group.c7.eq(1) & group["c" + pair[0]].eq(1)
            selected |= frame[flag] & group.score.ge(60)
    frame = frame[selected].copy()
    for h in HORIZONS:
        frame[f"z{h}"] = frame[f"r{h}"] / (frame.sd60 * np.sqrt(h))
    return frame.sort_values(["entry_date", "asset"])


def windows(frame, h):
    """Count connected return windows across markets. A shared endpoint alone is allowed."""
    if frame.empty:
        return 0
    ordered = frame.sort_values("entry_date")
    start = ordered.entry_date.to_numpy("datetime64[D]")
    end = ordered[f"exit{h}"].to_numpy("datetime64[D]")
    return 1 + int((start[1:] >= np.maximum.accumulate(end)[:-1]).sum())


def attribution(frame):
    """Compare the two catalysts and the two weightings on identical source IDs."""
    arms = {k: frame[frame.pm_band.eq("60-75") & frame["pm" + k]] for k in PAIRS.values()}
    both = arms["27"].index.intersection(arms["37"].index)
    union = arms["27"].index.union(arms["37"].index)
    for name, ids in (("both", both), ("union", union)):
        rows = frame.loc[ids]
        print(name, len(rows), "paths", rows.entry_date.nunique(), "dates", rows.asset.value_counts().to_dict())
    for pair, pm in arms.items():
        equal = frame[frame.equal_band.eq("60-75") & frame["equal" + pair]]
        same = pm.loc[pm.index.intersection(equal.index)]
        print(pair, "5d/10d windows", windows(pm, 5), windows(pm, 10),
              "PM only", pm.index.difference(equal.index).tolist(),
              "Equal only", equal.index.difference(pm.index).tolist(), "shared", len(same),
              "dates", same.entry_date.nunique(), "shared medians", same[["z2", "z5", "z10"]].median().to_dict())


def annotate(root, frame, bp_ids):
    """Resolve the winning Trend subtype and the actual as-known calendar, including replayed tags."""
    votes = pd.read_csv(root / "combo/votes.csv.gz", index_col="source_event").loc[bp_ids]
    native = pd.read_csv(root / "c13/events.csv", usecols=["event", "cell"], index_col="event")
    cells = pd.read_csv(root / "c13/forward_table.csv", usecols=["cell", "h", "tab", "metric"])
    trend = cells[(cells.h == 2) & (cells.tab == "trend")].set_index("cell").metric
    subtype = votes.trend_event.map(native.cell).map(trend)
    if not subtype.notna().equals(votes.trend_event.gt(0)):
        raise ValueError("Unmapped Trend vote")
    print("All multi-tab bp anchors", len(votes), "CFTC", votes.cftc_event.gt(0).sum(), "TM1", subtype.eq("tm1").sum())
    votes = votes.loc[frame.index]
    frame["trend_metric"] = subtype.loc[frame.index]
    frame["tm1"] = frame.trend_metric.eq("tm1")
    frame["cftc"] = votes.cftc_event.gt(0)
    frame["tabs"] = votes.apply(lambda r: "+".join(t for t in TABS if r[t + "_event"] > 0), axis=1)
    maps = pd.read_csv(root / "c13/mapping.csv", index_col="map", keep_default_na=False)
    calendar = calendar_events.load()
    closes = prices.load(root / "tapes").prices
    for row in frame.itertuples():
        tape = closes[maps.at[row.map, "outcome"]]
        start = tape.index.get_loc(pd.Timestamp(row.entry_date))
        for h in HORIZONS:
            if not np.isclose(tape.iloc[start + h] - tape.iloc[start], getattr(row, f"r{h}"), rtol=1e-7):
                raise ValueError("Endpoint differs from archived basis point move")
            frame.at[row.Index, f"exit{h}"] = tape.index[start + h].date().isoformat()
        hits = calendar_events.events_for(maps.loc[row.map], calendar, row.known_date, after=row.entry_date)
        for name, flag in (("meeting", row.c1), ("data", row.c2)):
            event = hits[name]
            if flag != (-1 if event is None else int(bool(event))):
                raise ValueError("Schedule differs from the frozen calendar")
            if event:
                frame.loc[row.Index, [name + "_date", name + "_name"]] = event
    return frame


def verify(frame, results):
    """Read the recorded grid once per partition. Attribute changes to the changed baskets."""
    cuts = pd.read_csv(results / "cuts.csv", index_col="cut")
    if tuple(cuts.loc[CUT, ["family", "label"]]) != ("ratesvol", "bottom"):
        raise ValueError("Unexpected regime numbering")
    cells = pd.read_csv(results / "cells.csv", dtype={"band": str})
    cells = cells[cells.metric.isin(METHOD) & cells.unit.eq("bp") & cells.direction.eq(-1) &
                  (cells.signal.eq("any_mix") | (cells.signal.eq("agree") & cells.band.eq("60-75"))) &
                  cells.tab.eq("combined") & cells.band.ne("<60")]
    target = cells[cells.metric.eq("positioning") & cells.signal.eq("any_mix") & cells.band.eq("60-75")]
    if target.series.tolist() != [300123]:
        raise ValueError("Unexpected pooled series")
    reports = []
    for part, group in cells.groupby("part"):
        path = results / "grid" / part
        prefix = tuple(f"{i},{CUT}," for i in group.series)
        keys = query._index([path / "keys.csv.gz"], ["series"], PAIRS, prefix=prefix)
        files = sorted(path.glob("arms-*.csv.xz")) or [path / "arms.csv.gz"]
        arms = query._index(files, ["series", "arm", "h"], ["n", "dates", "median", "read"], prefix=prefix)
        base = query._index([path / "base.csv.gz"], ["series", "h"], ["q75"], prefix=prefix)
        null = query._index([path / "null.csv.gz"], ["series", "arm"], ["draws", "beats"], prefix=prefix)
        for cell in group.itertuples():
            key, method = str(cell.series), METHOD[cell.metric]
            for test, pair in PAIRS.items():
                chosen = frame[method + pair] & frame[method + "_band"].eq(cell.band)
                if cell.signal == "agree":
                    chosen &= frame.signal.eq("agree")
                rows = frame[chosen]
                arm = keys.get((key,), {}).get(test, "0")
                if not len(rows) and arm == "0":
                    continue
                record = dict(series=key, test=test, method=method, band=cell.band, signal=cell.signal,
                              n=len(rows), dates=rows.entry_date.nunique(), cftc=rows.cftc.sum(), tm1=rows.tm1.sum())
                for h in HORIZONS:
                    actual = rows.dropna(subset=[f"z{h}"])
                    archived = arms[key, arm, str(h)]
                    value = actual[f"z{h}"].median()
                    if (len(actual) != int(archived["n"]) or actual.entry_date.nunique() != int(archived["dates"])
                            or not np.isclose(value, float(archived["median"]), rtol=1e-9)):
                        raise ValueError(f"Grid mismatch in {key} {test} at {h} sessions")
                    record[f"med{h}"] = value
                    record[f"q75_{h}"] = float(base[key, str(h)]["q75"])
                    record[f"read{h}"] = archived["read"]
                if (key, arm) in null:
                    trial = null[key, arm]
                    record["shuffle_pct"] = 100 * int(trial["beats"]) / int(trial["draws"])
                reports.append(record)
    return pd.DataFrame(reports)


def build(root):
    root = external(root)
    results = root / "results"
    fields = [*PATH, "source_event", "metric", "unit", "direction", "band", "score", "signed_score", "c3", "c7"]
    events = pd.read_csv(root / "combo/events.csv.gz", usecols=fields, dtype={"band": str})
    regime = pd.read_csv(root / "markets.csv", index_col="date", keep_default_na=False).ratesvol
    bp = events.loc[events.metric.eq("equal") & events.n_tabs.ge(2) & events.unit.eq("bp"), "source_event"]
    rows = annotate(root, overlap(events, regime), bp)
    checks = verify(rows, results)
    print(checks.round(4).to_string(index=False))
    attribution(rows)
    filename = results / "combined_checks/overlap.csv"
    filename.parent.mkdir(exist_ok=True, parents=True)
    rows.to_csv(filename, float_format="%.10g", lineterminator="\n")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    build(**vars(parser.parse_args()))
