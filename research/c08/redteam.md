# Red team · DESCRIPTIVE

**PASS** on 58 of 58 checks. Interpretation is limited by the vintage archive, missing tails and repeated events.

## What could still mislead

- **Vintage coverage.** 67 of 67 tab series have usable windows and 17 have a strict window. Requiring a strict release in both eras leaves 3 (claims, gasoline, jet) before market coverage and event-count filters. A lagged revised series still embeds revisions.
- **Dependence.** 23 qualifying index observations fall on 20 dates. Chaining dates within 40 weekdays gives 8 clusters across all indices. SPX contributes 0 observations. The estimates keep indices separate. Treating nearby recoveries as independent would overstate breadth.
- **Forward sample.** Joint cells have at most 2 matched events. 461 empty, 688 singletons and 251 with two. 90 nominal p values below 5% cannot establish breadth. 140 of 140 comparisons against stabilisations without stretched USD positioning are empty.
- **Spot extremes.** Quarantines stayed excluded, including USDCHF 2015-01-15, EURJPY 2007-04-02. Largest gaps over 90 days are USDJPY 277d, NZDUSD 1,831d, USDTHB 2,629d. Range filters can remove genuine dislocations.
- **Seasonality.** Of 196 Korean export flash YoY comparisons, 96 differ in weekday count and 11 include Lunar New Year on only one side. Month matching leaves that exposure.
- **Committee dates.** A future NBER or EABCN announcement could backdate a turn inside a recently completed alarm window. That could reduce Part 1 false alarms. Part 3 uses the announcement date.
- **Policy proxies.** 987 effective-date and 435 calendar-matched actions wait for implementation. These dates can lag the announcement. The replay verifies the stated convention and cannot recover the first tradable news time.
- **Release uncertainty.** CFTC positions enter the day after recorded release. 1,372 of 1,408 report dates use reconstructed schedules. 374 release dates match archive headers. Passing clock checks establishes consistency with the recorded or assumed availability date. Reconstructed days lack historical timestamp proof.
- **Joint selection.** For constant Gaussian ρ=0.60, selecting both upper quintiles gives 0.263, or 0.465 after variance correction. Direct integration verifies this reference. A change after the variance correction alone does not establish a new dependence regime.
- **Shortlist.** 3 shortlisted comparisons have fewer than five strict events (PMI_USA, hours, sahm). For rows where multiple hits share a release, the counts of distinct latest releases / hits are curve2 22/30, IP_USA 16/20, ORDERS_CHN 14/21, CLI_EMU 10/13, CLI_USA 17/24, IP_EMU 10/11, curve3m 11/13, baa 21/22, CLI_FRA 5/7.
- **Resolution.** With 87,291 rows, p = 1/1,001 requires rank 873 for a 10% BH cutoff. 568 rows sit at that simulation floor and 6 exact comparisons lie below it.

## What changed before scoring

- Gaps in a target calendar now censor windows that cross the outage. The strict alarm count uses eligible events.
- Smoothed ties are rounded before deciding a turn. Only the newest complete update in a publication batch can change direction, and the turn path excludes prelaunch months.
- The positioning clock now resets across suppressed reports. A launch bundle can seed historical ranks without arming an unwind on a hidden observation.
- The logistic tail test falls back to the block comparison at the independence boundary.

## Replay design

Seed 20261217. Picked 25 rows without replacement from sorted desk cells with at least one combined fire. Rebuilt price transitions and their release clocks, used yesterday’s phase, then required seven eligible publication days and a matching turn 30–270 calendar days earlier. Only a recognition strictly after the fire and within 63 days earns credit. One event can credit several fires. Coverage counts that event once.

Separately picked 25 rows with dated events and mature alarms. Recounted both denominators by calendar-day differences. These checks share the study’s support masks. Blackout and complete-window probes test those masks separately. The [check ledger](redteam_checks.csv) includes counts, discrepancies and hashes of the sampled cell keys. Run [redteam.py](redteam.py) after publication to regenerate both files.

## Attempted breaks

