# Independent check of headline figures

A separate agent wrote and ran [blind.py](code/blind.py) without reading the study's code, assembled price series, results, or drafts. The check uses the fixed definitions and three raw Yahoo chart responses. It shares the public appointments in [schedule.csv](schedule.csv) and coverage intervals in [schedule_coverage.csv](schedule_coverage.csv). It checks the timing logic independently. It does not reverify each announcement against its source document.

Run `python research/c24/code/blind.py` from the repository root with `C24_WORK` pointing at the download cache. The script checks each response against its SHA-256 digest. The run used Python 3.12, exchange-calendars 4.13.4 and QuantLib 1.44. [The output](tables/blind.csv) reports first and last entry, last outcome, count, hits and probability for each sample. The `hits` column always counts big days within the horizon, including on option rows. A positive option payoff is a different threshold.

## Counting conventions

- Each outcome uses its own preceding 21 moves. The first eligible SPX entry is 2 February 2000. A window crossing into 2019 or ending after 24 December 2026 is excluded. A five-session window with multiple big days counts once.
- `eligible` includes flagged entries and the other entries with documented coverage. For the US union, one known appointment suffices for a positive. A negative requires coverage of all three calendars. The 21- and 250-session scale checks use the same low-volatility dates.
- The US yield series retains 6,770 of 6,786 dated rows after removing six missing closes and ten unchanged, flat, zero-volume rows. Event flags use the next planned close, outcomes the next observed close. For seven payroll Fridays around Easter the observed close is Monday. Two CPI entries have a US yield observation before the planned session, on 12 October and 11 November 2020. These are forecast windows and can differ from announcement-day returns.

## VIX1D cash-window check

- The 702 Yahoo session labels leave 699 paired outcomes. The 30 January 2026 closing bucket is missing, 24 December 2026 lacks a subsequent return, and the 8 January 2025 entry skips the planned 9 January session. The CPI and Fed releases on 12 June 2024 count once in the 89-date union.
- The hourly sample uses the 15:30 New York bucket or 12:30 on short sessions. Yahoo marks regular hours ending at 16:00 or 13:00. The Cboe *1-Day Volatility Index Methodology*, pp. 4–5, describes further calculations until 16:15 on regular days. Hourly data cannot verify an exact final tick or an executable straddle.
- The premium proxy uses the error-function equivalent of the ATM formula, with 405 business minutes for a regular next session and 225 for a short one, over 102,060 per year. The cost assumption on either side is 2 bp plus 10% of premium. All payoff columns are arithmetic means in SPX basis points.
