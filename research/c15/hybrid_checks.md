# Two conditional Hybrid reversals

**The rates result is mostly a 2007–08 observation. The other reversal depends on energy exposures around US payrolls.** Both are worth a look under the [original criteria](design.md). Neither supplies 20 dates that pass even the initial filters of today's desk. These are post-scan checks on two distinct samples that retained a reversal both after equal weighting by date and against daily starts in the same state.

All entries have an **up** strike on the measured leg. A negative return in its own quote is a reversal. The 500-draw percentile uses the common displacement over the three horizons. The lower row for each case starts at the following session's close with a fresh holding period and volatility estimate. Dates and counts are unchanged at all three horizons.

| Sample and entry | n / dates | 2d / 5d / 10d medians, σ | 5d by date | 5d halves | Shuffle percentile | C13 direction across horizons |
| --- | ---: | --- | ---: | --- | ---: | --- |
| High rates volatility, archived | 37 / 27 | −0.784 / −1.041 / −0.931 | −1.023 | −1.273 / −1.023 | 100.0 | Reversal |
| Following close | 37 / 27 | −0.825 / −0.706 / −0.784 | −0.706 | −0.833 / −0.706 | 100.0 | Reversal |
| Low FX volatility, archived | 33 / 22 | −0.603 / −0.751 / −0.892 | −0.659 | −0.768 / −0.751 | 99.8 | Reversal |
| Following close | 33 / 22 | −0.408 / −0.330 / −0.876 | −0.291 | −0.217 / −0.330 | 96.0 | Mixed |

## High US 10y realised volatility with a peer turn

**11260 · cut 54 · i5.** Joint DROP, score 60 to below 75, leg B in bp. All 37 contracts have a three-month tenor. The measured yield or slope remains above its five-day average while a positively correlated peer has turned down. Leaders include rates, equities, FX and oil. The 211 other observations in this state have a five-session median of −0.238σ.

- **Exposure.** There are 26 US Treasury yields, six euro two-year yields and one UK ten-year yield. The remaining four are US 2s30s or 5s30s, measured long minus short. The 33 outright yields account for 25 of the 29 declines. Seven observations rose and one was flat. Declines averaged −1.37σ against +0.57σ for rises, before carry and costs.
- **Concentration.** There are 32 distinct market-dates and 13 groups of overlapping ten-session exposures. Their median five-day result with each group weighted once is −1.082σ. The second half begins on **24 March 2008**. Of the 37 observations, 29 come from 2007–08 and just one falls after 2015, a rise in December 2019. The two halves provide little evidence across cycles.
- **Instability.** The delayed five-day result just clears the ordinary lower quartile of −0.691σ and sits inside the high-volatility range starting at −0.724σ. In the adjacent 75–90 score band the same test has 43 observations on 36 dates, median +0.094σ. Its C13 read is nothing at every horizon.
- **Availability.** Sixteen rows pass the current initial Hybrid screen. Requiring same-day observations and entries leaves **13 rows on nine dates**, in just three overlapping groups through 12 January 2009. Gold or GLD is the other leg in 12. The rate reaction is worth tracking prospectively on a fresh peer turn, especially outside this gold-heavy cluster.

## Low G10 realised FX volatility with policy data alone

**11234 · cut 49 · e2.** Joint EXTREME LOW, score 60 to below 75, leg A in percent. All are one-month contracts. Every recorded catalyst here points to **US payrolls**. Fifteen releases and 15 overlapping exposure groups sit behind the 22 entry dates. The median across release medians is −0.466σ. In 13 observations the release was more than five weekdays away, outside a simple five-weekday attribution window.

- **Composition.** None of the measured legs are FX. Eighteen are WTI, Brent, natural gas or USO. Seventeen of those fell, compared with five of 15 other readings. Excluding those energy markets flips the five-session median to +0.442σ on just 11 dates. The eight post-2015 observations are confined to five dates. The last entry is 29 January 2020.
- **Definition.** The exact test requires the other six catalysts to be measured and absent. It leaves 293 comparators at +0.166σ and 1,060 observations outside both arms. Allow other catalysts and the positive sample expands to 475 on 247 dates with median −0.153σ, inside the ordinary range. The exact test has only three observations at 75 or higher in this state.
- **Availability.** Six rows meet the correlation-change test, five of which contain a volatility index. One survives the current initial screen. A live calendar item alone cannot establish the exact historical condition.

## Audit

Run `python -m research.c15.hybrid_checks "$ROOT"` after the two leg grids, daily tapes and permutations. [The script](hybrid_checks.py) verifies the original entries, risk and all three outcomes, then replays the [C13 pair screen](../c13/hybrid.py) on the 49 pairs and relevant dates. All 70 recorded scores, directions, target roles and publication slots match. The [C11 filter](../../attention/hybrid.py) excludes related and volatility-index pairs and requires the absolute excess-joint change to explain at least half the absolute joint change for these signals. These counts precede shortlist balance, desk ranking and live evidence checks.

In `results/hybrid_checks/`, `cases.csv` records derived outcomes, peer or calendar dates and screen flags. Episodes combine transitively overlapping windows across markets through the original ten-session exit, including touching dates. They can remain economically correlated. `neighbors.csv` covers the other bands and terciles with both catalyst definitions. `timing.csv` uses the original parent reference and permutation tickets. Every delayed start remains in the same market-year. `residual` retains the original exits and risk with one fewer session, so it has no full-horizon null.
