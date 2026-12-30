# C32 | Curves, spreads and cross-market links

Read the [five-line verdict](verdict.md) and [failed claims](rejected.md). The [coverage and independent checks](completeness.md) separate missing evidence from negative results. The [protocol](frozen.md) and executable design were [committed before market replay](https://github.com/mayank201181/Claudemacrotrades/commit/ac78c7f307e1a3b92c0ea07f194fbfb9f9f507fd). The [earlier research](prior_research.csv) was scanned before the test. Its comparison column was filled after the study.

This is a historical research snapshot at 00:25:31 Singapore on 27 December 2026. No production reader, data publication, scheduled build or trading logic changes. Every raw cache stays outside the checkout.

## Reading the evidence

| File | Contents |
|---|---|
| [Watch](watch_candidates.json) | One item per active, current condition. The two historical arrays list completed cases on information dates. The grade on the card is the 20-session grade. `new_case=false` marks a repeat inside the exclusion window. Cards can share most dates. |
| [Today](today.json) | All screened conditions with the latest available information, validity, stale flags, observations and market metadata. A stale active condition is **excluded** from Watch. |
| [Study record](codex_research.json) | Compact headline in the requested research format. |
| [Tests](tests.csv) | Full comparison register including zero-count rows and the rejection explanation on every C and D. Filter by `signal`, `target` and `horizon`. |
| [Case ledger](dates.csv.gz) | One record per test and information date. `obs` is the source session. `entry` and `exit` are the response interval, or the first and last constituent endpoints for pools. `z` is the trigger reading. `y` is the response, `net` the oriented response after cost, `control` the matched gross median, `donors` the donor count, `rank` the centred test score and `legs` the number of contributing signals on that date. |
| [Thin samples](thin.csv) | Every eligible date where a single rule has 3–9 completed outcomes overall or in either era. A full-sample row may also appear in an era. |
| [Leg contributions](contributions.csv) | Same dates, clock, units and fixed weights as the spread comparison. Signed means sum to the mean gross change in the tested direction. `raw_median` is in the leg's native units. |
| [Elapsed auction path](auction_path.csv) | Change **from the prior close** through day 0 and each horizon. These are gross descriptions. Use [tests](tests.csv) for changes starting *after* publication. |
| [Shifts](placebo.csv) | Each shared circular offset, number of rows at least as extreme as observed and maximum absolute shifted statistic. The primary adjusted probabilities are in the tests table. |
| [Class omission](class_stress.csv) and [cuts](class_cut.csv) | Equal-date hit advantage in percentage points across comparable price changes and fresh multiplicity adjustments after excluding each class. No replacement trades for dropped legs. |
| [Market ledger](markets.csv) and [daily z](market_z.csv.gz) | Native coverage, range coverage, dates, release and staleness, floors and estimated friction. `_CBOE` and `_RANGE` are separate yield candles. `public_through` is the last observation available by the cut. `n` and `last` describe the fetched history. |
| [Contract switches](roll_dates.csv) | Estimated or explicit switch, bridge status and removal of the intersession change. A bridge keeps the same-contract move. Each line is a market/date, so the same expiry may appear in more than one series. |

`pre_` covers the start through 2018, `post_` starts in 2019. `anchors` is the number of qualifying, spaced signal dates before target availability on individual tests. `n` counts completed dates. `normal_n` counts possible outcomes including event dates. `median`, `normal` and `matched` are in original quotation units on single tests. Yield down means bonds up. For a pooled row all outcomes have first been oriented to the hypothesis. `sign` multiplies a move so a positive value favours that hypothesis. `cost` is the median estimated round trip. `net` is the median of individually costed outcomes. `hit` and `base_rate` are after-cost fractions above zero. `edge` subtracts the signed ordinary gross median from the net event median. `matched_edge` is the median paired difference. Subtracting reported medians will not in general reproduce it. `p` is the two-sided common-shift probability and `q` its full-family adjustment. A row with zero events has p = 1 by design.

The trigger column named `z` holds the signed scaled shock or level reading specified in the [protocol](frozen.md). Exceptions include the correlation at a zero crossing, the least severe normalised loss for a three-way fall, the HY shock when HY and VIX disagree, and MOVE's standardised level when the quantile condition holds. Observed histories preserve different exchange and publication calendars.

## Data trail

| Scope | Dated material | Checks and conventions |
|---|---|---|
| Core market tapes | [84 public receipts](market_receipts.csv) | [Overlap](overlap.csv), [clocks and costs](markets.csv), [loader](sources.py) |
| Currencies | [105 receipts](fx_receipts.csv) | [Clocks and archive conventions](fx_sources.md), [coverage](fx_coverage.csv), [date checks](fx_shift.csv) |
| Fuel, physical prices and contract months | [76 receipts](energy_receipts.csv) | [Deliveries and gaps](energy_sources.md), [rolls](roll_dates.csv) |
| Government auctions | [16 receipts](auction_receipts.csv) | [Tenor conventions](auction_sources.md), [independent calendar check](auction_crosscheck.csv), [coverage](auction_coverage.csv) |

Observations are from the 26 December 2026 UTC collection. The cutoff applies to observed sessions and information dates. Collection before the study used archive identity, calendar, bounds and coverage checks. Historical archives can include revised observations. Source links for quoted research and cost anchors are in [prior work](prior_research.csv) and the [freeze](frozen.md). Exact GitHub input revisions are pinned. No credential is used.

**Rates.** The main [sovereign readers](../../analogs/rates.py) verify US Treasury against H.15, parse Bank of England nominal spot nodes and join RBA F2 vintages. Use the [real-yield reader](../../hybrid/us_inflation.py) for Treasury 10y TIPS. Data are bp throughout the rate calculations. No par reconstruction is substituted for the UK zero. The RBA long end is approximated separately from four F16 nominal lines. The issued cash line or two-line interpolation is identified before computing changes.

- Japan combines [the pinned MoF input](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/jp/mof_jgb_yields.csv) with its dated update and earlier nominal cash benchmarks. See [release guidance](../../history/release_times.md). The two extra-long tenors can be measured as historical responses before publication, with their pre-auction inputs suppressed.
- Germany joins [Bundesbank Svensson files](https://github.com/NicoWob/bund-curve/tree/d504eb754b7e397a979a3757a0dcca940a11c5a4/data/bundesbank_curve) to [sovereign-rates](https://github.com/julesvntr/sovereign-rates/tree/620e74367c6b33fad541d4746fb05488abd1be48/docs/data/curves) after verifying the common decimals. Its Spain 10y is a daily transaction bucket. France joins a cash prefix to [archived French 10y observations](https://github.com/micka2000/vigie-dette-france/tree/384470432af5fe3c652fb78e6415d87a26214b50/data/csv). Source changes restart both French and Spanish histories. Italy stays on the daily cash benchmark. The bases are not duration- or coupon-matched.
- Rate OHLC are available as independent reference candles, with separate names and counts. Range feeds can differ in clock, composition and duration. The official changes always use their own closes.

**Equities, metals and volatility.** Unadjusted [C13](../c13/prices.py) OHLC are assigned to the local exchange date, with bounded candles and flat untraded bars removed. [Global Macro Pulse](https://github.com/DarshitSarda/Global_Macro_Pulse/tree/72e82880e2f2bcba8a46f4c1befe9dff2f46251a) supplies earlier benchmark and index histories, including MOVE. The named history is used through 13 March 2026. An ambiguous vendor ticker could extend it only after both frozen overlap checks. The historic comparison had 1,400 matches, short of the 1,500 minimum, so the extension was rejected before the second check. SX7P and the ETF proxy remain separate. The HSCEI–CSI comparison uses native listings. The S&P equal-weight index is the actual available index. The nine-pair USD series is a complete-case geometric basket.

**Credit.** Two snapshots of the ICE BofA US high yield option-adjusted spread, FRED BAMLH0A0HYM2, matched on 213 overlapping sessions within one bp. Restrict to S&P trading days. The later archive starts 26 December 2023. Last eligible observation 23 December 2026. A positive `hit` on risk or correlation statistics means only that the oriented statistic is positive. Absolute daily movement is positive by construction. Use its level and paired difference to assess magnitude.

## Reproduction

Python 3.12 on Linux. Run from the repository root. Keep an absolute, private working directory outside this checkout. The two historical objects supply the input files and C18's source manifest. These are read-only fetches.

```bash
git fetch --no-tags --depth=1 origin 7347b50e9ea982b251341c058608c93cbc1b2d0a
git fetch --no-tags --depth=1 origin 5ebdd803ee0c5f39d6aea6764f5180e471320acc
export WORK="$(mktemp -d)"
export OUT="$WORK/results"
python3.12 -m venv "$WORK/env"
. "$WORK/env/bin/activate"
python -m pip install -r research/c32/requirements.txt
python -m pytest -q research/c32
python -m research.c32.export --work "$WORK" --out "$OUT" --fetch
python -m research.c32.audit --work "$WORK" --out "$OUT"
python -m research.c32.charts --out "$OUT"
C32_OUTPUT="$OUT" python -m pytest -q research/c32/test_outputs.py
```

- For exact replay use the original external cache at `WORK` and omit `--fetch`. The four cache directories are `auctions`, `energy`, `fx` and `macro`. The run here was repeated in an isolated environment using the pinned requirements. No service access is necessary to validate the published tables with pytest.
- A new download is a source refresh. Rolling intraday windows, expired contract tickers, publisher changes and historical corrections can change the available sample or stop a download. Compare the receipt hashes first. Do not silently treat a refreshed dataset as this snapshot.
- The independent calculation is runnable directly with `python research/c32/independent.py "$WORK/macro"`. Use `--first-reading` for its unclarified version. [Independent comparison](independent_audit.csv) reports both readings versus the published values. To reproduce [numerical tie checks](precision_audit.json), also pass `--original` and an output directory generated from commit `e49a1b8` on the same cached inputs to the audit module.
- The CLI emits the numerical tables and screen. The audit and chart commands regenerate their respective outputs. The interpreted headline, earlier-research comparisons, written verdict, failure notes and coverage report refer to this fixed run.
