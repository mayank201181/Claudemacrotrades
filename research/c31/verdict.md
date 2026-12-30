**Nothing cleared the 10% false-discovery cut.** The smallest adjusted p-value was 0.156 across 50,186 comparisons.<br>
**Korean selling persisted.** After a bottom-decile five-session foreign flow, sellers stayed net sellers over the next five reports on 548 of 695 dates, against 340 on matched ordinary dates.<br>
**KOSPI gave a different answer.** Across 689 matched dates the next five sessions averaged +0.12% against +0.32%. The gap went from −0.77 percentage points through 2018 to +0.22 since.<br>
**Taiwan’s FX sensitivity per $1bn fell 64% even as its correlation with foreign buying rose.** The standard deviation of daily flow more than tripled.<br>
**The missing Korean buyer was probably other corporations.** Their KRX-only purchases of $9.45bn almost explain the dashboard’s $9.34bn residual over 20 sessions to 24 December.

[All 15 lines and five monthly histories](lines.md) · [Current tab](flows_stats.json) · [Full results](tests.csv) · [Audit and limits](completeness.md)

## Who absorbed the latest sales

The [state built at 16:28 UTC on 26 December 2026](today.json) records net transactions. It cannot tell us the size of outstanding holdings, the hedge book or consensus expectations. Sales can persist after the price adjustment has already happened.

