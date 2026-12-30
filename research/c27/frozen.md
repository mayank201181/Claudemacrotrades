# C27 rules fixed before the first new score

26 December 2026 UTC. The initial commit adding this file fixes the analysis code listed below. The [brief](../../astra_tasks/C27_euraud_turn_and_jgb_cuts_2026-12-26.md) was read only after fetching main at `c662d83d9041e178af0f8ae5adc6648f755cfc6a` and verifying SHA-256 `9e73174ffc820aaa71ea30173d34c0a2667d6a31380d9e3c1bb0900434c347d4`. The [five prior sources](prior.md), source availability, existing C18 definitions and calendar coverage, raw extracts, event documentation and synthetic unit tests precede scoring. There are no C27 outcome tables at the freeze. Only public sources on permitted hosts and the designated public input branch are admissible.

**Sequence.** Freeze these decisions and executable code now. Complete the remaining Japanese source search independently of the reaction data. Commit the dated evidence ledger before scoring Japanese events. Record any subsequent corrections to implementation, data or coverage in a separate change log. Charts, audits, summaries and reproduction instructions may follow. No changes to direction, sample or selection criteria from results.

## 1. EURAUD

### Clocks, claim and control families

- Use December anchor years. The brief reports 15 of 20 declines, a −0.58% median and a 53% ordinary rate. Both signed C18 legs list 21 years from 2005 through 2025. Keep **all 21** in the spent sample and give both natural contiguous 20-year cuts as sensitivity checks. No choice by fit. Recompose W1b and W2 from the two USD legs at C18 `5ebdd803ee0c5f39d6aea6764f5180e471320acc` as a cross-check. Never use the 2026 turn as a completed observation.
- Primary fresh check is 1985–2004 inclusive at the RBA's approximately 16:00 Sydney daily reference, with both legs on that clock. The RBA workbook Notes give 1.95583 DEM per EUR. Divide DEM per AUD by that constant through 31 Dec 1998 and use EUR per AUD thereafter. Invert to obtain AUD per synthetic/actual euro. Show the pre-conversion block without 1998, omit the transition in another check, and show the euro-only tail. The old sample is earlier history, not a forward trial. C18 saw some earlier USD legs. Use the same RBA source on the spent period, and separate Fed H.10 noon New York fixes from the euro era to diagnose clock effects. Do not pool repeated clocks.
- Spent sample uses 17:00 New York. Pinned OANDA candles start at the preceding 17:00 local, with DST. Use the next local date as the close. As in C18 omit weekends, Christmas Day, New Year's Day, 26 Dec 2016, 2 Jan 2017 and 26 Dec 2022. Use the Yahoo hour ending at 17:00 from Dec 2026 with the last available 16:xx minute for 24 Dec. Never use an appended quote after cut. No filling FX holes. RBA and H.10 use their own observed sessions. Keep the latest date and quote time for each input.
- EURAUD is USD per EUR divided by USD per AUD. Enter at the first valid close strictly after 25 Dec. Split at the last close on or before 31 Dec. Exit at the last close on or before 8 Jan. Entry close is excluded from the risk path. Strictly negative simple return counts as down. Show simple returns in each half and both USD legs separately. Signed log basis point contributions add exactly. Run all three entry offsets −1, 0 and +1 session crossed with all eight exit dates 5–12 Jan, rolling back on a closure. This grid is descriptive. Show full years and omissions, never pick from this grid.
- On every calendar month use close −3 through close +5 around the final session. Separate non-quarter months, non-December quarters and December. Also label the nested totals, without adding them. Pair comparisons by year on complete panels and resample whole years 10,000 times for descriptive 95% intervals, seed 261227. Ordinary eight-session rates use all rolling windows, windows sharing no returns with the actual Dec–Jan turns, and a greedy disjoint subset. Rolling windows are not independent observations.
- Closest relatives are lower EURNZD, higher AUDCHF and higher NZDCHF. Extensions are lower EURCAD and EURNOK. Lower GBPAUD is the sterling control. Pre-specify those directions. A common currency or year is not an independent replication. The six new relative hypotheses get one-sided matched-year tails and BH at 10% separately. Their signs cannot override the EURAUD grade. Show the same clocks where data exist, including missing early NOK.
- Estimate slopes on daily log returns with an intercept, ending at entry, over the last 252 FX sessions, minimum 180 complete rows. Subtract the sum of fixed slopes times the realized log moves over the actual window. Also show subtraction of historical drift. Separately estimate S&P 500 alone, plus nearby copper and gold, plus Shanghai Composite, and substitute the US-listed FXI price for Shanghai as a sensitivity. Yahoo daily closes are proxies, subject to holiday staleness, rolls and distributions. Use only the last partner mark observable at each FX cut, at most five calendar days old. At Sydney use the prior calendar date even for Shanghai, which closes after this cut. Carry the same loadings across both halves. Show raw and residual signs, dates and a matched ordinary residual benchmark re-estimating slopes at each anchor, requiring ≥100 eligible ordinary observations for that year's comparison. The realized controls are an attribution exercise and do not enter a forecast or grade.
- Compute a one-expected-move band as the sample standard deviation of 20 daily log returns through entry times the square root of the actual session count, applied symmetrically in simple percent. Use closes everywhere. Also calculate independent NY17 direct EURAUD OHLC bands from that series' own entry and past volatility. Require complete valid ranges and keep dual first-day touches unresolved. Never combine asynchronous leg extrema. Adverse for the lower hypothesis is max(0, highest appreciation from entry). Show adverse dates, opposite excursion, either first side and neither, plus the December contribution on original entry notional, pooled share and median individual share conditional on a terminal decline.
- Approximate carry for the lower direction using AU less German or euro-area BIS policy rates as observed at entry, at most seven days old, held for calendar days ACT/365. Add to the negative spot return in basis points. Stress round-trip costs of 0, 2, 5, 10 and 20 bp. Neither actual turn forwards nor executable spreads are presumed. Break-even total cost is the gross spot result plus that carry estimate.

