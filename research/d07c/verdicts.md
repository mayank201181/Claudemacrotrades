| Lead | Old | New | Selection rank (pctile) | Plateau | Holdout, net | Latest completed state | PM read and sizing |
|---|:---:|:---:|---:|---:|---|---|---|
| Short EURGBP after a UK GDP upgrade | B | B | 0.0 | 41/41 | 6/7, +0.319% | 18 Dec 17:00 NY 0.83542. Await 22 Dec 07:00 UTC | Pass on +0.8%. At most ¼ usual event risk on a much stronger package. |

**Sterling first delivery · Monday 21 December 2026.** [Tuesday sheet](uk/tuesday.md) · [Selection replay](selection/section.md) · [Prior research](literature/section.md). The UK trade passes D07b's held-return and two placebo gates. The B is provisional pending the single joint BH correction with gold and Korea. Local shares include variants with at least three held trades. The selection column is the percentile against 1,000 simulated winners from the full [D07 menu](selection/menu.csv.gz). D07 used editorial judgment, so the replay substitutes a specified directional score. Zero means none of the winners was weaker. It is not a probability of loss.

## EURGBP · Pass on a one-tenth upgrade

**Wait for Tuesday’s full UK release.** At 07:00 UTC / 15:00 Singapore on 22 December the consensus and the preceding Q3 estimate are both **+0.7% q/q**. +0.5% on some screens is Q2. The bar for an upgrade is +0.8%, but I would put no risk on that print alone. [Tuesday decision sheet](uk/tuesday.md) · [Calendar evidence](uk/calendar.csv)

- **Expression.** Only consider short EURGBP at 07:30 UTC on **≥+1.0%**, a current-account deficit narrower than **£20.1bn** and business investment at least **+0.4%**. Pass on a miss or an expensive package. Pay at most a quarter of normal event risk in premium and close by 17:00 NY. This sizing screen is discretionary. No exact +0.2 pp increase occurred in the sample.
- **Crowding.** Friday 18 Dec, 17:00 NY, [EURGBP 0.83542](uk/state.csv), up 0.072% in five closes and below 0.83670 / 0.85483 (50 / 200). Leveraged funds were short 6,715 direct cross futures on 16 Dec, 18th percentile of three years, published 18 Dec. A disappointing external balance threatens a squeeze. Monday’s close is still ahead.
- **Prior work.** An upgrade can be anticipated. The [BoE example and fix studies](literature/section.md) establish that forecastable revisions, other news and benchmark flows all matter. None establishes this particular delayed return. Twenty of the 23 upgrades beat the GDP forecast, including all seven held. All 23 shared a current-account release.

| Direct EURGBP, net after 1.2 pips | Full wins / n | Held wins / n | Held mean | Held median | Held mean ex best |
|---|---:|---:|---:|---:|---:|
| Any upgrade | 18 / 23 | 6 / 7 | +31.9 bp | +24.8 bp | +21.1 bp |
| Exactly +0.1 pp | 12 / 17 | 5 / 6 | +5.8 bp | +5.9 bp | +2.0 bp |
| ≥+0.2 pp | 6 / 6 | 2 / 2 | +75.8 bp | +75.8 bp | +55.0 bp |
| Unchanged, still short | 17 / 35 | 5 / 11 | −8.8 bp | −5.5 bp | −12.9 bp |
| Downgrade, still short | 9 / 16 | 2 / 5 | +0.9 bp | −0.6 bp | −4.7 bp |

[Results by bucket](uk/reference.csv) · [Events](uk/finals.csv) · [Held dates and pips](uk/cohorts.csv). Each row reserves its own last 30% rounded up. The last three small upgrades in the pooled holdout earned +5.6 bp. The five December upgrades won 5/5 and averaged 6.8 pips, but the four small ones used the former 09:30 London release. The only 07:00 December upgrade was +0.5 pp in 2020. The four [earlier finals in 2007](uk/calendar_history.csv) contain no upgrade. Monthly data imply one in 2006 Q1 without a verified timestamp.

![Seven held spot results with adverse excursions and six smaller upgrades compared with a modeled put spread.](charts/eurgbp.png)

### What the same-day news explains

Four 2021–22 upgrades supplied **92.5% of the summed held return**. Each came with an external beat of £6.7bn–£10.3bn. The gain mostly preceded the London fix. Of +33.28 bp gross, +25.99 bp accrued by 15:40 London, −1.17 bp in the next 40 minutes and +8.45 bp later. Earlier quarter-end flow remains possible. Only one comparable summer quarter-end in 2021–26 lacked a final GDP release.

