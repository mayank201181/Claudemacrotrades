# 05 · The Brent roll and the cost of fading the front

[Scan](../stands_out.md) · [Pre-event states](t05_states.md) · [All paths](t05_paths.csv) · [Summary](t05_summary.csv) · [Curve receipts](t05_sources.csv) · [Shared receipts](market_sources.csv)

## Mark the February contract through expiry

21 Dec 2026 New York close. The active BZ=F quote of 88.59 matches March, while February remains listed through 30 Dec. The NYMEX Last Day proxy puts February–March at **2.02** per barrel. March–April at 1.83 would miss the strict $2 screen. This is day 2 of the new run. All prices below are USD/bbl.

| New York close | M1/M2 | M1 | M2 | M3 | M1−M2 | M2−M3 | Feb−Mar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-11-18 | 2027-01/2027-02 | 91.95 | 89.17 | 86.87 | 2.78 | 2.30 | 2.30 |
| 2026-11-30 | 2027-01/2027-02 | 95.66 | 90.44 | 87.96 | 5.22 | 2.48 | 2.48 |
| 2026-12-11 | 2027-02/2027-03 | 84.77 | 83.04 | 81.58 | 1.73 | 1.46 | 1.73 |
| 2026-12-18 | 2027-02/2027-03 | 90.02 | 87.80 | 85.73 | 2.22 | 2.07 | 2.22 |
| 2026-12-21 | 2027-02/2027-03 | 90.61 | 88.59 | 86.76 | 2.02 | 1.83 | 2.02 |

- **18 Nov → 18 Dec, 21 closes.** The M1 quote moved −2.10% while one rolled barrel earned +3.58% and February alone moved +0.95%. The generic Jan–Feb to Feb–Mar comparison gives −0.56 dollars. February–March itself moved only −0.08 dollars. Rolling a long calendar earned +2.18 dollars because the 30 Nov outgoing premium exceeded the incoming premium. This comparison uses a BZ=F fill on 30 Nov.
- **11 → 18 Dec, five closes.** M1 gained +6.19% but ended below both moving averages. At that pre-event close the latest usable NYMEX managed-money net was +1,521 contracts (14 Dec report available 16 Dec). The next report dated 16 Dec, available after the oil close on 18 Dec, was +1,139 at the 14th percentile over three years. The low net leaves scope for a squeeze. This is the CFTC futures-only 06765T market. It covers all expiries and says little about positioning in the ICE calendar.

## Returns and carry

From 2 Jan 1990 through 21 Dec 2026, 281 of 9,457 observed daily closes have M1−M2 strictly above $2/bbl, in 33 contiguous runs. Exclude 3 exact $2 closes. The first hit is 11 Sep 1990. Only complete windows count, leaving 279 through the 10 Dec 2026 signal at +5 and 267 through 20 Nov 2026 at +20. Many windows overlap. The live signal has no outcome.

**D close → D+5 / D+20 observed closes** throughout unless labelled. Pre-moves use D−6 → D−1 for a week and D−22 → D−1 for a month. The prior M1 quote rose or fell on every completed observation. Pairs of results within each row below are M1 / M2. Each column is a separate median.

| Prior M1 quote | Exit | n | Implied M1 / M2 % | Quoted Δ % | Roll pp | Held % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | +5 | 279 | +3.43 / +2.83 | −1.11 / −0.54 | 0.00 / 0.00 | +0.89 / +0.54 |
| All | +20 | 267 | +3.51 / +2.87 | −3.42 / −2.56 | +3.78 / +2.76 | +0.86 / +0.47 |
| M1 rose | +5 | 191 | +3.59 / +3.13 | −0.72 / −0.26 | 0.00 / 0.00 | +1.26 / +0.85 |
| M1 rose | +20 | 191 | +3.59 / +3.13 | −2.60 / −2.06 | +3.61 / +2.94 | +1.78 / +1.50 |
| M1 fell | +5 | 88 | +3.36 / +2.61 | −1.57 / −1.28 | 0.00 / 0.00 | −0.26 / −0.10 |
| M1 fell | +20 | 76 | +3.40 / +2.67 | −5.95 / −3.65 | +5.00 / +2.55 | −1.32 / −1.52 |