### Search penalty and grade

1. Match one horizon per anchor year to that year's actual return sessions. Eligible ordinary paths start from the last close through Jan 8 or later and finish by the December entry, with all levels present. Use one common complete universe for the 45-cross test. For fresh EURAUD use only that pair. Give each year equal weight. Compute the fresh one-sided tail exactly by convolving year-specific ordinary down probabilities. Require at least 16 completed years, negative median, positive hit-rate lift and p ≤ 0.10. Show equal-tail 95% binomial intervals for observed proportions. Early reversal means positive median and a lower down rate than ordinary.
2. For each of 50,000 draws per sample, independently choose one eligible date per year uniformly, preserving simultaneous G10 returns on that date, path length and shared legs. Seed 271226, in chronological sample order full, first 20, last 20. Re-search all 45 unordered crosses and both signs on each draw. Use the larger of the up and down count excesses standardized by their own matched Bernoulli standard deviations. Compare EURAUD with its own two-sided distribution and with the maximum statistic each time. Apply Benjamini–Hochberg at 10% to all 45 own p values within the primary search. Use plus-one randomization tails. Also report the chance of any directional winner matching the raw hit count, both count and median in that orientation, and the brief's 15/20 and −0.58% hurdles on the two 20-year cuts. These are diagnostics.
3. Search passes only on the primary 21-year sample with negative median, positive down-rate lift, best-of-45 p ≤ 0.10 and own BH q ≤ 0.10. **D** takes precedence for a fresh reversal. Otherwise **A** requires both fresh and search passes, **B** exactly one, **C** neither. The dates, financing, state, cross checks and other diagnostics cannot rescue a failed test.

### State at Christmas

- Observe each year on 24 December using the last valid mark on or before that day (max age five calendar days for prices), before the event window. Label EURAUD's RBA F11 Sydney and NY17 clocks separately. Use US daily closes for S&P 500, ICE DXY and VIX, and H.15/Treasury US constant maturity yields. Through 24 December 2026 only. Do not extrapolate to entry.
- Use percentage gaps to the trailing 50 observed-session arithmetic means of SPX and DXY, the US 10y gap to its 50-session mean in bp, the VIX percentage gap to its 252-session median, 10y less 2y in bp and EURAUD changes over 5 and 21 valid sessions in percent. Means and medians include the observed close. Display the curve below 50 bp and flatter over 63 sessions, plus the joint configuration of the first four variables. Show dates and counts even for empty matches. No extra threshold search.
- Rank complete historical turns by mean absolute difference from 2026 in the seven features' pooled percentile ranks including 2026, ties to the earlier year. Compare the nearest five with the rest, check three and seven and each era separately. Call the regime helpful (harmful) only when the pooled near group's down frequency is strictly higher (lower) **and** median return strictly lower (higher) than the rest at all three values of k. Otherwise call it indeterminate. The comparison is descriptive and cannot improve the grade.
- Display CFTC TFF futures-only EUR and AUD leveraged funds and asset managers, net contracts and percent of own open interest. Use the 21 December 2026 report scheduled for 23 December at 15:30 New York. In a sensitivity only add both leveraged percentages from 2010 to the seven features, lagged at least seven calendar days historically and omitting any unresolved late release, including 2025 shutdown backlog. Recompute distances with and without the two position features on that same restricted sample. Report 156-week position percentiles for context only, retaining the final observation per week. No assumption that IMM legs equal cross positioning.
- Acquisition and state code are `code/state_fetch.py` and `code/state.py`, with a separate replay audit in `code/state_check.py`. Source extracts and receipts live in `inputs/state*`. Use the designated EURAUD rows in `inputs/fx_daily.csv.gz` and `tables/fx_turns.csv` for the two eras, write `tables/state*`. Every historical state is pre-Christmas, before the subsequent post-Christmas entry.

