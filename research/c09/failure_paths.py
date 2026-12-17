"""Describe each already-recorded miss using the path and concurrent signed US moves.

No search, no added outcome. Use the same observation date and session count.
End dates can differ between exchanges. Omit a peer finishing after the miss.
The extra chronology comes only from existing US discovery paths, statements
and monthly states. Never infer a Fed decision from the sign of a yield move.
"""
from __future__ import annotations

import csv
import gzip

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


def calendars():
    checks = {}
    fields = ("favourable_count", "best_date", "last", "reversal")
    with gzip.open(HERE / "path_checks.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            key = r["id"], r["decision"]
            values = {k: r[k] for k in fields}
            previous = checks.setdefault(key, values)
            assert previous == values
    actions = [(u.published, "hike" if u.direction == 1 else "cut")
               for u in load("fed_statements").itertuples()]
    states = [(u.date, "bull" if u.spx_bull == 1 else "bear")
              for u in load("state_review").itertuples() if not u.partial and pd.notna(u.spx_bull)]
    return checks, actions, states


def chronology(row, checks, actions, states):
    """Within the measured US interval, excluding the entry close and including the final date."""
    path = checks[row.id, row.decision]
    n = int(path["favourable_count"])
    assert (n > 0) == bool(path["last"]) == bool(path["reversal"]) == (row.favourable_extreme > 0)
    moves = [(d, a) for d, a in actions if row.entry < d <= row.end]
    changed = next(((d, t) for d, t in states if row.entry < d <= row.end and t != row.trend), ("", ""))
    record = dict(favourable_closes=n, best_date=path["best_date"], last_favourable=path["last"],
                  final_reversal=path["reversal"], spx_other_month_end=changed[0], spx_other_trend=changed[1],
                  fed_changes="|".join(f"{d} {a}" for d,a in moves))
    notes = []
    if n:
        side = "above" if row.sign > 0 else "below"
        notes.append(f"{n}/{row.horizon} closes {side} entry, last on {path['last']}.")
    if changed[0]:
        notes.append(f"SPX {changed[1]} by {changed[0]}.")
    if moves:
        if len(moves) == 1:
            notes.append(f"Fed {moves[0][1]} on {moves[0][0]}.")
        else:
            counts = [(sum(v == a for _, v in moves), a) for a in ("hike", "cut")]
            terms = " and ".join(f"{c} Fed {a}{'s' if c > 1 else ''}" for c, a in counts if c)
            notes.append(f"{terms} from {moves[0][0]} to {moves[-1][0]}.")
    return record, " ".join(notes)


def note(row, original, paths, history):
    finish = pd.Timestamp(row.end)
    evidence, dates = {}, ""
    if row.sample == "discovery":
        us_end, direction = paths[(original, row.horizon, row.decision)]
        assert us_end == finish and int(row.change > 0) - int(row.change < 0) == direction
        evidence, dates = chronology(row, *history)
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
    tail = f"{', '.join(context)}." if context else ""
    summary = " ".join(filter(None, (f"{state}. {row.market} {path}.", dates, tail)))
    return dict(id=row.id, sample=row.sample, economy=row.economy, market=row.market,
                decision=row.decision, entry=row.entry, end=row.end, horizon=row.horizon,
                direction="up" if row.sign == 1 else "down", raw_pct=row.change,
                raw_best_for_direction_pct=row.sign * row.favourable_extreme,
                raw_worst_for_direction_pct=row.sign * row.adverse_extreme,
                first_favourable=row.first_favourable,
                description=summary,
                **record, **evidence)


def build():
    paths = lookup()
    roster = load("shortlist").set_index("id").market.to_dict()
    missed = load("odds_episodes").query("hit == False").reset_index(drop=True)
    failed = load("failures")
    common = ["id", "sample", "economy", "market", "decision", "entry", "end", "change", "reason"]
    pd.testing.assert_frame_equal(missed[common], failed[common])
    history = calendars()
    rows = [note(r, roster[r.id], paths, history) for r in missed.itertuples(index=False)]
    return pd.DataFrame(rows)


if __name__ == "__main__":
    save(build(), "failure_paths")