| Reassign seven upgrades among comparable finals | Expected net | Excess over matches | Exact upper tail |
|---|---:|---:|---:|
| Same 07:00 clock, BST and quarter-end | +9.47 bp | +22.41 bp | 151 / 11,440 = .013 |
| Also preserve month | +14.17 bp | +17.71 bp | 11 / 480 = .023 |
| Also preserve current-account beat or miss | +19.23 bp | +12.65 bp | 5 / 64 = .078 |
| Split beats again at £5bn | +21.13 bp | +10.75 bp | 4 / 32 = .125 |

- **Residual association, weak identification.** On 72 complete finals the controlled upgrade coefficient is +19.4 bp (HC3 95% interval −0.8 to +39.7). It reaches +22.5 bp with earlier retail, labour and CPI news but falls to +11.5 bp excluding large upgrades under the base controls. Retail upgrades lost 10.2 bp on average in 30 holds. Better pay and claimant revisions earned 5.3 and 2.3 bp respectively, turning negative without a headline beat. CPI y/y had no revisions in 239 paired releases. [Controls, vintages and exact tests](controls/section.md)
- **Limited transfer.** Long the domestic currency from +30 minutes to NY close won **8/20** on held German, euro-area and Japanese upgrades, mean **−6.3 bp**. The Australian and Canadian quarterly calendars give one headline per quarter. When the prior quarter was revised up alongside the new release, AUDUSD earned +28.9 bp on 13 against +21.9 bp on 11 other prints. Short USDCAD lost 1.2 bp on three. US third-estimate upgrades against the same two currencies produced opposite-signed average returns. [G10 timing and proxy limits](g10/section.md)
- **Selection.** The direct cross gives the same 23 trade signs as D07b’s two-leg series. Fixed-direction exact block p = .027, versus .378 when selecting from ten representatives and 1.000 against the best in the full scan. D07b’s original non-event placebo gates still pass at .001 matched and .004 shuffled. Those controls miss the simultaneous news. [Original nulls](uk/summary.csv) · [Exact non-event count](uk/exact_matched.csv) · [Scan replay](selection/section.md)
- **Stability.** All 41 eligible neighbours were positive, yet there are just three held date sets. Another 21 lack three holds. The wider grid kept the sign in 1,469/1,837 eligible upgrade cells. Small upgrades remained positive on 105/132 clocks and just 59 after removing the best win. [Timing map](charts/eurgbp_clocks.png) · [Plateau](uk/plateau.csv) · [Every test](uk/variants.csv.gz)

### What could be paid

- **Spot.** Across 23 upgrades median / 90th / worst adverse minute-close moves were 15.2 / 37.8 / 49.3 pips. Of 21 dips, 18 recovered to entry after a median 38½ minutes from the worst point. Three stayed underwater. The [minute record](uk/paths.csv) misses 216 minutes across 23 trades, with no gap over eight minutes. Three held exit marks end at 16:59 NY. On the small-upgrade holdout, average net profit was 5.0 pips against median adverse movement of 14.2. [Paths](uk/paths.csv) · [Distribution](uk/path_summary.csv)
- **Options.** The 17:00 NY ATM / 99.5% EUR put spread earned 12.3 pips on average on seven held upgrades. On the six held one-tenth cases it won only **1/6**, averaging **−3.4 pips** after an 11.3-pip mean all-in debit. At Friday’s reference, 1.2 × 3.02% realised vol and 1.2 pips of charges imply 7.1 pips at risk for up to 34.7 pips, or 4.9R. Small-print mean intrinsic at that reference is 7.6 pips and just 4.8 ex best. The standard 10:00 NY expiry ends seven hours early and won 2/6 on small upgrades. These are indicative Black values with flat smile, zero carry and volatility from the two daily legs. Refresh after Monday’s close. [Model and terms](uk/protocol.md) · [Outcome ledger](uk/option_summary.csv) · [Current scenario](uk/scenario.csv)
- **Grade.** Fresh off-quarter-end winter upgrades that preserve both placebo passes and clear the joint correction would support A. Losing either current gate while multiplicity still fails would lower the grade to C.

## Sources wanted

- Direct bid and offer history at the event and roll, plus contemporaneous EURGBP same-day implieds. [Dukascopy and a separate Yahoo direct cross query returned HTTP 429](sources/checks.csv). The BoE yield-curve page returned 403. The independent [OANDA-labelled outright archive](sources/cross.csv.gz) has minute indications from 2005 through 11 December 2026 and no bid/offer split. The last 17:00 NY state uses the established D07 closing legs.
- [UK release gaps](controls/section.md#sources-wanted) include no timed pre-2007 final and no isolated GDP upgrade. [G10 gaps](g10/section.md#sources-wanted) include the earlier Canadian sequence, missing calendar snapshots and an ALFRED US vintage check (503). [Literature discovery](literature/section.md#sources-wanted) records the Fed IFDP index (403), a BIS speech PDF and a public repository README (404).