- **Implied at D.** 100 × (outgoing / incoming − 1), one hypothetical switch on an unchanged curve. On 21 Dec the rates were +2.28% and +2.11%. Neither is cash received at the roll.
- **Roll contribution.** Sum outgoing minus incoming prices at switches in [D, exit) and divide by the initial quote, in percentage points. Roll M1 to M2 and M2 to M3 at the outgoing prompt close. A last-day signal switches immediately. Exit uses the old contract if the exit itself is a roll day.
- **Held return.** For each signal add the roll contribution to the percentage change in the generic quote. Equivalently sum the daily dollar moves in the same delivery, divided by its initial notional. One barrel throughout, no interest, spread costs or slippage. Closing marks are estimates, especially at expiry. The median components need not sum to the median return.
- **Calendar.** Long one M1 and short one M2, both rolling. P&L in dollars per barrel. **Fixed M2** instead keeps the delivery that stood second at entry, even as it moves to the front. Every completed signal still has that delivery quoted at exit.

## Collapse and expiry

Count any close from D+1 through the named exit at or below the threshold. **Halved** means at most half the starting premium. **Same pair** stops at expiry of the starting M1, giving some observations less time. **After roll only** counts a first halving in a later pair. **Half at exit** checks just the last mark.

| Prior M1 quote | Exit | n | ≤$2 | ≤$1 | ≤$0 | Halved | Same pair | After roll only | Half at exit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | +5 | 279 | 71 | 22 | 1 | 52 | 14 | 38 | 39 |
| All | +20 | 267 | 125 | 88 | 13 | 133 | 43 | 90 | 85 |
| M1 rose | +5 | 191 | 38 | 13 | 0 | 32 | 9 | 23 | 25 |
| M1 rose | +20 | 191 | 72 | 55 | 5 | 90 | 30 | 60 | 50 |
| M1 fell | +5 | 88 | 33 | 9 | 1 | 20 | 5 | 15 | 14 |
| M1 fell | +20 | 76 | 53 | 33 | 8 | 43 | 13 | 30 | 35 |

The next pair can start flatter, so a shrinking generic premium can coexist with a profitable long calendar. These are outcomes grouped by the subsequent path, unavailable as entry signals. Medians and counts are in +5 / +20 order.

| First halving | n | Calendar $ | Long calendar up, n | M1 % | M2 % |
| --- | ---: | ---: | ---: | ---: | ---: |
| Halved before roll | 14 / 43 | −2.23 / −3.30 | 0 / 6 | −8.37 / −11.78 | −6.20 / −9.16 |
| Halved after roll only | 38 / 90 | −0.23 / −0.45 | 15 / 30 | +0.02 / −1.11 | +0.10 / −0.82 |
| Did not halve | 227 / 134 | +0.21 / +2.08 | 125 / 105 | +1.70 / +5.39 | +1.15 / +3.18 |

With the same prompt still live through D+5, 9/189 spreads halved. After a falling monthly M1 quote, 34/56 such spreads widened over D → D+5, median +0.32 dollars across 6 runs. All 7 [nearest calendar dates](t05_states.md) come from one run and 7 widened on a rolled basis to D+5. Keeping one nearest date per run gives 4/7 positive calendar returns instead ([distinct runs](t05_unique.csv)).

## Conditioning on the prior month

Each cell gives **+5 / +20**, with medians except for counts. The split uses unadjusted nearby prices unless marked held. A run starts above $2 and lasts until the first close at or below $2. A single day qualifies and rolls do not reset the count. To remove overlap, keep the first signal, skip the next 20 closes and repeat. Long runs can then contribute more than once. Switch rows use the roll calendar.

