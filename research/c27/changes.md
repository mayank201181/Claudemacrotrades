# Changes since the freeze

## 26 Dec 2026, 16:14 UTC · FX input repair before scoring the replacement

The [initial test](frozen.md) at `c261fb518a434340943364112f7a8db927c7fe17` ran with the specified RBA column. It gave 9/20 lower at a +0.136% median, hence a mechanical D. A −15.58% return straddling two RBA workbooks in 1994–95 triggered a source check. **Do not use that original estimate.** The [original observations](tables/fx_quarantined_turns.csv) and [test](tables/fx_quarantined_test.csv) remain visible.

- The RBA [1991–94](https://www.rba.gov.au/statistics/tables/xls-hist/1991-1994.xls) and [1995–98](https://www.rba.gov.au/statistics/tables/xls-hist/1995-1998.xls) sheets label column R DEM per AUD. Between 30 Dec 1994 and 2 Jan 1995 that column goes from 0.9827 to 1.2065. The AUD/USD, NLG, FRF and GBP observations are unchanged. The DEM and NLG daily return correlations in these workbooks are near zero or negative in each full year through 1994, then 0.989–0.998 in 1995–98. [Annual audit](tables/fx_rba_quality.csv). This is a multi-year alignment or source problem, not a reason to winsorize a single observation. The exact cause is unverified.
- Disqualify this entire early panel, including its apparently usable second half, for the main test. Replace all 20 early turns, early state, controls and paths with the [BIS USD exchange rates](https://data.bis.org/topics/XRU) daily D:DE:EUR:A and D:AU:AUD:A and matching currencies. Per [BIS documentation of 24 Sep 2026](https://www.bis.org/statistics/xrusd/xrusd_doc.pdf), Germany and Australia both use the European Commission through 1998, then ECB daily observations (13:15 GMT in BIS documentation). The EC collection hour is unverified. German observations before 1999 already express DEM at the irrevocable conversion. Exclude missing marks and keep the same last-valid-day convention. Use the prior calendar day's available close for all early market controls, retaining the conservative lag. Keep the 2005–25 NY17 sample untouched. Also show BIS on the late sample for a constant-clock comparison.
- Pre-specify a second check using Bank of England UK daily spot, XUDLADS divided by XUDLDMS/1.95583 before 1999 or XUDLERS thereafter. The [statistical series](https://www.bankofengland.co.uk/statistics/details/further-details-about-spot-exchange-rates-data) has no guaranteed fixing hour. Retain the derived turn returns only. No selection between BoE and BIS by outcome. The corrected primary grade will use BIS whatever the London result. This is a disclosed post-observation repair. The original sample cannot be made unseen.
- No change to windows, directions, family assignment, search statistic, seeds, thresholds, residual models or grade logic. The first commit with this note locks this correction and code before scoring the replacement. The raw dates, source hashes and UK URL are [here](inputs/fx_quality_sources.csv).

## Dated futures supplement before the Japan test

- Use the standard 6% 10-year JGB contract. Original daily marks and expiry IDs come from [PST a62269d](https://github.com/pst-group/pysystemtrade/blob/a62269d27707806ba61f516791b71a9cd14cf268/data/futures/multiple_prices_csv/JGB.csv) through 28 March 2024. Keep PST's 23:00 daily tag and actual MOF session dates. The tag is a [notional closing time](https://github.com/pst-group/pysystemtrade/blob/a62269d27707806ba61f516791b71a9cd14cf268/syscore/dateutils.py#L597-L627).
- Extend through 1 May 2026 with [the public PST fork 22342a7](https://github.com/BorderCollieLover/pysystemtrade/blob/22342a773e310abd63d8281b1b7bee4c0de3f92e/data/futures/multiple_prices_csv_spliced/JGB.csv). Its 5,434 overlapping daily rows agree exactly in both price and expiry with upstream. Retain the earlier original observations, including holes. The fork's overlapping source versions can differ. Treat the published spliced file as a single frozen vintage.
- For later marks check [daily archived public reports](https://github.com/robcarver17/reports/tree/7ec0e3598dcb89d045ccdbcaad73734541370c95). Require both files changed in the same commit, both header dates equal the UTC commit date, and an MOF session. Extract only the JGB price from Instrument_risk_report and its contract_priced code from Roll_report. The [price field](https://github.com/pst-group/pysystemtrade/blob/a62269d27707806ba61f516791b71a9cd14cf268/sysproduction/data/prices.py#L448-L462) is the latest endpoint of a backward-adjusted series. The [expiry](https://github.com/pst-group/pysystemtrade/blob/a62269d27707806ba61f516791b71a9cd14cf268/sysproduction/reporting/data/rolls.py#L35) must be live. No stale report dates, unpaired rows, carry-forward or roll jumps.
- Before scoring, compare **levels** on all common MOF dates from 10 November 2025 through 1 May 2026. Require at least 40 paired same-expiry dates and at least 90% of those prices to agree within 0.01 point. If this fails, omit report marks. Even on a pass, identify report observations as daily snapshots, with no exchange settlement or exact capture-time claim. Repeated prices can be genuine and cannot establish freshness.
- Pair marks only within the same source block and exact expiry. Do not cross a boundary. Report four yield tenors, curve and FX regardless of futures availability. All study decisions, windows and exclusions stay fixed. This supplement is for data acquisition only.

This pre-Japan-score addendum changes only the futures input loader, reading the validated extension and enforcing a common source within each window. The validation against 81 same-contract dates passed on just 9, so no later snapshot enters. The [overlap record](inputs/jgb_extension_audit.csv) preserves that failed check. No Japan event reaction was inspected before this decision.

## Amended implementations

```text
58ad75d740c1406fc9ed93ed46f6cb9dad2dd0ac519a8e3580f3d40154831a94  code/fx.py
8aaba5e3e0fc19f03f4a1c734c20f56ba776fc2700a564f3d148a8506c13575b  code/fx_search.py
dcc93a4f193d060f33268c09a700b0d48ad0bedcb31adfc932d13fc29ea1706c  code/fx_factors.py
6734cc0a33893550b00e9a2c165d49edaf503a5752c48afa93e16de5ae8254a3  code/fx_quality.py
0648c4d268b60a0b4422d30cd5ce7c78474136af51591adcf2044693be6fb2ce  code/state.py
f81ba6e98cbd4b9119f4a23ab91e56c1aa4d7f07cfbdc24896d0a7214514e702  code/state_check.py
9481a078a1f4cd500a6c520e5d04a5d7cd65a55cc5c28be21336a39d2a4e4c70  code/jgb.py
2f27647a6b6c126bc02aa9b4762c5168acce51686adfa33f41967b9447093487  code/jgb_extension.py
5cda89b1a0e9282fec50cbde0044045c5dc58235982de2e7d962600dd0cb269e  code/jgb_tests.py
```

## 26 Dec 2026, 16:16 UTC · Additional 2025 positioning coverage

The original state result and the original positioning comparison exclude 2025 from the latter owing to the shutdown backlog. Following verification of the CFTC's [9 December revision](https://www.cftc.gov/PressRoom/PressReleases/9147-25) to the [18 November calendar](https://www.cftc.gov/PressRoom/PressReleases/9138-25), test restoration of the 16 Dec 2025 observation scheduled for 23 Dec only in a supplemental 2010–25 same-sample seven- versus nine-feature comparison. No additional feature or threshold. Code locked before the extra comparison in `code/state_2025.py`.

## 26 Dec 2026, 16:33 UTC · Longer control histories before the supplementary calculations

The initial FX diagnostics cover all 21 spent turns with the joint model but only four early turns, because both Yahoo metal histories begin on 30 August 2000. Retain those results. For a separate early diagnostic apply the **same** 252-session loadings, minimum 180 valid observations, prior-day cut, five-day staleness limit and matching rules from the freeze. Compare S&P 500 plus gold and copper, then add Shanghai from inception with sufficient training history. No substitute market before that. No change to the grade.

- Build rebased returns from 242 dated public [contract files](inputs/fx_legacy_sources.csv) in a pinned PST archive. Use the active delivery months March, May, July, September and December for copper, even months for gold. Use the highest preceding volume per metal, earlier expiry breaking a tie. Require a positive final and volume on both dates and expiry after the observation month. Compound same-expiry returns only. Keep the chosen contract codes. The US daily FINAL field is a historical proxy with no guaranteed timestamp.
- Use the archived TongdaXin Shanghai Composite close (000001.SH) from 19 December 1990. The HQChart archive has the same 3,474 dates through January 2005. Their return correlation is 0.999998. The [input checks](inputs/fx_legacy_checks.csv) also show differences against Yahoo on common dates. These mirrors may share upstream data. No adjustment to outliers or selection on event returns.
- Extend the six pre-specified relative tests with a separate BH family in 1985–2004. Original observed directions and medians were already visible. Use eligible dates shared by the six and the same exact upper tails. No pooling with the later family.
- The first commit containing this note pins both scripts and the extra input panel before any new fitted results or six-pair early significance calculations. Earlier raw returns remain known.

```text
cfc577a4c1d3a00a30d4800b914381101e5a94db8e704713cf7167c89b00cd64  code/fx_legacy.py
652bbf578a22f3f304b8c2f47ba3838139b3dbe901a0da61c040ca04a0ff3ff3  code/fx_legacy_inputs.py
f93ee1994580754b4a7077343310a353a49c915a8f0c06bbb8c738dcec8425fa  inputs/fx_legacy.csv.gz
```

## 26 Dec 2026, 16:35 UTC · Search penalty for the four-control residual

The raw search and EURAUD residuals are already known. Before computing cross-sectional residual scores, lock one **exploratory** check. Repeat the 21-year, both-direction 45-cross standardized maximum and BH tests on residual log changes from the joint S&P 500, copper, gold and Shanghai model only. Keep the original seed, 50,000 draws, paired dates and horizons. Re-estimate the trailing regression of each cross for every eligible date, retaining each pair's valid training rows. A shared null date must have all 45 eligible residuals and a complete FX path. Require at least 100 anchors per year. Check that these actual EURAUD residuals reproduce the frozen single-pair model. This tests whether the apparent ex-post residual survives the same breadth penalty. No grade change and no search over control specifications.

```text
c63cdf7dba8979bbcb2280a7d18d647357dd336c00870b8f1f0cac620bd7a7f6  code/fx_residual_search.py
```

## 26 Dec 2026, 16:40 UTC · Japan event ledger and special cases before any reactions

The first commit with this entry pins the Japan [dated evidence](jp_sources.md), the event, clock, source, exclusion and maturity CSVs, and final calculation and verification scripts. Dated press research and the calendar, price-level, expiry-overlap and synthetic checks precede the first event scoring. No changes to the economic direction, benchmark, size bands, maximum horizon or deduplication rule.

- For the 16 June 2026 schedule a timestamp exactly at the 15:00 JST MOF observation was recovered. Add `at_close` to avoid a false before/after label. D0 is concurrent with the fix and contains the earlier policy announcement. Use D1 for the first unambiguous subsequent close. Retain the separate `after_close` subset. A 17:05 dispatch on 31 March alone cannot prove the official hour. Keep that release unclassified.
- For a same-day preview require an earlier public post ID timestamp and an explicitly prospective statement. Preserve the distinction between general expectations, prior official targets and the next allocation. Split advance press results for schedules alone and for schedules, revisions and policy excluding individual offers. Report empty categories, including absence of a contrary prior. Clock calibration for six press dates is [recorded independently](inputs/jp_calibration.csv). It cannot identify the BoJ time. Grouped download and retry support and the independent clock audit change no release economics.
- Report the ordinary quarter-end control both before and from [19 March 2024](https://raw.githubusercontent.com/gtfintechlab/WorldCentralBanks/70a90d3c004a8fdb6d74df9e88455a42c0654022/cleaned_data/bank_of_japan/2024/g240319.md), the YCC exit. This is a composition check because the older policy framework could compress changes. Retain the pooled no-known-cut comparator as primary.
- As a separate dated instrument, check the SGX SGB mini 10-year future, JPY 100,000 per point. Use the first March, June, September or December contract strictly after D1's month. Require positive volume and a valid daily FINAL on all three relevant MOF dates. Never splice with the standard contract. Show price points, dates, delivery month and omissions. Source receipts for the 44 contracts and two instrument files are [pinned](inputs/jgb_sgx_sources.csv). The independent mini series ends on 18 September 2026.
- The two reported ¥200bn steps that equal ¥195bn in nominal buckets qualify on rounded total guidance as originally specified. Show exact nominal changes apart. Never infer a hypothetical reaction to December's announcement before the next MOF release.
