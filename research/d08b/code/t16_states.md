[D08 scan evidence](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t16_states.md) · [Frozen rule 3](../rules.md) · [All verdicts](../verdicts.md) · [Variant register](i4/variants.csv)

## 4. US 10y · the 5% recross falls inside an existing window

**C · Pass on a fresh buy.** The [Treasury close](../code/i4/sources.csv) rose from 4.98% on 18 Dec to 5.02% on 21 Dec. The prior close sat below its 50-mark mean (5.0112%) and above its 200 (4.6789%). On the continuous signal clock, the 1 Dec cross at 5.06% blocks re-entry. Its 2 Dec entry proxy at 5.07% was +5.0 bp at D+14, down from +23.0 bp. D+20 projects to 30 Dec, subject to actual CMT prints. If the 1 Dec trade was skipped, the recross qualifies for 22 Dec at 15:30 NY (13:00 if an early close is announced). Missing execution legs cancel entry. The rule has no price stop.

- **Positioning.** Leveraged funds were net short 2.539m 10y futures, at the 1.6th percentile over three years ([CFTC](../code/positioning.csv), 16 Dec, released 18 Dec, positions stale by 5 days versus the close). A squeeze would hurt shorts, though cash-futures basis hedges can inflate that net. At 5% alone the median gain was +8.0 bp against up to 15 bp adverse on closes.
- **What was known.** [Fed work](../prior_research.csv) links the 2023 move through 5% to term premium and the reversal partly to changing rate expectations. Treasury auction cycles also move on-the-run premia. Neither establishes incremental value from the round number.

**Measurement.** A positive bp result means yields fell from D+1 to the indicated CMT mark. This approximates the gain per DV01. Of 18 original-era triggers, eight overlapped and one remains open. The same nine completed signals enter both horizons. No trade had verified same-CUSIP bid, offer, fees and financing. The latest three were visible in D08, so the holdout is contaminated.

| Sample | n | +12 hit | Median | Mean | t | +20 hit | Median | Mean | t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1962–89 | 5 | 20% | −4.0 | −6.2 | −1.26 | 20% | 0.0 | −4.6 | −0.75 |
| Fit · 2003–08 | 6 | 67% | +8.5 | +5.0 | 0.88 | 83% | +8.5 | +7.3 | 1.50 |
| **Holdout · 2023–26** | 3 | 100% | +25.0 | +18.0 | 2.24 | 100% | +26.0 | +24.0 | 2.75 |
| Original era · 1990+ | 9 | 78% | +13.0 | +9.3 | 1.93 | 89% | +13.0 | +12.9 | 2.63 |
| Other rises · all | 142 | 64% | +7.0 | +5.0 | 2.11 | 62% | +8.0 | +5.8 | 1.65 |
| Other rises · spaced | 35 | 63% | +9.0 | +5.2 | 1.79 | 60% | +7.0 | +3.4 | 0.85 |
| Placebo · +15 bp | 6 | 67% | +3.0 | +4.8 | 0.56 | 50% | −5.5 | −2.7 | −0.33 |
| 5y · same rule | 7 | 43% | −2.0 | +1.7 | 0.30 | 71% | +7.0 | +4.1 | 0.37 |

Both controls require an upward day, the same mixed trend, no round cross and prior yields of 3.75–5.75%. The all-days benchmark has 24 overlapping-window clusters at +20. Spacing through +20 leaves 35 trades. Each level below counts only retained signals in its own pooled grid.

| Round | n | +12 mean | +20 mean | Placebo | n | +12 mean | +20 mean |
|---|---:|---:|---:|---|---:|---:|---:|
| 4.00% | 2 | −2.00 | +5.00 | 4.15% | 4 | +10.00 | −3.50 |
| 4.50% | 4 | +18.50 | +20.25 | 4.65% | 0 | — | — |
| 5.00% | 3 | +4.67 | +8.33 | 5.15% | 2 | −5.50 | −1.00 |
| 5.50% | 0 | — | — | 5.65% | 0 | — | — |

![Completed 10y signals and paths after the four 5% crossings](../charts/i4.png)

- **Selection.** At +20 the full mean beat 87.2% of 1,000 disjoint date shuffles (p 0.129). The final three draw slots alone gave p 0.062 against the holdout. There was just one joint assignment matching those three dates. Repeating the best of 16 full-period comparisons gave p 0.756. Shifting the wider [D08 search](../code/i4/scan_menu.csv) together gave p 0.962 across 286 distinct windows and groups.
- **Matching.** Exact weekday, calendar month and trend controls exist separately for all nine, but the two October slots conflict. Across 216 maximum assignments only 8/9 can be matched without overlap. The average gap was +9.5 bp. Removing controls sharing any signal exposure leaves 5/9 and +4.3 bp. No full-support pass.
- **Concentration.** Drop the best event and +20 averages +9.8 bp. Exclude 4.50% and it falls to +7.0, close to the +5.8 all-days control. The 2000s supplied the entire fit and the 2020s the entire holdout. Prior-week up versus flat/down gave +18.5/+11.3 bp (n = 2, 7). Rising versus non-rising prior 50-mark mean gave +16.1/+1.5 bp (n = 7, 2). Earlier history had one win and two flats. The 5y transfer averaged −14.8 bp in fit and +29.3 in holdout.
- **Execution.** Gross +20 break-even drag was +12.9 bp per entry DV01, just +7.1 bp incremental to other rises. [Treasury Fig. 4.7](https://home.treasury.gov/system/files/276/joint-staff-report-the-us-treasury-market-on-10-15-2014.pdf#page=72) suggests about 4.5/256 price points round trip, 8/256 stressed, or 0.22/0.39 bp on model DV01. Indicative par accrual less effective fed funds averaged +0.90 bp. Financing is unsecured here. Actual repo, roll effects, fees and fills remain unmeasured.
- **Upgrade** if independent signals outside 4.50% beat fully matched controls after selection and BH with the same issue priced at both ends.

**Sources wanted.** Archived benchmark quotes at 15:30 NY and 13:00 on announced early closes, issue repo and fees. Treasury CMT uses indicative inputs around 15:30. FRED returned 503 for SOFR, DFF and CMT cross-checks. NBER PDFs returned 403 and two Federal Reserve liquidity article links returned 404. [Source log](../code/i4/sources.csv) · [Events and skips](../code/i4/events.csv) · [All splits](../code/i4/diagnostics.csv) · [Nulls](../code/i4/variants.csv) · [Method](../code/i4/README.md)
