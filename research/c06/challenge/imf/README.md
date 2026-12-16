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

## Reproduction

After the shared snapshot, pass Exa’s public fetch function to `readEditions` in [fetch.mjs](fetch.mjs). Save each returned string under `C06_CACHE/imf-paper/<key>.md` outside Git. Run `python research/c06/challenge/imf/check.py`. The [manifest](sources.csv) records the original publication, text offset, time cached and SHA-256. Text extraction may change table layouts. The parser checks the year headings and rejects duplicated fiscal matches. Rows headed by individual member states must never inherit the euro-area aggregate label.
