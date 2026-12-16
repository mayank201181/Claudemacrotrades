# Dashboard at 390 × 844

All 22 tabs showed a date or selected day on first open and a visible error when tab data was unavailable. The integrated review had no document overflow, uncaught script errors or invalid-date text in 210 cases.

| Check | Pinned main | Integrated review |
| --- | --- | --- |
| Page wider than phone | Seasonality by 21 px in 7 cases across 3 views | 0 cases |
| Visible warning after a failed, missing or expired health refresh | 9/36 | 36/36, all clear on recovery |
| Visible warnings with feeds late / health read missing | 9/12 and 0/12 | 12/12 and 12/12 |
| History alone behind | Selected button overran scroller by 11 px, warning hidden | Warning visible, including delayed response and stylesheet tests |
| Hybrid dates beside pair, without swiping | 0/50 Rankings, 0/20 Attention, 0/15 Directional | 85/85 |
| CFTC dates within each group | Shared header | 37/37 rows in each of five groups |
| Positioning cold error and malformed refresh | Invalid dates twice, good data replaced | Error visible, good sample retained |
| Countries units clipped | 246 | 0 |

The pinned receipt warned on Drivers. Review also shows the failed Technicals job and marks Analogs and Seasonality unverified because the receipt predates their checks.

## Comparison checks

- [Countries](country_gaps.csv) expanded 2,766 rows across 24 economies. All 2,756 supplied dates fit. Eight PH and two FR rows have neither a reading nor a date. Of 2,554 numeric readings, 405 lacked both the default 3m change and 10y rank. Unit text suggests 133 transformed series and 18 have other windows. Inspect the remaining 254, including three policy and nine 2y yield rows. These are candidates. The pinned input predates the new previous-observation field.
- [Vol](vol_check.csv) had 15 unranked Range values in 312 populated snapshot cells. All had zero eligible history and review labels each one. Cross had 82/82 ranks.
- [Source fields](release_checks.csv) pair all 57 Alt readings and 28 mid/long flow sums. Review adds 14 latest ranks, four weekly ranks and ten prior five-session sums. The Philippines detail and old summary now flag the absent YTD base. CFTC has comparisons for all 74 net and open-interest fields per group.
- History's daily table retains raw observations. Its [summary](../../../site/history.js#L1001-L1003) shows the range change and ranks the final close against all historical closes.

## Reproduce

Use Python 3.12, Node 24, Playwright 1.62.1 and Chromium 156.0.8078.79. Set `C06_CACHE` outside the checkout. Run from the audit tree with a second local checkout combining the proposed site changes.

```sh
python research/c06/ui/inputs.py
python research/c06/ui/report.py . /path/to/integrated-review-tree
```

[Coverage](coverage.csv) compares `6ca027b` and the review tree on [70 pinned public files](inputs.csv) at the health check time, 16 Dec 2026 23:46 SGT. Only the first command can download files. Chromium runs offline with real site scripts, CSS and fallback fonts. Client, session, History and gated data are synthetic. Live books, prices and feed content remain untested.

Each tree has 102 baseline views, 22 seven-day delays, 22 missing reads, 36 delayed refreshes, four isolated navigation tests and 24 economy screens. Baseline includes History and Analogs after sign-in, YTD inside Trades, flows inside Drivers, 23 Technicals studies and the multi-asset matching worker.

`overflow_px` measures the page. `scroll_boxes` counts local scrolling. `dated_in_width` checks text ranges inside the phone and scroller edges, allowing vertical scroll. Dates may refer to events. Text matches are diagnostics. Only `tab_alert` checks the warning glyph. `checked_fields` counts explicit pairs on Countries, CFTC, Asia flows and Vol. Zero means that test did not apply.
