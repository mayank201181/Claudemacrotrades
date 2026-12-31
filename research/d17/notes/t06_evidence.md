# European equity highs against EURUSD lows

**Shares did most of the early adjusting.** Five US sessions after the 52-week extremes, EURUSD had outperformed European equities in EUR on 12/18 episodes vs 2,709/5,942 ordinary dates. Equities were the bigger contributor on 9/18 vs 1,831/5,942. For EURUSD alone, the score was close to ordinary, up on 9/18 vs 2,988/5,942. The first-week comparison is sensitive to the spacing of episodes. At 63 sessions the gap had narrowed on only 3/15 vs 2,077/5,171.

## Which side moved?

Start at the later signal's 17:00 New York FX mark, with European and US shares bought at their respective next local opens. End at the fifth, 21st or 63rd US trading date, marking the last scheduled local equity close by that date and currency at 17:00 NY. Every comparison uses complete observations on that clock. Counts are positive outcomes over eligible starts. Median returns are percentages, spreads are percentage points. Every cell below shows episode vs ordinary.

| Sign on exit | +5 (18 / 5,942) | +21 (16 / 5,730) | +63 (15 / 5,171) |
|---|---:|---:|---:|
| EURUSD up | 9 vs 2,988 | 9 vs 2,827 | 7 vs 2,598 |
| European shares in EUR down | 10 vs 2,632 | 6 vs 2,385 | 3 vs 2,011 |
| Only EURUSD up | 5 vs 1,655 | 6 vs 1,662 | 5 vs 1,660 |
| Only shares down | 6 vs 1,299 | 3 vs 1,220 | 1 vs 1,073 |
| Both | 4 vs 1,333 | 3 vs 1,165 | 2 vs 938 |
| Neither | 3 vs 1,655 | 4 vs 1,683 | 7 vs 1,500 |
| Narrowed, EURUSD contributed more | 3 vs 878 | 1 vs 814 | 1 vs 709 |
| Narrowed, shares contributed more | 9 vs 1,831 | 4 vs 1,672 | 2 vs 1,368 |
| Europe beat S&P in USD or EUR | 6 vs 2,964 | 8 vs 2,710 | 9 vs 2,362 |

The two “only” rows, both and neither partition all paths. A gap narrows if the EURUSD return exceeds the EUR equity return, a directional comparison from the entry marks. It need not erase the entire earlier divergence. On narrowing paths compare the FX return with minus the EUR equity return. The larger contribution determines the label. This matters when both prices decline, including 27 April 2010. A falling euro can still outperform shares.

| Median at the same exit | +5 (18 / 5,942) | +21 (16 / 5,730) | +63 (15 / 5,171) |
|---|---:|---:|---:|
| EURUSD | +0.002 vs +0.008 | +0.42 vs −0.04 | −0.21 vs +0.02 |
| European shares, EUR | −0.64 vs +0.29 | +1.04 vs +0.91 | +2.65 vs +2.00 |
| S&P 500, EUR | +0.36 vs +0.31 | +0.70 vs +0.92 | +2.29 vs +2.40 |
| Europe less S&P, EUR | −0.682 vs −0.003 | −0.280 vs −0.214 | +0.281 vs −0.683 |
| European shares, USD | −0.62 vs +0.26 | +0.40 vs +0.81 | +0.52 vs +1.68 |
| S&P 500, USD | +0.36 vs +0.29 | +0.77 vs +1.10 | +2.49 vs +2.68 |
| Europe less S&P, USD | −0.678 vs −0.003 | −0.282 vs −0.215 | +0.302 vs −0.684 |

Relative medians are calculated from paired outcomes. A common currency translation preserves the sign of Europe’s relative performance. A stock basket in EUR has USD gross value equal to its EUR value multiplied by the EURUSD gross return. For the OMX Stockholm 30, divide SEK local gross by the USDSEK gross return, then divide the resulting USD mark by the EURUSD gross return for EUR. S&P EUR uses the latter conversion too. Currency exposure begins at the 17:00 decision mark, with equity cash uninvested until the applicable opening. The published DAX reinvests dividends. The other price indices have different dividend treatment. The figures omit costs, carry, financing and possible cash-opening slippage.

[Event portfolios](../cases/t06_episodes.csv) · [Every raw member path and opening mark](../cases/t06_paths.csv) · [Aggregate results, local exits and means](../cases/t06_summary.csv) · [Chart](../charts/t06_gap.png)

## The information clock

