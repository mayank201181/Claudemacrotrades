# How much sterling drift belongs to GDP?

**Give a one-tenth upgrade little weight on 22 December, even with a stronger current account.** All seven held upgrades came at a quarter-end during British Summer Time. The six accompanied by better-than-forecast external balances won **+39.3 bp** on average. The sole miss lost **12.8 bp** on 28 June 2024. The four large 2021–22 upgrades coincided with current-account (CA) beats of £6.7bn–£10.3bn. Assigning their gains to GDP alone would overstate the evidence.

- **There is a GDP association.** Among comparable 07:00 BST quarter-end finals, the nine unchanged or lower prints averaged −8.0 bp. Even the four with CA beats averaged −6.4 bp. Across the full sample, 20 of 23 upgrades beat the GDP forecast, including all seven held. No unchanged or lower print beat. Distinguishing an upgrade from an upside surprise is difficult.
- **Tuesday is different.** The five December upgrades all won, averaging +7.9 bp. Four were +0.1 pp on the old 09:30 clock. The sole 07:00 case was +0.5 pp on 22 December 2020. On the [post hoc](addendum.md) intersection of +0.1 pp and a CA beat, all months yielded 7/8 wins and +7.7 bp. The three Decembers averaged **+5.6 bp**. Forex Factory (FF) shows a small CA miss in December 2019 where D07 shows a small beat. Applying FF leaves two Decembers at **+3.9 bp**. Neither set supplies an observation at Tuesday's hour.

![Direct EURGBP returns and current-account surprises on comparable final GDP releases. The gap narrows as assignments also preserve current-account news.](../charts/controls.png)

## Reassign the upgrades within other final releases

[Exact conditional tails](conditional.csv) · [Dates in each cell](support.csv) · [Finals and contributions](finals.csv.gz)

Take the 23 finals from 2021 through September 2026. Sixteen share the held upgrades' 07:00 clock, British summer time and last London business day of a quarter. Reassign seven upgrade labels among them, preserving the number in each indicated group. The observed short EURGBP mean is **+31.9 bp** from +30 minutes to 17:00 New York after 1.2 pips. The one-sided tail counts all assignments equalling or beating that result.

| Conditions beyond clock and quarter-end | Expected bp | Excess bp | At least as good | Exact p |
|---|---:|---:|---:|---:|
| None | +9.5 | +22.4 | 151 / 11,440 | .013 |
| Month | +14.2 | +17.7 | 11 / 480 | .023 |
| Month and CA surprise sign | +19.2 | +12.6 | 5 / 64 | .078 |
| Month and CA surprise size | +21.1 | +10.8 | 4 / 32 | .125 |

The size check groups misses, beats below £5bn and larger beats. Two upgrades have no alternative date in those groups. The FF version gives the same sign result and 3/16 for size. The D07 synthetic cross also gives 5/64 on sign. These are stress tests of the chosen dates. Changing news magnitudes and a concentration of shocks in 2021–22 weaken the exchangeability assumption. The tighter checks also lose power.

**The 16:00 London fix cannot account for the gain by itself.** Of +33.28 bp gross, +25.99 accrued by 15:40, −1.17 from 15:40 to 16:20 and +8.45 later. Earlier portfolio flows remain possible. [Non-final quarter-ends](calendar.csv.gz) at the same BST clock supply just 31 March 2025 (−22.4 bp). The 25 ordinary month-ends in the same regime averaged +1.5 bp. All main-sample upgrades shared a CA release. On the sole split in 2011, the 5 October downgrade lost 26.6 bp and the delayed 25 October CA beat gained 21.1 bp. High Street Lending and a King speech also appear in that morning's [FF archive](sources.csv). [All splits](splits.csv)

## What remains after controls?

[OLS estimates](regressions.csv) in bp of **difference** versus unchanged or lower finals, with HC3 95% intervals. The controls include CA news per £10bn, the clock, summer and quarter-end. Two of 74 priced main finals lack a matching primary CA surprise.

| Comparison | n | Estimate | Interval |
|---|---:|---:|---:|
| Common sample, unadjusted | 72 | +20.9 | +1.8 to +40.1 |
| With controls | 72 | +19.4 | −0.8 to +39.7 |
| FF survey in place of D07 | 73 | +18.9 | −1.4 to +39.2 |
| Also control for the latest earlier UK data | 72 | +22.5 | +2.8 to +42.2 |
| Omit six large upgrades, retain original controls | 66 | +11.5 | −10.5 to +33.5 |

Earlier data are retail, total-pay and claimant revisions plus CPI news, all strictly before GDP. The fourth row supports a residual association, yet its interval does not account for selection. On their own dates, favourable revisions to other releases offer little evidence of a general long-sterling effect.

| GBP-positive revision | Held wins / n | Held mean bp | If the new print failed to beat, bp (n) |
|---|---:|---:|---:|
| Higher retail sales m/m | 13 / 30 | −10.2 | −12.0 (13) |
| Higher total pay, 3m y/y | 18 / 32 | +5.3 | −10.3 (10) |
| Lower claimant-count change | 25 / 48 | +2.3 | −7.3 (16) |
| Lower unemployment rate | 0 / 1 | −84.6 | — |
| Higher CPI y/y | 0 / 0 | — | — |

Each column reserves the last 30% of its own eligible dates, rounded up. Labour rows share release days. The [monthly ledger](monthly.csv.gz) pairs the previous reading displayed at release with the preceding reported actual. CPI shows no revision in 239 pairs. A CPI headline beat separately earned −3.8 bp on 29 held dates. [All 65 directional checks](variants.csv.gz) enter the joint adjustment.

## Sources wanted

- Exact pre-2007 GDP release days and clocks. [Search receipts](history_search.csv) and [IHYQ editions](early_months.csv) give one possible upgrade during 2005–06, from +0.6% to +0.7% in 2006 Q1. Month-only editions cannot time it. The [four dated 2007 finals](ca.csv) contain no upgrade.
- Original survey snapshots, unrevised press releases and timestamped flow data. The [supplemental FF archives](sources.csv) agree on 1,189 shared revision fields but share a source. The [ONS vintage check](vintage_check.csv.gz) agrees on direction at displayed precision for 233/238 retail monthly editions, 161/161 CPI, 170/170 claimant and 168/171 unemployment observations. The three-month total-pay series has no like-for-like vintage check here.
- [D07b UK inputs](../sources/uk.csv.gz) and [direct OANDA](../sources/cross.csv.gz), retrieved 21 December 2026 UTC. The December direct file ends on 11 December. Later monthly releases have no scored return. Twenty conflicting clock rows and stale exits are excluded. [Design](design.md) · [Offline audit](../code/controls/check.py). Returns in the data files are percentage points. Gross columns in this appendix are signed for short EURGBP.
