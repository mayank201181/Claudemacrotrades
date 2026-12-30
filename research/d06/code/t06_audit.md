# 06 · China LPR holds and USD/CNY fixing gaps

[Scan](../stands_out.md) · [Source pins and retrieval times](t06_sources.csv) · [Fixing gaps](t06_fix_gaps.csv) · [Hold ledger](t06_events.csv) · [Pre-event splits and nearest setups](t06_states.md)

## Monday 21 December 2026

Forex Factory and Myfxbook via QuarkFX, archived 18 Dec at 15:32 UTC, both show unchanged 1y / 5y LPR at 3.00% / 3.50%. Their calendars give 09:00 / 09:15 SGT respectively. The calendar numbers give no panel size or market-implied probability.

| Fix date | Estimate time SGT | Fix less estimate, pips | CNY |
| --- | ---: | ---: | ---: |
| 2026-12-14 | 08:26:38 | +215 | Weaker |
| 2026-12-15 | 08:23:30 | +133 | Weaker |
| 2026-12-16 | 08:22:00 | +101 | Weaker |
| 2026-12-17 | 08:13:04 | −154 | Stronger |
| 2026-12-18 | 08:14:35 | +45 | Weaker |

FinancialJuice's pre-fix estimates agree with all five in the historical archive. The weekly average was **+68 pips**, meaning a weaker CNY than estimated. Over the available history, exactly one stronger fix preceded only these two holds. The July quote carries a warning about a title error. Returns run from each asset’s last pre-release close through the first close after (D0) and five further sessions (+5).

| LPR date | USDCNH D0 | USDCNH +5 | CSI 300 D0 | CSI 300 +5 |
| --- | ---: | ---: | ---: | ---: |
| 2026-03-20 | +0.36% | +0.56% | −0.35% | −1.76% |
| 2026-07-20 | −0.13% | −0.19% | +1.53% | +3.83% |

## Which closes count

- AKShare's public LPR archive has 88 consecutive monthly dates from 20 Aug 2019 to 20 Nov 2026. A hold requires both 1y and 5y unchanged from the previous month. There are 73 such days. The comparable FX estimate history starts in January 2024, leaving 31 holds. The preceding 42 stay unclassified. The 20 Feb 2024 5y cut fails the hold rule. Dated FinancialJuice headlines confirm July–November 2026 releases including Sunday 20 Sep.
- All reaction tables start at the last close before the release. D0 is the first close after it, +5 is the fifth observed session after D0, both simple cumulative %. USDCNH uses 17:00 New York, CSI 300 uses 15:00 Shanghai cash. The Sunday announcement maps to Monday 21 Sep for both. Over Lunar New Year, CSI 300 last closed 13 Feb before 24 Feb 2026. Keeping the observed holiday gap extends C12's eight-day FX cap for this one cash event. Excluding it leaves the other group's CSI 300 D0 at +0.09% (6/11) and +5 at +0.89% (6/11) (up counts).
- CSI 300 uses index 000300. The 2,189 overlapping Sina closes through 29 Nov 2024 agree with a second cash archive within 0.0051 index point. Two-year control is the ChinaBond government yield to maturity through the prior NY close date for FX and strictly before the Shanghai pre-close date for equities, avoiding same-day valuation timing. All 766 shared two-year marks from 1 Nov 2023 to 30 Nov 2026 agree. The second series supplies two extra valuation dates, 20 Sep and 10 Oct 2026.
- CFTC futures-only 082744 has only two reports in 2024–26, dated 23 and 30 Apr 2024. Neither supplies a released observation within ten days of a pre-event close. CSI 300 has no matching leveraged-fund contract in the TFF tables. Position splits are empty for both assets.

## Estimate quality and definitions

Prior week means the five actual fixes immediately before each release. Holidays can extend that span. The gap is actual USD/CNY central parity minus estimate, multiplied by 10,000. Negative means stronger CNY. The ChinaMoney archive agrees with the separate SAFE-based file on all 719 fix dates and levels through 18 Dec 2026. Neither archive was treated as an independent survey.

