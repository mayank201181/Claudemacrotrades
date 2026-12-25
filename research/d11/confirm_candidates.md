# D11 · Two rules for later confirmation

These rules freeze the question and the comparison. No confirmation test has been run. Count every qualifying start once, retain overlaps and leave incomplete paths unscored. Where a path crosses year-end, show both legs at the last December close. A start on that close has no first leg.

## 1. Does an isolated heating-oil decline precede fewer Brent declines in backwardation?

- Use the [prompt contracts and roll rules](code/t07_windows.md) from 4 Jan 2000. Require consecutive common NYMEX and Brent dates, no delivery switch into D0, heating oil down at least 3.50% and Brent’s signed return greater than half the signed heating-oil return. At D0 require Brent M1 above M2.
- Count a hit if Brent is strictly lower two NYMEX sessions after the signal close. Chain same-contract returns through intervening switches. Require all marks. Use the same endpoint on every eligible backwardated date as the base.
- The scan through 24 Dec 2026 gave **14/39** vs **1,482/3,348**. The rule fails directionally if the conditional proportion equals or exceeds the base. Roll dates and overlapping shocks limit the independent observations.

## 2. Does ZN fall more often after an open-interest-scaled short record?

- Use [CFTC futures-only market 043602](code/t02_weeks.md), starting with the 3 Dec 2010 public backfill. Require leveraged funds’ net contracts divided by that report’s open interest to be negative and strictly below all prior holdings weeks in the preceding three calendar years. Exclude a new record if one already occurred in the preceding 12 weeks or earlier that week. No asset-manager filter.
- Count a hit if nearby ZN is strictly lower at the tenth subsequent settlement than at the publication-day mark. Use the same price series, publication clock and complete-path requirement for every eligible report. The day’s mark can precede publication.
- The scan through 24 Dec 2026 gave **7/8** vs **416/817**. The rule fails directionally if the conditional proportion equals or falls below the base. The eight starts include just two after a down week in ZN. Nearby rolls remain in the series.
