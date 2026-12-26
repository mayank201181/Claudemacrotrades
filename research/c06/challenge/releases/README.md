# Publication dates, revisions and mixed editions

**A current last observation can still carry an outdated comparison.** [The release check](checks.json) separates an actual revision from a preliminary release and from an unmatched currency conversion. The original mapped requests stay `source_blocked`.

## South Africa

- [SARB’s 10 September publication](https://www.resbank.co.za/content/dam/sarb/publications/quarterly-bulletins/current-account/2026/Current%20account%20release%20-%20September%202026.pdf) matches all five quarterly balances printed alongside the year total, including the dashboard’s last quarter. The [3 December edition](https://www.resbank.co.za/content/dam/sarb/publications/quarterly-bulletins/current-account/2026/current-account-release-december-2026.pdf) reflects benchmarking. All four overlapping quarterly amounts changed beyond rounding. The Q2 balance revision is −11.7 billion rand at release precision, seasonally adjusted at an annual rate.
- The Q3 ratio on screen agrees with the footnote at two decimals. Four earlier quarterly ratios differ by more than the last decimal’s half-unit. The change from Q2 to Q3 is 0.1508 pp larger on the published release than on the API-based display. The maximum joint rounding allowance is 0.05505 pp. The paper also gives a rounded Q3 rand amount. Neither a rounded headline nor the ratio supplies the full revised workbook history.
- The publisher’s [December page](https://www.resbank.co.za/en/home/publications/publication-detail-pages/quarterly-bulletins/current-account/2026/current-account-release-december-2026) lists a hyphenated historical-tables attachment. The public pipeline records a 404 on the earlier naming pattern. The caption alone does not confirm the download URL or worksheet. The pinned status note on the file remains relevant. Keep the two vintages separate until a real workbook is available to validate.
- **G4-32.** The display identifies the API and the release workbook. [Both table orientations and the overview](render.json) pass. An unsuccessful workbook request no longer appears as the source for an earlier retained figure. An accepted link remains available. Changing provider or country removes the warning. No balance, ratio, period or retained status was changed.

## Japan and New Zealand

- The [September preliminary](https://www.mhlw.go.jp/toukei/itiran/roudou/monthly/r08/2609p/dl/pdf2609p.pdf) and [final](https://www.mhlw.go.jp/toukei/itiran/roudou/monthly/r08/2609r/dl/pdf2609r.pdf) national total cash earnings rates differ by −0.2 pp on revision. The dashboard agrees with the final reading. The [October report](https://www.mhlw.go.jp/toukei/itiran/roudou/monthly/r08/2610p/dl/pdf2610p.pdf) dated 8 December is preliminary, with its issue date correctly scheduled on screen. These comparisons use all employment types and establishments with five or more workers. The extracted first pages contain the full headlines. The e-Stat machine-readable history remains unverified.
- The [Stats NZ release](https://www.stats.govt.nz/news/current-account-deficit-4-5-billion-in-the-september-2026-quarter/) includes 81 quarters of seasonally adjusted domestic-currency balances. Components reconcile within the joint two-million rounding bound. The balance in Countries needs the unadjusted quarter and three monthly NZD/USD inputs. The separate four-quarter GDP share cannot substitute for it.

## Same-date chart checks

**G4-33.** All 1,882 visible, non-India public numeric histories with at least two points passed [the unmodified test](render.json). The earlier draft rejected changed dates but accepted simulated mismatched values on all 1,882. The final draft rejects both. Of these histories, 1,239 exercise four decimal places below ten in absolute value and 643 exercise two decimal places. The test changes only the compact endpoint, beyond the permitted rounding in each case. Differences below that precision and changes confined to earlier dates are undetectable with this test.

## Replay

Use [fetch.mjs](fetch.mjs) with the Exa public text reader. Write each returned UTF-8 string to `$C06_CACHE/report-paper/<key>.md` outside Git and compare [edition hashes](sources.csv). Use the frozen public snapshot. The chart check uses an offline VM and no authenticated data.

```sh
python research/c06/challenge/releases/check.py
node research/c06/challenge/releases/render.mjs ../g4 3939674 | cmp - research/c06/challenge/releases/render.json
```
