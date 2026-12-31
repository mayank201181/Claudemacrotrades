# China NBS manufacturing PMI · 31 December 2026

**December official manufacturing PMI printed 49.5** (+0.1 vs November’s 49.4). It remained below 50 and came within the 49.3–49.5 pre-release calendar range. [Dated report](../cases/pmi_release.csv) from Forex Factory via TraderGlobalNews at 09:35:08 SGT on 31 December, retrieved at 09:35:42 SGT through a public archive. Direct NBS access was outside the permitted sources. No December analogue had a fresh sub-50 print between the low and month-end. The actual can inform the remaining leg only after publication. The 31 December closes remain outstanding.

**Signal-time reading was 49.4** in all three late-December metal events. The [November reading](../cases/t07_pmi.csv) was released on 30 November at 09:30 Singapore time. It was the latest public observation when iron ore, nickel and aluminium set lows on 21–23 December.

**Release clock.** December’s manufacturing survey was scheduled for 09:30 SGT on 31 December (01:30 UTC). Three public archives retrieved at 09:03:14 SGT had blank actuals and agreed on the previous reading. Their forecasts span **49.3–49.5**. This is a range across published calendars, with unknown overlap among respondents.

| Calendar | Feed snapshot in UTC | November | December forecast |
|---|---|---:|---:|
| Forex Factory | 28 Dec 01:53 | 49.4 | 49.3 |
| Myfxbook | 28 Dec 01:54 | 49.4 | 49.4 |
| TradingView | 30 Dec 21:23 | 49.4 | 49.5 |

[Post-release feed checks](../cases/pmi_release_sources.csv) · [Three dated entries](../cases/pmi_previews.csv) · [Retrieval times and digests](../cases/pmi_preview_sources.csv) · [Public release check](../code/pmi_release.py)

The feed ledger gives the first retrieval for each revision, the last recheck and the feed’s own update time or newest item. An updated clock alone does not establish a new reading. The survey can only update the state after its release. The [historical split](../cases/t07_splits.csv) always uses the manufacturing figure known at each original metal close. Non-manufacturing, composite and private surveys are excluded.

## Which part of the move follows the new reading?

**Only one comparable December episode had a new release by its last local trading close.** Nickel on 16 Dec 2025 initially saw a 49.2 manufacturing PMI. The 31 Dec 09:30 SGT release printed 50.1. Nickel was up 18.14% by that day’s 15:00 Shanghai close. The subsequent move from that close to 16 Jan 2026 was +6.32%. A single event gives little evidence about the survey’s contribution.

For the same six first 12-month closing lows on 15–31 Dec in the long Chinese contract archive, classify the **remaining** leg by the latest PMI at the last local close of the signal month. The original anchor and +21-session exit stay fixed. Compare with identical Jan–Nov lows, using each of their own month-end closes. Post-cut holding lengths vary.

| PMI by month-end · THIN | Positive from month-end to original +21 | Median return vs control | One-sided chance |
|---|---:|---:|---:|
| All | 4/6 vs 31/77 | +1.77% vs −0.58% | 20.2% |
| Below 50 | 1/1 vs 8/22 | +3.07% vs −1.52% | 39.1% |
| Above 50 | 1/3 vs 15/37 | −2.60% vs −0.29% | 79.5% |
| Unknown | 2/2 vs 7/14 | +1.93% vs +0.22% | 30.0% |
| New release since signal | 1/1 vs 7/16 | +6.32% vs −0.26% | 47.1% |

- The last row overlaps the rows above. None of the six had a reading of 50 at the cut. One of four controls did rise in that bucket. Of the 16 control months with a fresh release, 4/8 rose below 50, 1/1 at 50 and 2/7 above 50. No new sub-50 print was available between the trigger and year-end in the six historical December observations.
- This timing check uses only releases available by 15:00 Shanghai at the cut, with a maximum age of 36 days. The exact upper tails reassign December labels in the combined state pool. All estimated tails reach 1.00 after charging 27 nonempty cells including the separate main-contract panel and groups without a December analogue. Return signs can cluster by year and metal. Both 1997 and 1998 copper lacked PMI coverage.
- [Cases and original signal states](../cases/pmi_turn_cases.csv) · [Summaries, counts and test family](../cases/pmi_turn_summary.csv) · [Timing check](../code/pmi_turn.py). The three December 2026 local month-end closes remain pending.
