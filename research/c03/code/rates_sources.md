# Sovereign yields and effective policy rates

The [source register](rates_pins.csv) gives the public URL, SHA-256, retrieval time and identifier of each input. [Series receipts](rates_series.csv) give counts, first and last marks, tenors and hashes after normalization. The research cutoff is 14 December 2026 at 23:51:24 UTC. Retrieval continued after the cutoff. The panel starts in January 2010 for lookbacks. Its 120,473 yield marks cover 33 of 34 slots. The Thai front slot remains empty. All 17 markets have effective policy histories, with 83,047 observations.

## Sovereign marks

Each date represents an observed yield in percent. The UTC conversion uses the named domestic time zone and its historical daylight saving rules. Clocks below are local observation times. An asterisk denotes an assumed end-of-session or fixing time. A release near such a mark can fall on the wrong side of the cutoff. Publication can follow considerably later. These are daily research marks and may include fitted values, benchmark rolls, rounding or delayed publication. They provide no executable intraday price. No yield series is forward-filled.

| Market | Front | Clock | Input and material limits |
|---|---|---|---|
| US | 2Y | 15:30 New York | Treasury par curve. [Treasury methodology](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology) specifies indicative prices near this hour. Early closes can differ. |
| Euro area | 2Y | 12:00 Frankfurt | ECB Data Portal YC, AAA sovereign spot curve, continuously compounded. Use the [desk's documented noon convention](../../../astra_results/a55/prior_research.csv). |
| UK | 2Y | 16:15 London* | Public archives of the BoE nominal gilt spot curve. The daily histories agree within rounding on over 2,600 common marks and the later extensions on over 1,200. |
| Japan | 2Y | 15:00 Tokyo | [MoF constant maturities](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm), JSDA reference prices. Very long runs of unchanged short yields during low-rate periods. |
| Australia | 2Y | 16:30 Sydney* | RBA F2 interpolated government closing assessments. Join the historical XLS and current CSV by series ID. The 2Y series skips 20 May to 30 August 2013. The RBA publishes the daily series weekly. |
| New Zealand | 2Y | 16:30 Wellington* | RBNZ B2 daily close via G8 archive. Front gaps in 2013–14, 2018, 2019–20 and 2021. |
| Canada | 2Y | 16:00 Toronto* | Bank of Canada Valet benchmark yields via CanadaObservatory. Cross-checks match on 4,230 2Y dates and 4,206 10Y dates across the independent archives. |
| Switzerland | 2Y | 17:00 Zurich* | SNB Confederation zero-coupon spots via G8 archive. The monthly release of daily marks runs through November, followed by SNB1A daily. All 14 overlapping values agree at each tenor. |
| Norway | 3Y | 16:00 Oslo* | Norges Bank synthetic then generic government curve. The shortest GBON tenor available throughout is 3Y. Ends 9 June 2026. See the link calculation below. |
| Sweden | 2Y | 16:15 Stockholm* | Riksbank SWEA government benchmark series SEGVB2YC and SEGVB10YC. An independent SWEA archive confirms all 1,942 overlapping dates per series. |
| Korea | 3Y | 15:30 Seoul* | BoK ECOS 817Y002 daily KTB quotes, 15:00 before 1 August 2016. Use A15's continuous liquid 3Y series. The 2Y starts only on 10 March 2021. |
| China | 2Y | 17:30 Shanghai* | ChinaBond sovereign yield-to-maturity curve. Includes weekend make-up sessions. Exclude two exact whole-curve year-end carries on 31 December 2017 and 2018. An independent archive confirms 10Y within 1 bp on over 3,600 common dates. |
| India | 2Y | 17:00 Mumbai* | Daily government curve in a public research workbook with weekday-only benchmark extensions. All 2,243 shared 2Y and 3,723 shared 10Y observations match exactly. Front ends 30 January 2026, long end 20 July. Upstream fixing time unverified. |
| Indonesia | 2Y | 16:00 Jakarta* | 2Y PHEI fitted IBPA government yield from 23 October 2023. Multiply decimals by 100. The 750 workbooks include one duplicate date with the same value. The 10Y is the Ministry of Finance SUN benchmark via AsiaDecoded. The early 2014 sequence is unusually volatile and retained as reported. |
| Philippines | 2Y | 16:00 Manila* | PDEx PHP BVAL benchmark curve via a public archive from 15 August 2022. Missing July 2025. |
| Thailand | Missing | 16:00 Bangkok* | Only the 10Y Investing.com history from 4 January 2016 to 14 October 2026. Keep dates on the XBKK calendar. Sparse in 2022–23. A handful of undated or partial front quotes cannot establish a daily closing series. |
| Taiwan | 2Y | 15:00 Taipei* | TPEx fitted cubic B-spline zero-coupon government yields from November 2021. An independent check verifies the archive's traded benchmark fields on 242 days in 2024. Those benchmarks frequently repeat, so the model uses the fitted nodes. |

The registered `_2Y` slot carries the true tenor in `tenor`. Norway's two published curves overlap on 621 days. To avoid a change in definition entering a daily return, take synthetic yields through 30 June 2021. For later dates set `linked_value` equal to GBON plus the synthetic-minus-GBON difference observed on 30 June. That adjustment is +4.0 bp at 3Y and −0.8 bp at 10Y. This preserves each subsequent GBON change. The unadjusted daily observation remains in `value`. The other archive extensions append only observations after the earlier series ends.

## Effective policy path

Use the daily columns of BIS WS_CBPOL at the date-only 21:00 UTC convention. The [registered rule](../definitions.md) excludes the release date itself and limits how stale a comparison can be. No market yield enters a policy surprise.

- The US path uses the fed funds midpoint. The surprise uses the surveyed upper bound. The euro area path uses the ECB deposit facility throughout to avoid a change in operating instrument. Its decision surprise uses the main refinancing rate.
- The RBA's effective cash target table lists changes and holds. Expand those steps through the verified retrieval date. The Taiwan CBC rediscount change history runs through 10 November 2026. A dated [Taiwan report](https://github.com/daiman411/taigunotes-site/blob/64e8be8c6aea73292bad9c123a4b3e900f65f3df/drafts/daily/2026-12-14/report.json) confirms ten unchanged decisions through 13 December. No projection follows that date.
- `cycle_value` preserves the previous linked level on the Philippine corridor change of 3 June 2016, Indonesia's switch to the 7-day reverse repo on 19 August 2016 and China's switch to the 1Y LPR on 20 August 2019. Subsequent nominal changes flow through unchanged. The original raw levels remain in `value`.
- Japan has no numeric BIS target from 4 April 2013 through 20 September 2016. The Thai series omits an isolated 6 May 2020 downtick reversed the following day. The 20 May cut remains in the history.
- Documented supplements after the BIS observation cutoff cover the BoC change effective 10 December 2026 (C01 official change ledger), the RBNZ change effective 10 December (9 December calendar decision corroborated by the archived RBNZ release title) and the RBI path through 14 December (dated EconVitals snapshots, the 4 December decision citing RBI release 64116 and FinancialJuice IDs 9879388 and 9879389). The change and level agree across sources despite an inconsistent verb in one wire item. Newer BIS observations supersede these supplements in the daily refresh.

## Rebuild and checks

Run `python code/rates.py --cache /path/to/cache --out /path/to/cache/rates.csv`. Add `--offline` to reuse an existing cache. Inputs stay under `rates/responses/` in that cache. `rates/sources.csv` records the current retrieval receipts. The generated `rates_meta.csv` includes local clocks and series details. `rates_checks.csv` checks cutoffs, uniqueness, source references, clocks, policy discontinuities, the Norwegian adjustment and normalized hashes. A digest is SHA-256 over ordered LF-terminated rows of `obs_utc,value,cycle_value,linked_value` without a header. A changed historical series fails comparison to the registered input receipts. An independent public download and an offline replay produced identical rates, metadata and checks.

The short `refresh_policy(as_of, days=220, timeout=40)` path skips yield downloads. It reads current BIS, ECB and RBA series plus the pinned Taiwan change list. It includes dated supplements only if needed. Beyond the last supported date, staleness rules apply. The historical model stays fixed.

## Sources wanted

- An official daily Thai short government series and a complete Thai 10Y history, especially 2022–23. ThaiBMA, BoT and AsianBondsOnline were outside the allowed domains. A public Git LFS source for Thai terms returned 403 in the markets search.
- Direct daily archives for RBNZ, BoC, SNB, Norges Bank, Riksbank, BoK, ChinaBond, RBI or FBIL, PHEI, PDEx and TPEx were outside the allowed domains. Earlier ID, PH and TW and later NO and IN observations would improve coverage. Verified intraday fixing and early-close histories would reduce timing uncertainty.
- The BoE IADB and bulk gilt download returned 403. FRED graph requests for Treasury maturities returned 503. Candidate Stooq downloads and the alternative ECB market-rate query did not return usable series. The independent public archives in the register were obtained as published. No blocked endpoint was bypassed.
