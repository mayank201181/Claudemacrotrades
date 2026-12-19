# Vol · FX smile and event windows

The Vol monitor’s **FX smile & events** view reads the optional `fx_options` field in
`vol-data/vol.json`. Desk pack 2 and bundle 2c use the bounded copy in `brief.json`.
Both show the DTCC observation date. A late report, incomplete sample or elapsed event
can leave a field blank. Missing observations do not count as zero.

## Sample

* [DTCC CFTC cumulative FX reports](https://pddata.dtcc.com/ppd/api/report/cumulative/cftc/)
  supply the premiums. [CFTC reporting conventions](https://www.cftc.gov/media/9921/Part43_45TechnicalSpecification12132023CLEAN/download)
  determine the base call, quote premium per unit of base and strike orientation.
  Reuse the Vol filters for uncapped, original, standalone European vanilla or NDO trades
  reported on their UTC execution date. Retain only one print per dissemination ID.
* Black-76 inversion uses ACT/365, unit discounting, the latest completed hourly spot
  up to two hours old and the median of at least three same-day forward points known by
  execution, within five calendar days of expiry for ≤40 days or 15 for longer options.
  **F = spot** is a separate fallback sample. The UI keeps vanilla and NDO samples apart.
  Spot fallback, asynchronous execution, amount rounding and the delta band can materially
  distort the smile, particularly at longer tenors. The numbers are descriptive proxies.
* The Hybrid parser returns signed unadjusted forward deltas before its weekly ATM filter.
  Vol retains the 20–30 absolute delta wings on its own prior-only clock. Hybrid’s all-day
  forward median is unsuitable here. The original ATM archive and its history stay intact.
* The current DTCC report must be present and dated no later than the Vol as-of day,
  and the next UTC day must have begun. Exclude partial reports, unverified schemas,
  affected spot gaps and stale underlying series. Every five-weekday smile requires a
  matched group in the current report. All previously discarded observations are missing
  until checked again. Unused slots in the existing 28-report refresh budget gradually
  refill old days in the encrypted cache. A replay never replaces an earlier ATM mark.

## Estimates and comparisons

Within each report, pair, exact expiry, product and forward treatment, let C and P be
the two wing medians, and A the median IV at 40–60 absolute delta. RR25 is C − P in
annual vol points. A positive RR favours calls on the first currency. Smile BF25 is
(C + P)/2 − A using only complete groups. This arithmetic BF differs from a broker
market-strangle quote. Within each Vol tenor, take the weighted median over the last
five weekdays. Each group’s weight is the smallest leg count. Require at least three
matched sets. Show individual contributing leg counts and the sum of matched weights.

For a scheduled decision or US CPI within seven calendar days of a report, use only
pairs containing the affected currency. The week and month legs each need at least
three 35–65 absolute delta prints from that report on the same basis. Require short
expiries strictly after the last named event and before any other relevant event in
days 8–10. An expiry on decision day cannot establish exposure. Group by actual calendar
DTE (3–10 and 20–40), compute median IV in each group and solve for every expiry pair.

    Short total variance = b × Ts + J²
    Long total variance  = b × Tl + J²
    b  = (Tl × σl² − Ts × σs²) / (Tl − Ts)
    J² = Ts × Tl × (σs² − σl²) / (Tl − Ts)

Each expiry pair receives weight equal to the product of the two print counts. Take
weighted medians of b and J². Negative b or J² suppresses the move. A genuine zero is
retained. With IV in vol points, √J² is a one-standard-deviation move in percent of spot.
It is separate from the straddle-cost approximation on Snapshot. A crowded week has one
combined move per pair and basis. The residual also reflects other risks, and the
later part of the month can itself include catalysts.

Midranks require 20 earlier eligible samples within two years, matched by instrument,
product and forward treatment. RR and BF use non-overlapping five-weekday windows
ending on the same weekday, within the same tenor. Event comparisons rank signed
excess variance against all earlier eligible days with the same maturity filters,
including days without a scheduled event. A one-week change requires the exact
report seven days earlier. With fewer than 20 observations, a missing weekly
comparison suppresses the estimate.

## Calendar and verification

The schedule uses issuer-verified entries in [Event Library 032](../supabase/migrations/032_event_cal_2027.sql),
the [Countries policy calendar](../countries/cb_meetings.csv) and [release calendar](../countries/calendar.csv).
Issuer links are attached to the source rows. Coverage spans December 2026 and 2027,
with ten days of forward coverage required. The FOMC strategy meeting is excluded.
Scheduled release times use the calendar’s UTC stamps. For a date-only decision the
display closes at the start of the issuer’s local day. The page rechecks the cutoff
while open and after background suspension. Rescheduled decisions require a calendar
update. Ranks never require a backcast of event calendars.

Run `python -m vol.verify_fx_options` to check the public summary.
Add `--live` to independently reprice one-month wings from the day’s public archive
and completed Yahoo hourly bars on EURUSD, USDJPY and AUDUSD. It prints counts only.
The offline checks use generated premiums and ZIPs.

    python -m pytest --import-mode=importlib tests/test_c17_wings.py tests/test_c17_fx_options.py scripts/bundle/test_c17_idea5.py
    node --test tests/c17_fx_options.test.cjs