| Condition | n | Runs | M1 % | M2 % | Fixed M2 % | Calendar $ | Halved, n |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 279 / 267 | 32 / 31 | +0.89 / +0.86 | +0.54 / +0.47 | +0.70 / −0.32 | +0.01 / +0.15 | 52 / 133 |
| M1 rose | 191 / 191 | 18 / 18 | +1.26 / +1.78 | +0.85 / +1.50 | +1.06 / +0.87 | −0.09 / +0.18 | 32 / 90 |
| M1 fell | 88 / 76 | 17 / 16 | −0.26 / −1.32 | −0.10 / −1.52 | −0.36 / −2.09 | +0.19 / +0.01 | 20 / 43 |
| Held M1 rose | 218 / 216 | 23 / 22 | +1.36 / +1.71 | +1.06 / +1.32 | +1.49 / +0.85 | −0.04 / +0.14 | 37 / 97 |
| Held M1 fell | 61 / 51 | 13 / 13 | −0.77 / −1.45 | −0.68 / −1.20 | −0.68 / −2.45 | +0.17 / +0.19 | 15 / 36 |
| M1 fell, held M1 rose | 27 / 25 | 8 / 7 | +2.72 / −0.37 | +1.73 / −3.33 | +2.27 / −1.73 | +0.23 / −0.44 | 5 / 7 |
| M2 rose | 190 / 190 | 18 / 18 | +1.08 / +1.61 | +0.82 / +1.14 | +0.95 / +0.65 | −0.09 / +0.16 | 31 / 88 |
| M2 fell | 89 / 77 | 19 / 18 | +0.10 / −0.37 | +0.20 / −0.69 | −0.16 / −1.40 | +0.21 / +0.05 | 21 / 45 |
| Spread widened | 198 / 194 | 25 / 25 | +1.20 / +3.02 | +0.78 / +2.98 | +0.82 / +2.18 | +0.14 / +0.64 | 40 / 93 |
| Spread narrowed | 81 / 73 | 12 / 11 | −0.35 / −7.18 | −0.49 / −7.79 | −0.52 / −8.37 | −0.16 / −0.63 | 12 / 40 |
| Same prompt to exit | 189 / 17 | 13 / 5 | +0.84 / +5.01 | +0.54 / +5.01 | +0.54 / +5.01 | +0.05 / +0.20 | 9 / 6 |
| Switched by exit | 90 / 250 | 25 / 31 | +0.96 / +0.82 | +0.55 / +0.29 | +0.97 / −0.48 | −0.12 / +0.14 | 43 / 127 |
| First close in run | 32 / 31 | 32 / 31 | +1.41 / +4.93 | +1.14 / +5.78 | +1.51 / +5.11 | −0.02 / +0.09 | 13 / 23 |
| 20 closes skipped | 33 / 32 | 25 / 25 | +1.06 / +3.31 | +0.93 / +3.84 | +1.06 / +3.38 | +0.05 / +0.12 | 16 / 23 |
| No switch at entry | 253 / 242 | 20 / 19 | +0.89 / +0.57 | +0.54 / +0.16 | +0.70 / −0.78 | +0.04 / +0.13 | 34 / 112 |
| Switch at entry | 26 / 25 | 20 / 20 | +0.56 / +1.94 | +0.56 / +3.03 | +0.58 / +2.06 | −0.21 / +0.19 | 18 / 21 |
| Day two | 13 / 13 | 13 / 13 | +1.68 / +6.07 | +1.75 / +5.01 | +1.42 / +5.01 | −0.09 / −0.13 | 4 / 8 |

## Does the weekly rally conflict with the monthly curve move?