- [Design](t06_design.md). A fresh local close above every earlier close in the trailing 364 calendar days, or separately the observed historical record. A fresh EURUSD low uses the same trailing period. Exclude the left endpoint, include the right. A scheduled missing observation in the window invalidates it. All-time comparisons use observed history with older hole counts disclosed. The 252-session sensitivity gives the same 18 pooled dates, +5 narrowing 12/18 vs 2,724/5,969. The [pair ledger](../cases/t06_pairs.csv) gives the earlier date, the later date, asset, both marks and the signed lag.
- Five EURUSD sessions either way, inclusive, with at least one fresh extreme on the decision date. A holiday can leave the earlier equity leg in force. Anchor the first completion across markets and require at least 40 FX sessions from the previous anchor. Equal money in those indices qualifying on the anchor date only. The count of assets and the identity of the basket never update retrospectively.
- [Ordinary starts](../cases/t06_coverage.csv) use one potentially eligible, equal-weight basket per FX date, including signals. All members must have complete pricing paths. Calendar coverage and group composition therefore matter. [Same constituent controls](../cases/t06_same_basket.csv) compare each specific basket with all its eligible dates. [Year and basket controls](../cases/t06_same_year.csv) compare individual episodes with their own eligible start years. Separate index rows de-cluster each constituent independently, which can change the dates and the denominator. They are not additive.
- Public sources span 4 Jan 1999 to 30 Dec 2026 for EURUSD. NY17 comes from minute bars, then OANDA bars dated one day after the 17:00 opening timestamp, then the December Yahoo 16:00–17:00 NY hour. No daily FX date is inferred. The first clean combined rolling date is 29 Sep 2000 after the initial history and 1999 data holes. The primary EURO STOXX 50 and OMX Stockholm 30 listings begin 30 Mar 2007 and 20 Nov 2008. The first eligible primary dates are 6 Sep 2010 and 19 Nov 2009 respectively. AEX and DAX have pre-1999 history.
- [Inputs and dating](scan_inputs.md) · [UTC receipts](../cases/scan_sources.csv) · [First and last observations](../cases/scan_coverage.csv) · [22–30 December, all dates](../cases/scan_close_audit.csv) · [Earlier blanks](../cases/scan_missing_sessions.csv). Where an exchange is closed, use the latest scheduled session. An absent mark on that session remains unknown. A portfolio requires all legs. The missing December 2016 and January 2017 FX closes remove the 14 Dec 2016 observation after +5. The 24 Apr 2019 Stockholm observation loses +63 to June gaps in the primary history. The 3 Dec 2026 +21 and +63 exits have yet to occur.

## How the layers change the comparison

Same entry convention through the fifth US trading close. The first four rows each compare with all eligible dated baskets. Subsequent rows compare with ordinary baskets in the same state. THIN means fewer than ten episodes.

| Layer | Narrowing vs ordinary | Europe beat S&P vs ordinary |
|---|---:|---:|
| Equity high alone, every date | 382/823 vs 2,709/5,942 | 394/823 vs 2,964/5,942 |
| EURUSD low alone, every date | 80/179 vs 2,709/5,942 | 94/179 vs 2,964/5,942 |
| Joint, every date | 53/109 vs 2,709/5,942 | 48/109 vs 2,964/5,942 |
| Joint, at least 40 sessions apart | 12/18 vs 2,709/5,942 | 6/18 vs 2,964/5,942 |
| S&P above SMA50 | 8/13 vs 1,762/3,832 | 3/13 vs 1,934/3,832 |
| DXY at or above SMA50 | 12/17 vs 1,314/3,034 | 6/17 vs 1,541/3,034 |
| US 10y below SMA50 · THIN | 6/8 vs 1,344/3,070 | 3/8 vs 1,553/3,070 |
| 2s10s positive | 12/18 vs 2,426/5,314 | 6/18 vs 2,607/5,314 |
| Fed not raising | 10/14 vs 2,195/4,732 | 4/14 vs 2,333/4,732 |
| Three or more regime flags | 8/11 vs 2,193/4,740 | 3/11 vs 2,348/4,740 |
| Fewer than three · THIN | 4/6 vs 501/1,152 | 3/6 vs 593/1,152 |
| Three or more linked flags · THIN | 6/9 vs 1,237/2,745 | 2/9 vs 1,324/2,745 |
| Both majorities · THIN | 4/6 vs 1,023/2,220 | 1/6 vs 1,070/2,220 |