- The scan uses a timestamped FinancialJuice estimate before 09:15 SGT when available, then the Reuters estimate reported in the investingLive archive. Historical backfills include some estimates quoted in result headlines. Exact pre-fix publication cannot be certified for every observation. The archive alone yields identical majority assignments.
- There are 149 estimates for 155 prior fixes. Six missing estimates across five holds leave at least three confirmed votes on one side every time. They are never treated as zero. The wire supplies the missing 15 Oct 2026 estimate. On 16 Nov 2026 the tracker estimate matches the previous fix. The 08:22:10 SGT wire implies a gap of +370 pips against the tracker’s −11. Both versions put that hold in the same group.
- Stricter sources require a pre-fix wire or a forecast explicitly marked “expected” in the archived URL. The 20 Jul 2026 hold then lacks a decisive majority. Its 15 Jul quote has a title-error flag. Mean-gap, unanimous and single-fix rows use only complete weeks. On 20 Sep 2024 three fixes were stronger but the mean gap was positive. This single reclassification moves the unusually large CSI 300 +5 outcome between groups.

| Prior five USD/CNY fixes | n | USDCNH D0 ↓ | USDCNH +5 ↓ | CSI 300 D0 ↑ | CSI 300 +5 ↑ |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3+ stronger, all known | 14 | −0.09% (11/14) | −0.10% (7/14) | +0.19% (9/14) | +0.97% (10/14) |
| 0–2 stronger, all known | 12 | −0.09% (11/12) | −0.18% (7/12) | +0.35% (7/12) | +0.40% (6/12) |
| All five stronger | 12 | −0.07% (9/12) | +0.03% (5/12) | +0.28% (7/12) | +0.81% (8/12) |
| Any other complete week | 14 | −0.10% (13/14) | −0.19% (9/14) | +0.12% (9/14) | +0.90% (8/14) |
| Mean gap below zero | 13 | −0.09% (10/13) | 0.00% (6/13) | +0.22% (8/13) | +0.90% (9/13) |
| Mean gap ≥0 | 13 | −0.10% (12/13) | −0.19% (8/13) | +0.16% (8/13) | +0.89% (7/13) |
| Exactly one stronger | 2 | +0.11% (1/2) | +0.19% (1/2) | +0.59% (1/2) | +1.03% (1/2) |
| None stronger | 10 | −0.09% (10/10) | −0.22% (6/10) | +0.35% (6/10) | +0.40% (5/10) |
| 3+ stronger, stricter sources | 19 | −0.09% (14/19) | −0.12% (10/19) | +0.16% (11/19) | +0.71% (12/19) |
| Other, stricter sources | 11 | −0.09% (10/11) | −0.18% (6/11) | +0.09% (6/11) | −0.10% (5/11) |

Each entry is median % (down count for USDCNH or up count for CSI 300), last pre-hold close to D0 / +5 as above.

## Date overlap

Every hold with a majority of stronger fixes precedes every other hold in this comparison, so the comparison cannot separate the currency regime from fixing policy. For perspective, USDCNH fell on 25/42 earlier holds of both LPRs, 21 Oct 2019 to 20 Dec 2023, measured from the prior 17:00 NY close to D0. Each row below compares that same one-session change on hold days and other NY sessions within the stated dates, removing **all** LPR release sessions from the latter.

| Inclusive NY D0 dates | Holds ↓ | Non-LPR days ↓ | Non-LPR median |
| --- | ---: | ---: | ---: |
| 2024-01-22 to 2025-11-20 | 14/19 | 204/454 | +0.018% |
| 2025-12-22 to 2026-11-20 | 11/12 | 134/226 | −0.030% |

USDCNH history, the DXY control, CFTC publication clocks and the C12 state code follow the [shared inputs](README.md). The quote and index sources here are publicly archived secondary copies. No original publisher page outside the allowlist was queried.
