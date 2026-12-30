# Taiwan orders and Malaysia CPI · November 2026

[Scan](../stands_out.md) · [Source receipts](t10_sources.csv) · [Taiwan observations](t10_taiwan.csv) · [Malaysia observations](t10_malaysia.csv) · [SOX daily source](market_sources.csv)

**Calendar forecasts had lower average absolute error for Taiwan in each matched comparison.** The Malaysia fit cut average absolute error by just 0.003 pp across 53 monthly observations. There is no verified November poll for either economy. All errors below are descriptive. Each model has the advantage of coefficients fitted on its own history.

## Release clocks and current assumptions

- **Taiwan, Tue 22 Dec at 16:00 SGT.** The 17 Dec Taiwan statistics calendar entry for MOEA table 207 in `ising2026-12-17.js` and Capital Futures event 1179770 both specify Tuesday. The task listed Monday. The latter file was updated **18 Dec 19:53 UTC** and committed at 21:07 UTC, before the 22:00 UTC cutoff. The event's numeric forecast and actual fields are blank. The previous value is October's 78.3%. The mirror flags even this future event as `actual_released`, as it did in all 12 earlier Capital pre-release snapshots. We checked the date and numeric fields directly.
- **Malaysia already released, Fri 18 Dec.** On 17 Dec, DOSM's metadata still showed October as latest and 18 Dec as the next update. The new file shows a 12:20 MYT update and capture at 12:41 MYT. The DOSM calendar mirror and a Malay Mail headline archived by 12:57 MYT agree on the day. The update clock is only an upper bound on publication. The pre-release reconstruction uses source files committed by **17 Dec 22:00 UTC**. It was calculated after the release.

## Monthly forecast errors in percentage points

One annual growth rate per reference month. Each comparison scores the identical set of reports where the calendar has a number. Bias is estimate less actual. MAE uses the unrounded fitted estimate against the published one-decimal rate. The rows overlap.

| Calendar proxy | Matched reference months | n | Calendar MAE | Fit MAE | Calendar bias | Fit bias | Below actual, calendar / fit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Taiwan · Archive | Jan 2017–Oct 2026 | 102 | 4.942 | 6.393 | −1.134 | −0.468 | 57 / 58 |
| Taiwan · Prior weekday | Mar 2026–Oct 2026 | 6 | 9.967 | 12.689 | −9.967 | −6.464 | 6 / 4 |
| Taiwan · Release day | May 2026–Oct 2026 | 5 | 6.660 | 11.279 | −6.060 | −3.809 | 4 / 3 |
| Malaysia · Archive | Feb 2022–Jun 2026 | 53 | 0.106 | 0.103 | +0.045 | −0.008 | 10 / 26 |
| Malaysia · Prior weekday | Dec 2025–Jun 2026 | 6 | 0.100 | 0.066 | +0.033 | 0.000 | 1 / 3 |

- The fitted estimate was closer to the print in 42/102 Taiwan months and 24/53 Malaysia months on the archive rows. Rounding the model to the same one decimal as the forecasts changes fitted MAE to 6.396 pp and 0.098 pp respectively. The MAE ranking is unchanged.
- **Archive** takes the Forecast field from the XAUUSD-Calendar-Agent calendar (16 Jul 2026 snapshot) through April 2026 orders and June 2026 CPI. The June CPI forecast was already visible on 16 Jul before the 17 Jul release. The Capital Futures file dated 18 Dec supplies May–October orders from its 13 Dec history check. These archived fields are proxies for expectations. The contributing institutions, poll size and original survey timestamps are unavailable. The archive misses 16 of 118 Taiwan and 4 of 57 Malaysia quotes. No missing expectation is imputed.
- **Prior weekday** checks 2026 releases against dated snapshots. Use only the latest file committed by 17:00 New York on the weekday before release, with an empty actual. See exact capture times below. Calendar updates can change the number. The short Taiwan set undershot actual in 6/6. Its mean absolute error was 9.97 pp, so that direction alone offers little precision.
- **Release day** uses the last available Capital Futures file saved by 15:59 SGT before the 16:00 Taiwan release, June–November 2026. Only 5 of six had a number. These quotes undershot 4/5, with the May reading changing sides as the forecast moved from 46.1% to 48.7% against a 47.2% print. This is a short, overlapping sample.
- Input vintages matter for the comparison. Input archives can include later revisions and the fitted errors use the whole historical estimation period. These are retrospective fits. The November outputs are kept separate from every historical error comparison.

