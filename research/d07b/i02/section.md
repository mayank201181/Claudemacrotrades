# 2 · DXY after a high that rates explain poorly

**D · Pass on the fade.** Friday 18 December triggered it. Shorting DXY from T+2 through T+10 made **30.4 bp** on average in sample and lost **28.0 bp** in the holdout. The six-currency 17:00 New York replica lost **27.8 bp** and long EURUSD lost **24.6 bp** over the same held dates. Each also lost before costs. The standard error of 40.1 bp gives little reason to reverse the trade on this evidence.

- **The trigger.** On Wednesday 16 December 2026 DXY closed at **106.62**, up 2.965% over 21 sessions. US minus the equal-weight euro area, Japan, UK and Canada 2y spread widened 8.07 bp. The three-year fit through 16 November attributed +0.537 percentage points, **18.1%** of the price move, to rates. Another 3.08 bp of widening at that slope and dollar gain would have met the 25% exclusion threshold. A low share can reflect other persistent drivers. It puts no fair-value target on the dollar.
- **Two clocks.** Friday 18 December was T+2. The daily index marked **106.29** and the 17:00 NY hour ended at **106.441**, with EURUSD **1.06689**. The late indication was 16.8 bp below the daily invalidation level. Wednesday's late mark was 106.592. The stop uses the **first daily print above 106.62**, never the late reference or an intraday touch. Friday’s entry remains unscored until the scheduled exit. [Dated levels and model](current.csv)
- **Where positioning hurts.** CFTC leveraged funds on 16 December, public by the 18 December NY cut, were short **79,224** CME EUR contracts, just below the first percentile over three years. ICE DX was long **1,386** at the 67th percentile. EUR upside is the obvious squeeze, but a short-euro crowd alone does not time the reversal. These are futures positions. A survey or option-implied consensus for this conditional return was unavailable.
- **Risk.** For the tested short to +10, average winner/loss was **0.94×** with 8/20 winners. A closing stop cut the worst loss from 341 to 136 bp and turned three eventual winners into losses. The stopped payoff rose to **1.75×** with only **5/20** winners versus **36.4%** required at that payout. Of the 13 breaches, the median overshoot was **23.8 bp** and the worst **85.9 bp**. The price gap to the trigger understates potential loss. [Payoff and stop statistics](risk.csv)
- **What would change the grade.** A new, separate set of runs with a positive net mean and median would clear the first hurdle. Both nulls, multiple testing and robustness would still need to pass for A.

![Mean net returns turn negative at both horizons. The right panel links each of the 20 held returns to its exit on the first fresh daily high, if any.](../charts/i02.png)

## What failed

The [frozen rule](rules.md) reproduces the [D07 signal](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/t06.py) at every 52-week high. Of 215 highs, 126 had a signed spread contribution below 25% and 65 closed lower at T+2. There were 64 complete T+10 windows and 63 at T+20. The primary T+10 test covers 44 training dates from 4 July 2005 to 7 March 2022 and 20 held dates from 18 April 2022 to 23 November 2026. Those 20 came from **five runs**, with at most ten disjoint windows. The latest run's two completed +10 fades lost 126 and 110 bp.

| Daily short, T+2 to T+10 | Net hits | Mean bp | Median bp | HAC SE bp | t | Matched rank | Shuffled rank |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| In sample | 28/44 | +30.4 | +44.6 | 38.8 | +0.78 | 98.3 | 98.8 |
| Holdout | 8/20 | −28.0 | −40.7 | 40.1 | −0.70 | 37.8 | 28.7 |
| Combined | 36/64 | +12.1 | +28.7 | 29.4 | +0.41 | 92.8 | 92.9 |

Both nulls retain the lower T+2 requirement. The first draws from eligible non-events matched on T's weekday and month. The second shuffles labels over eligible dates. On 1,000 draws apiece the holdout one-sided p values were **0.622** and **0.713**. The holdout HAC p was **0.753** under the [common protocol](../rules.md). The primary has q = 1.00 and none of the 20 variants survives [global BH at 10%](../variants.csv). This retrospective split measures instability in a hypothesis selected from the original full scan.

### Twenty registered variants

Enter on DXY T+2. The numbered exits count sessions from T. DXY dates determine both legs' exits unless marked **FX dates**, where the EURUSD exit uses its own calendar. DXY and the basket are short. EURUSD is long. The 17:00 NY variants keep the original daily signal. **Hit** means positive net P&L. Figures give hits/n and rate, then **mean / median in bp / HAC t**. Ranks are holdout matched / shuffled percentiles, higher favours the fade. W/L is mean win divided by absolute mean loss in the holdout.

#### Scheduled exits