**Live first match on 21 Dec 2026.** The run above $2 began on 18 Dec, but its prior M1 move from 10 to 17 Dec was −0.58%. Only the second close met both conditions. The most recent completed first match was 9 Oct 2026. March is the live second contract. The next-close entry would be 22 Dec, still unobserved at cutoff. January-expiry March protection is a current hedge idea.

An exploratory comparison adds a rising M1 quote from D−6 to D−1 and signs the change in the M1−M2 premium from D−22 to D−1. The current combination is a rally with a narrower premium. **First per run** takes the first day meeting both conditions within each run above $2. **Fixed pair** compares the D−1 delivery pair at both endpoints. 4 signals lack the necessary fourth contract at D−22. **Held calendar lost** uses rolled dollar P&L instead of a quote change. Outcomes are D → +5 / +20.

| Prior state | n | Runs | M1 % | M2 % | Fixed M2 % | Fixed M2 down, n | Calendar $ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Week up, narrower | 37 / 34 | 9 / 9 | −2.33 / −12.52 | −1.85 / −10.46 | −1.85 / −11.69 | 21 / 29 | −0.48 / −1.23 |
| Week up, wider | 127 / 125 | 20 / 20 | +1.68 / +3.05 | +1.27 / +3.03 | +1.62 / +2.67 | 57 / 54 | −0.09 / +0.30 |
| Week up, narrower first per run | 9 / 9 | 9 / 9 | −2.33 / −2.09 | −1.95 / −2.65 | −2.38 / −2.89 | 6 / 6 | −0.43 / −0.56 |
| Week up, wider first per run | 20 / 20 | 20 / 20 | +1.73 / +3.52 | +1.51 / +4.52 | +1.85 / +3.54 | 7 / 8 | +0.08 / −0.03 |
| Week up, narrower before 2026 | 6 / 6 | 6 / 6 | −3.07 / −2.73 | −2.88 / −3.05 | −3.10 / −2.92 | 5 / 4 | −0.36 / −0.50 |
| Week up, narrower in 2026 | 31 / 28 | 3 / 3 | −1.91 / −13.44 | −1.01 / −11.02 | −1.01 / −12.24 | 16 / 25 | −0.66 / −1.57 |
| Week up, fixed pair narrower | 15 / 15 | 4 / 4 | +2.89 / −9.25 | +2.13 / −8.95 | +2.13 / −10.29 | 5 / 12 | +0.03 / −1.06 |
| Week up, fixed pair wider | 146 / 142 | 22 / 22 | +0.95 / +1.68 | +0.46 / +1.09 | +0.73 / +0.18 | 71 / 71 | −0.20 / +0.19 |
| Week up, held calendar lost | 18 / 17 | 4 / 4 | −5.06 / −14.31 | −3.97 / −12.48 | −3.97 / −11.99 | 13 / 14 | −1.03 / −2.84 |

The fixed-pair version reverses the near-term sign. A March put spread is worth pricing as cover only. The +20 horizon runs beyond 8 Jan. The option cost and implied skew are unobserved. The first qualifying dates below have non-overlapping D → D+20 windows. Week is the M1 percentage move, month Δ is the generic premium change in dollars, spread is the premium at D.

