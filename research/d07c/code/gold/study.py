"""Run with the D07b shared market cache. See gold/README.md for exact paths."""
import numpy as np
import pandas as pd

from common import states
from i03 import gold as d07b
from i03.exact_gold import matched_counts
from inference import evaluate

import grid
import inputs
import payoff
import survey
from t11 import april as april_marks


def archive_controls(result, controls):
    """Small finite support for a network-independent exact held-null check."""
    events = result.events.query("sample == 'holdout'")
    pools = []
    for bucket in result.cells.query("sample == 'holdout' and null == 'matched'").itertuples():
        keep = (controls.stratum.eq(bucket.stratum) & (controls.entry.dt.year >= events.entry.dt.year.min())
                & controls.entry.dt.month.eq(bucket.month) & controls.entry.dt.weekday.eq(bucket.weekday))
        cell = controls.loc[keep, ["entry", "exit", "stratum", "gross", "cost"]].copy()
        assert len(cell) == bucket.non_events
        cell["weekday"] = bucket.weekday
        cell["needed"] = bucket.events
        cell["net"] = cell.gross - cell.cost
        cell["overlap"] = [((events.entry <= end) & (events.exit >= start)).any()
                           for start, end in zip(cell.entry, cell.exit, strict=True)]
        pools.append(cell)
    inputs.save(pd.concat(pools, ignore_index=True), "matched_cells.csv.gz")


def archive_april(annual, chain):
    fixed = annual[["entry", "exit", "year_end", "bp63", "fixed_hour", "fixed_gross", "fixed_cost"]].copy()
    for idx in fixed.index[fixed.fixed_hour.notna()]:
        row = fixed.loc[idx]
        marks, hour, contract = april_marks(chain, row.entry.year, (row.entry, row.year_end, row.exit))
        assert hour == row.fixed_hour
        fixed.loc[idx, ["contract", "initial", "final"]] = [contract, marks[0], marks[2]]
    inputs.save(fixed, "fixed_contract.csv")


def reference(panels, chain, fee):
    """Re-run the published primary, same matched/shuffled draws and exact finite tail."""
    prices, rates = panels["Gold"], panels["US10R"]
    history = states("Gold", local=True)
    history["rv20_pct"] = np.log(prices).diff().rolling(20).std() * np.sqrt(252) * 100
    annual = d07b.season(prices, history, rates, chain, "main", 2000, 2025, fee)
    d07b.replicate(annual)
    payoff.current(d07b.current(history, prices, rates), panels)
    controls = d07b.controls(prices, annual, chain, fee)
    up = annual[annual.bp63 > 0]
    result = evaluate(grid.PRIMARY, d07b.series(up), d07b.series(controls),
                      direction=1, unit="%", lag_days=60, description="GC through January")
    exact, _ = matched_counts(annual, result)
    old = pd.read_csv(inputs.PREV / "matched_exact.csv")
    pd.testing.assert_frame_equal(exact, old, check_dtype=False, rtol=1.e-10)
    tested = result.summary.query("sample != 'pre'")
    original = pd.read_csv(inputs.PREV / "summary.csv").query("variant == @grid.PRIMARY and sample != 'pre'")
    for field in ["n", "mean", "median", "t", "p", "matched_p", "shuffle_p", "matched_rank", "shuffle_rank"]:
        np.testing.assert_allclose(tested[field], original[field], rtol=1.e-10)
    inputs.save(exact, "matched_exact.csv")
    inputs.save(tested, "primary.csv")
    inputs.save(result.robustness, "robustness.csv.gz")
    archive_controls(result, controls)
    archive_april(annual, chain)
    fixed = up.dropna(subset=["fixed_gross", "fixed_cost"])
    record = grid.register("gold_up63_april", "roll_check", "GC_April", fixed.entry.dt.year,
                           fixed.fixed_gross - fixed.fixed_cost, comparison="up")
    return annual, history, record


def pretests(table):
    """No historical proxy is reused as a fresh holdout."""
    rows = []
    for name, field, first, last in [("early", "pg_bp63", 1969, 1974),
                                     ("pgdp", "pg_bp63", 1975, 1999),
                                     ("cpi10", "cpi10_bp63", 1992, 1999)]:
        frame = table[table.year.between(first, last)]
        for tag, mask in [("up", frame[field] > 0), ("other", frame[field] <= 0),
                          ("all", frame[field].notna())]:
            group = frame[mask]
            rows.append(grid.register(f"gold_pre_{name}_{tag}", "historical", "LondonPM",
                                      group.year, group.pm_net_pct, pre=True, comparison=tag))
        if name == "pgdp":
            fixed = frame[(frame[field] > 0) & frame.april_net_pct.notna()]
            rows.append(grid.register("gold_pre_pgdp_april", "historical", "GC_April", fixed.year,
                                      fixed.april_net_pct, pre=True, comparison="up"))
    fitted = table[(table.year == 1999) & (table.tips_bp63 > 0)]
    rows.append(grid.register("gold_pre_fitted1999", "historical", "LondonPM", fitted.year,
                              fitted.pm_net_pct, pre=True, comparison="up"))
    return rows


def main():
    panels, chain = inputs.load()
    fee = inputs.market_gold.round_trip()
    annual, state, april = reference(panels, chain, fee)
    early = survey.earlier(panels, chain)
    wins = grid.windows(panels["Gold"], panels["US10R"], state, 2 * fee)
    variants = grid.sweep(wins)
    grid.plateau(variants)
    grid.filter_check(wins, early)
    payoff.paths(panels["Gold"], annual)
    variants.append(april)
    variants.extend(pretests(early))
    variants.extend(survey.longer_checks(early))
    variants.extend(payoff.transfer(panels, annual, fee))
    variants.extend(payoff.options(panels, annual))
    results = pd.DataFrame(variants)
    assert results.variant.is_unique and results.primary.sum() == 1
    assert results.p_for_bh.between(0, 1).all()
    inputs.save(results, "variants.csv.gz")
    print(f"Gold • {len(results):,} registered variants, {int((results.n >= 3).sum()):,} with ≥3 held events")


if __name__ == "__main__":
    main()
