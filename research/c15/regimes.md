# Known-day regimes

**All eight comparable flags are reversals.** They represent seven distinct observation sets. Three keep the same three-horizon read both when each date gets one vote and when daily controls are restricted to the same state. At the following session's close none of those three clears its own state's daily range at every horizon.

[Study](study.md) · [Calendar blocks](periods.md) · [Combined](combined.md) · [Market clocks](markets.md) · [Inflation and Fed](inflation.md) · [Data](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c15-regimes-data/research/c15/results)

## What drove the three reversals?

- **[High VIX, four-hour extreme low](h4.md)** · 11801. A 60–75 SMA200 stretch after a VIX close above 25 preceded a +0.980σ five-session rebound, 18 up in 25. This was the only unconditional flag. The dated close captured +0.337σ and at most one signal could still have been fresh for today's morning build. The ten-session bar result clears the high-VIX upper quartile by 0.0011σ.
- **[High rates volatility, peer turned first](hybrid_checks.md)** · 11260. The up-strike yield or slope fell in 29 of 37 observations. Five-session median −1.041σ against −0.238σ without the peer signal. The second half begins in March 2008. With 29 observations in 2007–08 and one after 2015, a sign in both halves says little about distinct cycles.
- **[Quiet FX, policy data alone](hybrid_checks.md)** · 11234. The up-strike leg fell −0.751σ against +0.166σ for the comparator. Fifteen US payroll releases account for all 22 dates. None of the legs is an FX pair. Removing 18 energy observations flips the median to +0.442σ. Allowing other catalysts expands the sample from 33 to 475 and reduces the median to −0.153σ.

The remaining five labels depend on weighting or reference choice. For example, 11291's two versions have the same positive observations, with 24 of 43 five-session outcomes in 2010. Giving each date one vote takes +1.033σ to +0.337σ. The local 2–4% CPI flag contains 21 UK 10y observations in 27. The low-VIX peer/change reversal loses its consistent direction against low-VIX daily starts.

## How large was the search?

Each pair in the horizon columns is **continuations / reversals**. A consistent read requires the same direction outside the matched daily interquartile range at 2, 5 and 10 sessions. Eligibility requires a direction, 20 observations and ten dates throughout. For a catalyst contrast both arms must be non-thin. Flag means **worth a look** under the [pre-scan rule](design.md). All other cells are **chance level**.

<!-- horizons -->
| Native test | Eligible | 2d C/R | 5d C/R | 10d C/R | Consistent | Flags |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Unconditional | 14,205 | 51/78 | 51/78 | 43/65 | 4 | 1 |
| Inclusive | 56,677 | 152/314 | 169/527 | 190/970 | 56 | 6 |
| Exact | 6,549 | 23/38 | 29/71 | 32/71 | 10 | 1 |
<!-- /horizons -->

Of 77,431 eligible native comparisons, 75,060 read nothing at all three horizons. Of the 70 consistent labels, 58 fell short of 20 dates and four more failed sign stability. The 500 shuffled panels averaged **2.87 flags**, and 29 reached eight or more. For the unconditional scan alone, 156 of 500 panels had at least one flag. A top percentile on one row can coexist with a fairly common result across a whole screen.

## All comparable flags

Arrows show the side of the quoted outcome, including Hybrid A or B. Joint is the weaker signed strike payoff. C/R means continuation/reversal. Five-session n, dates, medians and halves follow the original quote in σ. All listed halves align in sign at **every** horizon. Pct gives the percentage of 500 shuffles beaten at the common three-horizon displacement, then at five sessions alone. Multiple labels on the same set of observations share a line.

`all` is unconditional. `i` allows additional catalysts, `e` requires the exact set with all seven measured. 1 central bank, 2 policy data, 3 seasonal shift, 4 MA5 turn, 5 peer turn, 6 change into event and 7 run-up. `3+` alone means three or more catalysts.

