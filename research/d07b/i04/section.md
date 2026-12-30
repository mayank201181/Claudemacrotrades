# 4 · KOSPI after sustained foreign selling

**B · Lean toward a three-month equity rebound. Leave the won leg out.** From the tenth consecutive net sale, KOSPI gained over 60 sessions in all six held-out cases. The median net gain was **9.91%**. Delaying entry by one Seoul close preserved all six gains and a 9.66% median. The early sample is less persuasive. Its mean of 2.80% fell short of the 2.94% average for matched dates with the same weak trend.

[Overall grade and BH decision](../verdicts.md) · [Frozen rule](rules.md) · [All 12 tests](summary.csv) · [Event rows](events.csv) · [Drawdowns](path_risk.csv) · [Prior research](prior_research.csv)

## This week

At 03:00 UTC on 21 December 2026, the [last completed closes on 18 December](state.csv) were **5,150.48** for KOSPI in Seoul and **1,342.98** for USDKRW at 17:00 New York. The tenth sale came on 17 December at 5,153.66. Friday was sale 11 and the first delayed entry. Both signals qualified using the previous close against both moving averages. Another sale on Monday would extend this episode without creating a new entry.

- **Who is selling.** KRX foreign cash sales from 4–18 December reached KRW 12.18tn, above the prior maximum of 8.54tn across 16 comparable 11-day runs. Scale by turnover and the picture changes. Friday’s cumulative 6.72% compares with a 4.04% median and 8.04% maximum. Two of the six histories with turnover were at least as intense. At day 10, 7.27% exceeded seven of eight earlier observations. Daily selling slowed from KRW 425.9bn on Thursday to 267.5bn on Friday.
- **Positioning.** The [18 December KOSPI 200 report](https://github.com/yoonjb020927/krx-daily-report/blob/3f5696368d27b4b7036b32d51a58b90480f604a4/reports/20261218.md) shows 19,960 regular monthly puts and 48,271 calls traded. Put/call was 0.41 by volume and 1.02 by open interest, against [prior 252-session medians](derivatives.csv) of 1.07 and 1.70. Only one earlier session had a lower open-interest ratio. The ratios vary with expiry and do not identify who bought volatility. Inferring a market-wide short from cash sales would overstate the evidence.
- **Pain and invalidation.** A rebound would punish investors extrapolating the outflows, but some may already have upside exposure. Consensus and option prices are unverified. A fresh close below the 15 December streak low of 5,010.04 alongside renewed heavy sales would undercut the exhaustion thesis. The historical test has no stop.
- **Expression.** Consider a three-month 100%/110% KOSPI 200 call spread. Risk is the debit and maximum profit is 10% of starting spot less that debit. No premium is assumed. The historical test measures KOSPI cash, so the change of underlying, volatility and basis still need pricing. Three of the six winners drew down over 5% from a running high, including the entry mark.

![Net performance and peak-to-trough risk in the six held-out tenth-sale episodes](../charts/i04_korea.png)

## The first ten sales

The rule requires the prior Seoul close at or below both the 50- and 200-session means. Use the tenth sale once per streak, even if the next day brings a purchase. Equity returns start at the signal close or one Seoul close later. USDKRW starts at the same-date Fed H.10 New York noon fix. Count 20 or 60 subsequent marks on each asset’s own calendar. Both tables show **net returns (%)** in the stated direction. DD is gross peak-to-trough drawdown (%) through that horizon. Ranks M and S are held-out percentiles versus matched and shuffled dates, respectively.

| Entry · horizon | IS hits | Mean / median | HAC t | Held hits | Mean / median | HAC t | Ranks M / S | Held DD median / worst |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| KOSPI +20 | 9/14 (64%) | +1.34 / +1.59 | 0.91 | 5/6 (83%) | +5.22 / +4.18 | 2.04 | 98.5 / 99.3 | −5.75 / −8.39 |
| **KOSPI +60** | **11/14 (79%)** | **+2.80 / +4.08** | **0.73** | **6/6 (100%)** | **+15.76 / +9.91** | **3.29** | **100.0 / 100.0** | **−5.75 / −8.39** |
| KOSPI next close +20 | 10/14 (71%) | +2.59 / +2.69 | 1.73 | 4/6 (67%) | +6.91 / +4.41 | 1.34 | 100.0 / 99.8 | −5.00 / −8.14 |
| KOSPI next close +60 | 12/14 (86%) | +4.33 / +3.21 | 1.16 | 6/6 (100%) | +16.93 / +9.66 | 2.51 | 100.0 / 99.9 | −5.75 / −8.14 |
| Short USDKRW +20 | 7/13 (54%) | +0.78 / +0.62 | 0.96 | 4/6 (67%) | +0.95 / +1.92 | 0.87 | 88.3 / 90.0 | −2.35 / −3.89 |
| Short USDKRW +60 | 5/13 (38%) | +0.60 / −0.20 | 0.32 | 5/6 (83%) | +2.94 / +3.65 | 2.50 | 97.1 / 96.5 | −2.83 / −6.15 |

- **Two nulls.** The six disjoint held windows start between January 2016 and April 2025. The primary +15.76% mean beat all 1,000 draws in each [null](cells.csv), p = 0.001 each after rounding. Matched draws averaged +3.14%, with 6–18 non-events per calendar-month and weekday cell. Label shuffles averaged +0.50%. Both preserve the prior weak trend. [Counting all 2,047,032 matched sets](../null_audit.csv) yields a +3.00% average, none as high as the observed result. The one-sided HAC test against zero gives p = 0.0108 before adjustment.
- **Stability.** Removing the March 2020 recovery leaves +12.04% on average across five holdouts. Across all 20 episodes the +60 mean after dropping the best is +5.23%. Untrimmed means were +2.69% in the 2000s (8), +4.69% in the 2010s (8) and +18.68% in the 2020s (4). A down or flat prior week gave +6.95% (15), an up week +5.88% (5). The [trend table](trend_context.csv) shows the unfiltered sale checkpoints. The tested equity trend itself is fixed. [All sensitivity splits](robustness.csv)
- **Dependence.** The 15 December 2015 training path runs through 17 March 2016, overlapping the first holdout from 20 January. Within-sample HAC cannot remove that shared history. D07 also saw these years before choosing this question. The holdout and both nulls pass. The primary misses [joint BH](../variants.csv) at q = 0.1543. None of the 12 variants passes.
- **What would change the grade.** To reach A, new independent streaks need to pull q below 10% while preserving both passes and robustness. Losing the advantage over other weak-trend dates would cut the grade.
- **Tail risk.** The worst held-out drawdown was 8.39%. Across all 20 cases the 1 September 2008 signal lost 27.21% net by +60, with a 37.48% peak-to-trough fall and a 33.63% loss at the worst close relative to entry. H.10 has no fix on that signal date. The FX sample omits this crisis entry and shows only 10/19 gains over 60 fixes. Its favorable holdout offers weak grounds for adding unhedged KRW risk.

## D07’s separate eleventh-sale comparison

Reapply the moving-average condition at the end of day 10. This can change membership. The full sample reproduces D07’s 14/16 equity gains at +60 and +6.20% gross median, +6.18% net. Of the five holdout signals only four 60-session equity windows are disjoint. These are adjacent observations from the same streak process.

| Entry · horizon | IS hits | Mean / median | HAC t | Held hits | Mean / median | HAC t | Ranks M / S | Held DD median / worst |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| KOSPI +20 | 9/11 (82%) | +3.04 / +2.65 | 1.74 | 3/5 (60%) | +7.17 / +3.98 | 1.13 | 99.8 / 99.7 | −5.34 / −8.14 |
| KOSPI +60 | 9/11 (82%) | +3.66 / +5.73 | 0.75 | 5/5 (100%) | +14.42 / +9.48 | 1.70 | 100.0 / 99.9 | −7.51 / −8.20 |
| KOSPI next close +20 | 8/11 (73%) | +3.03 / +2.60 | 1.57 | 3/5 (60%) | +4.66 / +1.74 | 1.02 | 96.1 / 97.3 | −5.34 / −8.14 |
| KOSPI next close +60 | 8/11 (73%) | +3.61 / +4.71 | 0.73 | 5/5 (100%) | +11.65 / +7.22 | 1.76 | 100.0 / 99.2 | −7.51 / −8.20 |
| Short USDKRW +20 | 8/11 (73%) | +0.73 / +0.30 | 0.63 | 3/5 (60%) | +0.10 / +1.71 | 0.08 | 59.8 / 66.2 | −1.57 / −6.28 |
| Short USDKRW +60 | 4/11 (36%) | −1.66 / −0.65 | −0.47 | 4/5 (80%) | +2.58 / +3.60 | 2.89 | 97.1 / 95.7 | −2.72 / −8.40 |

## Evidence and limits

- **Prior work.** Chai-Anant and Ho document next-day continuation in Korean equities and FX after foreign purchases. Stock-level studies give mixed evidence across flow definitions and regimes. The [papers and code](prior_research.csv) do not establish a 60-session index reversal after consecutive sales.
- **Costs.** Each equity window pays 2 bp round trip, based on the [KOSPI 200 futures study’s assumption](https://raw.githubusercontent.com/sqine/kospi200-ga-strategy/4fd3c114163a8ae3841300bb010715e8c0d7d468/README.md). At Friday’s March 2027 KOSPI 200 futures close of 782.55, the [0.05-point increment](derivative_sources.csv) was 0.64 bp. The 2 bp budget covers about three such ticks. That is a scale check, with no measured historical spread series. Each short USDKRW window pays 10.5 bp, the midpoint of the 9–12 bp one-month NDF indication in [BIS table 3, 6 April 2004](https://www.bis.org/publications/markets-non-deliverable-forwards-asian-currencies_1.pdf). These are historical execution allowances. They exclude carry, roll, size impact and basis. The [provider’s collection code](https://github.com/jejukairos/ai-credit-risk-dashboard/blob/ac2f4c60f61f40f410d75dc7066c9c74aaad37a0/update.py#L1034-L1061) skips same-day flows before 15:40 Seoul. Give more weight to the delayed-entry check.
- **Clocks and completeness.** [KRX-only foreign net amounts](sources.csv) cover 5,419 consecutive cash sessions from 3 January 2005 through 18 December 2026. The [shared receipts](../code/market_sources.csv) identify the Naver index panel and Fed archive. H.10 ends on 11 December, stale by 7 calendar days against the last completed NY close. The FX state uses the separate 17:00 NY hourly bar. [Friday’s derivatives comparison](../code/i04/positioning.py) was added for current context only and does not enter any test. H.10 history never uses a substituted mark. [Coverage](coverage.csv) · [Excluded windows](exclusions.csv)

### Sources wanted

Earlier daily KRX-only investor classifications, release timestamps and contemporary executable spreads. Direct KRX and Bank of Korea ECOS access is outside the allowlist. The [earlier-history search](extension_search.csv) found no usable pre-2005 daily panel. The BIS paper’s earlier aggregate results cannot reconstruct sale streaks. Yahoo’s historical KOSPI 200 request returned no dated daily bars. The derivatives figures use the separate dated KRX report. [Search log](search.csv) records NBER 403, SSRN 500, the obsolete BIS search path 404 and an empty repository (409).

## Reproduction

From `research/d07b`, use the shared Python environment and prepared D07 panels. The [acquisition script](../code/i04/acquire.py) verifies the frozen rule at [f89fbb9](https://github.com/mayank201181/Claudemacrotrades/commit/f89fbb95081369caed3101b9466c378390c80861), Git blob `d284a18d51ce612786b7b50023c136e1db7cbee7`. [The study](../code/i04/study.py) checks every included start, end and gross return against [D07](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/t03_events.csv). [Independent checks](../code/i04/check.py) can run without the raw cache by omitting `--cache`.

```bash
python code/i04/acquire.py
python code/i04/study.py
python code/i04/chart.py
python code/i04/check.py --cache
```
