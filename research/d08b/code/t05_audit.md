[D08 scan evidence](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t05_audit.md) · [Frozen rule 4](../rules.md) · [All verdicts](../verdicts.md) · [Variant register](i1/variants.csv)

## 1. Brent · pass on the March short

**C · Two wins in three mask a USD 27.93/bbl squeeze.** April lost 19.21 at exit and June made 19.06. Exclude June and the other two holdout trades averaged −7.17. None of the nine completed Brent signals had M1 below both its 50- and 200-session means on D−1. This one does.

- **21 Dec 2026 New York close** on the NYMEX Brent Last Day proxy put February at 90.61, March at 88.59 and Feb–Mar at 2.02, just two cents through the hurdle. The active generic already showed March. Shifting the pair to March–April gives 1.83 and misses the signal.
- **[Why Monday](../code/i1/clock.csv).** The spread moved from 1.95 to 2.22 on 18 Dec. That first day failed the lagged rally test by 0.52. On 21 Dec the test used the 11–18 Dec M1 rally from 84.77 to 90.02 (+6.19%) and a quoted spread down from 2.78 on 18 Nov to 2.22 on 18 Dec. The 50- and 200-session M1 means on 18 Dec were 98.48 and 96.20.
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

![Brent positions from worst mark to exit, with separate paths for the three 2026 holdout trades](../charts/i1.png)

**No fully executable observations.** The [ledger](../code/i1/events.csv) holds D’s original M2 through any roll, using 19 close-to-close changes. One Brent signal awaits entry. Four flat/wider controls and one WTI signal overlapped an open trade in their own series. [Maximum adverse moves](../code/i1/paths.csv) omit intraday extremes. The 1989 Brent history begins in August with no qualifying event. The WTI pre-sample starts in 1985. Four of its six later trades share 2026 with the Brent holdout.

| Date null | Shuffled percentile | Shuffled p | Matched p | Reselected p |
|---|---:|---:|---:|---:|
| Brent | 92.2% | 0.079 | 0.082 | 0.855 |
| Brent holdout | 75.3% | 0.248 | 0.233 | — |
| Flat/wider | 0.1% | 0.999 | 1.000 | 1.000 |
| WTI | 96.2% | 0.039 | 0.063 | 0.546 |

The nine-event mean beats both simple nulls at 10%. Repeating the choice among 48 populated oil screens and horizons removes that distinction. The 2026 holdout was already visible when the rule was chosen. [All variants and exclusions](../code/i1/README.md) include the four empty cells and four separate holdout checks.

- **[Decade means](../code/i1/robustness.csv)** ran +4.54 in the 1990s (1), −4.38 in the 2010s (2) and +4.29 in the 2020s (6). No trades in the 2000s. Prior weekly rallies up to 5% averaged +3.25 (7), larger ones −0.64 (2). The two rallies below the 50-session mean but above the 200 averaged +16.42. Above both means averaged −1.22 (6), above 50 only −4.00 (1).
- **[Middle East supply headlines](../code/i1/headlines.csv)** appeared in all five wire-covered windows, which averaged +4.17. Separate [13 Oct 2026 metadata](https://raw.githubusercontent.com/qweeqw231/macro-news/c8fd729e81c9467f81239b790a384a9bf2165774/data/archive/2026-10-13.json) adds the October trade. The six confirmed cases (+4.29 mean) are exactly the six trades in the 2020s. The other three (−1.41) have incomplete coverage. There is no verified quiet group. EIA titles alone find one case (+19.06) and seven without a match (−0.30 mean), missing five known positives.
- **Costs** use the [2 Nov 2026 public configuration](../code/i1/sources.csv) of 1¢ per side for Brent execution plus USD 1.05 per 1,000 barrels per side. At 2.21¢ round trip, the holdout mean falls to +1.55. The gross break-even is +1.58. WTI and NYMEX Brent each model 1.2¢ and USD 2.37 per side, 2.874¢ round trip. Fixed delivery incurs zero rolls. Curve convergence is in the marks. Margin funding and live settlement slippage remain unobserved.
- **[Prior research](../prior_research.csv)** shows large spot–futures gaps sometimes improve forecasts. Those studies leave the timing of a short in the second delivery open. Upgrade only with fresh ICE trades that survive reselection, multiplicity and removal of the best outcome.
- **Sources wanted.** Direct ICE settlements, historical expiry and holiday files, executable quotes and fees, intraday paths and continuous supply news. The D08 reconstruction infers older rolls and uses NYMEX from 9 Sep 2026, which can miss ICE sessions. NBER papers w13249, w16974, w12076, w10595 and w15002 returned HTTP 403.
