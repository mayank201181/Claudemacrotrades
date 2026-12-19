# Calendar blocks

**No comparable extreme repeated a direction in two non-overlapping blocks of the same length.** This holds even before the extra checks for 20 dates, stable halves and the shuffle. Eleven catalyst labels are worth a look in individual windows. They reduce to **eight distinct sets of observations**. None retains a three-horizon direction with equal weight by date.

[Study](study.md) · [Regimes](regimes.md) · [Combined](combined.md) · [How to read a cell](query.md) · [Data](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c15-regimes-data/research/c15/results)

## Which results repeat?

The unit is a specific row type, side, outcome, unit, score band and test. Compare like with like within each window family. Count a repeat only when the same direction occurs at least twice. A majority requires more than half the eligible windows. The conclusion is identical using all scheduled windows.

| Family | Scheduled | Row × tests seen | Eligible in ≥2 | Direction once | Same direction twice | Majority | Worth a look |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 years | 3 | 4,332 | 2,625 | 11 | 0 | 0 | 4 |
| 5 years | 5 | 3,453 | 2,394 | 14 | 0 | 0 | 5 |
| 2 years | 11 | 2,857 | 2,027 | 14 | 0 | 0 | 0 |
| Rolling 2 years | 21 | 3,028 | 2,594 | 31 | 1 | 0 | 2 |

- **The only comparable repeat** is 11284, Hybrid SURGE, leg A ↓ bp, 75–90, ahead of a central bank event with a seasonal shift. Reversal in 2018–19 and 2019–20, two of eight eligible rolling windows. The samples overlap in 2019. They have only 14 and 16 dates and five-session medians of +0.550σ and +0.508σ. Both are chance level.
- **The four decade flags** all come from 2015–24. Two are identical Hybrid samples. The other two describe the same 27 Moves drops under two catalyst names. Eleven of those drops fell in 2020. The second half starts on 9 March 2020. Removing 2020 flips the five-session median from −0.735σ to +0.087σ. Removing the six US 10y observations from the Hybrid sample takes its −0.758σ to zero.
- **The five-year reversals** include a data/run-up joint payoff whose 60 observations all occurred in 2008–09. Its match in the rolling table is exactly the same set. The 2010–11 peer-turn result has 64 of 66 observations in 2010. Both halves begin in January 2010.
- **Unconditional extremes** supplied three consistent labels in 8,246 tests, all Moves with fewer than 20 dates. These are the 2016–17 and 2019–20 episodes, with 2019–20 counted again in rolling windows.

## How large was the search?

Each entry in the 2d, 5d and 10d columns is **continuations / reversals**. For a row to be consistent, the same direction must clear the matched daily interquartile range at all three horizons. A cell needs 20 outcomes and ten dates at each horizon. For a catalyst contrast, the group without the catalyst must also meet that minimum. A flag means **worth a look** under the [pre-scan rule](design.md). Other results are **chance level**.

<!-- horizons -->
| Native test | Eligible | 2d C/R | 5d C/R | 10d C/R | Consistent | Flags |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Unconditional | 8,246 | 36/34 | 28/44 | 29/78 | 3 | 0 |
| Inclusive | 44,015 | 144/296 | 120/523 | 170/1,021 | 61 | 11 |
| Exact | 3,947 | 20/34 | 19/50 | 15/65 | 8 | 0 |
<!-- /horizons -->

Of 56,208 eligible labels, 54,031 read nothing at all three horizons. The 72 consistent directions include 20 continuations and 52 reversals. Of these, 51 lacked 20 dates and another ten failed the halves check. The 500 shuffled panels averaged **2.25** flags. Eight panels reached the observed 11 or more. These panels retain duplicate labels and shared event dates within an instrument. Independent instruments can move together in a crisis, which makes a cross-market cluster easier to find than the null implies.

## All comparable flags

Arrows show the signal in the quoted outcome. A/B are Hybrid legs. Joint measures the weaker signed leg relative to its strike, which mechanically tends to be negative. C and R are continuation and reversal. All returns below are in horizon σ. Counts, by-date medians and chronological halves refer to five sessions. All reported halves agree in sign at **every** horizon. Pct is the percentage of 500 draws beaten on common displacement, followed by the five-session percentile.

`all` is unconditional. `i` allows other catalysts and `e` requires the exact set. 1 central bank, 2 policy data, 3 seasonality, 4 MA5 turn, 5 peer turn, 6 change into event, 7 pre-event run-up. `3+` alone means three or more catalysts. Multiple tests on the same source observations share a line.