<!-- flags -->
| State | Series · band | Test | Read | n/dates | 5d / by date | 5d halves | Pct / 5d |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| VIX <15 | 11284 surge A↓ bp · 75-90 | i5+6 | R | 27/20 | +0.520 / +0.460 | +0.520 / +0.640 | 100 / 98.2 |
| VIX >25 | 11801 extreme low H4.stretch200↓ % · 60-75 | all | R | 25/25 | +0.980 / +0.980 | +0.287 / +1.499 | 100 / 100 |
| G10 FX RV low | 11234 extreme low A↑ % · 60-75 | e2 | R | 33/22 | −0.751 / −0.659 | −0.768 / −0.751 | 99.8 / 99 |
| US 10y RV mid | 11202 surge Joint↑ · 95-99 | i1+4 | R | 47/26 | −1.385 / −0.940 | −1.798 / −0.825 | 100 / 100 |
| US 10y RV mid | 11291 surge B↓ % · 95-99 | i1, i1+6 | R | 43/25 | +1.033 / +0.337 | +1.316 / +0.567 | 100 / 100 |
| US 10y RV high | 11260 drop B↑ bp · 60-75 | i5 | R | 37/27 | −1.041 / −1.023 | −1.273 / −1.023 | 100 / 100 |
| Local CPI 2–4% | 11333 drop A↓ bp · 75-90 | i5+6 | R | 27/22 | +1.052 / +0.834 | +0.873 / +1.112 | 100 / 100 |
<!-- /flags -->

## Which states showed direction?

Each cell gives **C/R of eligible**. Native columns cover C13 scores ≥60. Multi-tab counts separate the sign mix. The [pooled-sign sensitivity](combined.md) finds two overlapping rates cases. A dash means no eligible comparison. The same observation can occur once under each of ten regime definitions.

<!-- blocks -->
| Cut | State | Unconditional | Inclusive | Exact | Native flags | Multi-tab |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 44 | VIX <15 | 0/1 of 420 | 0/1 of 1,846 | 0/0 of 198 | 1 | 0/0 of 1,384 |
| 45 | VIX 15–25 | 0/0 of 706 | 0/3 of 2,728 | 0/0 of 349 | 0 | 0/0 of 2,116 |
| 46 | VIX >25 | 0/1 of 314 | 0/5 of 1,639 | 1/0 of 164 | 1 | 0/0 of 825 |
| 47 | VIX below median | 0/0 of 785 | 0/1 of 2,783 | 0/0 of 356 | 0 | 0/0 of 2,115 |
| 48 | VIX ≥ median | 1/0 of 651 | 0/0 of 2,547 | 0/1 of 303 | 0 | 0/0 of 1,971 |
| 49 | G10 FX RV low | 0/0 of 468 | 0/0 of 2,226 | 0/1 of 241 | 1 | 0/0 of 1,750 |
| 50 | G10 FX RV mid | 0/0 of 406 | 0/0 of 1,893 | 1/0 of 229 | 0 | 0/0 of 1,366 |
| 51 | G10 FX RV high | 0/0 of 574 | 0/1 of 2,174 | 0/0 of 247 | 0 | 0/0 of 1,527 |
| 52 | US 10y RV low | 0/0 of 487 | 0/1 of 2,273 | 0/0 of 277 | 0 | 0/0 of 1,805 |
| 53 | US 10y RV mid | 0/0 of 367 | 0/3 of 1,833 | 0/0 of 184 | 3 | 0/0 of 1,291 |
| 54 | US 10y RV high | 0/0 of 588 | 3/4 of 2,174 | 0/1 of 251 | 1 | 0/0 of 1,544 |
| 55 | US CPI <2% | 0/1 of 577 | 0/1 of 2,186 | 0/1 of 269 | 0 | 0/0 of 1,633 |
| 56 | US CPI 2–4% | 0/0 of 589 | 0/1 of 2,520 | 0/1 of 283 | 0 | 0/0 of 1,973 |
| 57 | US CPI >4% | 0/0 of 309 | 0/1 of 1,492 | 0/0 of 139 | 0 | 0/0 of 723 |
| 58 | Local CPI <2% | 0/0 of 492 | 0/1 of 1,689 | 0/0 of 193 | 0 | 0/0 of 1,312 |
| 59 | Local CPI 2–4% | 0/0 of 410 | 1/3 of 1,729 | 0/0 of 196 | 1 | 0/0 of 1,400 |
| 60 | Local CPI >4% | 0/0 of 364 | 0/2 of 1,301 | 0/0 of 89 | 0 | 0/0 of 581 |
| 61 | DXY <200d | 0/0 of 672 | 4/0 of 2,519 | 0/0 of 299 | 0 | 0/0 of 1,956 |
| 62 | DXY ≥200d | 0/0 of 755 | 0/3 of 2,817 | 0/0 of 355 | 0 | 0/0 of 2,129 |
| 63 | SPX drawdown >10% | 0/0 of 361 | 0/2 of 1,690 | 0/0 of 161 | 0 | 0/0 of 872 |
| 64 | SPX drawdown ≤10% | 0/0 of 1,024 | 1/3 of 3,475 | 0/0 of 467 | 0 | 0/0 of 2,637 |
| 65 | 2s10s ≥0 | 0/0 of 1,122 | 0/3 of 3,663 | 0/1 of 504 | 0 | 0/0 of 2,730 |
| 66 | 2s10s <0 | 0/0 of 281 | 1/2 of 1,257 | 0/0 of 85 | 0 | 0/0 of 570 |
| 67 | Fed hiking | 0/0 of 556 | 0/1 of 2,013 | 1/0 of 210 | 0 | 0/0 of 1,557 |
| 68 | Fed holding | 0/0 of 514 | 0/0 of 2,198 | 0/0 of 266 | 0 | 0/0 of 1,574 |
| 69 | Fed cutting | 0/0 of 413 | 4/0 of 2,012 | 0/1 of 234 | 0 | 0/0 of 1,484 |
<!-- /blocks -->

