# C12 | Pricing and two-year yields

**Treat the sign of a small priced move with caution.** A fixed-tenor rate captures basis, premia, meeting timing and potentially several decisions. A volatile overnight fixing can dominate the spread. These proxies estimate signed bp independently of what the bank did. D03's original hike screen stays separate.

[Source receipts](rates_pins.csv) give retrieval UTC, URLs and raw SHA-256. [Dated series](rates_series.csv) give first and last marks, counts and hashes after cleaning. [Rates code](rates.py) reads only ID, bank, event date, pre date and type from the calendar requests, plus bank and date from the exclusion ledgers. Run `python code/rates.py` after preparing the calendar requests. Add `--offline` to require the local cache and `--verify` to replay each policy snapshot and each available weekly comparison after deleting later marks and calendar dates from memory. The local cache holds source files. A changed historical series fails validation.

## Coverage

Scheduled dates from **5 Jan 2000 through 9 Dec 2026**. Price at last eligible quote through the pre-event NY close, weekly change since seven calendar days before that close. Two-year moves end at the last eligible domestic mark and start 5 or 21 observed prints earlier. Counts are valid observations for each field.

| Bank | Decisions | Priced | Repriced | 2y, 5 | 2y, 21 |
|---|---:|---:|---:|---:|---:|
| BoC | 209 | 209 | 206 | 209 | 209 |
| BoE | 281 | 281 | 279 | 280 | 281 |
| BoJ | 321 | 321 | 319 | 321 | 321 |
| ECB | 298 | 298 | 298 | 297 | 298 |
| Fed | 215 | 215 | 184 | 215 | 215 |
| RBA | 288 | 288 | 286 | 288 | 288 |
| RBNZ | 204 | 204 | 204 | 189 | 188 |
| All | 1,816 | 1,816 | 1,776 | 1,799 | 1,800 |

For C03 releases in these markets, 2,714 and 2,718 of 2,737 have the corresponding two-year moves. The six additional C03 markets use their separate release convention. Meeting pricing applies only to monetary decisions and setups.

## Timing and units