<!-- flags -->
| Block | Series · band | Test | Read | n/dates | 5d / by date | 5d halves | Pct / 5d |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 10y 2015–2024 | 11182 surge B↓ bp · 60-75 | i6+7, i7 | C | 29/21 | −0.758 / −0.338 | −0.758 / −0.338 | 100 / 99.6 |
| 10y 2015–2024 | 12873 drop Moves↓ % · 90-95 | i1, i1+6 | C | 27/21 | −0.735 / −0.471 | −0.393 / −4.432 | 100 / 100 |
| 5y 2005–2009 | 11155 surge Joint↑ · 75-90 | i2+7 | R | 60/27 | −1.030 / −1.001 | −1.001 / −1.113 | 100 / 100 |
| 5y 2010–2014 | 11201 surge Joint↑ · 90-95 | i1+4 | R | 61/34 | −0.963 / −0.320 | −1.769 / −0.238 | 100 / 100 |
| 5y 2010–2014 | 11206 surge A↑ % · 90-95 | i3+4 | R | 45/20 | −0.760 / −0.687 | −0.328 / −0.887 | 100 / 100 |
| 5y 2010–2014 | 11206 surge A↑ % · 90-95 | i4 | R | 54/23 | −0.655 / −0.338 | −0.328 / −0.760 | 100 / 100 |
| 5y 2015–2019 | 11181 surge B↓ bp · 75-90 | i2+4 | R | 29/22 | +0.761 / +0.704 | +1.005 / +0.655 | 100 / 100 |
| Roll 2008–2009 | 11155 surge Joint↑ · 75-90 | i2+7 | R | 60/27 | −1.030 / −1.001 | −1.001 / −1.113 | 100 / 100 |
| Roll 2010–2011 | 11206 surge A↑ % · 90-95 | i5 | R | 66/20 | −0.554 / −0.393 | −0.329 / −1.171 | 100 / 100 |
<!-- /flags -->

## Which blocks show a consistent direction?

Each cell shows **C/R of eligible**. Native columns cover C13 scores ≥60. Multi-tab pools the six methods' counts after separating the sign mix. Their pooled-sign sensitivity is in [combined.md](combined.md). All periods start 1 January. † marks a shortened final ten- or five-year block. All 2026 windows end 16 December. A rolling window starting in an odd year coincides with a fixed two-year block.