## 2. Japan

- Identify public release dates in JST from 2016 through 26 December 2026. Audit monthly targets 2016–20, then quarterly to 2027 Q1, flag missing slots. One event per publication day. Classify schedule, revised schedule, policy and individual operation separately. Record mixed bucket moves and date-only updates without inferring a reduction. No conversion of an isolated offer or YCC rescue purchase into a monthly plan. Require separate evidence of timing and size. Record dated source, locator and evidence quality. Indicate if a source is a public mirror or a secondary description.
- An advance press item explicitly anticipating the cut or expecting otherwise is necessary for a yes or no. Silence, conflicting evidence or a post-event description alone is unknown. Prior official guidance is a separate field. Do not infer expectations from prices. Split monetary policy meeting days where documented.
- Define the ¥200bn comparison by an aggregate regular monthly buying reduction of ¥0.15–0.25tn inclusive, plus exact rounded ¥0.20tn and ¥0.40tn groups. Deduplicate effective periods, preferring the actual schedule, then revision, then policy announcement. Exclude the current 2027 Q1 change and single operations. Separately sum and difference the nominal maturity buckets, keeping linkers apart. Actual nominal sums may differ from rounded guidance.
- Use daily 15:00 Tokyo MOF yields from public `codex-inputs` at `7347b50e9ea982b251341c058608c93cbc1b2d0a` and the official current supplement, no later than 25 Dec 2026. Measure 5y, 10y, 20y and 30y in bp and 30y less 10y, positive for steepening. For daily 10y JGB futures take price points on one explicitly identified expiry throughout, no roll interpolation. Treat the PST daily time tag as a file convention. USDJPY rises with yen weakness. Use NY17 in percent and H.10 noon sensitivity, each with its own calendar.
- D0 is previous close to release-date close, D1 is that close to the next local session, D01 is their total. No second post-release day. When D0 is closed, a single next-session move may be available but a two-session total cannot be manufactured. For after-15:00 Tokyo news, D0 is pre-announcement and D1 is the first observable cash reaction. Only combine known pre-close D0 and known post-close D1 in the first-reaction summary. Unknown timing stays unclassified. Keep censored rows visible. Report count, dates, median, mean, range and up count per series on available outcomes.
- Compare the last MOF session of each completed quarter to the same D0, D1 and D01 windows. Exclude windows overlapping a documented cut on either day. Also show all quarter ends and those free of any documented event. Missing archives cannot establish no cut. Separately track last MOF session before each guided implementation from Oct 2024 through Oct 2026, removing these boundaries from that proxy's controls. These are calendar dates only. Do not use them to fill release gaps. No causal or actionable interpretation. Japan remains a descriptive study without an analogous 45-test grading exercise.

## Frozen code

The SHA-256 manifest below covers the entire initial implementation. Reproduce with the committed inputs. The commit containing the first version of this file is the freeze reference. SHA values refer to that commit even if a documented repair is subsequently needed.

