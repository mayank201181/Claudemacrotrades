[D08 scan evidence](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t09_evidence.md) · [Frozen rule 6](../rules.md) · [All verdicts](../verdicts.md) · [Variant register](i5/variants.csv)

## 5. Bund · keep the original bond on the ticket

**B on the price proxy. Pass without a firm borrow.** Both selected holdout windows worked on rolling benchmarks, averaging +7.05 bp. Keeping the same Bund at noon against the daily swap reduces that to +5.42 bp. The 2025 window alone falls from +5.40 to +0.72 bp. The January successor yielded 3.98 bp more at exit. A benchmark switch can manufacture most of that year’s apparent gain.

- **21 Dec close** put the late Bund at 3.201% and 10y six-month Euribor swap at 3.3209%, a +11.99 bp swap-minus-Bund indication. [Clock check](../code/i5/marks.csv) shows a 2.55 bp widening from 17 Dec. Pairing noon cash with that same daily swap gives 2.63 bp of narrowing instead. The ECB’s expected 25 bp hike came after the noon mark on 17 Dec. Dealer consensus on issuance and package positioning are unobserved.
- **Conditional clock.** A 17 Dec 09:38 UTC report put the 2027 plan at €596bn. If that date is D0, enter 28 Dec and exit 20 Jan at 16:00 Frankfurt. Short the then-benchmark 10y, currently 3% Aug 2036 (DE000BU2Z072), against a once-DV01-matched receiver. Keep both legs through the scheduled 6 Jan €5.5bn new Bund. Skip if the official time or joint calendar invalidates those dates, either quote is missing or borrow is undocumented. A squeeze in collateral is the risk.

| Price test, bp | n | Hit | Median | Mean | Cluster t |
|---|---:|---:|---:|---:|---:|
| Annual · fit 2017–22 | 4 | 75% | +6.59 | +6.12 | +2.41 |
| Annual · holdout 2023 and 2025 | 2 | 100% | +7.05 | +7.05 | +4.27 |
| Annual · all | 6 | 83% | +6.59 | +6.43 | +3.85 |
| Without 2022 | 5 | 80% | +6.07 | +5.35 | +3.42 |
| D08 including green-only report | 7 | 86% | +6.07 | +5.62 | +3.46 |
| March update | 4 | 50% | −2.28 | −3.01 | −0.95 |
| September update | 2 | 50% | −0.21 | −0.21 | −0.15 |
| D0 one session later | 6 | 83% | +5.14 | +4.65 | +3.84 |
| Same Bund ISIN at noon | 3 | 100% | +10.13 | +9.20 | +1.98 |
| 5y German transfer | 5 | 80% | +3.50 | +4.60 | +2.42 |
| 10y French transfer | 6 | 50% | +3.29 | +3.26 | +1.54 |

![Bund cheapening by report, fixed-ISIN checks and date controls](../charts/i5.png)

**Zero verified packages.** [Report coverage](../code/i5/coverage.csv) supplies six aggregate annual plans in 2016–25. The 2019 story named only a green bond. Official first-publication times and same-instrument 16:00 closes are unverified. We use report dates and D08 prices. Positive bp mean cash yields rose relative to swaps between +5 and +20. Annual less six [explicit quarterly updates](../code/i5/events.csv) averaged +8.51 bp. June had no verified quarterly date.

| Date checks | Shuffle p | Matched p | Reselected p |
|---|---:|---:|---:|
| Annual | 0.004 | 0.030¹ | 0.044 |
| Selected two-event tail | 0.019 | 0.001 | — |
| Annual less quarterly | 0.006 | 0.032¹ | 0.057 |
| D0 one session later | 0.021 | 0.319¹ | 0.212 |
| Same ISIN, noon | 0.028 | 0.001¹ | 0.241 |

¹ **No independent matched pass.** Only 2016, 2018 and 2024 supply December controls, with at most four disjoint windows for six slots. Reusing them gives a +3.34 bp baseline. Missing news does not establish absence of a plan. Matched calendar draws in 2000–15 averaged +2.62 bp, without verified announcement dates. The original scan saw the tail. [Reselection](../code/i5/variants.csv) covers 22 variants including the two record dates and D08’s alternative clocks. Pooled BH also counts the separate two-event tail.

- **[Robustness](../code/i5/splits.csv)** shows +6.07 bp in the 2010s (1) and +6.50 bp in the 2020s (5). Prior-week widening and narrowing gave +6.25 (2) and +6.52 (4). Above and below the trailing 20-session spread mean gave +7.59 (4) and +4.10 (2).
- **[Costs](../code/i5/README.md)** overwhelm the last same-bond margin under a historical stress. The 2025 break-even all-in drag was 0.715 bp. A 2014–15 cash spread sensitivity gives 0.37–0.55 bp per DV01. The DTCC-based swap spread cost estimate adds 0.55 bp. [Indicative carry](../code/i5/funding.csv) was −0.03 bp using 1.96% German collateral and 2.1395% six-month Euribor period averages. These are scale estimates. No executable net result.
- **[Prior research](../prior_research.csv)** links supply and balance-sheet costs to compression. It leaves the delayed German trade unresolved. The proxy passes holdout direction and pooled BH. Upgrade with fresh, independently matched events retaining gains after bond borrow and execution.
- **Sources wanted.** Finanzagentur’s first releases and joint-market calendars outside the allowlist, June and pre-2016 dates, paired 16:00 quotes, fees, same-swap close-outs and term ISIN specials. The ECB daily Euribor query had no series. Bank of England swap-liquidity research returned HTTP 403. [Dated sources](../code/i5/sources.csv)
