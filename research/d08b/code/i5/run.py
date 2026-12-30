"""Rebuild the price and funding checks. See README for public pins and external cache."""
from __future__ import annotations

import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import os

import numpy as np
import pandas as pd

from economics import funding, live_basis, live_dates, print_cost
from inference import N, SEED, build, infer, ledger
from inputs import HERE, FREEZE, PROJECT, market
from plot import plot


def show(value, places=2):
    if not np.isfinite(value):
        return "—"
    n = Decimal(str(round(value, 9))).quantize(Decimal(10) ** -places, rounding=ROUND_HALF_UP)
    return f"{n:+.{places}f}".replace("-", "−")


def table(cuts, groups):
    lines = ["| Price test, bp | n | Hit | Median | Mean | Cluster t |",
             "|---|---:|---:|---:|---:|---:|"]
    for key, group, title in groups:
        r = cuts.loc[(cuts.variant == key) & (cuts.split == group)].iloc[0]
        lines.append(f"| {title} | {r.n} | {r.hit_pct:.0f}% | {show(r.median_bp)} | "
                     f"{show(r.mean_bp)} | {show(r.t_cluster)} |")
    return "\n".join(lines)


def report(variants, cuts, events, costs, spreads, basis, info, grade):
    v = variants.set_index("variant")
    a, nx = v.loc["annual"], v.loc["next_close"]
    hold = cuts.loc[(cuts.variant == "annual") & (cuts.split == "holdout")].iloc[0]
    last = costs.iloc[-1]
    budget = last.fixed_proxy_bp
    cash_lo, cash_hi = last.cash_cost_per_3_price_bp, last.cash_cost_per_4_5_price_bp
    swap = spreads.iloc[0].roll_full_spread_bp
    current = basis.iloc[-1]
    hold_fixed = costs.loc[costs.report.isin(events.loc[
        (events.variant == "annual") & (events.split == "holdout"), "event"]), "fixed_proxy_bp"].mean()
    main = table(cuts, [
        ("annual", "fit", "Annual · fit 2017–22"),
        ("annual", "holdout", "Annual · holdout 2023 and 2025"),
        ("annual", "all", "Annual · all"),
        ("annual", "drop best", "Without 2022"),
        ("broad_5_20", "all", "D08 including green-only report"),
        ("quarterly", "March", "March update"),
        ("quarterly", "September", "September update"),
        ("next_close", "all", "D0 one session later"),
        ("same_isin", "all", "Same Bund ISIN at noon"),
        ("bobl", "all", "5y German transfer"),
        ("oat", "all", "10y French transfer")])
    reg = v.loc["annual_less_quarterly"]
    c = cuts.loc[cuts.variant == "annual"].set_index("split")
    scoring = ("The proxy passes holdout direction and pooled BH." if grade == "B" else
               "Only the holdout direction passes.")
    section = f"""## 5. Bund · keep the original bond on the ticket

**{grade} on the price proxy. Pass without a firm borrow.** Both selected holdout windows worked on rolling benchmarks, averaging {show(hold.mean_bp)} bp. Keeping the same Bund at noon against the daily swap reduces that to {show(hold_fixed)} bp. The 2025 window alone falls from {show(last.rolling_proxy_bp)} to {show(budget)} bp. The January successor yielded {last.successor_gap_bp:.2f} bp more at exit. A benchmark switch can manufacture most of that year’s apparent gain.

- **21 Dec close** put the late Bund at {current.late_pct:.3f}% and 10y six-month Euribor swap at {current.swap_pct:.4f}%, a {show(current.swap_less_late_bp)} bp swap-minus-Bund indication. [Clock check](code/i5/marks.csv) shows a 2.55 bp widening from 17 Dec. Pairing noon cash with that same daily swap gives 2.63 bp of narrowing instead. The ECB’s expected 25 bp hike came after the noon mark on 17 Dec. Dealer consensus on issuance and package positioning are unobserved.
- **Conditional clock.** A 17 Dec 09:38 UTC report put the 2027 plan at €596bn. If that date is D0, enter 28 Dec and exit 20 Jan at 16:00 Frankfurt. Short the then-benchmark 10y, currently 3% Aug 2036 (DE000BU2Z072), against a once-DV01-matched receiver. Keep both legs through the scheduled 6 Jan €5.5bn new Bund. Skip if the official time or joint calendar invalidates those dates, either quote is missing or borrow is undocumented. A squeeze in collateral is the risk.

{main}

![Bund cheapening by report, fixed-ISIN checks and date controls](charts/i5.png)

**Zero verified packages.** [Report coverage](code/i5/coverage.csv) supplies six aggregate annual plans in 2016–25. The 2019 story named only a green bond. Official first-publication times and same-instrument 16:00 closes are unverified. We use report dates and D08 prices. Positive bp mean cash yields rose relative to swaps between +5 and +20. Annual less six [explicit quarterly updates](code/i5/events.csv) averaged {show(reg.observed_bp)} bp. June had no verified quarterly date.

| Date checks | Shuffle p | Matched p | Reselected p |
|---|---:|---:|---:|
| Annual | {a.p_shuffled:.3f} | {a.p_matched:.3f}¹ | {a.p_selected:.3f} |
| Selected two-event tail | {info['hold_shuffled']:.3f} | {info['hold_matched']:.3f} | — |
| Annual less quarterly | {reg.p_shuffled:.3f} | {reg.p_matched:.3f}¹ | {reg.p_selected:.3f} |
| D0 one session later | {nx.p_shuffled:.3f} | {nx.p_matched:.3f}¹ | {nx.p_selected:.3f} |
| Same ISIN, noon | {v.loc['same_isin','p_shuffled']:.3f} | {v.loc['same_isin','p_matched']:.3f}¹ | {v.loc['same_isin','p_selected']:.3f} |

¹ **No independent matched pass.** Only 2016, 2018 and 2024 supply December controls, with at most four disjoint windows for six slots. Reusing them gives a {show(a.matched_mean_bp)} bp baseline. Missing news does not establish absence of a plan. Matched calendar draws in 2000–15 averaged {show(info['pre_mean'])} bp, without verified announcement dates. The original scan saw the tail. [Reselection](code/i5/variants.csv) covers {len(variants) - 1} variants including the two record dates and D08’s alternative clocks. Pooled BH also counts the separate two-event tail.

- **[Robustness](code/i5/splits.csv)** shows {show(c.loc['2010s','mean_bp'])} bp in the 2010s (1) and {show(c.loc['2020s','mean_bp'])} bp in the 2020s (5). Prior-week widening and narrowing gave {show(c.loc['week up','mean_bp'])} (2) and {show(c.loc['week down or flat','mean_bp'])} (4). Above and below the trailing 20-session spread mean gave {show(c.loc['trend up','mean_bp'])} (4) and {show(c.loc['trend down or flat','mean_bp'])} (2).
- **[Costs](code/i5/README.md)** overwhelm the last same-bond margin under a historical stress. The 2025 break-even all-in drag was {budget:.3f} bp. A 2014–15 cash spread sensitivity gives {cash_lo:.2f}–{cash_hi:.2f} bp per DV01. The DTCC-based swap spread cost estimate adds {swap:.2f} bp. [Indicative carry](code/i5/funding.csv) was {show(last.carry_scale_bp)} bp using 1.96% German collateral and 2.1395% six-month Euribor period averages. These are scale estimates. No executable net result.
- **[Prior research](prior_research.csv)** links supply and balance-sheet costs to compression. It leaves the delayed German trade unresolved. {scoring} Upgrade with fresh, independently matched events retaining gains after bond borrow and execution.
- **Sources wanted.** Finanzagentur’s first releases and joint-market calendars outside the allowlist, June and pre-2016 dates, paired 16:00 quotes, fees, same-swap close-outs and term ISIN specials. The ECB daily Euribor query had no series. Bank of England swap-liquidity research returned HTTP 403. [Dated sources](code/i5/sources.csv)
"""
    (HERE / "section.md").write_text(section, encoding="utf-8")
    summary = dict(topic="Bund cheapening after the annual financing outlook",
                   headline=(f"Two selected holdouts averaged {show(hold.mean_bp)} bp on rolling marks. "
                             f"Keeping the original Bund left {show(budget)} bp in 2025 before costs."),
                   n=int(a.n), caveat=("Report dates and asynchronous marks. No documented borrow, paired "
                                        "16:00 quotes or independent matched pass."),
                   assets=["Bund10Y", "EUR10YMinusBund"], as_of="2026-12-21", grade=grade,
                   holdout=f"2/2 · mean {show(hold.mean_bp)} bp gross proxy",
                   null_rank=f"{a.shuffled_rank_pct:.1f}% · selection p {a.p_selected:.3f}",
                   state=f"28 Dec conditional · {show(current.swap_less_late_bp)} bp · no borrow quote",
                   pm=f"Pass. The 2025 same-bond move of {budget:.3f} bp barely covers swap costs.")
    (HERE / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")


def run():
    work = Path(os.environ["D08B_WORK"]).resolve() / "i5"
    work.mkdir(parents=True, exist_ok=True)
    df, covers, fixed, cache = market(work)
    dates = live_dates(df)
    planned, day, tests = build(df, covers, fixed)
    events, cuts = ledger(df, day, tests, planned)
    variants, matches, draws, info = infer(df, day, tests)
    costs, spreads = funding(df, events, fixed, cache), print_cost(cache)
    basis = live_basis(df, cache)
    assert len(variants) == 22 and variants.iloc[0].role == "primary"
    assert np.isclose(variants.iloc[0].observed_bp, 38.57 / 6)
    assert events.loc[events.variant == "annual", "split"].tolist() == ["fit"] * 4 + ["holdout"] * 2
    assert len(draws) == N and variants.null_wins.sum() == N
    assert (variants.iloc[0].matching == "with replacement" and info["pre_mode"] == "disjoint")
    assert np.isclose(costs.iloc[-1].fixed_proxy_bp, .715)
    assert np.isclose(basis.iloc[-1].swap_less_noon_bp, 12.14)
    assert np.isclose(basis.iloc[1].swap_less_noon_bp, 14.774)
    assert np.isclose(spreads.iloc[0].roll_full_spread_bp, .552886, atol=1e-5)
    # An additional, transparent BH entry for the selected two-event tail.
    # It is a nested sensitivity, never eligible to win the full-sample search.
    hold = cuts.loc[(cuts.variant == "annual") & (cuts.split == "holdout")].iloc[0]
    h = draws.holdout_bp
    matched = draws.holdout_matched_bp
    extra = dict(variant="annual_holdout", role="test", n=int(hold.n),
                 p_shuffled=info["hold_shuffled"], p_matched=info["hold_matched"],
                 observed_bp=hold.mean_bp, shuffled_mean_bp=h.mean(), shuffled_std_bp=h.std(),
                 shuffled_rank_pct=100 * (h.round(9) < round(hold.mean_bp, 9)).mean(),
                 matched_mean_bp=matched.mean(),
                 matched_min=matches.loc[matches.variant == "annual_holdout", "matches"].min(),
                 matching=info["hold_mode"], n_subtracted=0, scope="Selected tail, separate BH check",
                 entry=5, exit=20, source="DE")
    variants = pd.concat([variants, pd.DataFrame([extra])], ignore_index=True)
    for name, table in [("variants", variants), ("events", events), ("splits", cuts),
                        ("matches", matches), ("nulls", draws), ("funding", costs),
                        ("swap_cost", spreads), ("marks", basis)]:
        table.to_csv(HERE / (name + ".csv"), index=False, float_format="%.12g")
    info.update(seed=SEED, draws=N, rule_commit=FREEZE, strict_packages=0,
                projected_2_5_20=dates, weights="Unit entry DV01, gross spread changes")
    (HERE / "checks.json").write_text(json.dumps(info, indent=2, allow_nan=False) + "\n")
    plot(events, costs, draws)
    # The report's grade applies to the measured proxy only. The pooled pass is
    # verified independently by assemble.py after all six families are included.
    report(variants, cuts, events, costs, spreads, basis, info, grade="B")
    print("Bund primary", variants.iloc[0][["n", "p_shuffled", "p_matched", "p_selected"]].to_dict())


if __name__ == "__main__":
    run()