- The regime flags follow topic 5. S&P above its 50-day mean, DXY below, 10y yield below, 10y less 2y positive and Fed not raising. Treasury marks use the previous scheduled US bond date. DXY was never below its mean for the 17 observed starts. One DXY history was incomplete. Requiring the equity and DXY flags together leaves no qualifying episode. The positive curve was universal. These layers have little independent variation.
- A supplementary linked check uses VIX3M above VIX, VVIX down, HY OAS tighter, USDJPY up and AUDJPY up. Returns are trailing five native sessions through the later signal, lagging HY by two US sessions. Topic 5 measures changes from an equity trough, which this screen does not have. Majority scores require all five flags observed.
- **Before 2010, 1/2 vs 1,183/2,378** narrowed by +5 (THIN), then **11/16 vs 1,526/3,564**. The [layer ledger](../cases/t06_layers.csv) includes each direction, cumulative regime requirements, linked and regime scores, all three exits and separate eras. [Standard splits](../cases/t06_splits.csv) use the local 50/200 trend, 5/21-session signs, current NY close VIX vs its 252-session median, the previous VIX close as a check, Fed vs three months earlier and 2010 cut. Mixed refers to disagreement among anchor constituents. A means above the moving average, B at or below.

## Distinguishing a fading response from a different sample

| Narrowing on the same entry clock | +5 vs ordinary | +21 vs ordinary | +63 vs ordinary |
|---|---:|---:|---:|
| All available observations | 12/18 vs 2,709/5,942 | 5/16 vs 2,486/5,730 | 3/15 vs 2,077/5,171 |
| All three outcomes complete | 10/15 vs 2,382/5,171 | 4/15 vs 2,272/5,171 | 3/15 vs 2,077/5,171 |
| Complete, excluding overlap at +63 | 6/11 vs 2,382/5,171 | 3/11 vs 2,272/5,171 | 1/11 vs 2,077/5,171 |
| Extended history and one day later equity closes | 11/18 vs 2,576/5,655 | 6/16 vs 2,363/5,525 | 4/16 vs 1,927/5,182 |

