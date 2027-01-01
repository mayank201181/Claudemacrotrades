# Four-hour check

The largest positive five-session gap depends heavily on 2026 and the Nikkei future. None of the four futures has a usable pre-2019 sample. Treat the comparison as descriptive.

## Independent reconstruction

[The script](code/hourly.py) starts from the 1,476,862 supplied hours in `pack/b_large/panel/hourly.csv.gz` and A’s costs. It constructs 370,828 complete four-hour slots. It reads B’s event data only for comparison, after generating results. It matches all 31,477 symbol × signal time × horizon rows, including entry, exit, side, both judges and roll flags. Across 110 directly compared rows in [hourly.csv](hourly.csv), the maximum absolute difference from B’s net gap is below 0.000000001 U. Tiny differences remain in some individual costs and net returns. The map in A gives finite precision.

The pooled net gaps from one to five sessions are −0.077, −0.031, −0.078, −0.054 and +0.025 U. The later one-session gap of −0.147 weakens to −0.030 without FX and −0.063 with one entry per instrument per month. The later five-session FX gap of −0.101 survives each single-year and single-pair omission. It flips to +0.354 (SE 0.307) with monthly thinning.

## Futures, five sessions, 2025–26

Each active signal week gets equal weight in each arm. Entries are at the next complete four-hour close, exits in that slot five observed sessions later. Estimates are WITH less AGAINST, net of stressed round trips, in daily move units. SE uses Bartlett weights through lag 12 on weekly influence scores.

| Sample | Weeks | WITH net | AGAINST net | Gap | SE |
|---|---:|---:|---:|---:|---:|
| Exclude roll windows, as registered | 61 | +0.452 | −0.366 | +0.818 | 0.510 |
| Drop 2026 | 27 | +0.109 | −0.040 | +0.149 | 0.644 |
| Drop 2025 | 34 | +0.831 | −0.617 | +1.448 | 0.688 |
| Drop NIY | 54 | −0.031 | −0.343 | +0.312 | 0.615 |
| Five quiet bars | 61 | +0.204 | −0.154 | +0.359 | 0.546 |
| Include adjusted roll paths | 82 | +0.223 | −0.245 | +0.468 | 0.369 |
| Widen windows three calendar days each side | 53 | +0.567 | −0.388 | +0.955 | 0.545 |
| Use unadjusted history, still exclude roll paths | 64 | +0.186 | −0.440 | +0.626 | 0.367 |
| First eligible entry per month | 35 | +0.721 | −0.983 | +1.703 | 0.482 |

Omitting 2026 hurts most. Only 25 of the 61 weeks have both arms. Monthly thinning strengthens this contrast on 59 entries. The sampling variants are checks on the original finding and have no independent validation. In the CSV, monthly thinning selects per symbol and horizon by entry session month among complete eligible windows. The next-open check uses that same next complete slot’s opening mark and holds the exit fixed. Completeness of a future slot is known only afterwards. Neither sensitivity establishes execution. Win columns give equal-week shares with positive net moves.

## Clock and splice audit

* D uses the hour ending 17:00 New York, even if another hour in the slot is absent. U uses 21 absolute changes ending before the signal session. The completed week appears at Friday 17:00 using the last available 17:00 mark of that week, including on shortened weeks. Neither mapped timestamp exceeds the signal time. Each H4 instrument supplies its own D and W series, including the Nikkei future. A Tokyo cash signal never enters this comparison.
* The checks convert UTC through the New York time zone. There are no sessions dated Saturday, Sunday, 1 January or 25 December. Sunday evenings enter Monday. This does not certify completeness on every local holiday. All 53,440 common 17:00 marks in the nine FX pairs match A exactly, including summer and winter. Moving the cut one hour earlier raises median absolute differences to 3.07–5.96 bp by pair. This checks assembly on a shared feed. The panel lacks volume, so original volume filtering cannot be rechecked.
* The [registered calendar](b_small/frozen_H4.md) gives 14,468 candidate hours. Independent gap removal matches [the log](b_small/rolls.csv) within 0.000000005 ticks. Subtraction accumulates forward only. Exclusion covers signal session through exit, inclusive. The [vendor records](b_small/hour_sources.csv) identify continuous contracts. The windows can strip ordinary gaps and can miss switches. Previous rolls still affect the signal history. Actual switches, tradable roll costs and any vendor revisions remain unverified.
