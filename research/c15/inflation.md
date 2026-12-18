# Inflation and Fed regimes on the observation date

**US CPI covers 619,066 of 621,865 extremes. Local CPI covers 338,947 of the
340,905 with an identifiable jurisdiction.** Of these local readings, 99,598
use the same US series. Fed policy covers every extreme. A CPI regime can
describe several weeks of alerts between releases.

| Cut | Below 2% | 2% through 4% | Above 4% | Missing among mapped |
| --- | ---: | ---: | ---: | ---: |
| US CPI | 247,997 | 269,885 | 101,184 | 2,799 |
| Local CPI | 131,267 | 118,723 | 88,957 | 1,958 |

These are C13 two-session outcomes scoring at least 60 with entry from 2005
through 16 December 2026, including parallel targets. Join C14 `tags.csv.gz`
by event, drop the extra change cohort and use `known_date` for both global
states and the [local country](crosswalk.md#local-inflation). Use only
information from **strictly earlier dates**, including for intraday alerts.
The daily file spans 8,020 calendar days. A blank excludes only the affected cut.

## US inflation

- Match the [pinned BLS and ALFRED release calendar](https://github.com/mayank201181/Claudemacrotrades/blob/c6cfd84df28b3c2a50497035727c343dff599985/research/c01/macro_notes.md#inflation)
  to headline all-items CPI-U, unadjusted, at the published one-decimal YoY
  precision. Both 2.0% and 4.0% fall in the middle. Use the
  [C13 Countries edition](https://github.com/mayank201181/Claudemacrotrades/tree/31eec526e0b4af0b930dad6e19c6b8de36cb4e89/hist)
  of CPIAUCNS from December 2006 and BIS US CPI for November 2004 through
  November 2006.
  All 237 overlapping rates agree after rounding. All 261 comparable six-month
  changes in the YoY rate match C01's independent ledger within 0.000001 pp.
  NSA figures are generally final on release but corrections may remain.
- The [C03 ALFRED archive](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/code/vintage_pins.csv)
  supplies a cross-check. Use both index levels from the first report's own
  vintage of **seasonally adjusted** CPIAUCSL. All 261 overlapping release
  dates match. Three reference months change bucket under that alternative,
  August 2007, February 2008 and May 2023. These cover 7,681 of 616,761
  overlapping observations. Seasonal adjustment can explain a boundary
  crossing, so this comparison cannot isolate revisions.
- BLS published no index for October 2025. The September reading remained
  the latest until the November reading was released on 18 December.
  The missing year-ago index prevents an
  October 2026 YoY rate. Clear the state from 11 November through 10 December
  2026 inclusive. This accounts for all 30 missing US calendar days.

## Local inflation

| Source in `inflation_events.csv` | Classified local observations | Observation rule |
| --- | ---: | --- |
| CPIAUCNS, BIS_US | 99,598 | Same US clock as above |
| C03 | 74,195 | Dated YoY release or calendar proxy |
| OECD | 122,207 | First usable consumer-price edition, month-end clock |
| BIS | 33,288 | Delayed current vintage |
| Countries_TW | 7,930 | Delayed Taiwan national series |
| ONS | 1,729 | Delayed UK CPI before C03 |

- [C03 events](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/events.csv)
  take over on the first dated headline YoY release for China, the euro area
  (flash HICP), UK, Indonesia, India, Korea, Philippines and Thailand. Australia
  switches from quarterly CPI to full monthly CPI on the 26 November 2025
  release. C03 includes 49,261 assignments from calendar or snapshot proxies.
  Their releases are dated but first-print identity is less certain.
  US and C03 readings expire after 62 days. India starts on 22 February 2012
  and has a gap from 15 June through 13 July 2020, a total of 1,387 missing
  outcomes including the early years.
- Before or outside those dated samples, use the OECD short-term statistics
  revisions archive, measure CP, index units. Both levels must appear in the
  same edition, from the exact reference period and one year before.
  Use the first qualifying edition in the next two calendar months and wait
  until its month ends. Require an unbroken annual path with ordinary
  observation status and no single-period jump over 20% in magnitude to
  avoid index breaks. Use only quarter-end months for New Zealand and
  pre-transition Australia. Retain the ratio's precision at the cutoffs.
- With no suitable vintage, allow **75 days after period end** for domestic
  publication. Apply this assumption to [BIS series 771](https://stats.bis.org/api/v1/data/WS_LONG_CPI/..771?format=csv&startPeriod=2004-01),
  [ONS D7G7](https://github.com/mayank201181/Claudemacrotrades/tree/129a27a53f0e26708a1ac8dec02e5ee4936073f6/uk)
  and Taiwan's Countries history. Index definitions can change and these
  values may have been revised. Taiwan starts on 17 March 2007, missing 128
  outcomes. Another 443 local US outcomes lack CPI. A late older period
  cannot displace a newer one. Cap these and OECD readings at 120 days
  from month-end or 180 days from quarter-end.

## Fed

**190,308 hiking, 261,244 holding, 170,313 cutting.** Use the sign of the
last announced target move for nine calendar months, then holding.
An unchanged meeting leaves the clock running. This follows the
[desk's nine-month convention](../../scripts/marketpack/marketpack.py)
without the futures overlay. A long pause can therefore stay in the prior cycle.

Reconcile the 51 scheduled moves in [C14](../c14/meetings.md), the December
2004 starting move and the January and October 2008 and two March 2020
emergency cuts to the [Fed's target table](https://www.federalreserve.gov/monetarypolicy/openmarket.htm).
The announcement date determines eligibility, even where the new target
became effective the following day.

## Reproduce

Use an external scratch directory and the original C14 extract. Omit
`--fetch` for a cached run. The final command independently checks all
328,820 daily assignments from derived events, offline. It also accepts
gzip-compressed CSVs. `inflation_audit.json` contains the source URLs,
hashes, US checks and calendar coverage. In `inflation_events.csv`,
`release` is the publication day or its conservative estimate, `expires`
is exclusive and `sa_check` is the US sensitivity only. Keep all raw
downloads outside the repository.

```sh
python -m research.c15.inflation "$ROOT/c14" "$ROOT/inflation" "$ROOT" --fetch
python -m pytest --import-mode=importlib research/c15/test_inflation.py
python -c 'import sys; from research.c15.inflation import verify; print(verify(sys.argv[1]))' "$ROOT"
```

## Sources wanted

Direct ALFRED release dates and CPIAUCNS vintages, and the FRED CPIAUCNS
CSV, returned HTTP 503. The study uses the existing public archives above.
A complete NSA first-print panel, national CPI release histories for the
lagged markets and pre-2007 Taiwan evidence would improve the timing checks.