## State × single catalyst

The entries below show **consistent / eligible**, before the extra date, halves and shuffle checks. Inclusive tests allow co-occurring catalysts. Of 3,554 central-bank and 2,702 peer-turn comparisons, one in each set passes every check. None does for the other five single catalysts. The run-up test has three consistent labels out of 1,606, all chance level. The precise hot and cold splits, all pairs and 3+ are in `regime_catalysts.csv` and the [full grids](query.md).

<!-- catalysts -->
| State | CB | Data | Season | Turn | Peer | Change | Run-up |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| VIX <15 | 0/118 | 0/81 | 0/123 | 0/81 | 0/90 | 0/62 | 0/49 |
| VIX 15–25 | 0/176 | 0/126 | 0/167 | 0/111 | 0/122 | 0/94 | 0/81 |
| VIX >25 | 1/96 | 0/79 | 0/89 | 0/71 | 0/82 | 0/61 | 1/46 |
| VIX below median | 0/171 | 0/134 | 0/181 | 0/113 | 0/126 | 0/97 | 0/78 |
| VIX ≥ median | 0/163 | 0/115 | 0/163 | 0/110 | 0/122 | 0/83 | 0/83 |
| G10 FX RV low | 0/141 | 0/98 | 0/140 | 0/93 | 0/99 | 0/75 | 0/68 |
| G10 FX RV mid | 0/117 | 0/88 | 0/109 | 0/82 | 0/93 | 0/68 | 0/46 |
| G10 FX RV high | 0/130 | 0/102 | 0/142 | 0/98 | 0/115 | 0/72 | 0/60 |
| US 10y RV low | 0/144 | 0/108 | 0/136 | 0/92 | 0/104 | 0/76 | 0/65 |
| US 10y RV mid | 1/111 | 0/79 | 0/111 | 0/84 | 0/87 | 0/59 | 0/48 |
| US 10y RV high | 0/133 | 0/99 | 0/132 | 0/94 | 1/107 | 0/73 | 0/66 |
| US CPI <2% | 0/133 | 0/106 | 0/149 | 0/94 | 0/105 | 0/71 | 0/62 |
| US CPI 2–4% | 0/168 | 0/108 | 0/154 | 0/106 | 0/117 | 0/84 | 0/77 |
| US CPI >4% | 0/86 | 0/74 | 0/80 | 0/69 | 0/77 | 0/58 | 0/40 |
| Local CPI <2% | 0/106 | 0/89 | 0/105 | 0/69 | 0/87 | 0/63 | 0/37 |
| Local CPI 2–4% | 0/119 | 0/90 | 0/107 | 0/74 | 0/88 | 0/66 | 0/38 |
| Local CPI >4% | 0/79 | 0/64 | 0/78 | 0/63 | 0/72 | 0/47 | 0/28 |
| DXY <200d | 1/151 | 0/117 | 0/158 | 0/103 | 0/115 | 0/85 | 0/76 |
| DXY ≥200d | 0/179 | 0/133 | 0/191 | 0/120 | 0/127 | 0/92 | 0/85 |
| SPX drawdown >10% | 0/100 | 0/82 | 0/95 | 0/73 | 0/88 | 0/60 | 0/45 |
| SPX drawdown ≤10% | 1/230 | 0/174 | 0/252 | 0/135 | 0/147 | 0/128 | 0/106 |
| 2s10s ≥0 | 0/243 | 0/185 | 0/266 | 0/144 | 0/163 | 0/137 | 1/116 |
| 2s10s <0 | 0/72 | 0/46 | 0/66 | 0/61 | 0/68 | 0/37 | 0/32 |
| Fed hiking | 0/128 | 0/86 | 0/126 | 0/82 | 0/96 | 0/68 | 0/51 |
| Fed holding | 0/134 | 0/101 | 0/149 | 0/98 | 0/110 | 0/78 | 0/63 |
| Fed cutting | 0/126 | 0/90 | 0/106 | 0/86 | 0/95 | 0/69 | 1/60 |
<!-- /catalysts -->