| First D | D+5 | D+20 | Week % | Month Δ $ | Spread $ | M1 % | Fixed M2 % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1990-10-09 | 1990-10-16 | 1990-11-06 | +3.43 | −0.11 | 2.15 | −5.45 / −16.16 | −3.82 / −15.13 |
| 2011-06-15 | 2011-06-22 | 2011-07-13 | +2.89 | −1.08 | 4.09 | +1.02 / +4.93 | +1.06 / +5.11 |
| 2011-10-14 | 2011-10-21 | 2011-11-11 | +5.09 | −0.84 | 2.45 | −2.33 / +1.68 | −2.38 / +1.72 |
| 2022-03-28 | 2022-04-04 | 2022-04-26 | +11.79 | −0.38 | 2.99 | −1.56 / −3.81 | −1.79 / −4.11 |
| 2022-06-30 | 2022-07-07 | 2022-07-28 | +4.05 | −3.43 | 5.78 | −3.81 / −1.65 | −4.02 / −1.73 |
| 2022-08-29 | 2022-09-05 | 2022-09-26 | +4.41 | −3.33 | 2.16 | −8.09 / −19.20 | −6.99 / −18.33 |
| 2026-04-16 | 2026-04-23 | 2026-05-14 | +0.19 | −0.05 | 5.82 | +5.71 / +10.00 | +6.18 / +12.98 |
| 2026-06-04 | 2026-06-11 | 2026-07-02 | +3.73 | −2.31 | 2.52 | −4.89 / −24.48 | −3.68 / −22.39 |
| 2026-10-09 | 2026-10-16 | 2026-11-06 | +1.93 | −0.79 | 3.47 | +4.91 / −2.09 | +5.50 / −2.89 |

**Wait one close.** Keep the same delivery that was M2 on D, enter on D+1 and retain D+20 as the exit, giving 19 close-to-close intervals. When D is a switch day this delivery starts as M1 on D+1. The first narrowing match per run still falls in 6 of 9 windows, median −4.02%. First widening matches fall in 9 of 20, median +3.56%. The two groups may share runs. The next_fixed2 fields keep this fixed exit.

## Timing, clusters and sources

Year groups condition on D. Normal returns are from D → D+5 / D+20. **Delayed** enters on D+1, even if the condition lapses, and holds for the same duration to D+6 / D+21. Sample counts use the corresponding exit. Through CO history includes the older archive and ends by 8 Sep 2026. Named BZ period includes all entries after that date. No BZ=F fill drops paths with any generic fallback from D through the usual exit inclusive.

| Period or check | n | Runs | M1 % | M2 % | Calendar $ | Delayed n | Delayed M1 % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 279 / 267 | 32 / 31 | +0.89 / +0.86 | +0.54 / +0.47 | +0.01 / +0.15 | 279 / 266 | +0.87 / +0.57 |
| 1990–2004 | 12 / 12 | 6 / 6 | −1.89 / −2.31 | −1.28 / −1.28 | −0.53 / −0.46 | 12 / 12 | −3.80 / −5.74 |
| 2005–2021 | 13 / 13 | 8 / 8 | +1.06 / +1.78 | +0.93 / +2.11 | +0.17 / +0.53 | 13 / 13 | +1.17 / +2.19 |
| 2022 | 97 / 97 | 8 / 8 | +0.87 / −1.33 | +0.29 / −2.55 | +0.41 / +1.02 | 97 / 97 | +0.75 / −1.33 |
| 2023–25 | 5 / 5 | 3 / 3 | −7.90 / −3.43 | −7.84 / −3.51 | −0.06 / −0.13 | 5 / 5 | −6.01 / −1.81 |
| 2026 | 152 / 140 | 7 / 6 | +1.08 / +3.37 | +0.70 / +2.42 | −0.21 / −0.05 | 152 / 139 | +1.20 / +3.19 |
| Through CO history only | 209 / 206 | 31 / 30 | +0.84 / +0.22 | +0.37 / −0.21 | +0.03 / −0.35 | 209 / 206 | +0.75 / −0.06 |
| Spans CO-BZ seam | 5 / 8 | 1 / 2 | +8.95 / +10.50 | +8.40 / +9.00 | +0.87 / +2.08 | 5 / 8 | +8.95 / +8.74 |
| Named BZ period | 65 / 53 | 2 / 1 | +0.79 / +2.00 | +0.47 / −0.07 | −0.09 / +0.70 | 65 / 52 | +0.79 / +0.32 |
| No BZ=F fill | 260 / 210 | 32 / 31 | +0.88 / +0.57 | +0.41 / +0.35 | +0.03 / −0.23 | 260 / 210 | +0.86 / +0.32 |
| First close in run | 32 / 31 | 32 / 31 | +1.41 / +4.93 | +1.14 / +5.78 | −0.02 / +0.09 | 32 / 31 | +1.56 / +3.25 |
| 20 closes skipped | 33 / 32 | 25 / 25 | +1.06 / +3.31 | +0.93 / +3.84 | +0.05 / +0.12 | 33 / 32 | +0.75 / +1.81 |
| Week up, narrower | 37 / 34 | 9 / 9 | −2.33 / −12.52 | −1.85 / −10.46 | −0.48 / −1.23 | 37 / 34 | −2.97 / −11.70 |
| Week up, wider | 127 / 125 | 20 / 20 | +1.68 / +3.05 | +1.27 / +3.03 | −0.09 / +0.30 | 127 / 125 | +0.99 / +2.24 |
| Week up, narrower first per run | 9 / 9 | 9 / 9 | −2.33 / −2.09 | −1.95 / −2.65 | −0.43 / −0.56 | 9 / 9 | −4.13 / −1.55 |