<!-- blocks -->
| Cut | Block | Unconditional | Inclusive | Exact | Native flags | Multi-tab |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4 | 10y 2005–2014 | 0/0 of 460 | 0/1 of 2,111 | 0/1 of 256 | 0 | 0/0 of 1,395 |
| 5 | 10y 2015–2024 | 0/0 of 904 | 7/1 of 2,642 | 0/0 of 323 | 4 | 0/0 of 2,144 |
| 6 | 10y 2025–2026† | 0/0 of 180 | 0/1 of 1,227 | 0/0 of 109 | 0 | 0/0 of 719 |
| 7 | 5y 2005–2009 | 0/0 of 227 | 0/1 of 1,268 | 0/0 of 93 | 1 | 0/0 of 370 |
| 8 | 5y 2010–2014 | 0/0 of 288 | 0/9 of 1,642 | 0/0 of 183 | 3 | 0/0 of 993 |
| 9 | 5y 2015–2019 | 0/0 of 351 | 0/2 of 1,591 | 0/0 of 181 | 1 | 0/0 of 1,195 |
| 10 | 5y 2020–2024 | 0/0 of 575 | 0/1 of 1,868 | 0/0 of 201 | 0 | 0/0 of 1,366 |
| 11 | 5y 2025–2026† | 0/0 of 180 | 0/1 of 1,227 | 0/0 of 109 | 0 | 0/0 of 719 |
| 12 | 2y 2005–2006 | 0/0 of 44 | 0/0 of 42 | — | 0 | 0/0 of 17 |
| 13 | 2y 2007–2008 | 0/0 of 129 | 0/1 of 843 | 0/1 of 46 | 0 | 0/0 of 149 |
| 14 | 2y 2009–2010 | 0/0 of 153 | 0/1 of 1,163 | 0/1 of 88 | 0 | 0/0 of 321 |
| 15 | 2y 2011–2012 | 0/0 of 136 | 0/2 of 1,053 | 0/0 of 89 | 0 | 0/0 of 366 |
| 16 | 2y 2013–2014 | 0/0 of 141 | 0/0 of 950 | 0/0 of 83 | 0 | 0/0 of 373 |
| 17 | 2y 2015–2016 | 0/0 of 191 | 3/0 of 1,067 | 0/0 of 92 | 0 | 0/0 of 465 |
| 18 | 2y 2017–2018 | 0/0 of 140 | 0/0 of 894 | 0/0 of 87 | 0 | 0/0 of 461 |
| 19 | 2y 2019–2020 | 1/0 of 158 | 1/1 of 998 | 0/0 of 93 | 0 | 0/0 of 478 |
| 20 | 2y 2021–2022 | 0/0 of 205 | 0/0 of 1,178 | 0/1 of 101 | 0 | 0/0 of 448 |
| 21 | 2y 2023–2024 | 0/0 of 231 | 0/0 of 960 | 0/0 of 66 | 0 | 0/0 of 552 |
| 22 | 2y 2025–2026 | 0/0 of 180 | 0/1 of 1,227 | 0/0 of 109 | 0 | 0/0 of 719 |
| 23 | Roll 2005–2006 | 0/0 of 44 | 0/0 of 42 | — | 0 | 0/0 of 17 |
| 24 | Roll 2006–2007 | 0/0 of 86 | 0/0 of 283 | — | 0 | 0/0 of 69 |
| 25 | Roll 2007–2008 | 0/0 of 129 | 0/1 of 843 | 0/1 of 46 | 0 | 0/0 of 149 |
| 26 | Roll 2008–2009 | 0/0 of 171 | 0/2 of 1,190 | 0/0 of 93 | 1 | 0/0 of 294 |
| 27 | Roll 2009–2010 | 0/0 of 153 | 0/1 of 1,163 | 0/1 of 88 | 0 | 0/0 of 321 |
| 28 | Roll 2010–2011 | 0/0 of 134 | 1/9 of 1,055 | 0/0 of 81 | 1 | 0/0 of 340 |
| 29 | Roll 2011–2012 | 0/0 of 136 | 0/2 of 1,053 | 0/0 of 89 | 0 | 0/0 of 366 |
| 30 | Roll 2012–2013 | 0/0 of 149 | 0/0 of 1,013 | 0/0 of 89 | 0 | 0/0 of 387 |
| 31 | Roll 2013–2014 | 0/0 of 141 | 0/0 of 950 | 0/0 of 83 | 0 | 0/0 of 373 |
| 32 | Roll 2014–2015 | 0/0 of 176 | 0/0 of 970 | 0/0 of 85 | 0 | 0/0 of 402 |
| 33 | Roll 2015–2016 | 0/0 of 191 | 3/0 of 1,067 | 0/0 of 92 | 0 | 0/0 of 465 |
| 34 | Roll 2016–2017 | 0/1 of 158 | 1/1 of 1,021 | 1/0 of 90 | 0 | 0/0 of 517 |
| 35 | Roll 2017–2018 | 0/0 of 140 | 0/0 of 894 | 0/0 of 87 | 0 | 0/0 of 461 |
| 36 | Roll 2018–2019 | 0/0 of 146 | 0/2 of 956 | 0/0 of 85 | 0 | 0/0 of 472 |
| 37 | Roll 2019–2020 | 1/0 of 158 | 1/1 of 998 | 0/0 of 93 | 0 | 0/0 of 478 |
| 38 | Roll 2020–2021 | 0/0 of 199 | 0/0 of 1,038 | 0/0 of 100 | 0 | 0/0 of 436 |
| 39 | Roll 2021–2022 | 0/0 of 205 | 0/0 of 1,178 | 0/1 of 101 | 0 | 0/0 of 448 |
| 40 | Roll 2022–2023 | 0/0 of 271 | 0/1 of 1,262 | 0/0 of 98 | 0 | 0/0 of 587 |
| 41 | Roll 2023–2024 | 0/0 of 231 | 0/0 of 960 | 0/0 of 66 | 0 | 0/0 of 552 |
| 42 | Roll 2024–2025 | 0/0 of 175 | 0/0 of 901 | 0/0 of 63 | 0 | 0/0 of 584 |
| 43 | Roll 2025–2026 | 0/0 of 180 | 0/1 of 1,227 | 0/0 of 109 | 0 | 0/0 of 719 |
<!-- /blocks -->

<details>
<summary>Remaining comparable directions, all chance level</summary>