## Taiwan · What would justify an upside view

The ministry's 20 Nov range of **US$115.0–118.7bn**, or **57.6–62.7% y/y**, came with the October report. The **64.9% y/y model** is 2.2 pp above that ceiling. Removing the lagged order figure takes the estimate to **49.8%**, below the range. A firm directional call would rely heavily on persistence after October's unusually high print. Ministry guidance and private expectations are separate.

| Ref month | CNA report | MOEA range | Release | Actual | Actual minus ceiling, pp |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-09 | 2026-09-22 | 50.7–55.1 | 20 Oct | +62.4 | +7.3 |
| 2026-10 | 2026-10-20 | 62.0–67.0 | 20 Nov | +78.3 | +11.3 |
| 2026-11 | 2026-11-20 | 57.6–62.7 | 22 Dec | — | — |

CNA reports dated 22 Sep, 20 Oct and 20 Nov, in the receipts as `cna*.html`. Rates are % y/y, all releases at 16:00 SGT. The range midpoint missed by 11.65 pp on average in September and October, the only two prior ranges verified here (n=2). Two consecutive overshoots do not establish a persistent bias.

**Model.** Monthly OLS with a constant, Jan 2017–Oct 2026 (118 reference months). Predict the same month's USD order growth versus a year earlier using the preceding published orders figure, same-month Taiwan exports, Korean days 1–20 USD exports, and month-end SOX. The last three inputs are all y/y changes. Rates use percentage units.

- Orders = -2.8582 + 0.4421 × prior orders + 0.4725 × exports + 0.1010 × Korea + 0.0504 × SOX.
- October orders were 78.3% (20 Nov release). Taiwan November exports grew 44.8% (9 Dec). Korea's 1–20 Nov subtotal grew 101.5% (23 Nov 08:00 SGT, Wallstreetcn ID qqdnpo). SOX rose 34.4% from the 28 Nov 2025 US close to the 30 Nov 2026 US close. Use the last observed US cash close of each reference month versus the last close twelve months earlier. No December return enters.
- The three-input fit without lagged orders has 7.14 pp in-sample MAE on the same 102 calendar matches, Jan 2017–Oct 2026. The main fit uses the preceding reference month’s published order growth. Calendar export and order figures are used throughout. Separate MOEA and MOF series in the monthly file show subsequent revisions. The Korean archive uses Dec 18 vintage totals. November's revised level differs from the first estimate, though the y/y figures agree at one decimal.

### Taiwan quotes captured before release

All releases below occurred in 2026. Times are the calendar slot in Singapore and the repository commit time in UTC. Dashes mean unavailable. Prior and archive refer to the same target, % y/y. The April 2026 release has the only numerical prior XAU quote in this set. The most recent observed pre-release quote, 64.6% on 20 Nov, covered October orders. The later 64.3% archive entry is a different vintage.