- **11 Aug 1989–31 Dec 2004.** Shared BRENT_W weekday marks at 23:00 use the observed carry, price and forward deliveries. After the expired leg became stale on 17–27 Dec 2002 and 15–18 Aug 2003, advance the first two legs and leave the third missing. No signal in those gaps. Against a separate front export, 3,826/3,890 common prices are within a cent and 11/12 signal prices match exactly. The six-cent difference on 15 Oct 1990 leaves both premiums above $2.
- **4 Jan 2005–8 Sep 2026.** Use the Aaryan Gandhi CO1–3 daily export, dropping unchanged triplets on 26 Sep 2014 and 2 Jan 2023 as possible stale marks. Use the BRENT_W roll file through Jun 2023, adding 29 Jan 2016 from the observed March carry leg for the shift to two expiries that month. Jul 2023–Dec 2025 uses the final observed close of the month, penultimate in December. Older inferred roll dates can be off by a session. In 2026 take the dated CO strip’s last-trade dates inclusive.
- The second generic export matches all three prices on 1,376 dates through 29 Apr 2026. Discard its 4 differing rows on 30 Apr and 5, 7 and 8 May. The dated CO strip reproduces the primary three quotes on all 106 shared dates from 2 Jan through 1 Jun 2026, including those disputed observations.
- **9 Sep–21 Dec 2026.** NYMEX BZ Last Day proxy, 73 observed closes. Use dated November–January contracts from the archived Axel Cohen dashboard before each snapshot day and Yahoo’s named February–April histories. All 18 available named prices from 31 Aug through 8 Sep match the CO archive. Use BZ=F for 4 missing M1 marks on 30 Sep, 30 Oct, 27 and 30 Nov. These are close to expiry and particularly sensitive to which month the vendor chooses. On 21 Dec take the previous-close field of the following session for BZG27.NYM, BZH27.NYM and BZJ27.NYM, excluding overnight ticks. BZ=F agrees with all shared dated M1 marks in this segment through 18 Dec, then matches M2. Observed NYMEX sessions may omit ICE holiday marks.
- [Prices and clocks](market_sources.csv) cover BRENT_W, BZ=F, US rates, DXY and the CFTC inputs. The shared release calendar applies a conservative lag to US controls at the oil close. [Curve sources](t05_sources.csv) give pinned archives and dated queries. Public exports may share an underlying vendor. Direct exchange settlements would improve the roll check.

[Companion splits](t05_aux_splits.csv) use the relevant leg’s pre-state for raw quotes, roll contributions and fixed M2. The calendar pre-state covers halving and flat curves, where the mean is the fraction and up counts hits. [Paths](t05_paths.csv) include the live signal, unlike the historical state ledger. Blank outcomes are incomplete. The input panel SHA-256 is `ed82f8165f28f3803dbfc3847d2e25375c2dbc85f535d02671504b4994105edf`.
