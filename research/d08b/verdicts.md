| Item | Grade | Holdout result | Null rank | BH survive | Today’s state | PM read |
| --- | --- | --- | --- | --- | --- | --- |
| [1. Brent M2](code/t05_audit.md) | **C** | 2/3 · mean +1.58 USD/bbl gross | 92.2% · selection p 0.855 | Pending | Proxy on · Feb–Mar 2.02, Mar 88.59 · ICE unverified | Pass. Worst adverse close 27.93/bbl, no prior match below both averages. |
| [3. USDJPY](code/t10_states.md) | **D** | −0.07% spot · 2/3 up | 96.2% · selection p 0.532 | Pending | 161.646 · qualifies provisionally, decide 23 Dec | Skip the calendar long. Two winners touched −1%. |

**Interim · 22 December 2026.** 2 of six reviews complete. Grades are provisional until the pooled test includes all six. The original scan saw the latest 30%, so this is not a clean holdout.

**Reading the table.** Holdout figures use the latest events by date. Null rank is the share of 1,000 full-period date shuffles beaten in the intended direction. Selection p repeats the choice of best standardised variant within each item. The original 18-topic search was broader. All current indications use completed closes through 21 December unless dated earlier.

[Prior research](prior_research.csv) · [Rules frozen before testing](https://github.com/mayank201181/Claudemacrotrades/commit/7ee3a1668e652eeac7ec3bcd4e01f65bdaf26834) · [Trade clocks and positioning](stands_out.md) · [Test plan](code/design.md) · [All variants and BH](code/tests.csv) · [Reproduction](code/README.md)

## 1. Brent · pass on the March short

**C · Two wins in three mask a USD 27.93/bbl squeeze.** April lost 19.21 at exit and June made 19.06. Exclude June and the other two holdout trades averaged −7.17. None of the nine completed Brent signals had M1 below both its 50- and 200-session means on D−1. This one does.

- **21 Dec 2026 New York close** on the NYMEX Brent Last Day proxy put February at 90.61, March at 88.59 and Feb–Mar at 2.02, just two cents through the hurdle. The run started on 18 Dec. Through that close, M1 rose 6.19% from 11 Dec and the quoted spread narrowed from 2.78 on 18 Nov to 2.22. The first qualifying day was 21 Dec. The active generic already showed March.
- **Execution** would mean selling March at the 22 Dec ICE settlement and covering at D+20, before its 29 Jan expiry. 88.59 is the prior close. Stand down without verified ICE prices, dates and a fill, or if the official record puts the spread at 2.00 or below or changes either prior test. A subsequent recross does not stop the trade.
- **Positioning** adds squeeze risk. CFTC NYMEX Brent managed money was net +1,139 contracts, 14th percentile over three years, on 16 Dec (released 18 Dec, five days stale against the cutoff). Light outright longs leave room to chase a supply shock. This report covers all expiries and cannot establish ICE calendar positioning.

| Short, USD/bbl gross | n | Hit | Median | Mean | t | Worst adverse close |
|---|---:|---:|---:|---:|---:|---:|
| Brent fit | 6 | 67% | +3.61 | +2.80 | +1.01 | 5.45 |
| Brent holdout · 2026 | 3 | 67% | +4.88 | +1.58 | +0.14 | 27.93 |
| Brent full | 9 | 67% | +4.49 | +2.39 | +0.65 | 27.93 |
| Brent less best | 8 | 63% | +3.61 | +0.31 | +0.09 | 27.93 |
| Flat/wider · fit | 11 | 55% | +0.40 | −3.06 | −1.30 | 36.88 |
| Flat/wider · holdout | 5 | 20% | −4.21 | −6.93 | −1.36 | 29.38 |
| Flat/wider · full | 16 | 44% | −2.66 | −4.27 | −1.93 | 36.88 |
| WTI · 1989 | 1 | 0% | −0.49 | −0.49 | — | 1.82 |
| WTI fit | 4 | 100% | +4.70 | +5.07 | +2.36 | 5.24 |
| WTI holdout | 2 | 50% | +3.92 | +3.92 | +0.65 | 12.47 |
| WTI full since 1990 | 6 | 83% | +4.70 | +4.69 | +2.25 | 12.47 |

![Brent positions from worst mark to exit, with separate paths for the three 2026 holdout trades](charts/i1.png)

**No fully executable observations.** The [ledger](code/i1/events.csv) holds D’s original M2 through any roll, using 19 close-to-close changes. One Brent signal awaits entry. Four flat/wider controls and one WTI signal overlapped an open trade in their own series. [Maximum adverse moves](code/i1/paths.csv) omit intraday extremes. The 1989 Brent history begins in August with no qualifying event. The WTI pre-sample starts in 1985. Four of its six later trades share 2026 with the Brent holdout.

| Date null | Shuffled percentile | Shuffled p | Matched p | Reselected p |
|---|---:|---:|---:|---:|
| Brent | 92.2% | 0.079 | 0.082 | 0.855 |
| Brent holdout | 75.3% | 0.248 | 0.233 | — |
| Flat/wider | 0.1% | 0.999 | 1.000 | 1.000 |
| WTI | 96.2% | 0.039 | 0.063 | 0.546 |

The nine-event mean beats both simple nulls at 10%. Repeating the choice among 48 populated oil screens and horizons removes that distinction. The 2026 holdout was already visible when the rule was chosen. [All variants and exclusions](code/i1/README.md) include the four empty cells and four separate holdout checks.

- **[Decade means](code/i1/robustness.csv)** ran +4.54 in the 1990s (1), −4.38 in the 2010s (2) and +4.29 in the 2020s (6). No trades in the 2000s. Prior weekly rallies up to 5% averaged +3.25 (7), larger ones −0.64 (2). The two rallies below the 50-session mean but above the 200 averaged +16.42. Above both means averaged −1.22 (6), above 50 only −4.00 (1).
- **[Middle East supply headlines](code/i1/headlines.csv)** appeared in all five wire-covered windows, which averaged +4.17. Four windows lacked wire coverage. The archive gives no clean no-news comparison. Restricting the search to EIA titles finds one positive flag (+19.06) and seven without a match (−0.30 mean), missing four known positives. These are ex-post tags.
- **Costs** use the [2 Nov 2026 public configuration](code/i1/sources.csv) of 1¢ per side for Brent execution plus USD 1.05 per 1,000 barrels per side. At 2.21¢ round trip, the holdout mean falls to +1.55. The gross break-even is +1.58. WTI and NYMEX Brent each model 1.2¢ and USD 2.37 per side, 2.874¢ round trip. Fixed delivery incurs zero rolls. Curve convergence is in the marks. Margin funding and live settlement slippage remain unobserved.
- **[Prior research](prior_research.csv)** shows large spot–futures gaps sometimes improve forecasts. Those studies leave the timing of a short in the second delivery open. Upgrade only with fresh ICE trades that survive reselection, multiplicity and removal of the best outcome.
- **Sources wanted.** Direct ICE settlements, historical expiry and holiday files, executable quotes and fees, intraday paths and continuous supply news. The D08 reconstruction infers older rolls and uses NYMEX from 9 Sep 2026, which can miss ICE sessions. NBER papers w13249, w16974, w12076, w10595 and w15002 returned HTTP 403.

## 3. USDJPY in a quiet uptrend over the turn

**D · Skip the calendar long.** The latest three turns averaged **−0.07%** in spot. In 2018 a −2.38% loss outweighed the other two gains. The earlier noon sample supports the direction, but the result weakens after accounting for selection. The holdout was visible during the scan.

**21 Dec close and 23 Dec decision.** Yahoo’s 16:59 New York minute closed at **161.646**, above the 50- and 200-session means of 159.366 and 159.298. Realised volatility was 3.85% against a preceding median of 7.24%. With a flat 22 Dec, the 23 Dec 17:00 NY close would have to exceed approximately **159.455** and stay at or below **164.564**. [Recalculate both thresholds](code/i3/scenarios.csv) after Tuesday. Cancel on a failed trend or volatility test. The frozen entry is the next tradable NY close, expected 24 Dec. Mark 8 Jan and exit 15 Jan 2027, with no stop or barrier.

**Positioning.** The BoJ’s 1.50% decision on 18 Dec matched the [calendar forecast](https://raw.githubusercontent.com/worrawoot-git/economic-calendar/76b10c264e2c05482f5c1dc6c9befeef7537f3b6/data.json). CFTC leveraged funds were short 27,749 yen futures on 16 Dec (released 18 Dec, positions stale by five days), at the 64th percentile of three-year net positioning. A yen squeeze hurts the long, although the short is well inside historical extremes. [CFTC](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf121626.htm) · [D08 ranks](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t10_targets.csv) · [Source receipts](code/i3/sources.csv)

| Sample, January exit year | n | Up | J10 median % | J10 mean % | Cluster t | J5 mean % |
|---|---:|---:|---:|---:|---:|---:|
| Fit 2001–14 | 5 | 100% | +1.09 | +2.35 | +2.39 | +1.48 |
| Holdout 2018, 2020, 2026 | 3 | 67% | +0.46 | −0.07 | −0.06 | +0.08 |
| Full NY proxy | 8 | 88% | +0.99 | +1.44 | +1.73 | +0.95 |
| 1975–99 H.10 pre-sample | 6 | 67% | +1.33 | +1.41 | +2.17 | +1.25 |
| 2000–26 H.10 bridge | 8 | 88% | +1.20 | +1.29 | +1.82 | +0.94 |
| Other months, same setup | 68 | 53% | +0.11 | +0.04 | +0.18 | −0.09 |
| Drop 2013 | 7 | 86% | +0.89 | +0.97 | +1.22 | +0.71 |
| Signals from 2005 | 6 | 83% | +0.78 | +0.99 | +1.05 | +0.54 |

![USDJPY January outcomes and intraday downside](charts/i3.png)

**Selection.** The full-period mean beat 96.2% of 1,000 date shuffles (p=0.039) and all matched draws (p=0.001). Controls matched signal weekday, month and joint moving-average state with identical session lags. At least 19 matched starts per event were available. Repeating the best standardised score across 30 modern variants raised p to **0.532**. The holdout alone had shuffled p=0.622. This replay covers a subset of the wider D08 search. [All variants](code/i3/variants.csv)

**Cross-checks.** The Fed’s [H.10 noon fixes](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip) gave 4/6 positive pre-sample turns (shuffled p=0.064). In the overlapping era noon identified all eight NY years, with different holiday and time cuts. Only two of six long-USD transfers had positive means. Only NZD had a positive holdout mean, from one event.

| Long USD vs | n | Up | J10 mean % | Holdout mean % (n) |
|---|---:|---:|---:|---:|
| CAD | 5 | 3/5 | +0.63 | −2.71 (2) |
| CHF | 3 | 1/3 | −0.83 | −2.64 (1) |
| EUR | 2 | 1/2 | +1.47 | −0.06 (1) |
| GBP | 4 | 2/4 | −0.01 | −0.13 (2) |
| AUD | 6 | 1/6 | −2.04 | −3.02 (2) |
| NZD | 2 | 1/2 | −1.40 | +0.18 (1) |

**Path risk.** From the next closing mark, **3/8, 1/8 and 0/8** touched −1%, −2% and −3% before session ten. Including the tenth session leaves the counts unchanged. Two winners traded through −1%. The worst low reached −2.56% in 2018. One-minute bars reproduce all 113 session lows. A quoted breach need not fill. [Breach minutes](code/i3/minute_breaches.csv) · [All breach sessions](code/i3/touches.csv) · [First touches and J5 marks](code/i3/paths.csv)

**Robustness.** J10 means by decade were 2000s +2.24% (3), 2010s +0.89% (3), 2020s +1.09% (2). After a positive signal week the mean was +1.58% (7), versus +0.46% (1) otherwise. Every signal had MA50 above MA200. [All splits](code/i3/robustness.csv) · [Other months](code/i3/other_months.csv)

**Execution hurdle.** All returns are spot. The holdout requires **7.0 bp** of average carry after spreads and fees to break even. Its ex-post [BIS policy differential](code/i3/policy.csv) averaged 11.9 bp, enough for funding terms to change the sign. Today’s [Fed midpoint](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm) of 4.125% versus 1.50% implies 15.8 bp over 22 days at unchanged rates, ACT/365. The [RBA](https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html) observed roughly two pips before the January 2019 dislocation, about 1.2 bp round trip at today’s level if unchanged at both ends, and 100–300 pips during it. These are illustrations. All eight trades lack a complete executable record.

**Prior research and upgrade.** BIS and AQR document trend returns. The RBA documents turn liquidity risk. The extra return from this December filter remains unproven. Upgrade with fresh wins after actual funding and fees, stronger replication and a pass after selection and pooled BH.

**Sources wanted.** Firm 17:00 NY quotes, fees, value-date tom-next and pre-2000 NY intraday paths. Dukascopy’s 21 Dec tick file returned HTTP 503 and NBER w3818 returned 403. Of 27 NY turns, [one lacked history, 14 missed trend and four missed volatility](code/i3/events.csv). [Methods and reproduction](code/i3/README.md)
