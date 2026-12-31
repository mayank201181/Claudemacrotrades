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
    """Completed weeks plus the later sessions, as a chart screen draws them.

    Returns (bars, is the last week complete, scheduled sessions missing among the added ones). The published weekly
    bars leave out a week with a missing session. Here it is kept and counted, else the reading would skip a week."""
    last, label = day.index[-1], week.index[-1]
    if last <= label:
        return week, True, 0
    asset = day.attrs.get("asset")
    fx = str(day.attrs.get("asset_class", "")).startswith("FX") and asset != "DXY"
    name = None if fx else "SDR:" + sdr_feed.currency(asset) if asset in sdr_feed.ASSETS else WEEK_CALENDARS.get(asset)
    friday = last + pd.Timedelta(days=(4 - last.weekday()) % 7)
    due = scheduled_dates(name, label.year, friday.year)
    due = due[(due > label) & (due <= friday)]
    if name is None:  # plain weekdays: no market closes a day's bar on Christmas Day or New Year's Day
        due = due[~due.strftime("%m-%d").isin(["12-25", "01-01"])]
    part = day.loc[day.index > label, ["open", "high", "low", "close"]]
    bars = part.resample("W-FRI").agg(dict(open="first", high="max", low="min", close="last")).dropna(subset=["close"])
    whole = part.notna().all(axis=1).resample("W-FRI").min().reindex(bars.index).astype(bool)
    bars.loc[~whole, ["open", "high", "low"]] = math.nan
    out = pd.concat([week[["open", "high", "low", "close"]], bars])
    out.attrs.update(week.attrs)
    return out, not (due > last).any(), int((~due[due <= last].isin(part.index)).sum())


def running_vote(day, week):
    """The weekly study vote with the running week included: side, age, strength, and the last completed week's strength."""
    if day is None or week is None or day.empty or week.empty:
        return None
    bars, complete, missing = with_running_week(day, week)
    _, tapes = indicators.evaluate(bars, "W")

    def strength(pos):
        states = [t.state.iloc[pos] if len(t.state) >= -pos else 0 for t in (tapes[s["id"]] for s in indicators.CATALOG)]
        up, down = states.count(1), states.count(-1)
        return round(100 * (up - down) / (up + down), 1) if up + down else 0.0

    side, age = vote_side(tapes)
    return dict(side=side, side_age=age, strength=strength(-1), done=strength(-1 if complete else -2),
                through=day.index[-1].date().isoformat(), complete=complete, missing=missing)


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
