# IMF print editions and the blocked SDMX rows

**214 distinct dashboard rows match the printed October tables within half of the final displayed digit.** These include 148 named forecasts and 66 fiscal observations. The [comparison](checks.csv) covers all 236 visible rows in these families mapped to the inaccessible IMF API. The attempted endpoint retains its `source_blocked` classification.

| Publication | Successful comparisons | Control |
| --- | ---: | --- |
| [World Economic Outlook statistical appendix](https://www.imf.org/-/media/files/publications/weo/2026/october/english/tablea.pdf) | 108 | A2 and A4 annual real growth, A6 and A7 annual average inflation, A8 net lending and gross debt. Exclude Q4/Q4, December prices, structural balances and net debt. |
| [Fiscal Monitor statistical appendix](https://www.imf.org/-/media/files/publications/fiscal-monitor/2026/october/english/msa.pdf) | 134 | A1/A9 overall balance, A5/A13 revenue, A6/A14 expenditure and A7/A15 gross debt. The appendix identifies the October WEO database as its primary input. |
| [Asia and Pacific regional outlook](https://www.imf.org/-/media/files/publications/reo/apd/2026/october/english/projectiontable-eng.pdf) | 22 | Read the two projected growth years before the changes versus April. |

The 264 comparisons include repeated checks of the same dashboard observation. They do not represent independent forecasts. The WEO edition date agrees on all visible forecasts. The fiscal observations are checked at the dashboard’s stated last actual. These rounded tables cannot establish the machine-readable boundary between actual data and estimates.

- Six Taiwan fiscal rows have no corresponding printed table in this set. The two withheld Taiwan budget forecasts never enter the count.
- Sixteen Singapore and New Zealand fiscal rows were excluded from the matches. The Fiscal Monitor specifies a fiscal-year basis. The dashboard uses calendar presentations. Fifteen comparisons round alike and one New Zealand expenditure figure differs by 0.1 pp. Without the exact conversion this is insufficient evidence of a value error.
- Match the reference year of fiscal observations ending in March or September by their starting year. For the forecasts the label is the WEO reporting year. A single issue date can support more than one target. The [year-end replay](../weo_red/README.md) checks the difference.

## Structural appendix

**G4-34.** The [October issue page](https://www.imf.org/en/publications/fm/issues/2026/10/05/fiscal-monitor-october-2026) links the [statistical appendix](https://www.imf.org/-/media/files/publications/fiscal-monitor/2026/october/english/msa.pdf). The [briefing](https://www.imf.org/en/news/articles/2026/10/14/tr-10142026-press-briefing-transcript-fiscal-monitor-annual-meetings-2026) describes the analytical chapter and the next regular report. It does not establish that the appendix is missing. Both structural tables are present on printed pages 38 and 39.

[All 62 displayed cells](structural.csv) remained on 15 April after HTTP 403 in each of the three public builds. Even a successful catalogue request selected April. The 62 comparisons below are against a later edition, separate from the 214 same-edition checks. All ten inactive cells remain absent.

| Column | Non-India changes | India changes |
| --- | ---: | ---: |
| Gross financing need, % GDP | 17 / 18 | 1 / 1 |
| Average term to maturity, years | 14 / 21 | 1 / 1 |
| Nonresident share of government debt, % | 18 / 20 | 1 / 1 |

Financing needs changed by −9.1 pp for Japan, −6.7 pp for Singapore and −5.6 pp for Spain. A23 note 7 and A24 note 6 specify end-2024 or latest available for holdings despite the 2025 heading. The 2026 financing and maturity columns have different units. The table edition is distinct from all three measurement periods. The catalogue provides the WEO month. The Fiscal Monitor release day is unverified, so the existing month-end convention applies. The code keeps April's verified date and retains that print and its URL on failure. India selectors and notes are unchanged.

Run `python research/c06/challenge/imf/structural.py ../g4` with the cache below and the two later Countries builds. The script checks the original text hashes and merged column counts before matching. It reads real printed cells. The draft tests use a synthetic compressed PDF to exercise the existing decoder and both failure stages. No successful live binary PDF refresh is asserted.

## Check the retained April edition separately

The [IMF eLibrary](https://www.elibrary.imf.org/display/book/9798229042512/CH004.xml) gives 15 April 2026 as the print date. All 62 retained dates agree. The [full April book](https://www.imf.org/-/media/files/publications/fiscal-monitor/2026/april/english/text.pdf) confirms [61 of the 62 values](april.csv). Of these 61, 51 differ in October and ten remain the same at printed precision. This check tests the edition and numbers that were displayed. The October comparison tests whether the dashboard used the latest edition.

**Do not infer an Australia error.** The extracted A23 text leaves Australia’s financing need blank and shows the displayed number on the adjacent Austria line. It also orders financing need and term to maturity differently in A23 and A24. The check follows each table’s own headings and requires the expected units. There is no verified visual or binary comparison of that blank with the mapped appendix. The Australia row remains unresolved. Its displayed number still differs from the October table. That is why 52 dashboard entries differ from October but only 51 changes have verified printed figures at both dates.

Run [april.mjs](april.mjs) with the Exa text reader. Save the metadata under `$C06_CACHE/apr-paper/0.md` and the tables under `$C06_CACHE/full-april/432417.md`. Run `python research/c06/challenge/imf/april.py` and compare the [two receipts](april_sources.csv). Text offsets depend on extraction and may change. Neither check validates a live PDF download by the dashboard.

## Reproduction

After the shared snapshot, pass Exa’s public fetch function to `readEditions` in [fetch.mjs](fetch.mjs). Save each returned string under `C06_CACHE/imf-paper/<key>.md` outside Git. Run `python research/c06/challenge/imf/check.py`. The [manifest](sources.csv) records the original publication, text offset, time cached and SHA-256. Text extraction may change table layouts. The parser checks the year headings and rejects duplicated fiscal matches. Rows headed by individual member states must never inherit the euro-area aggregate label.