- Cap domestic quote dates at the last completed NY close strictly before the release, no later than **16 Dec 2026, 17:00 NY**. A local quote on a later calendar date is ineligible. Price lag can reach four calendar days. Of 1,816 policy marks, 1,782 match the cutoff date, 8 lag one day, 16 lag three days and 10 lag four. Keep actual dates. Yield end lag ≤5 days and elapsed ≤12 or ≤40 days. Both endpoints must use the same series.
- These are present-vintage market histories by observation date. Public distribution, next-day fixes, fitted curves, weekly releases and archive updates can lag the underlying market. Intraday availability at every historical cutoff cannot be certified. In particular, EMMS is retrospective, RBA F2 can lag and a EURIBOR fixing can predate free publication. A dated level here does not establish live executability.
- Use the [D03 pricing conventions](https://github.com/mayank201181/Claudemacrotrades/blob/fec9c1401242a424afb595fbbfead5579ceaf48c/research/d03/code/t1_hikes.py) with additional public histories. Rates are percentage points. Positive priced bp denote tightening. Weekly change subtracts the same meeting and same method as of pre minus seven days, with the same quote-age cap. Exclude proxy or contract switches, intervening announcements, and policy resets since the older baseline. Of 40 missing weekly pairs, 27 involve the nearby Fed contract, nine other pairs lack a comparable quote and four contain unscheduled decisions. The [Asian](asia_exclusions.csv) and [Western](west_exclusions.csv) exclusions count both quotation dates conservatively. For 7 Oct 2008, the BoJ emergency meeting on 29 Sep ended at 13:45 UTC, after that day’s London LIBOR fix. For 7 Sep 2010, the interval from 27 Aug through 6 Sep includes the unscheduled 30 Aug decision. For 5 Nov 2010 the scheduled 28 Oct announcement preceded that day’s London fix and the comparison remains.
- For Fed futures use 100 less the Yahoo close, rounded to four decimals in percentage points to remove binary price noise before stripping. Require the meeting month and ≥4 remaining calendar days. Strip H.15 daily EFFR through quote minus one day, carrying the last fixing on non-business days. Project the prior target before 2008, otherwise the latest known EFFR, from quote through decision day inclusive. Solve for the remaining daily average less this base. The nearby series can roll, and the assumed effective day is approximate.
- OIS uses 100 × (fixed rate − last overnight observation **strictly before** quote), allowing up to five days for the overnight. No accrual scaling on historical fixed tenors. In 40 decisions the latest overnight differs from its preceding five-fixing median by at least 25 bp, including 28 UK and 12 euro area. Flag these and equivalent weekly-base jumps without trimming. Example on 9 May 2001, 5.175% GBP OIS less 8 May SONIA at 6.524% gives −134.9 bp. Treat reserve-period effects seriously.
- Money markets use 100 × (term quote − policy) less the trailing median basis in bp. For quote day *w* take flat-policy 30- or 90-calendar-day intervals **ending** from *w*−365 to *w*−1, inclusive, at least 20 quotes. Test the entire interval. Permit up to six calendar days since the last policy print. The term must extend beyond the decision. BIS WS_CBPOL supplies policy, with ECB deposit facility rate from June 2014 and RBA target rounded to two decimals. A positive repricing can also reflect tenor roll-down, fixing noise, or a changing basis.

## Source choices

| Bank | Pricing in descending priority | Domestic two-year series |
|---|---|---|
| BoC | CORRA 1m OIS, CAD LIBOR 1m, BoC 3m zero or local bill. A fresher local term quote takes precedence over London. | BoC 2y zero before Feb 2001, then benchmark |
| BoE | BoE 1m OIS zero, historical GBP OIS, liability zero. OIS reference is SONIA. | BoE nominal gilt zero |
| BoJ | TONA 1m OIS, JSDA Tokyo repo 1m, JPY LIBOR 1m, TIBOR 1m | Japan MoF JGB |
| ECB | Dated Central Bank Watch OIS estimates where pinned, EMMS FV 1–3m pooled OIS, historical EONIA 1m OIS, EURIBOR 1m, AAA 3m zero | Bundesbank WT3401 before 2005, then ECB AAA zero |
| Fed | Stripped nearby ZQ, USD 1m OIS less EFFR, H.15 AA financial CP 30d, Treasury 1m CMT | H.15 Treasury CMT with Treasury 2026 extension |
| RBA | F1 OIS 1m less cash, then F1 30d or 90d bills. Switch if the OIS archive trails a fresher bill. | RBA F2, GACGB2 during the 2013 gap |
| RBNZ | NZD 1m OIS less OCR, B2 bills 30d, NDBB1M, NZD LIBOR 1m, then B2 bills 90d | RBNZ B2, GNZGB2, then interest.co.nz government benchmark |

- **Archive checks.** DROP 1m OIS marks are restricted to dates with a domestic market print. For each currency compare the archive overnight field to the separate fixing series, then use the latter. GBP 1m vs BoE has median absolute gap 0.11 bp over 1,824 common dates from 2 Jan 2009 to 21 Mar 2016. EUR 1m vs the separate EONIA swap archive has 0.20 bp over 2,306 from 21 Jun 2005 to 25 Jun 2014. Old repeated JPY marks lack equivalent validation. For ARBS retain D03's usable spans only, CAD from 2020 and JPY from 2024.
- **Euro benchmark transition.** EMMS FV reports transaction-weighted rates without specifying each leg. Reference EONIA until an earlier €STR fixing exists, then €STR. Flag all 18 decisions in the overlap. EONIA exceeds €STR by 8.5 bp on all 579 shared fixing dates from 1 Oct 2019 through 31 Dec 2021. The 23 Oct 2019 quote for 24 Oct gives +9.3 bp vs €STR and +0.8 bp vs EONIA. A changing benchmark mix can distort both the priced move and the resulting surprise.
- **BoJ regime changes.** During gaps in the BIS target use a near-zero basis anchor from 1 Mar 1999 through 10 Aug 2000 and 19 Mar 2001 through 8 Mar 2006. Use the complementary deposit tier +0.10% from 4 Apr 2013 through 15 Feb 2016, then the marginal −0.10% through 20 Sep 2016. See the pinned BoJ statements and minutes, including 19 Mar 2001 attachment 1(c) and the Jan 2016 tier appendix. These are estimates for the money-market basis only. They never supply a missing delivered move.
- **Australia and New Zealand.** Use domestic bills and OCR calendars respectively for historical DROP marks. GACGB2 supplies five decision windows spanning the F2 break between 17 May and 2 Sep 2013. F17 moves 30 bp on 20 May as F2 disappears. GNZGB2 vs B2 has a 0.8 bp median absolute gap over 756 common dates from 2 Oct 2009 to 19 Jan 2016. For 12 incomplete decision windows, including all eight in 2008, use the interest.co.nz government series on both ends. The archived reader converts epochs to Auckland dates. Exclude zero placeholders and weekends. The median absolute gap to B2 across 3,862 common OCR-calendar observations from 29 Jan 2009 through 10 Dec 2026 is 1 bp. Differences in benchmark, timing or stale marks are possible. Flag daily moves of at least 30 bp within those 21-print windows as possible rolls. Government gaps remain, especially in 2014 and 2020. Exclude apparently doubled B2 30d and 90d bills on 9 May 2014 (6.37% and 6.72%). The independent 1m mark is 3.18%. The DROP archive OCR on 28 Apr 2004 moves a day early. B2 OCR agrees with BIS on the date.

## Provisional snapshots

[Schedule evidence](upcoming_sources.md) and [pinned calendar](https://github.com/mayank201181/Claudemacrotrades/blob/1f18fdf7f128b3f3c4661e33d9869f6696a3fedd/countries/cb_meetings.csv). All nine use **16 Dec 2026, 17:00 NY**, with weekly comparison to **9 Dec, 17:00 NY**. The same lag limits apply. Refresh before each future decision.

- **BoE.** For 17 Dec, 16 Dec 1m zero 4.161846% less 15 Dec SONIA 3.9852% gives +17.66 bp, up 2.80 bp. For 4 Feb, solve flat-step accruals using 1m and 3m zeros and 365/12 and 365/4 days. Let *a*, *b* be days to 17 Dec and 4 Feb, *t*, *T* the two tenors, and *x*, *y* zero-minus-SONIA spreads in bp. December step = *xt/(t−a)*, February increment = *[yT − December step × (T−a)]/(T−b)*. The 3m rate is 4.220994%. Estimated February +12.20 bp ignores compounding differences and term premium. Both curves end before 18 Mar.
- **ECB.** Use third-party Central Bank Watch cumulative mean changes from the public policy-odds archive, never a single probability. Snapshots built 16 Dec 16:05 UTC and 9 Dec 19:05 UTC imply +23.3 and +22.6 bp for 17 Dec, +28.1 and +27.5 bp cumulative through 4 Feb. February increments are +4.8 and +4.9 bp. Earlier 28 and 21 Oct snapshots give −0.3 and +0.2 bp for 29 Oct. Underlying quote fields stay empty for these estimates.
- **BoJ.** 16 Dec Tokyo repo 1m 1.464% less 15 Dec policy 1.25%, zero median basis over 181 eligible maturities, gives +21.4 bp for 18 Dec. A collateral or year-end effect can move this spread.
- **Fed.** 16 Dec January and February implied rates of 4.1650% and 4.3400% isolate a 27 Jan step of (4.3400 − 4.1650) × 100 × 31/27 = +20.09 bp. Assume one scheduled move, effective the next day, before 17 Mar.
- **Other tenors.** The 15 Dec Canadian 3m bill, 16 Dec Australian 90d bill and 15 Dec NZ 90d bill give +6, +1 and +7 bp for 27 Jan, 9 Feb and 10 Feb respectively. These term spreads can include more than one decision. Suppress the BoC, Fed and RBNZ weekly comparison across December resets. The last Australian F2 2y print, 4.545% on 9 Dec, is seven days old and excluded.

## Sources wanted

- Stooq daily `2auy.b`, `2nzy.b` and `3nzm.b` returned verification pages. Fresh Australian 2y and missing NZ government 2y observations remain desirable.
- Expired Yahoo CBOT ZQ contracts for Aug 2006, Aug 2012, Nov 2020, Nov 2024 and May 2025 returned HTTP 404. Comparable dated contracts would improve weekly coverage at month boundaries.
- Public daily meeting-specific OIS strips with publication timestamps, separate EUR overnight legs through the transition, and longer verified TONA history. The public ECB EMMS extract ends in 2025. Daily ECB 1m queries and separate Japanese call-rate paths did not supply the missing series.