| Instrument and exit | In-sample hit | Mean / med / t | Holdout hit | Mean / med / t | Ranks | W/L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Daily DXY +10 | 28/44 · 64% | +30.4 / +44.6 / +0.78 | 8/20 · 40% | −28.0 / −40.7 / −0.70 | 37.8 / 28.7 | 0.94 |
| 17:00 basket +10 | 26/44 · 59% | +28.0 / +39.8 / +0.73 | 8/20 · 40% | −27.8 / −34.8 / −0.69 | 37.3 / 34.6 | 0.95 |
| 17:00 EURUSD +10 | 26/44 · 59% | +39.5 / +58.6 / +0.86 | 8/20 · 40% | −24.6 / −27.4 / −0.62 | 38.9 / 27.8 | 0.98 |
| EURUSD, FX dates +10 | 29/44 · 66% | +41.7 / +58.6 / +0.92 | 8/20 · 40% | −17.5 / −27.4 / −0.42 | 42.3 / 36.4 | 1.12 |
| 17:00 DXY index +10 | 2/4 · 50% | +42.8 / +40.8 / +1.11 | 0/2 · 0% | −114.9 / −114.9 / −36.88 | — / 15.5 | — |
| Daily DXY +20 | 21/44 · 48% | +8.5 / −11.4 / +0.15 | 9/19 · 47% | −19.7 / −3.4 / −0.46 | 69.9 / 44.3 | 0.79 |
| 17:00 basket +20 | 22/44 · 50% | +10.0 / −2.2 / +0.18 | 10/19 · 53% | −21.1 / +5.2 / −0.49 | 69.2 / 42.1 | 0.63 |
| 17:00 EURUSD +20 | 23/44 · 52% | +31.0 / +13.1 / +0.43 | 9/19 · 47% | −6.2 / −3.2 / −0.16 | 75.6 / 42.4 | 0.99 |
| EURUSD, FX dates +20 | 22/44 · 50% | +36.1 / +1.4 / +0.52 | 11/19 · 58% | −0.2 / +11.1 / −0.004 | 79.8 / 49.1 | 0.73 |
| 17:00 DXY index +20 | 2/3 · 67% | +14.4 / +4.1 / +0.91 | 1/2 · 50% | −60.5 / −60.5 / −0.37 | 24.9 / 30.6 | 0.45 |

#### Stop above the original daily high

| Instrument and exit | In-sample hit | Mean / med / t | Holdout hit | Mean / med / t | Ranks | W/L | Stop hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Daily DXY +10 | 24/44 · 55% | +27.7 / +6.4 / +0.82 | 5/20 · 25% | −23.4 / −55.8 / −1.20 | 24.6 / 32.2 | 1.75 | 13/20 · 65% |
| 17:00 basket +10 | 22/44 · 50% | +26.9 / +3.4 / +0.82 | 5/20 · 25% | −22.6 / −55.2 / −1.12 | 25.5 / 33.0 | 1.79 | 13/20 · 65% |
| 17:00 EURUSD +10 | 22/44 · 50% | +33.3 / +3.2 / +0.86 | 5/20 · 25% | −14.8 / −37.3 / −0.71 | 35.5 / 41.2 | 2.09 | 13/20 · 65% |
| EURUSD, FX dates +10 | 25/44 · 57% | +33.1 / +30.0 / +0.83 | 5/20 · 25% | −11.1 / −37.3 / −0.49 | 37.3 / 45.3 | 2.32 | 13/20 · 65% |
| 17:00 DXY index +10 | 2/4 · 50% | +21.1 / +29.6 / +0.46 | 0/2 · 0% | −66.1 / −66.1 / −15.48 | — / 21.4 | — | 2/2 · 100% |
| Daily DXY +20 | 16/44 · 36% | +8.8 / −48.6 / +0.23 | 5/19 · 26% | −24.5 / −53.7 / −1.23 | 30.5 / 32.9 | 1.50 | 13/19 · 68% |
| 17:00 basket +20 | 17/44 · 39% | +9.2 / −54.4 / +0.25 | 5/19 · 26% | −25.2 / −54.1 / −1.34 | 24.9 / 32.5 | 1.47 | 13/19 · 68% |
| 17:00 EURUSD +20 | 18/44 · 41% | +19.2 / −38.2 / +0.43 | 5/19 · 26% | −14.8 / −34.2 / −0.70 | 44.4 / 40.2 | 1.91 | 13/19 · 68% |
| EURUSD, FX dates +20 | 17/44 · 39% | +23.2 / −17.0 / +0.49 | 6/19 · 32% | −11.6 / −34.2 / −0.52 | 45.8 / 44.5 | 1.62 | 13/19 · 68% |
| 17:00 DXY index +20 | 1/3 · 33% | −36.8 / −44.1 / −1.25 | 1/2 · 50% | +23.1 / +23.1 / +0.30 | 100.0 / 67.6 | 1.85 | 1/2 · 50% |

