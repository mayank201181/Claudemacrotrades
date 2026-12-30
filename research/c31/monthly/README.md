# Monthly flow sources

These five series provide a slower comparison to the dashboard. The tab rebuild has no dependency on them.
The [capture register](receipts.csv) gives the request, UTC capture time and SHA-256 for each input.
For the public state, the timestamp is the recorded build time. Cross-checks use local units before any FX conversion.

## When the flow was observable

The study assigns a fixed buffer after calendar month-end. The buffer is an assumption. Publisher archives can
revise earlier months and do not preserve every first print. These comparisons describe revised histories.
They cannot establish what a portfolio manager would have seen on each release day.

| ID | Positive flow | Input | Buffer, calendar days | Last month admitted at 26 Dec 2026 UTC |
|---|---|---|---:|---|
| kr_bok_hh | Korean households and nonfinancial firms buying foreign equities | USD mn | 60 | Sep 2026 |
| tw_foreign_monthly | Foreign purchases on TWSE, including mainland investors | TWD mn | 7 | Nov 2026 |
| in_fpi_equity_monthly | FPI purchases of Indian equity | INR mn | 7 | Nov 2026 |
| in_fpi_debt_monthly | Direct FPI purchases of Indian debt | INR mn | 7 | Nov 2026 |
| in_rbi_fpi | Inward portfolio investment by FPIs, across instruments | USD mn | 120 | Jul 2026 |