For the overlap check, skip the next anchor if it falls before the prior retained +63 scheduled exit. Establish this list before discarding any unpriced outcomes. [Membership](../cases/t06_membership.csv) · [Matched horizons](../cases/t06_fixed_sample.csv). The longer history check uses the next **close** for both equity markets and the same subsequent US closing dates. It changes some baskets as well as the entry clock. [Longer history](scan_inputs.md#european-history-sensitivity) · [Alternative qualifying pairs](../cases/t06_long_pairs.csv) · [Portfolios](../cases/t06_long_episodes.csv) · [Outcomes](../cases/t06_long_summary.csv).

### Record sensitivity

The initial listing histories produced 11 all-time-high anchors. The longer Swedish file records a close of 1,539 on 7 Mar 2000. That exceeds the 1,067.90 close of 26 Apr 2010 that paired with the next day’s euro low and the 1,416.79 close of 18 Sep 2014. Neither early Stockholm signal qualifies as a record on this history. With longer histories and the original next-open entry, **5/9 vs 2,709/5,942** narrowed over five sessions, all five driven by equities. The chance of five or more narrowings is 39.25% under a simple draw of nine ordinary starts without replacement. The corresponding figures are **3/8 vs 2,486/5,730** at +21 and **2/8 vs 2,077/5,171** at +63. All three samples are THIN. The underlying initial clocks remain in the files. The second archive adds observed Swedish closes back to September 1986 and EURO STOXX intraday proxies from January 2000. Some proxy marks differ substantially from the daily feed. The longest observed record still need not be a lifetime record.

[Repriced longer records](../cases/t06_records_repriced.csv) · [Comparisons](../cases/t06_records_summary.csv) · [Archive diagnostics](../cases/europe_history.csv) · [Alternate price receipts](../cases/europe_sources.csv). USDSEK availability before 2005 does not support the same NY17 conversion. No noon marks were substituted.

### Chance and episode dependence

Under a same-year shift of the priced 40-session anchors in each calendar year, the probability of at least 12 narrowings at +5 is 2.31%, two-sided **4.62%**. Keep each basket, shift by the same number of FX sessions within the year with circular wraparound, and retain only shifts in which the full set is priced and eligible. There were ten years with an episode and at least 108 usable shifts per year. Exact convolution of the ten distributions gives 7.18 expected successes. Independent same-year, same-basket draws give 7.08 expected and a two-sided 3.42%. Both rise to 100% after adjustment. The longer-history next-close result has a two-sided year-shift p of 13.30%.

[Chance tables](../cases/t06_chance.csv) and [longer-clock tables](../cases/t06_long_chance.csv) count 3 screens × 3 horizons × 6 outcomes × 2 clocks × 2 randomisations, **216 comparisons**, including repeated screens. Two-sided means twice the smaller inclusive tail, capped at one. These are conditional descriptions. Starts can cluster in time, calendar years are treated as independent and 63-session paths can overlap across them. Same-portfolio checks, alternative record repricing, the sign decomposition, additional layers and exclusions are descriptive. None measures a risk premium.

**THIN · Falling VVIX.** When VVIX had fallen over the five sessions through the signal, the gap narrowed by the fifth subsequent US close in 4/4 episodes vs 982/2,259 ordinary dates. The four anchors were 11 Nov 2014, 26 Jul 2019, 24 Nov 2021 and 3 Dec 2026. The chance of all four under a uniform draw without replacement is 3.56%, two-sided 7.12%. The separate [THIN ledger](../cases/t06_thin.csv) gives dates and finite-population tails for all splits with 2–9 observations and the longer-record opening checks. These 444 screen results include duplicated selections. Every two-sided probability reaches 1 after a Bonferroni adjustment across that ledger. This calculation ignores time clustering and basket composition.

## The turn and the current episode

- The [monitor](../cases/t06_monitor.csv) shows **AEX 1,146.94**, **OMXS30 3,380.7053** and **EURUSD 1.060108** making simultaneous extremes on 30 Dec. DAX 26,585.06 and EURO STOXX 50 6,311.32 remained below their 52-week highs of 26,771.88 and 6,551.22. The current prints are 18 FX sessions into an episode anchored by Stockholm on 3 Dec. AEX separately rearmed on 29 Dec. The first possible fresh pooled observation under the 40-session rule is 1 Feb 2027. This is a spacing date, with no assertion that the price condition will hold.
- At the 30 Dec cut, the prior Treasury session's +22 bp curve was the only positive regime flag. The other inputs were a below-mean S&P, above-mean DXY and 10y yield, and a raising Fed. Four contemporaneous linked flags held, with AUDJPY the exception. Only **29 Sep 2021 and 3 Dec 2026** combined a linked majority with fewer than three regime flags. The gap narrowed by +5 in 2/2 vs 199/482 comparable starts, THIN. The chance of both is 17.00% under the same finite-population draw. One of the two observations is the current episode.
- From the 3 Dec decision through the 10 Dec US close, EURUSD fell 0.51%, the Swedish index in EUR fell 1.18%, and in USD fell 1.68% vs the S&P's 4.15% loss. The scheduled +21 and +63 exits are 5 Jan and 8 Mar 2027, split **19 + 2** and **19 + 44** at the 31 Dec close. From the 30 Dec repeat, +5 is 7 Jan (1 + 4), +21 is 1 Feb (1 + 20) and +63 is 2 Apr (1 + 62), outside Q1. Through 31 Mar 2027 there are 1 + 60 scheduled S&P sessions. [All forthcoming dates](../cases/t06_clock.csv).
- [Year legs](../cases/t06_yearlegs.csv) and [comparison legs](../cases/t06_turn_summary.csv) split a path at the final scheduled December mark in each component. Cash retained before the next opening has zero equity return. Portfolio legs compound to the whole. The only complete +21 year-crossing observation, 18 Dec 2024, returned −0.58% in USD through 31 Dec and +7.34% from that close to 22 Jan 2025, vs +1.30% and −0.34% on average for 389 comparable crossings. THIN.

## Sources wanted

A continuous 17:00 NY FX history through holiday interruptions, complete Stockholm and euro-area daily opens back to 1999 and same-time executable local and currency marks. The [public Dukascopy check](../cases/t06_sources_wanted.csv) returned HTTP 403. No bypass was attempted. The shared [source limitations](scan_inputs.md#sources-wanted) also apply.

## Reproduce

From the D17 folder run `python code/t06_study.py`, then `T06_EXTENDED=1 python code/t06_study.py`. Run `python code/t06_calendar.py` and the same command with `T06_EXTENDED=1`. Then run `python code/t06_records.py`, `python code/t06_thin.py`, `python code/t06_chart.py` and `python code/t06_verify.py`. The verifier rebuilds extreme dates independently from direct lookbacks, reprices the member paths, checks currency identities and compounds every observed annual bridge. The alternative-clock files carry the prefix `t06_long_`. Headings in the CSVs ending in `_a` and `_b` refer to the two calendar legs. Returns are percent, differences are percentage points and `_k` is an integer hit count.
