"""Item 1. Run from research/d07b with D07_WORK set and code plus D07 code on PYTHONPATH."""
from __future__ import annotations

import numpy as np
import pandas as pd

from i01 import releases, spot
from i01.sources_uk import END, FOLDER, OUT, prepare, scan
from inference import evaluate, export, publish
import t12

DIRECTIONS = {"EURGBP": -1, "GBPUSD": 1, "UK2Y": 1}
LABELS = {
    "EURGBP": "Short EURGBP, D07 OANDA cross from +30m to 17 NY",
    "GBPUSD": "Long GBPUSD, D07 OANDA from +30m to 17 NY",
    "UK2Y": "Higher BoE gilt zero yield, prior daily to release-day mark, diagnostic",
}
GILT_COST = 1.0  # bp round trip. See i01/rules.md.


def gilt(ledger):
    y = t12.price("UK2Y")
    marks = pd.DataFrame(dict(date=y.index, entry=y.index.to_series().shift(1), exit=y.index,
                              gross=100*y.diff(), cost=GILT_COST, stratum="daily"))
    marks = marks[marks.date.between("2007-01-01", END)
                  & (marks.date-marks.entry).dt.days.between(1, 5)].reset_index(drop=True)
    marks["era"] = np.where(marks.date.dt.year.lt(2008), "pre", "main")
    is_event = marks.date.isin(ledger.event)
    assert is_event.sum() == len(ledger)
    return marks[is_event], marks[~is_event]


def join_state(asset, ledger, events):
    # D07's unchanged history() builds C12 up to the previous close, plus the current snapshot.
    states, current = t12.history(asset, ledger)
    state = states.rename(columns={"event": "date", "D0": "daily_move"})[
        ["date", "pre", "w", "ma50", "ma200", "daily_move"]]
    panel = ledger.rename(columns={"event": "date"})[
        ["date", "quarter", "vintage", "prior_qoq", "final_qoq", "revision_pp",
         "archived_fc", "surprise_pp", "current_account_row", "clock_sgt", "era"]]
    joined = events.merge(panel, on=["date", "era"], validate="one_to_one")
    joined = joined.merge(state, on="date", validate="one_to_one")
    assert len(joined) == len(events) and joined.pre.lt(joined.date).all()
    if asset == "UK2Y":
        np.testing.assert_allclose(joined.gross, joined.daily_move, atol=1e-8)
        assert joined.entry.equals(joined.pre)
    else:
        assert joined.clock_sgt.equals(joined.release_sgt)
        joined = joined.drop(columns=["role", "failure", "reserve_index", "release_sgt", "asset"])
    # Reconcile prior weekly moves and trends against the original D07 main sample.
    ref = scan("events")
    ref = ref[ref.asset.eq(asset) & ref["sample"].str.endswith("All UK finals")].copy()
    ref["date"] = pd.to_datetime(ref.event)
    q = joined.loc[joined.era.eq("main")].merge(ref, on="date", suffixes=("", "_scan"),
                                               validate="one_to_one")
    assert len(q) == joined.era.eq("main").sum()
    for k in ("w", "ma50", "ma200"):
        np.testing.assert_allclose(q[k], q[k+"_scan"], atol=1e-8)
    return joined.drop(columns=["daily_move"]), current


def variants(asset, observed, placebo):
    x, ca = observed.revision_pp, observed.current_account_row
    cuts = [("up", x.gt(0)), ("up1", x.eq(.1)), ("up2", x.ge(.2)), ("flat", x.eq(0)),
            ("down", x.lt(0)), ("down1", x.eq(-.1)), ("down2", x.le(-.2))]
    flags = [("", x.notna(), "all"), ("_ca", ca, "same-time CA"), ("_no_ca", ~ca, "no CA row")]
    for name, size in cuts:
        for suffix, mask, detail in flags:
            yield evaluate(f"{asset.lower()}_{name}{suffix}", observed[size & mask], placebo,
                           direction=DIRECTIONS[asset], unit="bp" if asset == "UK2Y" else "%",
                           lag_days=7, description=f"{LABELS[asset]} / {name} / {detail}")


def payoff(results):
    """Payoff asymmetry and spread that would use up the unrounded mean gross return."""
    records = []
    for result in results:
        event = result.events
        if event.empty:
            continue
        for sample in ("is", "holdout", "main", "pre"):
            x = event[event.era.eq("main") if sample == "main" else event["sample"].eq(sample)]
            if x.empty:
                continue
            win = x.net[x.net > 0].mean()
            loss = -x.net[x.net < 0].mean()
            rate = x.direction.iloc[0] * x.gross.mean()
            be = rate / x.cost.mean() * (1.2 if "gross_pips" in x else 1.)
            records.append(dict(variant=x.variant.iloc[0], sample=sample, n=len(x),
                                win=win, abs_loss=loss,
                                payoff_ratio=win/loss if loss > 0 else np.nan,
                                gross_break_even=be, spread_unit="pips" if "gross_pips" in x else "bp"))
    export(pd.DataFrame(records), OUT / "payoff.csv")


def snapshot(current):
    rows = []
    for name, s in current.items():
        x = t12.price(name) if name != "EURGBP" else (t12.price("EURUSD")/t12.price("GBPUSD")).dropna()
        rows.append(dict(asset=name, date=s.pre, stale_days=(END-s.pre).days,
                         level=s.level, w_start=s.w_start, w=s.w, mean50=s.mean50, mean200=s.mean200,
                         mon14=x.at[pd.Timestamp("2026-12-14")], report=s.report, released=s.released,
                         net=s.net, rank=s.pctile))
    df = pd.DataFrame(rows)
    ref = scan("setup").set_index("asset").loc[df.asset]
    for key, other in (("level", "level"), ("w", "prior_five"), ("mon14", "monday_14_dec"),
                       ("net", "leveraged_funds"), ("rank", "three_year_rank")):
        np.testing.assert_allclose(df[key], ref[other], atol=1e-8, equal_nan=True)
    export(df, OUT / "state.csv")


def main():
    prepare()
    ledger = releases.releases()
    releases.calendar_now()
    events, controls = spot.batch(ledger)
    results, current = [], {}
    for asset in DIRECTIONS:
        if asset == "UK2Y":
            x, c = gilt(ledger)
        else:
            x, c = events[events.asset.eq(asset)], controls[controls.asset.eq(asset)]
        panel, current[asset] = join_state(asset, ledger, x)
        assert not c.date.isin(ledger.event).any()
        results.extend(variants(asset, panel, c))
        export(c, FOLDER / f"{asset}_controls.csv")
    assert len(results) == 63
    snapshot(current)
    payoff(results)
    summary = publish("i01", results)
    print(summary.loc[summary.variant.eq("eurgbp_up"),
                      ["sample", "n", "hits", "mean", "median", "t", "matched_rank", "shuffle_rank"]])


if __name__ == "__main__":
    main()