The direct **17:00 DXY index** has only 6 and 5 complete windows. With two observations in each holdout, even a large t has no reliable interpretation. One November Wednesday in the +10 holdout lacked an eligible matched date. One of the 13 daily +10 holdout breaches occurred on the scheduled exit day and counts as a stop. A same-close daily fill may be optimistic. A 17:00 exit can move materially after the daily trigger.

[All estimates and null distributions](summary.csv) · [Support for each null](cells.csv) · [Event returns, stops and C12 states](events.csv) · [Coverage by variant](counts.csv) · [Exclusions](exclusions.csv)

### Stability of the primary

| DXY daily +2 to +10 | Net hits | Mean bp | Median bp |
| --- | ---: | ---: | ---: |
| Holdout excluding best T, 12 May 2022 | 7/19 | −41.0 | −53.7 |
| Combined excluding best T, 5 Mar 2009 | 35/63 | +2.0 | +24.9 |
| 2000s | 9/15 | +14.8 | +40.4 |
| 2010s | 12/18 | +21.2 | +50.5 |
| 2020s | 15/31 | +5.6 | −6.2 |
| Holdout, prior five DXY marks up | 6/18 | −45.1 | −54.5 |
| Holdout, prior five flat or down | 2/2 | +125.9 | +125.9 |

All 64 primary pre-event closes were above both the 50- and 200-session means. That split has no counterfactual. Tuesday 15 December's prior five-session move was **+0.94%**. That fixes the C12 state before Wednesday’s high. [Full robustness by sample](robustness.csv)

### Inputs and limits

- [Prior research](prior_research.csv) documents currency momentum, persistent non-rate dollar drivers, divergence monitors and index replication. The joint high, spread-share, T+2 failure and stop are untested in the material reviewed. [Search receipts](literature_receipts.csv)
- [Shared D07 panels](../code/panels.csv) and [dated sources](../code/market_sources.csv) supply daily DXY, FX, curves and CFTC. All five 2y valuation dates match 16 December at the trigger and 16 November at the other endpoint. First public timestamps and original vintages for all five are unverified. Friday's frozen scan uses euro-area, UK and Japanese yields stale by one day and Canada stale by two days. The subsequent Japanese 18 December reading leaves the trigger unchanged.
- [Additional execution data](execution_sources.csv) and [clock checks](coverage.csv) cover the 17:00 index and USD legs. Daily DXY was closest to 15:00 NY with a 0.30 bp median absolute gap across 492 common dates. The six-spot replica tracks the direct 17:00 mark to a **0.26 bp** median absolute difference and **1.26 bp** at the 95th percentile across 494 dates. It carries vendor and rebalancing risk. DXY is an index indication. No futures roll, funding or carry is modelled.
- [Spread allowances](costs.csv) are the registered fallback, 7.252 bp for DXY via the absolute basket weights and 4.99 bp for EURUSD per round trip. [BIS WP 366, table A.1](https://www.bis.org/publications/working-paper-366-currency-momentum-strategies.pdf) gives historical quoted means through January 2010. The authors caution on pp. 11–12 that indicative spreads overstate effective costs. A current executable NY-roll spread remains unknown. **The primary holdout lost 20.8 bp gross**, so no nonnegative spread rescues it. The FX-calendar EURUSD +20 mean breaks even at 4.82 bp and is sensitive to this assumption.
- **Cost context only.** [Aliyev et al., BIS WP 1229, November 2024, table 1C](https://www.bis.org/publications/working-paper-1229-through-stormy-seas-how-fragile-liquidity-across-asset-classes-and-time_1.pdf), retrieved 21 December 2026, report a 2.77 bp EURUSD mean using one-minute spot quotes during filtered trading hours. This is below the 4.82 bp threshold but does not establish a 17:00 NY fill. The registered cost stays unchanged.
- **Pre-sample.** A separate [Bank of Canada benchmark archive](https://raw.githubusercontent.com/TerryJDeveau/ratesplot/7043ad04d8d1a34929d765e3c415139de373e102/ratesplot/data/boc/BD.CDN.2YR.DQ.YLD.csv) requested from 1900 starts on 2 January 2001. It matches all 6,490 Canadian 2y observations. The required lookback first clears on 2 March 2004. No earlier comparable signal is available.

### Sources wanted

[Dukascopy hourly ticks](unavailable.csv) returned HTTP 503 upstream timeout. A current bid/offer at each cut, an earlier exact Canadian benchmark, historical release timestamps and a longer direct 17:00 index archive would improve this test. The NBER 16942 full paper returned 403 and the older BIS index returned 404.

[Study](../code/i02/study.py) · [Execution inputs](../code/i02/quotes.py) · [Independent checks](../code/i02/check.py) · [Figure](../code/i02/chart.py) · [Freeze record](../freeze.csv)
