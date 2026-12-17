# CFTC positioning inputs

**21,479 weekly rows across 23 contracts.** 16 have at least one run of 156 consecutive report weeks. The other series (AUDJPY, AUDNZD, EURCHF, EURJPY, EURSEK, GBPJPY, USDCNH) remain in the inventory with unavailable z-scores. The last report in the snapshot is 2026-12-08, released 2026-12-11. The study cutoff is 2026-12-14T14:50:24+00:00. Eligibility still depends on each instrument's completed session.

## Contract choice and signs

The [annual CFTC Legacy futures-only archives](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm) supply raw contract counts, noncommercial long less short, all maturities, excluding spreads. [The contract inventory](contracts.csv) includes the orientation and longest continuous run. One direct contract per instrument prevents splicing, double-counting and synthetic crosses. SPX and NDX use the E-mini series throughout. The CFTC introduced consolidated equity-index reports partway through the sample. N225 uses the dollar-denominated CME Nikkei contract. WTI uses NYMEX light sweet crude. Gold and copper use COMEX.

Contract units establish the sign. Long CAD, CHF or JPY against USD has negative loading on the study's USD-base quote. Short Treasury futures indicate a positive yield move. The USD/CNH contract has USD face value, and the old NYCE yen-per-pound contract has GBP face value. Both have positive orientation. All series other than inverse USD quotes and Treasury yields have positive orientation. The unadjusted net and the orientation occupy separate fields.

## Timing

* The [CFTC description](https://www.cftc.gov/MarketReports/CommitmentsofTraders/AbouttheCOTReports/cot_about.html) and [release schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm) place usual publication on Friday at 15:30 New York time, for Tuesday positions. The [CFTC FAQ, section 5](https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm) says there is no comprehensive historical release list. **Historical dates are reconstructed.** Silent revisions and unscheduled delays cannot be ruled out.
* Preserve the actual as-of. Monday through Wednesday as-ofs align to that Friday. Friday holiday substitutions align to the next Friday. The default release is the later of the aligned Friday and the third US government business day following the observation. The current official calendar and [special announcements](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm) override that estimate. The government calendar includes mourning days and extra closures and counts listed half-day closures conservatively.
* [2013 shutdown](https://www.cftc.gov/PressRoom/PressReleases/6745-13) recovery weeks use their Friday where the regulator gave only a week. [2018–19 shutdown](https://www.cftc.gov/PressRoom/PressReleases/7864-19) uses the published Tuesday and Friday catch-up sequence. The ION delays use individual CFTC issuance notices. The later accelerated shutdown table supersedes the earlier 2025 schedule. The table below counts distinct as-of dates before contract-specific corrections.

| Basis | Dates | First as-of | Last as-of |
|---|---:|---|---|
| cftc_calendar | 50 | 2025-12-30 | 2026-12-08 |
| friday_est | 1222 | 2000-01-04 | 2025-09-23 |
| holiday_est | 81 | 2000-11-07 | 2025-07-01 |
| ion_notice | 7 | 2023-01-31 | 2023-03-14 |
| irregular_asof_est | 19 | 2000-07-05 | 2023-07-03 |
| shutdown2013_week_bound | 5 | 2013-10-01 | 2013-10-29 |
| shutdown2019_schedule | 10 | 2018-12-24 | 2019-02-26 |
| shutdown2025_schedule | 13 | 2025-09-30 | 2025-12-23 |

* A second check compares the CFTC's [weekly CME archive](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalViewable/cot122419) HTTP Last-Modified day to the schedule. The day agrees in 374 cases. Starting in 2019, a later individual update defers all instruments conservatively in 10 cases. A file modification cannot establish first publication and never advances release. The 2018 archive rollout and batches of three or more files modified on the same UTC date are unreliable for inferring delays. Those use the documented schedule or holiday model. 2018-09-25 has a mismatched as-of in the short archive and uses the annual file plus schedule.
* The annual archive incorporates a retrospective energy reclassification. WTI observations starting 2007-07-03 through 2008-07-22 enter no earlier than 2008-07-25. Known corrections to the selected legacy files also defer the affected observations as follows. A later corrected value cannot be used for an earlier signal.

| Report | Release bound | Affected series |
|---|---|---|
| 2010-05-18 | 2010-05-27 | AUDUSD, EURUSD, GBPUSD, NZDUSD, USDCAD, USDCHF, USDJPY |
| 2012-11-27 | 2012-12-05 | AUDUSD, COPPER, EURUSD, GBPUSD, GOLD_FUT, N225, NDX, NZDUSD, SPX, US10Y, US2Y, USDCAD, USDCHF, USDJPY, WTI |
| 2017-03-28 | 2017-04-04 | SPX, US10Y, US2Y |
| 2019-03-26 | 2019-04-03 | GOLD_FUT, NDX, SPX, US10Y |

Within each series release bounds are nondecreasing. The downstream join requires a strictly later local trading date, an as-of within 14 calendar days and a closed information set. A tied bound selects the latest report. A gap resets the 156-week sample. See [definitions](definitions.md) for the signal calculation.

## Audit and replay

An independent text parser found 5,226 matching noncommercial nets in the weekly CME short reports. The misdated archive above prevents 11 comparisons. There are no disagreements among the available comparisons. This test compares two formats from one regulator. Two clean offline replays from the frozen source bytes and their SHA-256 index reproduced all five CFTC output files byte-for-byte.

Run `python research/c01/cot.py --root PATH --mode fetch` in a new private directory. For the exact snapshot, retain `raw/` and `sources.csv` and use `--mode replay`. Run `python research/c01/cot_audit.py --root PATH --inventory --verify-replay` to inspect units and verify the builds. A fresh download may differ after official revisions or a calendar rollover. No raw positions, prices or downloaded archives belong in Git.