<details>
<summary>Remaining comparable directions, all chance level</summary>

Each label gives the series ID and test. D means fewer than 20 dates, H means inconsistent halves, S means at most 95% of shuffles beaten. Use the [offline reader](README.md#read-the-results) for the underlying counts and magnitudes.

<!-- rest -->
| State | Continuation | Reversal |
| --- | --- | --- |
| VIX <15 | — | 12930 all (H) |
| VIX 15–25 | — | 11291 i1+4 (D), 11291 i1+5 (D), 11303 i4+6 (DH) |
| VIX >25 | 11179 e2+6 (D) | 11171 i2+7 (D), 11212 i1 (H), 11212 i1+2 (D), 11212 i1+6 (H), 12911 i7 (D) |
| VIX below median | — | 11291 i1+4 (D) |
| VIX ≥ median | 2159 all (D) | 11252 e5 (D) |
| G10 FX RV mid | 11234 e1+3 (DH) | — |
| G10 FX RV high | — | 11303 i2+4 (DH) |
| US 10y RV low | — | 11181 i1+5 (D) |
| US 10y RV high | 11169 i2+7 (D), 11169 i3+7 (D), 11182 i2+7 (D) | 11252 e5 (D), 11260 i3+5 (D), 11292 i5+6 (D), 11303 i2+4 (DH) |
| US CPI <2% | — | 11181 i2+4 (D), 11234 e1 (D), 12784 all (D) |
| US CPI 2–4% | — | 11284 i2+5 (D), 11296 e3+ (D) |
| US CPI >4% | — | 11303 i2+4 (DH) |
| Local CPI <2% | — | 11181 i2+4 (D) |
| Local CPI 2–4% | 12873 i1+7 (D) | 11284 i2+5 (D), 11333 i1+5 (D) |
| Local CPI >4% | — | 11221 i2+7 (D), 11303 i2+4 (DH) |
| DXY <200d | 12873 i1 (D), 12873 i1+3 (D), 12873 i1+6 (D), 12873 i1+7 (D) | — |
| DXY ≥200d | — | 11212 i4+6 (D), 11303 i2+4 (DH), 11333 i5+6 (D) |
| SPX drawdown >10% | — | 11221 i2+7 (D), 11303 i2+4 (DH) |
| SPX drawdown ≤10% | 11182 i2+7 (D) | 11407 i3+ (H), 13018 i1 (D), 13018 i1+6 (D) |
| 2s10s ≥0 | — | 11252 e5 (D), 11300 i3+7 (DH), 11300 i6+7 (DH), 11300 i7 (DH) |
| 2s10s <0 | 11284 i1+2 (D) | 11291 i5+6 (D), 11303 i2+4 (DH) |
| Fed hiking | 12866 e2+6 (D) | 11303 i2+4 (DH) |
| Fed cutting | 11182 i6+7 (DH), 11182 i7 (DH), 12873 i1+3 (DH), 12873 i1+7 (DH) | 11252 e5 (D) |
<!-- /rest -->

</details>

## Conditional samples with thin comparators

Counting every measurable positive arm gives **23 flags in 97,531** tests. The 15 additional labels below describe 11 sets of readings. Each meets the standalone rule. The other arm is thin, so a catalyst's incremental effect is uncertain.

- Hybrid 11326 alone contributes eight labels. In the >10% drawdown data case, 13 of 23 entries occurred in 2022 and nine used TLT. The comparator has just 14 observations.
- [Scanner 12930](scanner_checks.md) includes cash VIX on 12 of the 25 change-into-event dates. Removing it turns the five-day median positive. All the Scanner cases lose their three-horizon read at the next close.
- No separate C14 change series qualifies in 21,641 comparable state tests. There are no flags in 10,925 unconditional native tests under score 60.

<!-- thin -->
| State | Series · band | Test | Read | n/dates | 5d / by date | 5d halves | Pct / 5d |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| VIX >25 | 12911 extreme low Z20↓ % · 75-90 | i3+ | R | 43/34 | +0.690 / +0.588 | +0.637 / +1.019 | 100 / 100 |
| G10 FX RV low | 11326 surge A↓ % · 95-99 | e3+, i3+ | R | 23/20 | +0.663 / +0.665 | +0.663 / +1.130 | 100 / 99.8 |
| DXY ≥200d | 11310 surge A↑ bp · 95-99 | i3+ | R | 43/26 | −0.809 / −0.338 | −0.438 / −0.911 | 100 / 100 |
| DXY ≥200d | 11310 surge A↑ bp · 95-99 | i6 | R | 47/28 | −0.630 / −0.290 | −0.239 / −0.885 | 100 / 100 |
| SPX drawdown >10% | 11326 surge A↓ % · 95-99 | e3+, i2, i2+6 | R | 23/22 | +0.625 / +0.652 | +0.737 / +0.320 | 100 / 99.4 |
| SPX drawdown >10% | 11326 surge A↓ % · 95-99 | i2+3 | R | 21/21 | +0.625 / +0.625 | +0.884 / +0.398 | 100 / 98.8 |
| SPX drawdown >10% | 11326 surge A↓ % · 95-99 | i3+ | R | 25/24 | +0.679 / +0.708 | +1.068 / +0.398 | 100 / 100 |
| SPX drawdown >10% | 11326 surge A↓ % · 95-99 | i3+6 | R | 23/23 | +0.679 / +0.679 | +1.103 / +0.310 | 100 / 99.6 |
| SPX drawdown ≤10% | 12930 extreme high STRETCH↑ % · 75-90 | i2+6 | R | 22/22 | −0.662 / −0.662 | −0.597 / −1.002 | 100 / 99.6 |
| SPX drawdown ≤10% | 12930 extreme high STRETCH↑ % · 75-90 | i2+7 | R | 24/24 | −0.662 / −0.662 | −0.658 / −0.803 | 100 / 100 |
| SPX drawdown ≤10% | 12930 extreme high STRETCH↑ % · 75-90 | i6, i6+7 | R | 25/25 | −0.720 / −0.720 | −0.332 / −0.990 | 100 / 100 |
<!-- /thin -->

## Information available on the day

- Take the latest observation **strictly before** the C14 public date. Dates with missing inputs drop only from that split. Market states cover all 8,020 calendar days. Use trailing one-year and three-year distributions excluding the session being ranked. The 200-session DXY mean and trailing S&P high include the latest completed session.
- G10 FX and US 10y use **21-session realised volatility**. Their thresholds are rolling terciles. No verified long public implied-index history was available. A high-tercile reading cannot establish that option premium was rich.
- [Inflation](inflation.md) uses publication dates where available and documented release lags elsewhere. US CPI covers 619,066 of 621,865 extremes. Local CPI covers 338,947 of 340,905 with a mapped jurisdiction, including Countries by reporting economy. Some vintages and release dates are estimates. The Fed state carries a hike or cut for nine months from the last announced change, then switches to holding.
- The first daily reference follows C14, holding the contributing market-years fixed across both arms. A separate [state-matched check](diagnostics.py) reselects starts within the same regime. Seven of eight comparable flags keep the reversal against that range. Weighting dates equally leaves only three. Neither sensitivity changes the nominal labels.
