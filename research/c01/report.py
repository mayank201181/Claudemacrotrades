"""Render the research note exclusively from frozen tables. No new trials or payoff calculations."""
from __future__ import annotations
import argparse
import math
from pathlib import Path
import numpy as np
import pandas as pd

from design import ASSETS, FAMILY, HERE, HORIZONS, KEY, SPLITS, csv, load_json, read
from summaries import open_tables


def fmt(v, precision=4):
    if not np.isfinite(v):
        return "—"
    if abs(v)<.5*10**(-precision):
        return f"{0:.{precision}f}"
    return f"{v:+.{precision}f}".replace("-","−")


def table(names, rows):
    return "\n".join(["| " + " | ".join(map(str,x)) + " |"
                      for x in [names, ["---"]+["---:"]*(len(names)-1), *rows]])


def count(n):
    return f"{int(n):,}"


def render(root,directory):
    datasets, labels = open_tables(root,directory)
    manifest = load_json(directory/"manifest.json")
    med = read(directory/"medians.csv", dtype={"h":str})
    counts = read(directory/"label_counts.csv", dtype={"h":str})
    gate = read(directory/"gate_counts.csv").set_index("step")
    coverage = read(directory/"coverage.csv")
    contracts = read(directory/"contracts.csv")
    sparse = read(directory/"redteam_sparse.csv").set_index("split").loc["holdout"]
    checks = read(directory/"checks.csv")
    comparison = read(directory/"comparison.csv")
    candidates = read(directory/"candidates.csv")
    reports = read(directory/"redteam_candidates.csv.gz")
    sample = read(directory/"replication_sample.csv")
    watch = reports[reports.label=="WATCH"]
    holdout = datasets["holdout"]
    conditional = holdout.regime.ne("all")
    selected = holdout.loc[labels.candidate]
    selected_rw = selected[selected.rw_p<.1]
    directions = read(directory/"directions.csv")
    ntrials = len(holdout)
    grid = counts.iloc[0]
    total = grid.trials
    allcount = manifest["unconditional_controls"]
    names = {"TSMOM":"TSMOM","Trend":"5/35 states","Carry":"FX carry",
             "Reversal":"5-day reversal","Positioning":"CFTC positioning"}
    family_order = list(names)
    def median(split="holdout",scope="conditional",family="ALL",h="ALL",regime="ALL"):
        a=med[(med.split==split)&(med.scope==scope)&(med.family==family)&(med.h==str(h))&
              (med.asset_class=="ALL")&(med.variant=="ALL")&(med.regime==regime)]
        assert len(a)==1
        return a.iloc[0]
    def label(family="ALL",group="ALL"):
        z=counts[(counts.family==family)&(counts.asset_class==group)&(counts.h=="ALL")&
                 (counts.variant=="ALL")&(counts.regime=="ALL")]
        assert len(z)==1
        return z.iloc[0]
    hmed = median()
    hbase = median(scope="baseline")
    chosen = median(scope="candidates")
    rows=[]
    for f in family_order:
        delta = [fmt(median(family=f,h=h).median_delta_atr) for h in HORIZONS]
        base = [fmt(median(scope="baseline",family=f,h=h).median_ev_net,3) for h in HORIZONS]
        z=label(family=f)
        rows.append([names[f],*delta," / ".join(base),count(z.candidates_with_holdout),
                     count(z["WATCH"]),count(z["PASS"])])
    by_signal = table(["Family","Δ ATR 5d","Δ ATR 20d","Δ ATR 60d","Unconditional net R, 5 / 20 / 60d",
                       "Candidates observed","WATCH","PASS"],rows)
    rows=[]
    for s,title in zip(SPLITS,("IS","Validation","Holdout")):
        for scope,group in [("grid","All keys"),("conditional","Conditional"),("candidates","Locked candidates")]:
            m=median(s,scope)
            rows.append([title+" · "+group,count(m.observed),fmt(m.median_atr_mean),
                         fmt(m.median_matched_control_atr),fmt(m.median_delta_atr),
                         fmt(m.median_ev_net),fmt(m.median_delta_ev)])
    decay = table(["Sample","Measured","Mean return, ATR","Matched mean, ATR","Δ ATR","Net EV, R","Δ EV, R"],rows)
    by_class=[]
    for group in [*ASSETS,"ALL"]:
        q=label(group=group)
        by_class.append([group,count(q.trials),count(q.all_three),count(q.unobserved),count(q.candidates),
                         *[count(q[k]) for k in ["PASS","ISOLATED","WATCH","REGIME-ONLY","NO EDGE"]]])
    label_table=table(["Class","Conditional keys","All splits","Never observed","Candidates",
                       "PASS","ISOLATED","WATCH","REGIME-ONLY","NO EDGE"],by_class)
    by_regime=[]
    for k,name in [("growth_us","US growth"), ("growth_oecd","OECD growth"),("inflation","US inflation"),
                   ("quad_us","US quadrant"), ("quad_oecd","OECD quadrant"), ("fed","Fed"),
                   ("dollar","Dollar"), ("vix","VIX")]:
        r=median(regime=k)
        by_regime.append([name,count(r.observed),count(r.n30),fmt(r.median_delta_atr),fmt(r.median_delta_ev),
                          count(r.rw10),count(r.bh10)])
    regime_table=table(["Partition","Observed","n ≥ 30","Δ ATR","Δ net R","RW < .10","q < .10"],by_regime)
    step=["IS and validation net EV > 0","Observed in holdout","Holdout net EV > 0",
          "Positive Δ ATR","At least 30 entries","Both placebos above 95th percentile",
          "Romano–Wolf p < .10","BH q < .10","Signed deflated Sharpe > 0","Pool breadth if applicable"]
    gates=table(["Cumulative gate","Remaining","Condition alone among candidates"],
                [[k,count(x.remaining),count(x.meets_alone_among_candidates)] for k,x in zip(step,gate.itertuples())])
    feed = coverage[coverage.bar_type=="ohlc"]
    actual = holdout[holdout.n.gt(0) & ~holdout.asset.str.startswith("@")]
    support=actual.asset.nunique()
    rates = coverage.loc[coverage.bar_type.eq("close-only"),"asset"].tolist()
    fx = coverage[coverage.asset_class.eq("FX")]
    omitted = coverage[coverage.bar_type.eq("unavailable")].asset.tolist()
    threshold = int(math.floor(ntrials/(manifest["draws"]+1)/.1))+1
    raw_floor = holdout.p_raw.min()
    watch_rows = len(watch)
    total_checks = len(read(directory/"redteam_checks.csv"))
    prior = (HERE/"prior.md").read_text().strip()
    label_code = labels.label.value_counts()
    known_clip = read(root / "fx/cleaning_log.csv")
    shock = known_clip.query('action == "quarantine" and asset in ["EURCHF","USDCHF"]')
    common_shock = pd.to_datetime(shock.date).dt.date.astype(str).mode().iat[0]
    min_q = holdout.q.min()
    p95=gate.loc["both_p95","remaining"]
    for family in family_order:
        assert label(family=family)["PASS"]==0
    assert label_code.get("ISOLATED",0)==0 and gate.loc["rw","remaining"]==0
    # Only presentation is conditional on what the sealed run found.
    note=f"""# C01 | Does a macro regime improve the same signal?

**NO EDGE under the frozen gate.** {count(grid['PASS'])} PASS and {count(grid['ISOLATED'])} ISOLATED across {count(total)} conditional keys. Among {count(hmed.observed)} with holdout observations, median incremental return was **{fmt(hmed.median_delta_atr)} ATR** and the change in stopped net EV was **{fmt(hmed.median_delta_ev)}R**. Of {count(chosen.observed)} measured candidates, {count(p95)} cleared the economic, count and placebo screens. **None of those cleared Romano–Wolf.**

{prior}

## Holdout results

The primary estimate is the return of the conditioned signal minus the same signal over all eligible dates. A positive trade expectancy alone can reflect the unconditional signal. A positive increment alone can still leave a loss.

{by_signal}

Each horizon column is a median of **within-key differences** in net unstopped returns. The R column reports the median stopped expectancy for the standalone, unconditioned keys. These different endpoints cannot be subtracted. All observed cells count once in their respective medians, including class pools. The trial counts are in [medians.csv](medians.csv), down to family, variant, class and horizon. No portfolio return is implied.

- **Reversal had small positive median increments at all three horizons.** The median unconditioned stopped EV was negative at all three. Conditional stopped EV remained negative at {", ".join(fmt(median(family="Reversal",h=h).median_ev_net,3)+"R" for h in HORIZONS)} in horizon order.
- **Carry had the clearest absolute versus incremental distinction.** Unconditional medians were positive across horizons. Conditioning failed to improve the median forward outcome at any horizon. This measures spot response to the rate differential and excludes forward points.
- **5/35 accounts for {count(label(family="Trend")["WATCH"])} of {count(watch_rows)} WATCH labels.** Those counts are correlated across buckets and horizons. Only {count(watch.increment_positive_in_three_splits.sum())} of all WATCH keys improved the unstopped return in each of the three splits, and {count(watch.raw_count_below_30.sum())} had fewer than 30 holdout entries. WATCH is a sign and median check, with no familywise discovery claim.

### How much survived selection?

{decay}

Table entries are medians of cell estimates. The matched control uses the same underlying instruments, side rules and horizon as the cell. The median of paired differences can differ from the difference of medians. The full grid includes unconditional rows, where Δ is identically zero. The candidates were selected on both development samples. The decline to {fmt(chosen.median_ev_net)}R in the holdout is the relevant comparison. {count(len(candidates)-chosen.observed)} candidates had no eligible holdout observations. They could not qualify.

### Does any partition add information?

{regime_table}

The US and OECD quadrants are separate growth × US CPI splits. The OECD aggregate stopped updating near the start of the holdout. Its small early subsample is compared with the full unconditional history by construction. This invites calendar-composition effects. The class pools use paired constituent sets within a split, but membership can change over time.

### Why no finding clears the gate

{gates}

- **No candidate passed both the regime placebo and Romano–Wolf.** The {count(len(selected_rw))} candidates that passed RW on Δ alone all missed the regime-label placebo's 95th percentile. Their highest percentile was {selected_rw.pct_a.max():.2f}. The {count(p95)} that met both placebo hurdles and the preceding gates all failed RW. The result therefore does not depend on the interpretation of a positive deflated Sharpe.
- **The group tests look stronger than the individual candidates.** Of {count(sparse.rw_below_10pct)} conditioned keys below .10 on RW across the full holdout grid, {count(sparse.rw_below_10pct_n_below_30)} had fewer than 30 entries. Hansen SPA rejected at .10 in {count(sparse.significant_spa_groups)} of {count(sparse.positive_spa_max_groups)} class × family groups. In {count(sparse.sparse_significant_spa_groups)} of those groups a maximizing key had fewer than 30 trades. These are group maxima over absolute controls and incremental tests, without the candidate screen. They do not identify which model generalizes. A singleton's centered bucket influence is zero even though its matched control can vary, so sparse studentized maxima can be misleading. See [SPA](spa.csv) and [sparse-sample audit](redteam_sparse.csv).
- **BH also lacked resolution.** The smallest holdout q was {min_q:.4f}. The plus-one Monte Carlo p floor was 1/{manifest["draws"]+1:,}. {count((holdout.p_raw==raw_floor).sum())} keys hit it. At that p, a rank of at least {count(threshold)} is needed for q below .10 with {count(ntrials)} trials. Higher ranks at larger p also failed. Small samples with effective counts below 30 contributed {sparse.dispersion_share_n_eff_below_30:.1%} of the cross-trial Sharpe dispersion used for deflation. This is evidence against declaring a robust edge under these gates. It cannot establish that the true effect is exactly zero.
- The {count(hbase.observed)} measured unconditional controls had median net EV of {fmt(hbase.median_ev_net)}R. Of those, {count(hbase.rw10)} passed RW on net stopped EV and {count(hbase.bh10)} passed BH. The [candidate audit](redteam_candidates.csv.gz) gives the failed gates for every locked candidate.

## Labels and denominator

{label_table}

Of the {count(grid["NO EDGE"])} NO EDGE keys, **{count(grid["NO EDGE fully observed"])} had observations in all three splits**. {count(grid.unobserved)} had none in any split. The latter are explicit coverage failures. All counts include pooled keys. Unavailable histories have no economic interpretation. [Label detail](labels.csv.gz) preserves measured split count and [counts](label_counts.csv) separate unobserved from partially observed keys.

- PASS requires the positive IS and validation screen and the full holdout gate above. A market PASS without a confirming class PASS is ISOLATED. Class confirmation requires two or more members. A one-member pool cannot corroborate its constituent.
- WATCH requires positive stopped EV in all three splits and both holdout placebo percentiles above 50, falling short of PASS. REGIME-ONLY describes a unique bucket × split meeting positive EV and increment, 30 entries and both 95th percentiles within an otherwise observed regime partition. Higher labels take precedence. Remaining conditional rows are NO EDGE. BASELINE identifies the separate controls.

## Protocol and data

- **{count(ntrials)} trials per split** = {count(total)} conditional keys + {count(allcount)} unconditional controls. The total includes {count(manifest["pooled_cells"])} pooled keys and every empty key. {count(manifest["split_measurements"])} cell × split rows. The same hypotheses were measured three times. No additional directions, regime intersections or tuned parameters. [Frozen definitions](definitions.md) · [Grid](grid.csv) · [Manifest](manifest.json).
- Cutoff **{manifest["cutoff_utc"]}**. The latest complete US and FX session was {fx["last"].max()} and Asian closes run to {feed["last"].max()}. Observed histories begin {feed["first"].min()} or later. {count(len(feed))} of {count(len(coverage))} series had OHLC, {count(support)} supplied holdout observations. [Coverage](coverage.csv) includes actual bounds, split counts, long gaps and A49 comparisons. [Cleaning](cleaning.csv) counts exclusions and retained large moves.
- IS through 2014 determines the common orientation for each 5/35 state, asset and horizon. Explicitly signed momentum, reversal, carry and positioning rules keep their mandated sign. The 2015–2021 validation tier is recorded, with all positive IS and validation pairs admitted to the candidate file. Locked holdout from 2022 through the cutoff. No expiry crosses a boundary. Signal history can cross one.
- Each asset uses its own close and backward UTC release joins. Growth uses first-available OECD editions and a full publication month lag. CPI uses headline NSA releases and exact month offsets. A Fed hold is an unchanged decision. DXY and VIX are admitted at 17:00 New York. Old CLI editions generally have month precision. Historical Fed intraday times sometimes use 16:00 New York as a conservative proxy. [Macro evidence](macro_notes.md).
- G10 rates and KRW use official or BIS rates, with announcement timing from public records including [InterestRateDecision.com](https://interestratedecision.com/). [Policy evidence](policy_notes.md). Positioning uses direct non-commercial futures only, 156 consecutive report weeks, available on the next trading date after release. Scheduled holidays, shutdowns and revisions are reflected where documented. [CFTC](cot_notes.md) · [contract list](contracts.csv).
- Next accepted open through close at 5, 20 or 60 observed sessions. Wilder ATR20 is fixed at t. The stopped trade exits at the first close through 1.5 ATR, with actual overshoot. A rise in yield is positive. Changes are reported in bp for yields and percentage points otherwise. The A33 round trip applies once to {count(coverage.cost_quote.notna().sum())} mapped instruments. {count(coverage.fallback_atr.notna().sum())} other inventory rows use the documented A49 ATR fallback where tradable. No carry accrual, dividends, roll adjustment or financing correction. [Cost map](../../technicals/a33_cost_map.csv).
- Each cell has {manifest["draws"]:,} regime permutations in 63-session blocks and {manifest["draws"]:,} matched random-date sets without replacement, preserving direction counts by volatility tercile. Overlap is handled with a synchronized stationary bootstrap on weekday influences with mean block 63. RW and BH use all keys within each split. DSR uses {count(ntrials)} trials and the signed score above zero. Both z and its CDF are reported. All inputs to the statistics are pre-cost or post-cost as specified in [definitions](definitions.md).

## Verification and files

**{count(checks.status.eq("PASS").sum())}/{count(len(checks))} checks passed.** The definitions and candidate receipts predate their first outcomes. One holdout launch, no rerun. The two raw builds used separate input trees, separate development simulations and separate holdout aggregation of the same immutable payoff tape. Each independent estimator rebuilt all {count(watch_rows)} WATCH keys plus {count(len(sample))} random keys, {count(manifest["holdout_runs"][0]["verified_keys"])} distinct holdout keys. The maximum discrepancy in the replica comparison was {comparison.max_abs.max():.3g}. The red team ran {count(total_checks)} checks, including a gate challenge for every candidate.

- [Checks](checks.csv) · [Rebuild hashes](rebuild.csv) · [Replications](comparison.csv) · [Statistical audit](stat_checks.csv) · [Timing traces](clock_audit.csv) · [Red-team findings](redteam_notes.md).
- Full [IS](cells_is.csv.gz) and [validation](cells_validation.csv.gz) tables, [IS orientation](directions.csv), [precommitted candidates](candidates.csv) and [candidate holdout results](cells_holdout.csv.gz) with paired controls. Only the requested aggregate summaries and exact current lookups expose additional holdout statistics. [Reading guide and replay commands](README.md).
- [Current regimes](current_regime.csv) and [current signal base rates](current_signals.csv) are separate information-only exports. Optional desk data were used solely to check current availability. No desk-derived input entered a test.

## UNFINISHED and limits

- **No remaining grid job.** Missing observations remain missing. Only US10Y supplied genuine yield OHLC. {", ".join(rates)} have close-only states. {", ".join(omitted)} lacked an eligible benchmark. Rates have no independent class breadth. Investing.com and RBNZ are `source_blocked`. [Yield sources](yields_notes.md).
- The strict FX roll leaves USDKRW below the volatility warm-up. Long interruptions reset all price windows. The inherited range guard quarantined the {common_shock} session on EURCHF and USDCHF. Moves over missing sessions, roughly simultaneous FX close and next open, an assumed DXY final-print clock and stitched commodity contracts limit the fill and tail interpretation. [FX exceptions](fx_notes.md).
- No comparable CNH or SGD policy target. JPY policy gaps and an unverified late NZD update stay missing. {count((~contracts.eligible_history).sum())} of {count(len(contracts))} direct CFTC contracts never supplied 156 consecutive observations. The regulator has no complete historical release list. Earlier delays and some publication times remain estimates. Later silent source corrections cannot be ruled out.
- Downloaded public source files stay outside Git. The [source hashes](sources.csv.gz) identify the snapshot. Replaying retained bytes is deterministic. A new public download can reflect upstream revisions or a shifted hourly window.
"""
    (directory/"study.md").write_text(note,encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--directory",type=Path,default=HERE)
    render(**vars(p.parse_args()))
