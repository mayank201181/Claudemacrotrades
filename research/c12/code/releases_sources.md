# C03 release coverage

**3,813 indicators at 3,009 distinct country and release timestamps.** Filter the [C03 calendar](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/events.csv) from 1 Jan 2012 00:00 UTC through its 14 Dec 2026 23:51:24 UTC cutoff. Each source locator gives the pinned revision and original CSV line. Separate indicators can share the entire return window. Keep them in their own series and out of the policy pool.

- The [registered targets](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/definitions.md) supply 2,678 CPI observations across 17 series including US core, UK services, Japanese national and Tokyo core, euro-area flash HICP and both Australian frequencies. The other 1,135 cover seven employment, unemployment, regular pay and payroll series. C03 has no GDP target. Omit its 517 earlier observations used for historical context.
- Survey surprise is actual less consensus, in thousands of jobs for US payrolls and Australian and Canadian employment, percentage points elsewhere. An upside unemployment surprise means more joblessness. Of the 3,813, C03 verifies pre-release captures for 492, draws 3,160 from retrospective records and lacks 161 surveys including 142 UK services CPI prints. Keep missing surveys blank. The calendar's reported actual may be a first-print proxy. See `quote_timing`, `release_actual_basis` and `clock_note`. No realized survey surprise enters a pre-event feature.

## Native reaction check

Use the last observation strictly before release to the first strictly after (D0), or one or five observed sessions later, each as **100 × ln(end/start)**. Skip an exact timestamp tie. Drop a window if either bracketing observation or an intervening gap exceeds seven days. Preserve each UTC endpoint in the `c03_` fields. Home appreciation is positive.

- [Public inputs](releases_inputs.csv) cover H.10 at noon New York through 11 Dec 2026, ECB EUR crosses for IDR and PHP at about 14:15 Frankfurt through 14 Dec, and US DXY at the date-only proxy of 21:00 UTC through 14 Dec. These are observation clocks. Distribution may lag. The DXY response bytes differed from C03. All 72 domestic [reference cells](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/reaction_table.csv) matched for observation counts, absolute mean and median, and signed mean by positive and negative surprise to within 0.000000001 log percentage point.
- D0 and +1 each cover 3,811 releases. H.10 lacks the first post-print fix for 14 Dec Canadian and Indian CPI. The +5 count is 3,808 because 9 Dec China CPI and both 10 Dec US CPI series have incomplete tails. `c03_status` flags the first missing endpoint. The [C12 calculation](../definitions.md) separately measures simple returns at the New York close for the seven bank markets, with a daily DXY proxy for US releases. The six markets below use simple returns at their native C03 fixes.

## Additional markets

For these CPI releases the two-year change in bp ends on the last domestic observation dated through the prior 17:00 New York weekday. Allow five calendar days of lag. Look back five or 21 observed quotes, at most 12 or 40 calendar days respectively. Benchmark holidays leave 16 rows with a more recent yield date than FX fix date. Both precede the announcement.

| Market | Eligible CPI | 5 / 21 quotes earlier, usable n | Public two-year yield coverage and limits |
|---|---:|---:|---|
| CN | 180 | 166 / 180 | ChinaBond government YTM including make-up sessions, 4 Jan 2010 to 14 Dec 2026 |
| ID | 180 | 36 / 35 | PHEI fitted IBPA curve, 23 Oct 2023 to 11 Dec 2026 |
| IN | 177 | 176 / 176 | Indian benchmark archive from 1 Jan 2010. Append weekdays after 30 Jan through 6 Nov 2026 from `in2extra`. All 1,963 common raw observations match `in2tail` exactly. The vendor's closing hour is unknown. |
| KR | 179 | 67 / 68 | Use KTB 2y from the ECOS archive, 10 Mar 2021 to 8 Dec 2026. C03's longer history uses a three-year tenor. |
| PH | 180 | 48 / 49 | PDEx BVAL from 15 Aug 2022 to 14 Dec 2026, missing July 2025 |
| TH | 180 | 0 / 0 | No verified daily two-year history |

With the pinned C03 commit fetched, run `python code/releases.py` from `research/c12`. Add `--offline` for an existing cache. The command reuses only the original public market input parsers, checks normalized FX and yield histories, and rebuilds the 72-cell reconciliation. Raw responses stay in the ignored work directory.

## Sources wanted

A dated daily Thai government two-year series, earlier PHEI, PDEx and Korean coverage, and more recent Indian observations. ThaiBMA, BoT and AsianBondsOnline are outside the permitted domains. The public snapshots located for Thailand lacked full dates or a usable daily two-year history. No nearby tenor was substituted. GDP would require a new release register and reaction history.