| Ref month | Release SGT | Snapshot UTC | Prior | Same day UTC · quote | Archive | Fit | Actual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025-12 | 20 Jan 16:00 | XAU · 19 Jan 15:42 | — | — | — | +37.91 | +43.8 |
| 2026-01 | 04 Mar 16:00 | XAU · 03 Mar 15:50 | — | — | +50.9 | +54.04 | +60.1 |
| 2026-02 | 20 Mar 16:00 | XAU · 19 Mar 15:50 | — | — | — | +39.40 | +23.8 |
| 2026-03 | 21 Apr 16:00 | XAU · 20 Apr 15:58 | +41.0 | — | +41.0 | +46.16 | +65.9 |
| 2026-04 | 20 May 16:00 | XAU · 19 May 16:37 | — | — | — | +57.14 | +48.1 |
| 2026-05 | 23 Jun 16:00 | Capital · 22 Jun 20:57 | +46.1 | 07:42 · +48.7 | +48.7 | +57.88 | +47.2 |
| 2026-06 | 21 Jul 16:00 | Capital · 20 Jul 20:57 | +49.5 | 07:50 · +49.5 | +49.5 | +50.99 | +59.4 |
| 2026-07 | 20 Aug 16:00 | Capital · 19 Aug 20:58 | — | 07:54 · — | +54.6 | +49.44 | +61.9 |
| 2026-08 | 22 Sep 16:00 | Capital · 21 Sep 20:10 | +63.6 | 07:22 · +63.9 | +63.9 | +54.75 | +71.4 |
| 2026-09 | 20 Oct 16:00 | Capital · 19 Oct 20:56 | +61.7 | 07:57 · +61.7 | +58.7 | +70.39 | +62.4 |
| 2026-10 | 20 Nov 16:00 | Capital · 19 Nov 18:16 | +62.9 | 07:06 · +64.6 | +64.3 | +65.64 | +78.3 |

## Malaysia · What the headline match hides

The reconstruction gives **1.91% y/y** and **−0.01% m/m**. DOSM reported **1.9% y/y** and **−0.1% m/m**. Transport fell 1.2% m/m while national food and beverages rose 0.1%. The Selangor grocery basket moved in the opposite direction to national food.

**Model.** Regress monthly growth in the national CPI level on monthly changes in Selangor groceries and RON97 with a constant. Fit Feb 2022–Oct 2026 (57 reference months) using only files dated 17 Dec. Compound to annual growth using October 2026's 137.7 index and November 2025's 135.1. Flat monthly CPI would produce 1.92% y/y.

- CPI m/m (%) = 0.15764 + 0.01215 × grocery change (%) + 0.01068 × RON97 change (%).
- Oct→Nov, full calendar months. The sum of 15 Selangor state item medians moved from RM147.29 to RM145.38 (−1.30%). KPDN PriceCatcher via Jejak Harga uses one monthly median per shop, then a median across shops. The basket uses one unit of each selected item and excludes other states.
- Carry each MOF pump quote from its effective day until the next change. RON97's daily-weighted mean moved from RM5.002 to RM4.288 per litre (−14.26%). Subsidised BUDI95 stayed at RM1.99, limiting the interpretation of RON97 as household fuel exposure.

### Malaysia quotes captured before release

The XAU history stops in mid-July. The July–October 2026 reference months have published CPI data but no archive quotes and drop out of the matched error calculation. The snapshot available ahead of 17 April is dated 30 March and lacks the event. The last dated 2.0% forecast from 16 Jul was for June CPI. No later CPI consensus was recoverable. Release times and growth rates follow the same conventions as Taiwan above.

| Ref month | Release SGT | Snapshot UTC | Prior | Archive | Fit | Actual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025-12 | 20 Jan 12:00 | XAU · 19 Jan 15:42 | +1.4 | +1.4 | +1.50 | +1.6 |
| 2026-01 | 19 Feb 12:00 | XAU · 18 Feb 15:49 | +1.6 | +1.6 | +1.59 | +1.6 |
| 2026-02 | 19 Mar 12:00 | XAU · 18 Mar 15:55 | +1.6 | +1.6 | +1.31 | +1.4 |
| 2026-03 | 17 Apr 12:00 | XAU · 30 Mar 15:57 | — | +1.7 | +1.81 | +1.7 |
| 2026-04 | 19 May 12:00 | XAU · 18 May 16:38 | +1.9 | +1.9 | +1.93 | +1.9 |
| 2026-05 | 19 Jun 12:00 | XAU · 18 Jun 16:44 | +2.1 | +2.1 | +2.01 | +2.0 |
| 2026-06 | 17 Jul 12:00 | XAU · 16 Jul 16:02 | +2.0 | +2.0 | +2.05 | +1.9 |

Malaysian source data from DOSM, MOF and KPDN via the pinned public archives, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Monthly aggregation, transformations, regressions and chart are this scan's calculations. The receipt as-of is the repository commit time except for the shared SOX observation cutoff. Files are downloaded after the cutoff from these immutable commits.
