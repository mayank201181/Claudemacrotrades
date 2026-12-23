# D09 · Rules for later confirmation

These rules were selected after seeing the scan through 22 December 2026. No confirmation test has been run. Use one observation per eligible start, keep overlapping windows, and leave incomplete outcomes open. Each comparison includes eligible event dates. The [market clocks](code/README.md) and [dated public inputs](code/market_sources.csv) are fixed.

## 1. SOX after a first 4% fall below trend

- **Rule.** Start in January 1995. On US cash session D, SOX closes at or below 96% of its previous close. None of the preceding 20 SOX returns meets that threshold. The close on D−1 is at or below the simple mean of the 200 closes ending on D−1. Keep every qualifying day regardless of reported cause.
- **Measure.** Simple SOX return from the D close to the fifth subsequent close. Compare the median with all SOX starts under the same D−1 trend condition. The hypothesis requires a lower event median.
- **Limit.** Repeated drops fail the rule. This excludes 22 December. [Trend groups](code/t01_groups.md) · [Events](code/t01_events.csv)

## 2. Treasury yields after a confidence drop

- **Rule.** Use scheduled and rescheduled US Conference Board consumer confidence releases since January 2007. The published actual less the prior value printed at the same release must be ≤−8.0 points. The last US 10y constant-maturity yield before publication must exceed its inclusive 50-observation simple mean. Freeze the initial event flag even if the next release revises the level.
- **Measure.** Change in the 10y yield, in bp, from the same-day Treasury mark to the 20th subsequent mark. Compare the median with all release dates satisfying that same prior trend. The hypothesis requires a lower event median.
- **Limit.** Archived calendars approximate the release vintage. A revised history can change the event list. [Release ledger](code/t03_releases.csv) · [Events](code/t03_events.csv)

## 3. Weak-currency remarks during a hiking cycle

- **Rule.** Use the [dated remarks](code/t10_remarks.csv) from 2008. Count one per bank and date that identifies domestic currency weakness as an inflation or policy problem, or explicitly defends the currency. At the prior shared mark, USD per home unit must be at most 1.02 times its minimum over 504 shared marks including that mark. The last effective BIS policy change of at least 1 bp in absolute value in the preceding six calendar months through that mark must be positive.
- **Measure.** From the first common mark on or after the report to the 20th subsequent common mark, take the simple return of home FX in peer units. Freeze NZD and AUD against each other, NOK and SEK against each other, CAD against AUD, KRW against TWD and IDR against MYR. Pool one observation per bank and eligible date. The hypothesis requires a higher median than on all near-low, hiking bank-dates using the same clocks and peers.
- **Limit.** Documented comments cluster around decisions and intervention. The outcome cannot isolate the effect of words alone. [Bank-level comparisons](code/t10_summary.csv) · [Events](code/t10_events.csv)
