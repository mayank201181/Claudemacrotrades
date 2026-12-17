"""Describe each already-recorded miss using the path and concurrent signed US moves.

No search, no added outcome. Use the same observation date and session count.
End dates can differ between exchanges. Omit a peer finishing after the miss.
"""
from __future__ import annotations

import pandas as pd

from evidence import HERE, load, save


def signed(value):
    if value == 0:
        return "flat"
    if abs(value) < .005:
        return "up <0.01%" if value > 0 else "down <0.01%"
    return f"{value:+.2f}%"


def lookup():
    meta = load("targets")
    symbols = {"SPX", "NDX", "DXY", "RUT", "US2Y"}
    selected = meta[(meta.economy == "USA") & (meta["mode"] == "forward")
                    & (meta.sign == 1) & meta.instrument.isin(symbols)]
    paths = pd.read_csv(HERE / "market_signs.csv.gz", dtype={"date": str, "end": str})
    pairs = paths.merge(selected[["target", "instrument", "horizon"]], on="target", validate="many_to_one")
    assert not pairs.duplicated(["instrument", "horizon", "date"]).any()
    pairs = pairs[pairs.sign != -9].copy()
    pairs["date"] = pd.to_datetime(pairs.date, format="%Y%m%d").dt.strftime("%Y-%m-%d")
    pairs["end"] = pd.to_datetime(pairs.end, format="%Y%m%d")
    assert pairs.end.notna().all() and pairs.sign.isin([-1, 0, 1]).all()
    return {(r.instrument, r.horizon, r.date): (r.end, r.sign) for r in pairs.itertuples()}


def note(row, original, paths):
    finish = pd.Timestamp(row.end)
    if row.sample == "discovery":
        us_end, direction = paths[(original, row.horizon, row.decision)]
        assert us_end == finish and int(row.change > 0) - int(row.change < 0) == direction
    # For an overseas miss compare against the question's original US benchmark.
    # For a US miss use SPX, except that SPX itself gets DXY as the companion.
    companion = original if row.market != original else ("DXY" if original == "SPX" else "SPX")
    context, record = [], {}
    for tag, ticker in [("peer", companion), ("rates", "US2Y")]:
        key = ticker, row.horizon, row.decision
        if key not in paths:
            continue
        end, sign = paths[key]
        if not 0 <= (finish - end).days <= 7:
            continue
        word = {-1: "fell", 0: "flat", 1: "rose"}[sign]
        context.append(f"{ticker} {word}")
        record.update({tag: ticker, tag + "_through": end.date().isoformat(), tag + "_sign": sign})
    if row.favourable_extreme > 0:
        path = f"reached {signed(row.sign * row.favourable_extreme)} before finishing {signed(row.change)}"
    else:
        path = f"never closed in the indicated direction and finished {signed(row.change)}"
    state = f"SPX {row.trend}, Fed {row.fed}, VIX {row.vix}"
    tail = f" {', '.join(context)}." if context else ""
    return dict(id=row.id, sample=row.sample, economy=row.economy, market=row.market,
                decision=row.decision, entry=row.entry, end=row.end, horizon=row.horizon,
                direction="up" if row.sign == 1 else "down", raw_pct=row.change,
                raw_best_for_direction_pct=row.sign * row.favourable_extreme,
                raw_worst_for_direction_pct=row.sign * row.adverse_extreme,
                first_favourable=row.first_favourable,
                description=f"{state}. {row.market} {path}.{tail}", **record)


def build():
    paths = lookup()
    roster = load("shortlist").set_index("id").market.to_dict()
    missed = load("odds_episodes").query("hit == False").reset_index(drop=True)
    failed = load("failures")
    common = ["id", "sample", "economy", "market", "decision", "entry", "end", "change", "reason"]
    pd.testing.assert_frame_equal(missed[common], failed[common])
    rows = [note(r, roster[r.id], paths) for r in missed.itertuples(index=False)]
    return pd.DataFrame(rows)


if __name__ == "__main__":
    save(build(), "failure_paths")