- **Korea, through 24 December.** In five sessions KOSPI foreigners sold $1.75bn and individuals sold $2.18bn. Institutions bought $3.71bn. Over 20 sessions, foreign and retail sales reached $5.76bn and $7.03bn, but institutional buying was only $3.45bn. KOSPI gained 10.76% in log terms and the won gained 0.71%. The institutional line alone accounts for 27% of the two sellers’ combined total despite nine straight days of buying.
- [The reconciliation](audit/korean_accounts.csv) leaves $9.34bn after those three categories. The [publisher mapping](../../asiaflows/sources.py#L52-L60) separates other corporations, code 7100. A public four-bucket KRX archive shows $9.45bn directly. The state includes Nextrade, and foreign amounts still differ by $30m after removing its reported component over these 20 days. Corporate buying is the best-supported explanation. No issuer or buyback is identified.
- **Taiwan.** Only eight of 662 prior windows (1.21%) matched or exceeded the current 60-session sale of $65.87bn. All eight end between 27 November and 23 December 2026. Six have five-session TAIEX returns, with a median of −3.14%, but only one has a usable price match. None has a 20-session exit. Over the latest five sessions foreigners bought $2.76bn.
- **India.** The $14.59bn 60-session equity inflow through 23 December sits at the 99.7th percentile. The two earlier readings as high ended 18 and 21 December. Neither has even a five-session exit. Over 20 sessions the inflow was $4.66bn while INR lost 0.66% and Nifty lost 1.14%. These are overlapping observations of one episode.
- **Japan.** Residents sold $8.42bn of foreign long bonds in the week ended 19 December, published 24 December. Of 86 earlier weeks at least as negative, 80 have paired five-session yen responses. See the [tab](flows_stats.json) for the actual threshold and [T20925](tests.csv) for the lower-decile US yield comparison.

## What price matching removes

The research tables extend the tab with validated earlier observations. All forward comparisons start at the first local close **after** the release day. The immediate reaction is excluded. Positive FX means a stronger local currency, except where USD/JPY is named explicitly. All gaps are event mean less matched mean. Price gaps below use percentage points, yields use bp. Fees are assumed round trips in the same units.

| Five sessions of foreign selling, bottom decile | Matched dates | During, median | Next 5, mean | Ordinary | Gap | Early / late gaps | Cost | Grade |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| KOSPI · T00641 | 689 | −1.92 | +0.12 | +0.32 | −0.20 | −0.77 / +0.22 | 0.20 | D |
| Won · T00640 | 75 | −0.31 | −0.02 | +0.06 | −0.07 | — / −0.07 | 0.15 | C |
| Korean 10Y · T00642 | 689 | +0.40 | +0.73 | +0.32 | +0.41 | +0.65 / +0.24 | 1.00 | C |
| KOSDAQ · T02321 | 998 | −1.10 | −0.48 | +0.30 | −0.78 | −1.22 / −0.48 | 0.25 | B |
| TAIEX · T07969 | 574 | −1.92 | +0.08 | +0.11 | −0.03 | −0.32 / +0.12 | 0.20 | D |
| Nifty · T13537 | 640 | −1.02 | +0.11 | +0.77 | −0.66 | −0.27 / −0.84 | 0.20 | C |

- **KOSPI.** Before matching, the 732 complete outcomes averaged +0.17%. The 689 pairs used 436 distinct ordinary dates. Mean window z was −0.677 versus −0.673, mean absolute distance 0.027. The ordinary median decline was only 1.20%, so matching on normalized moves still leaves different absolute market conditions. KOSPI rose on 56.46% versus 57.04% of dates. The median paired gap was **+0.11** despite the negative mean. [All pairs](audit/matched_dates.csv).
- The −0.20 gap shrinks to −0.02 on 179 disjoint entries and −0.01 excluding 2007 and 2022. Excluding 2008 and 2020 leaves −0.21. The two eras have 291 and 398 matches. The pooled two-sided placebo p is 0.542. The bottom **5%** gap is −0.72, but falls from −1.86 early to −0.11 late, below cost in the later sample (T00629).
- **KOSDAQ** retains −0.72 on disjoint dates and −0.51 without its best two years. The raw p of 0.0335 becomes q=1. **Nifty** underperformed controls while its average outright move remained positive. An underperformance statistic alone can misstate direction.
- [Subsequent flow](next_flows.csv) tells a clearer descriptive story. Five-report KOSPI foreign medians were −$713m versus +$20m on ordinary dates. Mean difference −$1.49bn, p=0.0075, q=0.922. The 695 pairs differ from 689 because flow reports and price exits mature on different dates.

![Median prices and yields before, during and after KOSPI sales](korea.png)

## When the price barely moved

[Quiet windows](quiet.csv) include all decile totals within a quarter of one normal window move. Flat endpoints can conceal a large path. These examples identify the equity counterparty only.

| End date and window | What changed hands | Price during | After +5 / +20 |
|---|---|---:|---:|
| KOSDAQ · 20 Sep 2023 · 5 sessions | Foreign −$161m, institutions −$108m and other −$53m. Retail bought $323m. | Exactly flat | −6.39% / −14.59% |
| KOSDAQ · 30 Dec 2024 · 20 sessions | Foreign +$503m and institutions +$252m. Retail sold $702m and other sold $53m. | Exactly flat | +5.23% / +6.26% |
| KOSPI · 15 May 2026 · 5 sessions | Foreign −$15.49bn, institutions −$1.45bn, retail +$16.49bn and other +$0.44bn. | −0.064%, −0.012z | +6.83% / +16.50% |
| TWSE · 2 Aug 2024 · 20 sessions | Foreign −$12.40bn, investment trusts +$3.79bn, remaining buyers +$8.61bn. TAIEX fell 6.85%. | Taiwan dollar exactly flat | TWD +0.88% / +2.01% |

- Both KOSDAQ examples had different intervening closes. Taiwan had one early terminal interval inside the window. Equal endpoints say little about exporter selling, intervention or hedge ratios. The Vietnamese feed is especially vulnerable to repeats.
- **Does the buyer matter?** For five-day KOSPI foreign sales the next five-session gap to ordinary flows was +0.13 when retail absorbed (340 dates) and −0.53 when institutions absorbed (111). Both reverse between eras. Match institution-led sales directly against retail-led sales in the same flow tail and price state, and the gap is **−0.005** across 85 dates, +0.93 early and −0.79 late (T00809, p=0.996). The label compares the two named groups. Either can be smaller than the residual.
- **Which side gave way?** When Korean foreigners sold heavily over five sessions while KRW held or rose, the won weakened by the +5 endpoint on 49% of 75 comparable dates. Published subsequent flow turned positive on 28%. FX alone gave way on 39%, only flow turned on 17%, both happened on 11% and neither happened on 33%. At +20 the won had weakened on 45% of 74 dates and flow had turned on 16%. The matched difference in resolution frequencies has p=0.286 at +5. On Taiwan’s 17 matched +5 dates TWD weakened 65% of the time versus 71% on controls. [Common endpoints](resolution.csv).
- A timing check matters. The five-session won gap after divergence was **+0.22** on 75 dates versus **+0.35** on just 24 continuously fresh pairs (T00748). The ordinary lower-tail comparison without the divergence condition was −0.07 on 75 dates, +0.02 on 46 fresh pairs. The underlying dates differ. Neither result identifies deferred FX orders.

## What ends a run

| KOSPI selling run reached | Closed runs | Median further reports | Ended here | First buy, median | KOSPI +5 gap after that first buy | Matched dates |
|---|---:|---:|---:|---:|---:|---:|
| 5 | 169 | 2 | 23.7% | $103m | −0.66 | 161 |
| 10 | 39 | 3 | 25.6% | $94m | −0.22 | 36 |
| 15 | 12 | 5.5 | 8.3% | $71m | −0.83 | 11 |
| 16 | 11 | 5 | 0% | $82m | −1.38 | 10 |
| 20 | 7 | 2 | 14.3% | $137m | −0.74 | 6 |

- **Reaching ten and seeing the first buy are different events.** On reaching ten consecutive sales, KOSPI gained 1.39% over the following five sessions versus −0.75% on controls. The +2.14 gap survived both eras and fell to +1.33 without 2020 and 2026, but p=0.0175 became q=1 (T00053). The first buy after ten gave a gap of −0.22, reversing across eras (T00065).
- After the first buy following at least five sales, the next five reports were net sales again on 56% of 162 dates. The median was −$75m. Runs longer than 15 reports are scarce. These thresholds nest. [Runs](runs.csv) · [Endings](endings.csv) · [Every thin case](thin.csv).

## Regional selling and calendar effects

- **Both KOSPI and TWSE in their bottom decile over five sessions.** Of 378 joint signals, 201 had a KOSPI pair. Its +5 gap went from −2.47 to +1.51. TAIEX went from −1.93 to +1.10 on 193 pairs. Only ten comparable NY FX dates survived per currency. Joint sales had no stable equity response (T26731–T26760).
- Joint buying gave 227 signals. At +5 the gaps were +0.65 on KOSPI and −0.44 on TAIEX (193 and 180 dates, q=1 for both). The two indices need not confirm each other even in the same flow tail.
- The equal-class basket after bilateral selling had a −0.033z gap against 0.072z cost. Removing FX, commodities, equity, VIX or rates gives −0.093, −0.073, −0.066, **+0.076** or −0.009 respectively. The six-market lower tail gave −0.012z on 39 dates and seven including Japan −0.049z on 14, both late only. Regional ranks describe breadth and can mix purchases and sales. [Joint dates](joint_dates.csv) · T26779–84, T27851, T33355.
- **Known dates.** Against the KOSPI −0.20 gap, excluding dividend season gives −0.41, excluding MSCI −0.22, excluding holiday windows −0.10 and excluding all three −0.27. April windows alone gave +0.92 on 62 dates, reversing from −0.32 to +1.32. On TAIEX the full −0.03 becomes −0.58 with all three removed. Each exclusion also changes the eligible controls. These are differences after rematching and cannot be added. [All 6,272 contrasts](calendar.csv).

## A smaller currency move per billion

Fed H.10 noon fixings give the long comparison. The slope is the same-period local log % per $1bn of net foreign buying, with an intercept. A positive number means local strength. The final noon observation used for Korea and Taiwan is 18 December 2026. [Annual estimates, dispersion and HAC intervals](currency.csv).

| Market | Through 2018 | 2019–26 | 2019–22 | 2023–26 | 2026 noon | 2026 NY cut |
|---|---:|---:|---:|---:|---:|---:|
| KOSPI → KRW | 0.616 | 0.135 | 0.439 | 0.092 | 0.093 | 0.053 |
| TWSE → TWD | 0.365 | 0.132 | 0.201 | 0.118 | 0.089 | 0.070 |
| Indian equity → INR | 0.447 | 0.098 | 0.150 | 0.069 | 0.063 | 0.048 |

- **Scaling changes the conclusion.** The standard deviation of Taiwan’s daily flow rose from $0.251bn to $0.824bn. Its fitted currency move for a one-standard-deviation purchase rose from 0.091% to 0.109%, with correlation up from 0.285 to 0.360. Korea’s flow dispersion rose from $0.235bn to $0.719bn. Its comparable currency response fell from 0.144% to 0.097%, with correlation down from 0.188 to 0.173.
- **Timing.** Korea still printed 0.713 at noon in 2023, then 0.276, 0.102 and 0.093. Taiwan moved from 0.288 to 0.118, 0.210 and 0.089. The lower per-dollar response is visible from 2024, unevenly. NY-cut KRW was 0.046 in 2024–25 and 0.053 in 2026. Evidence for another break this year is weak. The broad noon changes have q=0.156. Neither the break date nor hedge activity is established.

![Annual currency response per billion dollars of foreign buying](currency.png)

## Japan and the slower releases

**The yen strengthened on average after large Japanese purchases of overseas bonds.** On 123 matched weekly top-decile release dates the median purchase was $12.94bn. The next five sessions saw USD/JPY fall 0.13% on average versus a 0.12% rise on ordinary dates. The survey contains no country allocation or hedge share.

| +5 after buying overseas bonds | Case | Ordinary | Gap | Early / late | Ex best two years | Disjoint | Cost | p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| USD/JPY % · T21362 | −0.13 | +0.12 | −0.25 | −0.14 / −0.48 | −0.06 | −0.11 | 0.06 | 0.222 |
| US 10Y bp · T21365 | −0.17 | +1.81 | −1.98 | −0.52 / −5.00 | −0.003 | −0.41 | 0.50 | 0.266 |
| France TEC10 bp · T21366 | −0.30 | +1.02 | −1.33 | −1.56 / −0.85 | −0.58 | −0.63 | 0.50 | 0.336 |

- US yields had already fallen 3.9 bp during the buying week on the median date. Omitting 2010 and 2025 erases the subsequent US difference. Matching the French move as well as the US move changes France’s gap to +0.17 bp. Both yield gaps become positive by session 20. French daily changes also align imperfectly with cash closes. All three +5 results are B with q=1.
- **An adjacent result warrants a precise qualification.** Five of the eleven forward rows at the minimum attainable p involve Japanese equity inflows and JGB yields. After four-week upper-decile nonresident equity buying, the +1 JGB yield gap is +1.20 bp on 109 dates, +0.99 early and +1.39 late. The event mean itself is only +0.43 bp against a 0.50 bp assumed round trip. It remains B, q=0.156 (T16463). These are overlapping specifications of one relationship.
- **Monthly cross-check.** After large BOK overseas-equity purchases the five-session noon won gap is −0.65 on 44 pairs, p=0.062, q=1. Only three NY-cut pairs survive. The comparable noon gaps for monthly TWSE, NSDL equity, NSDL debt and RBI inward FPI purchases are +0.05, −0.25, +0.03 and +0.005 respectively. Coverage and publication lags differ. [Separate fixing comparisons](fixing_sensitivity.csv).

![Post-release yield and USD/JPY gaps by sample](japan.png)

## What would change the conclusion

A longer set of independently dated releases with fresh terminal quotes would need to confirm the same direction in a new period, with a gap beyond costs after matching both price moves. Several attractive averages depend on a handful of controls or one crisis. The present evidence supports a description of demand and absorption. It does not establish which market must move next.

The [protocol](frozen.md) treats each release date as one case. The 2,000 common shifts have a minimum p of 1/2,001. At that floor 161 cells tied, including 121 contemporaneous coefficients or changes, 29 subsequent-flow comparisons and 11 forward-price comparisons. At least 251 such ties would be needed to pass at the floor. **The limited resolution leaves room for real effects below the detection threshold.** [Inference](inference.json) · [Independent reproduction](audit/comparison.csv)
