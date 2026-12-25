# US money-market spreads

**2026-12-14T23:53:42+00:00 cutoff.** Positive means the first leg exceeds the second. Dates are reference dates of the latest shared observations. The C04 calculations below are derived measures, with the daily source levels kept outside the repository.

|Spread|Date|bp|Δ1|Δ5|Δ20|Rank 126|Rank 252|Rank 1,260|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|EFFR less IORB|2026-12-11|-1.0|+0.0|+0.0|+1.0|96.4%|78.0%|95.3%|
|SOFR less IORB|2026-12-11|-2.0|-2.0|-3.0|-2.0|34.5%|30.8%|—|
|AA financial CP less bill|2026-12-11|12.0|+1.0|+13.0|-27.0|72.6%|72.0%|64.7%|
|AA CP less trailing SOFR|2026-12-11|51.5|+1.4|+13.9|-13.8|94.4%|—|—|
|Bill less trailing SOFR|2026-12-11|39.3|+0.4|+0.7|+2.6|88.9%|94.4%|—|

Changes use the previous 1, 5 and 20 shared observations in basis points. Ranks count the share of strictly lower prior observations plus half of ties in the same series. They exclude the latest value and require the full window. Missing prints can lengthen elapsed time. For Δ20 the CP–bill comparison starts on 2026-10-30 and SOFR–IORB starts on 2026-11-12. A dash marks insufficient history in the current segment.

## Interpretation and limits

- **Overnight**. SOFR measures secured funding. EFFR measures unsecured transactions. Both subtract the reserve remuneration rate in force on the transaction date. IOER and IORB remain separate at the 2021-07-29 boundary. EFFR uses the brokered mean before 2016-03-01 and the transaction median from that date. SOFR uses the [revised DVP treatment](https://www.newyorkfed.org/markets/opolicy/operating_policy_241125) from the 2024-11-22 transaction date. Ranks restart across these boundaries.
- **Commercial paper versus bills**. The long comparison subtracts the three-month secondary-market Treasury bill rate from the 90-day AA financial commercial paper rate. Both use the H.15 bank discount basis. The CP series is a fitted offer-side rate, with gaps, and can include guaranteed or facility-affected paper. Changes reflect bill scarcity as well as funding conditions.
- **Trailing overnight comparisons**. No matched forward three-month OIS was available in H.15, so bill–OIS and CP–OIS remain unavailable. The two distinct trailing comparisons use the New York Fed's compounded **past** 90-day average. Convert each discount quote d in decimal units to simple ACT/360 using d / (1 − d × 90/360), assuming 90 days for the generic bill. Subtract the historical average. The resulting differences include policy repricing and maturity effects. They cannot isolate the term credit premium.
- **Clock**. The trailing average starts with the [official rollout](https://www.newyorkfed.org/markets/opolicy/operating_policy_200302) on 2020-03-02. The earlier indicative backfill and the 90-day window spanning the SOFR methodology change are omitted. H.15 and SOFR can arrive after their transaction dates. The daily tapes represent revised history. A common reference date does not establish intraday availability. No missing quotes are filled. The [Board](https://www.federalreserve.gov/monetarypolicy/reserve-balances.htm) publishes IORB for the next business day in advance. That future effective date is excluded from all spreads. EFFR uses the H.15 business-day series, which removes weekend carries.

## Observed coverage

|Series|First|Last|Shared dates|
|---|---|---|---:|
|EFFR_IOER_MEAN|2008-10-09|2016-02-29|1,855|
|EFFR_IOER|2016-03-01|2021-07-28|1,362|
|EFFR_IORB|2021-07-29|2026-12-11|1,347|
|SOFR_IOER|2018-04-03|2021-07-28|831|
|SOFR_IORB_ORIG|2021-07-29|2024-11-21|829|
|SOFR_IORB|2024-11-22|2026-12-11|511|
|AA_CP_BILL_3M|1997-01-02|2026-12-11|6,770|
|AA_CP_SOFR90_ORIG|2020-03-02|2024-11-21|769|
|AA_CP_SOFR90|2025-02-20|2026-12-11|248|
|BILL_SOFR90_ORIG|2020-03-02|2024-11-22|1,184|
|BILL_SOFR90|2025-02-20|2026-12-11|452|

## Sources

The Board’s [H.15 release and rate conventions](https://www.federalreserve.gov/releases/h15/), [commercial paper calculations](https://www.federalreserve.gov/releases/cp/about.htm) and [reserve balances](https://www.federalreserve.gov/monetarypolicy/reserve-balances.htm) describe the components. The private input ledger holds source hashes, retrieval status and update times. The four indexed FRED tables supplied the inputs after direct CSV requests returned HTTP 503. H.15 data use effective federal funds, 90-day AA financial paper and three-month secondary-market bills.

|Input|Capture|Latest source date|Latest update UTC if supplied|
|---|---|---|---|
|[SOFR](https://fred.stlouisfed.org/data/SOFR)|indexed|2026-12-11|2026-12-14T13:03:00+00:00|
|[IOER](https://fred.stlouisfed.org/data/IOER)|indexed|2021-07-28|2021-07-27T20:32:00+00:00|
|[IORB](https://fred.stlouisfed.org/data/IORB)|indexed|2026-12-15|2026-12-14T21:31:00+00:00|
|[SOFR90DAYAVG](https://fred.stlouisfed.org/data/SOFR90DAYAVG)|indexed|2026-12-14|2026-12-14T13:03:00+00:00|
|[EFFR](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip)|C04 H.15|2026-12-11|—|
|[CP](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip)|C04 H.15|2026-12-11|—|
|[BILL](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip)|C04 H.15|2026-12-11|—|

© 2026 Federal Reserve Bank of New York. Content from the New York Fed subject to the [Terms of Use at newyorkfed.org](https://www.newyorkfed.org/privacy/termsofuse).

The SOFR, SOFR Averages and effective federal funds rate data are subject to the Terms of Use posted at newyorkfed.org. The New York Fed is not responsible for publication of the SOFR, SOFR Averages and effective federal funds rate data by Claudemacrotrades, does not endorse any particular republication, and has no liability for your use.

Claudemacrotrades is not affiliated with the New York Fed. The New York Fed does not sanction, endorse, or recommend any products or services offered by Claudemacrotrades.