- **Korea.** [Bank of Korea ECOS](https://ecos.bok.or.kr/), 301Y013, item BOPF21142000. The
  [state reader](../../../asiaflows/sources.py) retains the USD mn `hh` field. The state contains
  Jan 2007 through Oct 2026. Foreign equities cover more than the US and the reporting sector extends beyond retail.
  The [published calendar extract](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/nonus_calendar_tradingview_20261226.csv)
  places the seven April–October 2026 current-account reports at 35–38 days after month-end in Seoul.
  This is a check on the broad BoP timetable. It does not timestamp the sector detail.
- **Taiwan.** [TWSE BFI82U monthly report](https://www.twse.com.tw/rwd/en/fund/BFI82U?type=month&monthDate=20261101&response=json).
  The API rejects requests before Apr 2004 and shows its first date as Apr 7.
  Start in May 2004 to avoid a partial month.
  Use the publisher's single foreign category through Dec 2017. From Jan 2018 add foreign dealers once to the
  row labelled “Foreign Dealers excluded”. The displayed grand total excludes those dealers.
  Require the requested month in the title and parameters and purchases less sales equal to each net.
  The daily carry sums exactly to each of the 35 completed monthly reports from Jan 2024 through Nov 2026.
- **India, NSDL.** The [monthly table](https://www.fpi.nsdl.co.in/web/Reports/Yearwise.aspx?RptType=6)
  groups custodian reports by their printed dates from Jan 2002. NSDL says these cover transactions up to the prior trading
  day. The same report can include multiple sessions. This accounts for month-end differences versus
  the dashboard's prior-session labels. The week-long buffer follows the month of the reports themselves.
- **India, RBI.** The Reserve Bank's *Foreign Investment Inflows – Monthly*, field `fpis`, includes inward FPI
  and excludes residents' purchases abroad. This differs from `netPortfolioInvestment`.
  The parser verifies the identity with offshore funds, GDR/ADR flows and Indian portfolio investment abroad.
  The [DBIE mirror](https://github.com/kksimsr/macro-data-cache/blob/55a1c54d6a1b122a699d80a1a1900ec74a9d7534/sources/india_external.py)
  relays a scraped RBI bulletin. Coverage is Mar 2011 through Aug 2026. The [23 August](https://github.com/kksimsr/macro-data-cache/commit/dde89b4da5fae6dbcb1f93a8d04f7b7b9ba95988)
  snapshot only reached Jan 2026. [29 September](https://github.com/kksimsr/macro-data-cache/commit/54dbf63184433f683b4a9f81acfebd4819e40ac8)
  reached July and [3 November](https://github.com/kksimsr/macro-data-cache/commit/1b5b095c54533defa6bfb1daaf3310294da80d7d)
  reached August. These archive dates give upper bounds on publication for the months observed.
  January 2026 changed from −2,406.57 to −2,338.60 USD mn. The loader uses the latest release and flags that month.
  Earlier revisions remain possible.

## Indian source reconciliation

- Jan 2002–Dec 2011 uses a [monthly NSDL transcription](https://github.com/kksimsr/macro-data-cache/blob/55a1c54d6a1b122a699d80a1a1900ec74a9d7534/data/india/fpi_nsdl_history.csv)
  with equity and total flows. Debt equals total less equity under the old two-category presentation.
  A [second NSDL archive](https://github.com/MrChartist/fii-dii-data/blob/7b6e91cab5b22e408c81a6d2694d5e19b0bf4eb4/data/fpi_yearly_monthly.json)
  shows equity and debt separately from 2005 and agrees exactly for each of the 84 overlapping early months.
  It also agrees with the original HTML for 2012–16. We could not verify the 2002–04 debt split in a second archive.
  Check monthly equity against
  the [separately transcribed daily reports](https://github.com/priyanshrm/navigating_the_dilemma/blob/cca6da8618d75c1dda84a7c60101746ddecca47c/fpi_data_2000_2025_FINAL.csv).
  The tolerance allows half a crore for each rounded report and the monthly total. That file's month-end debt and hybrid
  fields show apparent cumulative amounts and are excluded entirely.
- Jan 2012–Dec 2025 uses the [archived NSDL HTML](https://github.com/IIMKashipur/Rupee-Intelligence/tree/f771b4f2df27a7340911e63a8ef47813d2ab8283/data/raw).
  Jan–Nov 2026 comes from the [24 December capture](https://github.com/kksimsr/macro-data-cache/blob/55a1c54d6a1b122a699d80a1a1900ec74a9d7534/raw/nsdl/yearwise_2026.html.gz).
  Drop the starred December partial after validating each annual column. General debt includes the original
  undivided Debt category. Add VRR from 2020 and FAR when the new route split appears. Exclude Hybrid,
  mutual funds including their Debt schemes and AIFs. One INR crore equals ten INR million.
- **Source discrepancy.** [April 2014](https://github.com/IIMKashipur/Rupee-Intelligence/blob/f771b4f2df27a7340911e63a8ef47813d2ab8283/data/raw/nsdl_2014.html)
  shows equity +9,600 and debt −9,185 crore against an aggregate +418 crore. The legs sum to +415.
  Each component independently rolls up to its annual total. Keep the two printed components and never infer
  either from the inconsistent aggregate.
- The monthly transcription's equity and aggregate totals equal the archived HTML on their full overlap.
  Check direct debt and equity against the [monthly route subtotals](https://github.com/vrushank15/FII_Dashboard/blob/5d1adf8604680352d82f16519583008a1dcbae75/data/nsdl_month_totals.csv)
  for Apr 2021–Nov 2026. The [daily carry reconciliation](reconciliation.csv) independently compares every complete report month
  since Jan 2024, admitting only verified `nsdl_v2` debt. A route can contribute 0.5 crore of monthly rounding
  and 0.005 crore per printed daily subtotal. All 70 comparisons are within that allowance.

## Rebuild

From the repository root, with the Asia flows dependencies and the pinned state in the parent of the scratch directory,
run the following commands. `--work` and `--state` override either path. Network access on a cold run is limited to
the listed public sources. TWSE calls are spaced by more than four seconds. Add `--offline` to require local captures.

```sh
python -m research.c31.monthly.fetch --verify
python -m pytest -q research/c31/monthly
```

The default external directory is `/workspace/scratch/c31/monthly`. The command writes `series.csv`,
`receipts.csv` and `reconciliation.csv` there. Verification checks URLs and raw content against the study receipts.
Running without `--verify` produces a new register if TWSE later revises a response. Preserve the original captures
for exact replication. The source contains neither market prices nor trades from the dashboard.

The [daily history notes](EXTENSIONS.md) describe the separate research-only extensions for Korea, Taiwan and India.
