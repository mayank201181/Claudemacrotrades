# Japan | When the MoF buys yen

**2.38% / 12.25% / 22.55% in 1 / 5 / 10 sessions** from the 2026-12-16 17:00 New York bid of **162.171**. Five-session odds peak at **17.75% near 163.49**. I would use the level to rank risk and discount the absolute odds. In regime A, the model forecast 7.67% on average against 3.36% realised. [Today and all scenarios](today.md)

## PRIOR RESEARCH

[Ito and Ito–Yabu](prior_research.csv) find both pace and deviations from a long-run reference matter. Frenkel et al. link large operations to implicit targets. Neither validates a rolling maximum as a defended strike. Fatum–Hutchison group operations. Chen–Watanabe–Yabu address intraday endogeneity, while Beine et al. and Kim–Le study secrecy. BIS and IMF flag carry and rates confounds. NLI reads spring 2026 as slow level defence. Esaka–Fujii find greater persistence after coordinated summer action. The New York Fed confirms US Treasury participation.

## Where the risk sits

- Spot is 0.74% below **163.384**, the highest pre-purchase mark in two years. The five-session move of +0.70% is 2.47 daily standard deviations at 4.51% realised vol. A slow-looking move qualifies as fast under the literal rule.
- **The hump is mechanical.** Replacing only the last mark raises annualised vol from 5.64% at the peak to 8.09% at 165.0. Its negative coefficient outweighs the price effect. The local level slope remains positive. No reason to reduce tail protection above the peak. [Decomposition](redteam_curve.csv)
- [Money markets](https://www.newsquawk.com/headlines/preview-boj-rate-decision-scheduled-for-friday-18th-december-2026-anytime-after-0230gmt2130est) implied 97% for a hike by the 17 Dec 15:26 Singapore preview. [All 70 surveyed](https://www.investing.com/news/economy-news/boj-to-raise-rates-in-december-and-twice-more-to-reach-2-next-year-reuters-poll-5077661) expected +25 bp to 1.5%. [USDJPY at 15:38 Singapore](https://fx.minkabu.jp/news/387447) showed 7.50 one-week vol and -1.46 one-month 25Δ risk reversal favouring JPY calls.
- [CME leveraged funds](https://www.cftc.gov/files/dea/cotarchives/2026/futures/financial_lf121426.htm) sold a net 20,240 contracts to reach 20,884 short JPY on 2026-12-14, released 17 Dec. Net was more long JPY than 72.6% of three-year readings. This is fresh selling without an extreme short. A yen selloff on weak guidance would test the line. Sustained yen strength would remove that setup.

## Desk reconciliation and timing

**18/751 recovered** by carrying every weekday, excluding purchase-day origins and counting the unfinished tail as quiet. Literal observed Yahoo gives 25/756, including 7 purchase-day hits. With weekly √5 scaling, the carried version gives near 16/123 vs 11/109, near-fast 4/16 vs 1/19, near-slow 12/107 vs 10/90 and fast away from the line 0/40 vs 0/40. The original price tape and exact treatment of speed are unknown. [Convention bridge](desk_bridge.csv) · [Exact independent match on 9,086 sessions](reconciliation.csv)

On certified NY observations since 2022, near is **16/111** against **9/632** elsewhere. First-day-only near hits reduce to 15 overlapping windows around **3 starts**. The gap exceeds all 1,000 shuffled histories. BoJ ±2 captures 4/6 starts against 15.5% shuffled, upper-tail p=0.012. These are timing associations. [Placebo](placebo.csv) · [Buckets](buckets.csv)

## Annual walk-forward | 2011–26

A covers each purchase close and the following 365 calendar days. B includes every session. A has no eligible test rows before 2022. Each cell gives Brier / log loss, lower is better. **n = episodes**, shown as hit blocks / all blocks. Day counts overlap.

| Sample · sessions | Hits/days | n | Base | Level | Full |
|---|---:|---:|---:|---:|---:|
| A · 1 | 10/747 | 5/6 | 0.01346 / 0.0765 | 0.01345 / 0.0755 | 0.01130 / 0.0506 |
| A · 5 | 25/743 | 5/6 | 0.03585 / 0.1728 | 0.03619 / 0.1710 | 0.03172 / 0.1256 |
| A · 10 | 40/738 | 5/6 | 0.05928 / 0.2513 | 0.05945 / 0.2460 | 0.05540 / 0.1972 |
| B · 1 | 13/4091 | 6/6 | 0.00318 / 0.0223 | 0.00311 / 0.0188 | 0.00276 / 0.0138 |
| B · 5 | 40/4087 | 6/6 | 0.00978 / 0.0581 | 0.00950 / 0.0486 | 0.00907 / 0.0428 |
| B · 10 | 70/4082 | 6/6 | 0.01707 / 0.0910 | 0.01623 / 0.0741 | 0.01653 / 0.0689 |

- **Five sessions in A.** Time since purchase is USEFUL over level. Both speeds, realised vol, BoJ and US dates are COIN FLIP. Each gap alone is COIN FLIP against base in A. The standardised distance is USEFUL in B. The full A change in Brier versus level has a 90% block range of [-0.0134, +0.0032]. [All verdicts](verdicts.csv)
- **Calibration is fragile.** In the 10–20% forecast band, 3/84 windows hit, all from one episode. Dropping one block at a time gives 9.34%–13.83% now. Fitting only 2022 onward gives 0.42% with 5 hit episodes. January 1992 alone contributes 63/122 positive training windows. [Calibration](calibration.csv) · [Refits](current_sensitivity.csv)
- **Publication matters.** A assumes prompt recognition. Waiting for quarterly dates leaves zero hits across 567 windows. Published-date B gives 7.63% today and loses to base out of sample. On B days with a disclosed line the near advantage remains 5.72 points. [Red team](redteam.md)
- **Warnings.** GDELT was inaccessible. [Katayama on 11 Dec](https://www.mof.go.jp/public_relations/conference/my20261211.html) puts the separate MoF/FSA proxy in tier 3. Its five-session A hit rate was 14/80 (4 episodes), yet adding it to level scored DEAD on matched data. [Coverage](coverage.csv) · [Warning leads](warning_hits.csv)

## After intervention

[Six modern episodes](episodes.csv) had median day-one, five- and ten-session lows of -2.63%, -3.40% and -3.70%. Median closes at 5/10/20 were -2.96% / -1.59% / -1.68%. Day ten retained 88% of the first close move and 60% of the first trough. There was only one firmer-guidance episode and no nearby hike, leaving no direct hike comparison. [Splits](episode_splits.csv) · [Intraday clocks](intraday.csv)

[MoF](operations.csv) bought on 45 days across 12 episodes. [1991–2011 selling](yen_selling.csv) covered 321 days, 23 episodes and ¥80.90tn. H.10 noon marks precede 2015, then NY 17:00 bars. Two 1992 lows use separately flagged, approximate supplemental ranges. [Protocol](definitions.md) · [Replay and limitations](README.md)