| Check | Tested | Result | Evidence |
| --- | ---: | --- | --- |
| timing | 12,340 | PASS | Unique event keys, source URLs and recognition between reference date and cutoff. |
| equity redraw | 7,813 | PASS | First threshold breach and first close above the preceding 20 closes. 25 episodes end without a confirmed trough. |
| FX reversal | 350 | PASS | Rebuilt all dates, including cancellations, simultaneous impulses and expiry, with independent volatility. |
| FX overlap | 350 | PASS | A later impulse cannot start before the previous reversal. |
| FX selection | 21 | PASS | Quarantines stayed excluded, including USDCHF 2015-01-15, EURJPY 2007-04-02. Largest gaps over 90 days are USDJPY 277d, NZDUSD 1,831d, USDTHB 2,629d. |
| FX frequency | 105 | PASS | Only hourly spot requests enter the input archive. DXY is separate. |
| FX close | 274 | PASS | Spot extreme dates checked against raw opening timestamps of the hour ending at 17:00 New York. |
| macro recognition | 1,961 | PASS | Rebuilt alternating turns from complete flanks. 964 revised rows are retrospective. |
| macro windows | 28,951 | PASS | Checked all eligible centre periods, dates and vintages, including windows without a turn. |
| committee dates | 24 | PASS | Announcement text cross-checked. Same-day retrospective batches are ineligible. |
| payrolls and permits | 1,084 | PASS | First observed ALFRED stamp and both YoY legs checked in the same vintage. |
| claims vintages | 2,508 | PASS | 52 prints also match both DOL and ALFRED. 1,591 reference weeks by series have differing values across observed vintages. |
| CFTC labels | 35,052 | PASS | CFTC positions enter the day after recorded release. 1,372 of 1,408 report dates use reconstructed schedules. 374 release dates match archive headers. |
| CFTC unwind | 35,052 | PASS | Recovered 977 unwind starts from observable fresh extremes and half a rolling standard deviation within six uninterrupted reports. |
| CFTC ranks | 35,052 | PASS | Direct, cross and USD ranks rebuilt from 156 consecutive weeks. Every release must precede use. |
| IV clock | 330 | PASS | Prior 12 archived marks only. The monthly publication assumption is separate from the trade date. |
| crowding overlap | 545 | PASS | 23 qualifying index observations fall on 20 dates. Chaining dates within 40 weekdays gives 8 clusters across all indices. SPX contributes 0 observations. The estimates keep indices separate. |
| circular shift | 50 | PASS | Brute-force rotations checked against the FFT on odd and even synthetic panels. |
| variance shock | 5 | PASS | A linear one-factor model with stable residual risk recovers the original coefficient after adjustment. |
| joint truncation | 10 | PASS | For constant Gaussian ρ=0.60, selecting both upper quintiles gives 0.263, or 0.465 after variance correction. Direct integration verifies this reference. |
| overlapping null | 15,000 | PASS | Synthetic matched subsets without replacement. Recounted missed alarms at both boundaries and across overlapping dates, including a fixed event. |
| Korea flash dates | 196 | PASS | Of 196 Korean export flash YoY comparisons, 96 differ in weekday count and 11 include Lunar New Year on only one side. Month matching leaves that exposure. |
| FX blackout dates | 116 | PASS | Every gap over seven days tested on both clocks. Neither a gap nor a window across it is complete. |
| macro support | 43,101 | PASS | A complete macro flank belongs to the appropriate support calendar. |
| policy timing | 2,113 | PASS | Repeated moves reset the six-month clock. 480 event labels share an earlier row’s decision date. |
| policy states | 349,691 | PASS | Rebuilt daily phases from latest eligible published action. No retrospective Fed changes used. |
| policy proxies | 1,422 | PASS | 987 effective-date and 435 calendar-matched actions wait for implementation. These dates can lag the announcement. The replay verifies the stated convention and cannot recover the first tradable news time. |
| event prefixes | 50 | PASS | Cut the input history a day before recognition and on recognition for 25 seeded events across four families. |
| release maxima | 41,359 | PASS | Looked up all seven input months and all applicable YoY base months. |
| vintage exclusion | 41,359 | PASS | 23,211 usable rows excluded from walk-forward use. |
| equal observations | 41,359 | PASS | Independent three-month means with ties at 10 decimals. A tied centre cannot turn. |
| batch releases | 41,359 | PASS | Only one update per series on a publication date. No prelaunch month in a seven-month path. |
| release archive | 41,359 | PASS | The dated decision tape includes every usable update and retains release and vintage fields. |
| phase clocks | 1,483,872 | PASS | Daily cycle labels rebuilt from both available macro legs, then local closes and eligible policy. Scoring uses the preceding day. |
| A69 reuse | 163 | PASS | Original economy, official indicator, source and frequency links compared with the pinned A69 tab. |
| alt survivorship | 67 | PASS | 67 of 67 tab series have usable windows and 17 have a strict window. Requiring a strict release in both eras leaves 3 (claims, gasoline, jet) before market coverage and event-count filters. |
| C01 timestamp | 52,196 | PASS | Converted the New York cutoff across both offsets. No C01 regime can use a later record. |
| FX support | 99,445 | PASS | Each pair uses adjacent weekday or Friday endpoints. A missing endpoint removes the return. |
| position expiry | 99,445 | PASS | Checked release and stale-date limits on every CFTC and IV state, including the USD basket fallback. |
| freeze receipt | 7 | PASS | Re-read every calendar and the definitions at the freeze commit. Both receipts precede all raw grids. |
| 25 alarm replays | 25 | PASS | Checked direct lags, previous-day phase and every date of mature windows on the study support. 17 of 506 alarms covered multiple dates. 7 events had multiple prior turns. |
| 25 release replays | 25 | PASS | Independent price clocks and [30, 270] day lag filter. 3,323 baseline fires, 2,136 with prior releases. 75 event instances had multiple preceding fires. |
| confirmation matching | 50 | PASS | Compared simulated precision with the exact month × phase expectation within six Monte Carlo SE. |
| desk clocks | 102,120 | PASS | All event dates, recognition dates and eligibility fields checked against the timing ledger. |
| price offsets | 127,130 | PASS | Rebuilt every MA5 and A58 offset and observation count around both timestamps for available proxies. |
| tail_corr moments | 10,836 | PASS | Checked nesting, bounds and exact raw and adjusted differences wherever defined. |
| fx_regime_corr moments | 43,684 | PASS | Checked nesting, bounds and exact raw and adjusted differences wherever defined. |
| joint concentration | 1,540 | PASS | Joint cells have at most 2 matched events. 461 empty, 688 singletons and 251 with two. 90 nominal p values below 5% cannot establish breadth. 140 of 140 comparisons against stabilisations without stretched USD positioning are empty. |
| forward overlap | 1,058 | PASS | Mapped each matched entry back to its FX tape and recomputed forward returns. 6 overlapping case windows dropped across all cells, including repeated horizons. |
| turning_point_table publication | 14,840 | PASS | All 25 shared numeric fields checked after publication rounding. Counts must match exactly. |
| confirmation publication | 16,251 | PASS | All 24 shared numeric fields checked after publication rounding. Counts must match exactly. |
| Gaussian counts | 2,880 | PASS | 8 negative roundoff values in empty tails displayed as zero. None contributes a test. |
| tail_corr publication | 10,836 | PASS | All 34 shared numeric fields checked after publication rounding. Counts must match exactly. |
| fx_regime_corr publication | 43,684 | PASS | All 29 shared numeric fields checked after publication rounding. Counts must match exactly. |
| stabilisation publication | 1,680 | PASS | All 21 shared numeric fields checked after publication rounding. Counts must match exactly. |
| whole-grid BH | 87,291 | PASS | Independently adjusted all five grids in SciPy, including missing tests at p = 1. 0 flags at 10%. |
| screen resolution | 54,961 | PASS | With 87,291 rows, p = 1/1,001 requires rank 873 for a 10% BH cutoff. 568 rows sit at that simulation floor and 6 exact comparisons lie below it. |
| shortlist dependence | 15 | PASS | 3 shortlisted comparisons have fewer than five strict events (PMI_USA, hours, sahm). For rows where multiple hits share a release, the counts of distinct latest releases / hits are curve2 22/30, IP_USA 16/20, ORDERS_CHN 14/21, CLI_EMU 10/13, CLI_USA 17/24, IP_EMU 10/11, curve3m 11/13, baa 21/22, CLI_FRA 5/7. |
