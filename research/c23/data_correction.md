# 26 December 2026 · Owner-requested data correction after outcomes

**Recorded at 11:25 UTC, after the original run and before rerunning the study.** The [protocol](frozen.md) stays as committed. The [original delivery](https://github.com/mayank201181/Claudemacrotrades/tree/4778297ddc7a40207b5a729ccc56be8eac90caad/research/c23) contains the original adjusted histories' results, [18 tests](before_correction/primary.csv) and [descriptive 1 ATR comparison](before_correction/one_atr_primary.csv). All original outcomes used the final owner-selected rules, full history and basket. Those outcomes were visible when the owner reported this data fault.

The estimated switch method removed the entire overnight change at some genuine metal sell-offs. The owner identified the 28 October 2014 SI=F entry across the 30 October switch and requested the following changes.

- **GOLD_FUT, SILVER_FUT and COPPER** use the raw front for every change, forward move, volatility scale, path, control and feature derived from moves. The raw front retains the next contract's carry, roughly a month at monthly switches. Retain the prior additive adjustment as a check. The London fixing interval is unchanged.
- **BRENT** keeps the original adjustment. List every estimated switch night where the absolute removed gap exceeds 3% of the previous close. Flag historical and current card windows that touch them. WTI and gas are unchanged.
- **No change** to any price range, stay date, duration, exit margin, oscillator rule, age, inclusion criterion, spread band, statistical contrast, placebo seed, test family or grading rule. Evidence derived from a changed price path can change, including seasonal eligibility. Rebuild both margins, the common 18 tests, cards and verification. Show the before and after results side by side.
- Compare every dated stay and rarity count to the stored version. Check the reported silver example directly from dated closes. Preserve earlier outcomes in the original commit, with both sets of primary figures visible here. The corrected outcomes replace the original results for interpretation.

## What changed

**The main conclusion survived. The recent silver mean changed sign.** The [18 before-and-after rows](primary_before_after.md) give counts, effects, p, q and grade for both versions. [All fields](primary_before_after.csv) include arm means, control rates and splits. The 1 ATR check remains descriptive.

- The maximum absolute change in a primary gap was 0.099 percentage points, for the ten-session low-side trigger test. The smallest q moved from 0.511 to 0.501. No result passed in either version.
- The ten-session seasonal contrast at highs crossed zero, from −0.012 to +0.021 points. The fixed rule therefore moved it from D to C. The other 17 grades were unchanged. There were no changes in the two sample sizes for any of the 18 tests.
- In [silver futures](silver.md) the full-history ten-session mean from day 41 fell from +0.92% to +0.63%. Among eight earlier entries since 2000 the mean fell from +0.13% to −0.56%. The median went from +0.17% to +0.09%. The full sample still had nine positive, nine negative and one flat outcome. Both ages remain 41 with no outside closes.

### The reported example

Yahoo SI=F daily closes in New York time, [response dated 26 December](input_receipts.csv), entry on 28 October 2014 at 17.185, the 41st session from 2 September. The previous close on 29 October was 17.219. The 30 October open was 16.350. The shortcut removed **−5.047%** of the prior close. It turned a −4.809% daily decline into a +0.238% change.

| From 28 Oct 2014 | Date | Close rounded | Raw, primary | Earlier adjustment, check |
|---:|---|---:|---:|---:|
| 2 | 30 Oct | 16.391 | −4.6203% | +0.4364% |
| 5 | 4 Nov | 15.927 | −7.3203% | −2.2636% |
| 10 | 11 Nov | 15.664 | −8.8507% | −3.7940% |
| 20 | 25 Nov | 16.554 | −3.6718% | +1.3849% |

The overnight adjustment moved each return by about 5.06 percentage points of the entry price. The new version leaves roughly one month of carry in the raw front at a monthly switch. This series can jump on an actual roll. It measures the quoted front, without claiming to follow a single listed delivery through time.

### All four switch calendars

[Every planned switch](switch_nights.csv) uses the existing calendar. The comparison is the incoming open minus the prior daily close divided by the absolute prior close. The independent check subtracts the old additive change from the raw change on the same date. Zero-gap switches remain in the count. Thresholds are absolute and strict. “Entire” means the raw move was nonzero while the adjusted change was zero.

| Start and source | Switches | Over 1% | Over 3% | Entire | Entire and no usable range | How used |
|---|---:|---:|---:|---:|---:|---|
| Aug 2000 · Yahoo GC=F | 269 | 17 | 0 | 22 | 15 | Raw front |
| Aug 2000 · Yahoo SI=F | 315 | 55 | 9 | 34 | 30 | Raw front |
| Aug 2000 · Yahoo HG=F | 315 | 53 | 10 | 8 | 2 | Raw front |
| Jul 2007 · Yahoo BZ=F | 232 | 96 | 31 | 55 | 54 | Earlier adjustment |

The owner estimated 53 silver, 17 gold and 48 copper nights above 1%, eight silver and nine copper above 3%, and 32 silver nights losing the day's entire move on a flat candle. The direction of the problem is confirmed. The exact counts differ on these retained daily dates and estimated expiries. A missing high/low and an open equal to the close are separate checks. We cannot identify each discrepant date without the other switch list. No switch day was shifted to fit.

### Where the check appears

- [Every metal move](metals_move_check.csv.gz) gives entry volatility as a percentage of the raw close, signed changes and σ at 2, 5, 10, 20 and 60 sessions. Both the numerator and the 60-session scale use the indicated path. [Market summaries](metal_bounce_check.csv.gz) and [the 1 ATR check](one_atr/metal_bounce_check.csv.gz) put the adjusted columns next to the corrected estimates.
- The two stay files carry `adjusted_check_` columns for metal outcomes. Their [primary case dates](primary_dates.csv.gz) have paired returns and scales too. London fixing dates have identical values on both paths. Nothing crosses the London / Yahoo boundary.
- [Card history](card_dates.md) and [the wider margin](one_atr/card_dates.md) list the prior adjusted estimates alongside each metal entry. In [today.json](today.json), look for `moves_adjusted_check`, `moves_sigma_adjusted_check` and `groups.adjusted_check`. Commodity-class groups have the corresponding check, with other instruments left unchanged. The old outcome-dependent card evidence is in [the pre-correction record](before_correction/fingerprints.json).
- [Brent dates over 3%](brent_switches.csv) are listed below. The incoming date belongs to the interval after the anchor up to and including the endpoint. The 60-change scale includes the anchor. The [regime case ledger](regime_cases.csv.gz) and [primary entries](primary_dates.csv.gz) flag affected horizons. The stay ledger gives a broad index of flagged dates in the stay and up to 60 sessions on either side of its displayed anchors.
- No Brent-specific signal qualified for a 24 December card. The direct Brent scale still contains 1 October, 2 November and 1 December 2026. The four commodity cards carry a class warning. `groups_class.brent_switches` identifies the case, anchor, affected window and switch dates. None of these flags changes a count, a rule or an outcome.

## Brent · Yahoo BZ=F from 30 July 2007

| Previous close date | Incoming date | Removed gap | Raw day | Adjusted day |
|---|---|---:|---:|---:|
| 2008-03-14 | 2008-03-17 | −3.136% | −4.190% | −1.055% |
| 2008-09-15 | 2008-09-16 | −4.308% | −5.327% | −1.019% |
| 2008-10-15 | 2008-10-17 | −4.266% | −1.695% | +2.571% |
| 2008-11-12 | 2008-11-14 | +6.034% | +3.571% | −2.463% |
| 2008-12-15 | 2008-12-17 | +6.368% | +2.085% | −4.283% |
| 2009-01-14 | 2009-01-16 | +8.141% | +3.305% | −4.836% |
| 2009-02-11 | 2009-02-13 | +4.472% | +4.472% | +0.000% |
| 2009-06-15 | 2009-06-16 | +3.831% | +1.152% | −2.679% |
| 2009-08-14 | 2009-08-17 | −3.259% | −2.583% | +0.677% |
| 2009-09-14 | 2009-09-16 | +3.766% | +6.272% | +2.506% |
| 2009-10-14 | 2009-10-16 | +4.049% | +5.321% | +1.272% |
| 2009-11-13 | 2009-11-16 | +3.071% | +4.249% | +1.178% |
| 2010-03-16 | 2010-03-17 | +3.012% | +3.721% | +0.709% |
| 2013-09-13 | 2013-09-18 | −4.034% | −1.933% | +2.101% |
| 2019-05-31 | 2019-06-03 | −4.481% | −4.978% | −0.496% |
| 2020-01-31 | 2020-02-03 | −3.972% | −6.379% | −2.407% |
| 2020-03-31 | 2020-04-01 | +14.028% | +8.795% | −5.233% |
| 2020-04-30 | 2020-05-01 | +5.738% | +4.630% | −1.108% |
| 2020-05-29 | 2020-06-01 | +6.255% | +8.463% | +2.208% |
| 2022-05-31 | 2022-06-01 | −5.055% | −5.332% | −0.277% |
| 2022-06-30 | 2022-07-01 | −4.660% | −2.770% | +1.890% |
| 2022-07-29 | 2022-08-01 | −5.581% | −9.072% | −3.491% |
| 2023-03-31 | 2023-04-03 | +4.413% | +6.469% | +2.056% |
| 2023-09-29 | 2023-10-02 | −3.274% | −4.826% | −1.553% |
| 2025-04-30 | 2025-05-01 | −3.137% | −1.568% | +1.568% |
| 2026-02-27 | 2026-03-02 | +6.236% | +7.257% | +1.021% |
| 2026-03-31 | 2026-04-01 | −12.210% | −14.525% | −2.315% |
| 2026-07-31 | 2026-08-03 | −7.501% | −7.046% | +0.455% |
| 2026-09-30 | 2026-10-01 | −5.380% | −1.178% | +4.202% |
| 2026-10-30 | 2026-11-02 | −4.930% | −10.940% | −6.010% |
| 2026-11-30 | 2026-12-01 | −5.405% | −0.909% | +4.495% |
