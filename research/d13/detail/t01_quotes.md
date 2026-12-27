# Weekend quote check | a second clock for oil and gold

The 2005–25 archive supplies one-minute screen quotes. Exchange, contract and roll history are unverified. Keep this comparison separate from the futures [settlement study](t01_tables.md). A first quote can be much later than the actual first trade. The coverage split matters especially for Brent.

## Oil

All changes are from Friday 14:30 New York. The open is the first quote in the Sunday 18:00–22:00 NY range. H1 is exactly 60 minutes after that quote. Monday and Tuesday use 14:30 NY. Each path needs the intermediate endpoints. Nonzero gaps use the same signed retention and waiting definitions as the hourly study. A cost is recorded when the extension over the opening hour exceeds the positive amount given back by Monday 14:30.

Median % (n) on report weekends · same figure for all usable weekends. The second table gives medians of signed gap retention and counts for waiting.

| Market | Open | H1 | Monday | Tuesday |
|---|---:|---:|---:|---:|
| WTI | +0.04 (45) · +0.05 (996) | +0.01 (34) · +0.06 (737) | -0.29 (32) · -0.06 (697) | -0.14 (32) · +0.05 (696) |
| Brent | +0.00 (45) · -0.02 (949) | -0.07 (18) · -0.03 (540) | -0.69 (17) · -0.05 (509) | -0.25 (17) · +0.09 (506) |

| Market | % left H1 | % left Mon | % left Tue | Waiting cost more | At least half left Tue |
|---|---:|---:|---:|---:|---:|
| WTI | +163.51 (34) · +112.08 (735) | +40.31 (32) · +81.86 (695) | +170.65 (32) · +115.61 (694) | 13/32 · 238/695 | 20/32 · 377/694 |
| Brent | +97.92 (18) · +99.12 (540) | +187.36 (17) · +73.73 (509) | +252.43 (17) · +93.22 (506) | 5/17 · 135/509 | 10/17 · 282/506 |

The 16 Sep 2019 Brent quote series starts Monday 00:00 UTC, two hours after Sunday 18:00 NY. Its first quote is $68.776. EIA reports an ICE opening print of $71.57 and a fall to $67 within 23 minutes. This is why a delayed series cannot reconstruct the actual auction. The individual 15 Sep WTI minute file returned HTTP 503 during source checks. Its whole weekend opening comparison is excluded.

## Gold

XAUUSD quote check on the archive’s UTC clock. Before 2025 the archive frequently starts at 01:05 UTC on Monday, after 08:00–09:00 Singapore. The later interval is a separate hour. THIN for n ≤ 10.

| Window in Singapore time | Higher · all | Median % (n) · all |
|---|---:|---:|
| Fri 15:00 to Mon 15:00 | 24/45 · 524/939 | +0.17 (45) · +0.12 (939) |
| Mon 08:00 to 09:00 | 2/2 · 18/40 | +0.15 (2) · -0.01 (40) |
| Mon 09:05 to 10:05 | 28/45 · 460/892 | +0.04 (45) · +0.00 (892) |

## Evidence and clocks

- [Event marks](t01_quote_marks.csv) include the first UTC quote, delay versus 18:00 NY and number of observed minutes for oil. No quote more than two minutes old at an endpoint. A quoted hour requires at least 48 minute bars with positive tick counts and open and close inside the range. No missing calendar day is rolled forward. Paths stay within one calendar year.
- [Splits and directional chances](t01_quote_splits.csv) attach the corresponding pre-event futures state and separate reported confirmation and flow. Their broad base uses all observed quote weekends, including weekends with no report. The dedicated futures [settlement study](t01_tables.md) has the comparable large-gap bases.
- Every extraction ends by December 2025 to keep the check historical. [Observed end dates](../data/market_dates.csv) and [file hashes](../data/source_receipts.csv).

- [Brent-Crude-Oil-1m-2005-2015-Historical-Data](https://github.com/parshant65-lang/Brent-Crude-Oil-1m-2005-2015-Historical-Data/tree/660119dc05ab86a13709e51b5449304895e78f3a)
- [Brent-Crude-Oil-1m-2016-2025-Historical-Data](https://github.com/parshant65-lang/Brent-Crude-Oil-1m-2016-2025-Historical-Data/tree/5f8094dfc6bdf1f77556eceaaeb1a081db4de3a2)
- [WTI-Crude-Oil-1m-2005-2015-Historical-Data](https://github.com/parshant65-lang/WTI-Crude-Oil-1m-2005-2015-Historical-Data/tree/1335b55f0888fca875886b6885edf5e5815967c0)
- [WTI-Crude-Oil-1m-2016-2025-Historical-Data](https://github.com/parshant65-lang/WTI-Crude-Oil-1m-2016-2025-Historical-Data/tree/3eefa72af8e6a0241f25447d72df626b9fa1454e)
- [Gold-XAUUSD-1m-2004-2009-Historical-Data](https://github.com/parshant65-lang/Gold-XAUUSD-1m-2004-2009-Historical-Data/tree/32b5ac79774680797215267ac807d3884b05deb8)
- [Gold-XAUUSD-1m-2010-2014-Historical-Data](https://github.com/parshant65-lang/Gold-XAUUSD-1m-2010-2014-Historical-Data/tree/627b3b5adef8d8aa70d876c046b7bcc03ea60841)
- [Gold-XAUUSD-1m-2015-2019-Historical-Data](https://github.com/parshant65-lang/Gold-XAUUSD-1m-2015-2019-Historical-Data/tree/654002e81dc1ada541d1f20d4964d831d08843ee)
- [Gold-XAUUSD-1m-2020-2025-Historical-Data](https://github.com/parshant65-lang/Gold-XAUUSD-1m-2020-2025-Historical-Data/tree/b2cfdc571ffac9eff9f2132ea6946da559d29af2)