Each label gives the series ID and test. D means fewer than 20 dates, H means inconsistent halves, S means at most 95% of shuffles beaten. The [offline reader](README.md#read-the-results) supplies the observations, ratios and full cell names.

<!-- rest -->
| Block | Continuation | Reversal |
| --- | --- | --- |
| 10y 2005–2014 | — | 11211 i1+2 (H), 11296 e3+ (D) |
| 10y 2015–2024 | 11182 i2+7 (D), 11182 i3+7 (D), 12873 i1+3 (DH) | 11303 i2+4 (DH) |
| 10y 2025–2026† | — | 11179 i1+2 (H) |
| 5y 2010–2014 | — | 11202 i1+4 (D), 11206 i4+6 (DH), 11207 i3+4 (DH), 11264 i1 (H), 11264 i1+3 (DH), 11264 i1+6 (H) |
| 5y 2015–2019 | — | 11284 i1+2 (D) |
| 5y 2020–2024 | — | 11303 i2+4 (DH) |
| 5y 2025–2026† | — | 11179 i1+2 (H) |
| 2y 2007–2008 | — | 11296 e3+ (D), 11296 i3+ (D) |
| 2y 2009–2010 | — | 11202 i1+4 (D), 11211 e3+ (H) |
| 2y 2011–2012 | — | 11165 i1 (D), 11165 i1+6 (D) |
| 2y 2015–2016 | 11285 i2 (D), 11285 i2+6 (D), 11285 i3+6 (D) | — |
| 2y 2019–2020 | 11169 i3+7 (DH), 12873 all (DH) | 11284 i1+3 (D) |
| 2y 2021–2022 | — | 11217 e2+6 (DH) |
| 2y 2025–2026 | — | 11179 i1+2 (H) |
| Roll 2007–2008 | — | 11296 e3+ (D), 11296 i3+ (D) |
| Roll 2008–2009 | — | 11260 i5 (DH) |
| Roll 2009–2010 | — | 11202 i1+4 (D), 11211 e3+ (H) |
| Roll 2010–2011 | 11186 i1+2 (DH) | 11201 i1+4 (D), 11202 i4+6 (D), 11206 i1+3 (D), 11206 i3+5 (D), 11264 i1 (D), 11264 i1+3 (D), 11264 i1+6 (D), 11264 i3+6 (H) |
| Roll 2011–2012 | — | 11165 i1 (D), 11165 i1+6 (D) |
| Roll 2015–2016 | 11285 i2 (D), 11285 i2+6 (D), 11285 i3+6 (D) | — |
| Roll 2016–2017 | 11230 i4+6 (D), 11279 e3 (DH) | 11234 i3+4 (DH), 12871 all (DH) |
| Roll 2018–2019 | — | 11284 i1+2 (D), 11284 i1+3 (D) |
| Roll 2019–2020 | 11169 i3+7 (DH), 12873 all (DH) | 11284 i1+3 (D) |
| Roll 2021–2022 | — | 11217 e2+6 (DH) |
| Roll 2022–2023 | — | 11303 i2+4 (DH) |
| Roll 2025–2026 | — | 11179 i1+2 (H) |
<!-- /rest -->

</details>

## Positive samples with thin comparators

Counting every measurable positive arm gives **20 flags in 69,313** tests. The nine additional labels below are all Hybrid 11289. They pass the standalone checks but have only five to seven observations on the other side. They describe four samples, including a repeated 2009–10 window. They cannot establish that the named catalyst adds information.

<!-- thin -->
| Block | Series · band | Test | Read | n/dates | 5d / by date | 5d halves | Pct / 5d |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 5y 2010–2014 | 11289 surge Joint↑ · 99-100 | i1, i1+6 | R | 35/25 | −0.900 / −0.723 | −1.949 / −0.705 | 100 / 100 |
| 5y 2010–2014 | 11289 surge Joint↑ · 99-100 | i1+3 | R | 33/24 | −0.900 / −0.792 | −1.911 / −0.723 | 100 / 100 |
| 2y 2009–2010 | 11289 surge Joint↑ · 99-100 | i1, i1+6 | R | 39/21 | −0.850 / −0.708 | −0.400 / −1.821 | 100 / 100 |
| 2y 2009–2010 | 11289 surge Joint↑ · 99-100 | i1+3 | R | 38/21 | −0.791 / −0.708 | −0.400 / −1.769 | 100 / 100 |
| Roll 2009–2010 | 11289 surge Joint↑ · 99-100 | i1, i1+6 | R | 39/21 | −0.850 / −0.708 | −0.400 / −1.821 | 100 / 100 |
| Roll 2009–2010 | 11289 surge Joint↑ · 99-100 | i1+3 | R | 38/21 | −0.791 / −0.708 | −0.400 / −1.769 | 100 / 100 |
<!-- /thin -->

The separate C14 **change** cohort yielded no flag in 12,411 comparable tests. A single unpaired flag, Countries series 50265 in 2005–14 with a change into event, had 30 observations on 21 dates. The five-session equity median was +0.731σ, +0.774σ by date, with halves +0.687σ and +0.774σ and 500/500 wins. Its comparison group was empty. The 6,217 unconditional sub-60 native tests yielded no flags. [The archive bridge](README.md#reconciliation) accounts for older data and the pooled studies.