```text
f84f26a0bb3acb3d5054e211788b8eb2e7b96b14449f9e255ccdcfe5d200b41f  code/fx.py
895430102d6269888c4d179d3cb3eb2010c09c4961b1331bb3fcc955499f8c2a  code/fx_acquire.py
dd39fec9d7a4938eb61b69be609e12e10c0f4f4af08c0c4d0bfc2a2505eecff5  code/fx_audit.py
91a669bac3dd9414bacbbef7e871fa04f5e89a60a0d3c8027c63651268319657  code/fx_calendar.py
ef2cbe1096c90244ca85f5b6bb6858bfd003f4f3c52a71034662d4fe89912eb9  code/fx_factors.py
113d8fd163d7ef5278738baf0610642eb8eb3297632d088249c56401c859987e  code/fx_inputs.py
c5eab6552c30ac58d36e4d9912511f3c6a3aa4d5eee25466c204e9d8352e944e  code/fx_search.py
4195edead18893f9058abebe0eaaa6fed53c00d7ed176d3acd6207441da06e98  code/fx_tests.py
abceec5b96b0307a8ee84f7cc9bc172f7acd513a37d7c1b45d28a438fc67b3c0  code/jgb.py
0227594779d1066b52af3a54a325a6ddf9dfc8bacee6b54591e2b6baa18f2be5  code/jgb_data.py
d48fd3dff3f245ab67e716c70a160e2b235a584111ef0a9e1c9059a28fe62184  code/jgb_tests.py
65ef90d2a493daa182b8f139f492f7d6ddcc25fefad0056cb2461d7b1c21a5be  code/jp_sources.py
3fc7a4c06f7b8ee51efdc55299bdd7befcb81d007b691aae45790cc7877d7637  code/state.py
fafccbb1ecf35037d530f38319c017886d614680be7d9e439cc136e7acb6f511  code/state_check.py
412b1a7c2357d0a902f91971d938d634330da69c48cf8d495eaeb8c09b60e53a  code/state_fetch.py
```

## Dated addenda

The original freeze above is unchanged. See [the chronological record](changes.md) for the failed RBA quality check and pre-replay BIS replacement, the supplementary histories and separate Japan data locks. The uncorrected test remains in the repository. Use the corrected BIS results in the verdict.

## Japan pre-reaction code and source lock

Use the [Japan addendum](changes.md) for the concurrent-fix case, dated mini future, clock checks and extra control splits. This manifest identifies the evidence used for the first reactions. It supplements the earlier rules and retains all unmatched periods.

```text
40e113c0b06caa361d72b600f82efbfec75d9d033d8541594639d07cd3df3d05  code/jgb.py
3bc365fe4754faa74c7b49ace53dac5d3fabd52d1fb4caf5243c1f945392b767  code/jgb_tests.py
cd2993618ed10d1bdb0b9a132217ca5ca1cd9a42c682c363e83991ab78b30546  code/jgb_sgx.py
f190a489656313f63754c0317d064ca11d12b3774a776fef3d22f3a73af507ee  code/jgb_verify.py
fb9a2801d57ebd4e813c16feb70afb6ecb00358788b485c060280641fcac34c4  code/jp_sources.py
6ae35d1a052b4b3b43348ced685ce6e6d7c37fc0275d3f92f33b42a96364bc75  code/jp_sources_clocks.py
af1015385d9b2f11d2e4bafe0c57f47150e96ff6aab982341700e7b72a1bcd66  inputs/jgb_sgx_sources.csv
fa4ff5c18d53422cec5ce1475503b97010c418fb65c99624d4a251827a7a88b2  inputs/jp_buckets.csv
76315475c28821e8c2fac219301a9958adb1520a1ef34d3619e858d23b094f2c  inputs/jp_calibration.csv
5238d4ade65eeba8102182661784c98cbc2e8d43ddf7feb1c788212d2fe95d85  inputs/jp_clocks.csv
a19e2e605d0fd83820adacfa360da36997844881bdd689b6145a495d0881187c  inputs/jp_coverage.csv
2f61afef7943da790796c7ea78f13d118da261ff5e2f767f533aaca9d335671f  inputs/jp_documents.csv
eea47c86911f245543c3921db505f7b1769ad78199452ef0dd4c06bdeb86a421  inputs/jp_events.csv
f4a90f255c4242c4068d048872862f3653423d4adbf5f53c26040b404581fc90  inputs/jp_exclusions.csv
dbafe1643cea2bd04a0d797ab0d3b163858900ff44df671ff76f8f374cc1f7aa  inputs/jp_guidance.csv
904e2781faf737dceb27043b4ed52854444a5aea2c85cba31765a3000bfbf92e  inputs/jp_maturities.csv
04e28b56843f2a6be16be1c0233e2ba02497646225345b2ac31c58d65dd83d68  inputs/jp_notices.csv
```
