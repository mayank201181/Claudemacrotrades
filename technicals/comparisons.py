"""Build generation-matched, price-free comparisons for Technicals and the TL1 summary.

Run after the existing Technicals audit, using the same acquisition and final
observations. Never alter a positional cell or store private study lines.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import pandas as pd

from scripts.trendlabels.ta_metrics import extension, rank
from . import indicators
from .data import WEEK_CALENDARS, scheduled_dates, sdr_feed
from .indicator_publish import attention_scanner, confluence, pack_cell
from .publish import encoded, load_frames


def _votes(tapes, offset):
    """Net is a signed count of distinct families. No carry of past flags into net."""
    sides = {"bull": set(), "bear": set()}
    available = False
    for study in indicators.CATALOG:
        t = tapes[study["id"]]
        if len(t.state) < offset + 1:
            return None
        pos = -1-offset
        value = t.state.iloc[pos]
        found = {k["side"] for name, k in study["flags"].items() if t.flags[name].iloc[pos]}
        if found or math.isfinite(value) or abs(t.reading.iloc[pos]) <= 1e6:
            available = True
        if value == 1:
            found.add("bull")
        elif value == -1:
            found.add("bear")
        for side in sides.keys() & found:
            sides[side].add(study["family"])
    return len(sides["bull"]) - len(sides["bear"]) if available else None


def vote_side(tapes, lookback=60):
    """Side of the study vote (bullish minus bearish states, as the published strength) and its age in bars.

    A tie keeps no side. The age stops at the first bar on another side; None = older than the lookback."""
    votes = None
    for study in indicators.CATALOG:
        x = tapes[study["id"]].state.iloc[-lookback:].fillna(0).to_numpy(float)
        votes = x if votes is None else votes + x
    signs = [1 if v > 0 else -1 if v < 0 else 0 for v in votes]
    side = signs[-1]
    age = next((n for n, v in enumerate(reversed(signs)) if v != side), None)
    return side, age


def with_running_week(day, week):
    """Completed weeks plus the week in progress, as a chart screen shows it. None when a session is missing in it.

    Returns the completed weeks alone once the last daily bar closes a week they already hold."""
    last, label = day.index[-1], week.index[-1]
    if last <= label:
        return week
    if last > label + pd.Timedelta(days=7):
        return None
    asset = day.attrs.get("asset")
    fx = str(day.attrs.get("asset_class", "")).startswith("FX") and asset != "DXY"
    name = None if fx else "SDR:" + sdr_feed.currency(asset) if asset in sdr_feed.ASSETS else WEEK_CALENDARS.get(asset)
    due = scheduled_dates(name, label.year, last.year)
    due = due[(due > label) & (due <= last)]
    part = day.loc[day.index > label]
    if not len(due) or not due.isin(part.index).all():
        return None
    whole = not part[["open", "high", "low"]].isna().any().any()
    bar = pd.DataFrame(dict(open=part.open.iloc[0] if whole else math.nan, high=part.high.max() if whole else math.nan,
                            low=part.low.min() if whole else math.nan, close=part.close.iloc[-1]),
                       index=[label + pd.Timedelta(days=7)])
    out = pd.concat([week, bar])
    out.attrs.update(week.attrs)
    return out


def running_vote(day, week):
    """Side, age and strength of the weekly study vote with the running week included."""
    if day is None or week is None or day.empty or week.empty:
        return None
    bars = with_running_week(day, week)
    if bars is None:
        return None
    _, tapes = indicators.evaluate(bars, "W")
    states = [tapes[s["id"]].state.iloc[-1] for s in indicators.CATALOG]
    up, down = states.count(1), states.count(-1)
    side, age = vote_side(tapes)
    return dict(side=side, side_age=age, strength=round(100 * (up - down) / (up + down), 1) if up + down else 0.0,
                through=day.index[-1].date().isoformat(), complete=len(bars) == len(week))


def band_order(frame, reading):
    """Monotone ordering of Bollinger %B with exact whole-bp Treasury ties."""
    if frame.attrs.get("asset") not in {
            "US2Y", "US5Y", "US10Y", "US30Y", "US2Y10Y", "US2Y30Y", "US5Y30Y"}:
        return reading
    # 4*(%B-1/2) = (20*last-sum)/sqrt(20*sum_of_squares-sum**2).
    # Rank its signed square, keeping the A51 value, availability and
    # state unchanged. Mixed-precision windows retain native ordering.
    x = frame.close
    bp = x.round().where((x-x.round()).abs() <= 1e-8)
    total = bp.rolling(20).sum()
    diff = 20 * bp - total
    scale = 20 * bp.pow(2).rolling(20).sum() - total.pow(2)
    z = 4 * (reading - .5)
    exact = diff * diff.abs() / scale.where(scale > 0)
    return exact.fillna(z * z.abs()).where(reading.notna())


def study_comparison(frame, tf, card=None, *, keep=None):
    """Rebuild the closing cell and require parity before reporting a comparison."""
    if frame is None or frame.empty:
        return None
    _, tapes = indicators.evaluate(frame, tf)
    cells, ranks, new = {}, {}, []
    window, minimum = (1260, 252) if tf == "D" else (260, 52)
    for study in indicators.CATALOG:
        key = study["id"]
        t = tapes[key]
        cell = pack_cell(study, indicators._latest_cell(study, t))
        if card is not None and cell != card[key][tf]:
            raise ValueError(f"Comparison differs from the published {tf} {key} cell")
        cells[key] = {tf: cell}
        if cell[2]:
            new.append(key)
        if study["unit"] not in {"Pattern", "Direction", "Count"} and cell[0] is not None:
            values = t.reading.where(t.reading.abs() <= 1e6)
            if key == "bollinger":
                values = band_order(frame, values)
            ranks[key] = rank(values, window, minimum)
    if keep is not None:
        keep.update(tapes)
    votes = confluence(cells, tf)
    net = votes["net"] if votes["available"] else None
    if net is not None and net != _votes(tapes, 0):
        raise ValueError("Mismatched family count")

    def delta(offset):
        previous = _votes(tapes, offset)
        return None if previous is None or net is None else net - previous

    side, side_age = vote_side(tapes)
    if side != (votes["bull_raw"] > votes["bear_raw"]) - (votes["bull_raw"] < votes["bear_raw"]):
        raise ValueError("Mismatched study vote")
    prior = frame.index[-2].date().isoformat() if len(frame) > 1 else None
    return dict(net=net, prior_date=prior, change_1=delta(1), change_5=delta(5), new=new,
                side=side, side_age=side_age,
                ranks=ranks, extension20=rank(extension(frame), window, minimum))


def build(root, public, *, scanner=None):
    index = json.loads((public / "indicators.json").read_text())
    with (root / "coverage.csv").open() as f:
        manifest = {row["asset"]: row for row in csv.DictReader(f)}
    rows = {}
    for meta in index["assets"]:
        asset = meta["id"]
        card = json.loads((public / "indicator-assets" / f"{asset}.json").read_text())
        if card["build_id"] != index["build_id"] or card["asset"] != asset:
            raise ValueError("Mixed Technicals builds")
        frames = load_frames(root, manifest[asset])
        row = dict(as_of=index["snapshot_utc"], last_bar_date=meta["daily"],
                   sessions_behind=meta["sessions_behind"], status=meta["status"],
                   history_warning=bool(meta.get("historyWarning")), bar_note=meta.get("bar_note"))
        for tf in ("D", "W"):
            if meta.get("retained"):
                # The old audit proof has a cell, not the underlying distribution.
                votes = index["confluence"][tf][asset]
                row[tf] = dict(net=votes["net"] if votes["available"] else None, change_1=None,
                               change_5=None, new=[], ranks={}, extension20=(None, 0),
                               side=None, side_age=None)
            else:
                keep = {} if scanner else None
                row[tf] = study_comparison(frames[tf], tf, card["rows"], keep=keep)
                if keep:
                    scanner.observe(meta, tf, frames[tf], keep, index["snapshot_utc"])
            item = row[tf]
            if tf == "W" and item is not None:
                item["now"] = None if meta.get("retained") else running_vote(frames["D"], frames["W"])
            if item is not None:
                if not set(item["new"]) <= set(card["rows"]):
                    raise ValueError("Unknown flagged study")
                for pct, n in [item["extension20"], *item["ranks"].values()]:
                    if (pct is not None and not 0 <= pct <= 100) or n > 1260:
                        raise ValueError("Invalid comparison")
        rows[asset] = row
    if set(rows) != set(manifest):
        raise ValueError("Comparison coverage mismatch")
    return dict(schema=1, build_id=index["build_id"], as_of=index["snapshot_utc"], rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--public", type=Path, required=True)
    parser.add_argument("--attention", action="store_true")
    args = parser.parse_args()
    tracker = attention_scanner() if args.attention else None
    payload = build(args.root, args.public, scanner=tracker)
    (args.public / "ta_comparisons.json").write_bytes(encoded(payload))
    from .audit import audit_output
    audit_output(args.public)
    if tracker:
        tracker.publish(args.public, json.loads((args.public / "indicators.json").read_bytes()))
