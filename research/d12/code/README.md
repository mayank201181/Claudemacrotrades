# Reproducing D12

The scan is fixed at 26 December 2026 Singapore time. The common [marks](../tables/market_checks.csv) show 22–25 December one series at a time. Intraday cuts appear in the [ISM](../tables/t7_check.csv) and [minutes](../tables/t8_check.csv) audits. The dated public inputs have [URL, retrieval time and SHA-256 receipts](../tables/market_sources.csv). Topic-specific records are linked below. Raw vendor downloads are not part of the change.

## Run

Use Python 3.12, Git and Poppler’s `pdftotext`. The numerical environment is recorded in [requirements.txt](requirements.txt). From `research/d12`, the following commands rebuild tables and charts in place. The final command also checks the accompanying written scan against its inputs. In a checkout with just the published results, `python code/check.py` checks the saved data and local links without downloading market data.

```bash
source code/env.sh
python -m pip install --target .work/lib -r code/requirements.txt
bash code/rebuild.sh
```

The repository must contain these objects. [sources.py](sources.py) reads the prior work with Git’s object reader. It verifies the brief both in the checkout and at the pinned base before preparing input files.

| Object | Use |
|---|---|
| [Main 4b9265c](https://github.com/mayank201181/Claudemacrotrades/tree/4b9265c924528f8ca93d074049b0198f4e36c7c7) | D12 brief and dated ISM calendar quotation |
| [C12 ba4d863](https://github.com/mayank201181/Claudemacrotrades/tree/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12) | PR #676 price features, TFF archive reader, publication calendar, rank and policy-rate changes |
| [D10 b02281d](https://github.com/mayank201181/Claudemacrotrades/tree/b02281d02cef6b4d55212afa5a958dc34f024bd7/research/d10) | Japanese Cabinet date evidence |
| [D11 e714cc7](https://github.com/mayank201181/Claudemacrotrades/tree/e714cc712f58c83e74cc903ca9c9576e9a43185d/research/d11) | Market, Brent and survey source manifests |

The Fed release calendar is fixed in [t8_calendar.csv](t8_calendar.csv). The optional [collector](t8_calendar.py) reads the Board’s historical calendars, voting lines and clock notices. Dynamic public files can be revised. Yahoo intraday history expires. A later cold download can therefore fail checks or have different coverage. The dated reaction, state and control tables retain the evidence behind the text. Never replace a missing bar with the next available observation. Short local archives can be rebuilt from their pinned URLs while available.

## Common conventions

- **Date and horizon.** Start at the last market close strictly before the event unless a timed release is available. The D0, +1 and +2 columns share a start and finish at the first, second and third eligible closes. Timed release paths and daily comparisons remain distinct. The release studies stop at the following close. Prices use simple returns in percent. Yield changes use bp. Positive means a higher yield, price or quoted pair. A flat outcome is in n. Positive and negative counts need not sum to n.
- **Year-end.** Use the last actual mark on or before 31 December for that series. The December and January legs are separate. A release on the first January session has a zero first leg. Rates changes add and price returns compound. See [additional 5/21-close lookbacks](../tables/turn_states.csv) for topics 1, 3 and 8, and the [Japan](../tables/t2_turn.csv), [Hong Kong](../tables/t4_turn.csv), [roll](../tables/t6_turn.csv) and [ISM](../tables/t7_turn.csv) ledgers. The [India paths](../tables/t5_windows.csv) start at the last December close.
- **Survey errors.** Actual less survey, divided by the expanding sample SD of earlier errors for the same report. At least two earlier observations are necessary. There is no mean adjustment. The first two releases stay in unconditional comparisons. Ordinary means strictly inside ±1 SD. Thai deficit groups require a negative actual. No surprise is assigned to minutes.
- **FX dating.** OANDA daily bars open at 17:00 New York and belong to the next calendar day. The December extension uses the close of the 16:00 NY hourly bar. Hong Kong uses explicitly timed yuan marks. USDINR is the ECB INR-per-euro rate divided by USD-per-euro at the same fixing. No Yahoo daily FX pair labels enter a reaction.
- **Features.** [common.py](common.py) uses [C12 definitions](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/definitions.md) for the requested state through the pre-event close. `w` and `m` are 5- and 21-close changes. `ma50` and `ma200` indicate strictly above the trailing arithmetic mean. `rv` is 20-observation annualised sample volatility of log returns or yield/spread changes relative to the median of the preceding 252 volatility values. Flags equal 0 at or below the mean. Zero signed moves have separate rows.
- **Rates.** `y2w` and `y2m` are 5- and 21-print changes in the 2y yield, in bp. Topic 1 uses ChinaBond, lagged one date for the earlier CSI close. Topic 2 uses the MoF JGB curve. Elsewhere the US 2y is the common rates control. It is a proxy for local markets. The NY FX close can use the same day's US mark. Hong Kong, India, commodities, the DXY vendor close and shortened SPX sessions use a strictly earlier US date. End lag ≤5 calendar days. The 5- and 21-print spans are capped at 12 and 40 calendar days.
- **Leveraged funds.** [positions.py](positions.py) uses futures-only CFTC TFF contracts, long less short (`lev`), trailing three-year midrank in percent with ≥52 reports (`levpct`), and change from the preceding weekly observation 5–10 days earlier (`levchg`). A near-zero Treasury futures percentile describes a relatively short futures position. The C12 public release calendar gates reports, including revisions and delayed backfill. Same-day publication is excluded for CMT, DXY and early SPX closes. The 16 Dec report replaces 14 Dec in subsequent weekly comparisons. [Latest publications](../tables/tff_latest.csv) include the 21 Dec positions released on 23 Dec. Offshore yuan coverage expired in 2024. No commodity managed-money or unrelated currency contract is substituted for a missing TFF series.
- **Nearest five.** The distance uses five equal-weight blocks when available, consisting of price changes, trend, rates, volatility and positioning. Within a block average squared differences scaled by historical event SD. Skip constants, unavailable target fields and a duplicate 2y block for the 2y itself. Charge one squared standardised unit per missing historical field. Take the square root of the mean block loss, require at least three overlapping blocks, then sort by distance and recency. Candidates require measured outcomes on the specified clocks. Neither surprise nor subsequent performance enters distance. The 24/25 Dec targets for future dates are provisional. No forward observation enters them.

## Source and clock notes

| Topic | Dated inputs | Coverage and calculations |
|---|---|---|
| 1 · China | [Sources](t1_sources.csv) and [events](t1_calendar.csv) | [Evidence, quotations and clocks](../tables/t1_notes.md) |
| 2 · Japan | [MoF, BIS, headlines](../tables/t2_sources.csv) and [25 Dec reports](../tables/t2_current.csv) | [Approval dates and issuance bridge](../tables/t2_method.md) |
| 3 · Thailand | [Calendars, Ministry mirror and bars](t3_sources.csv) | [Survey and net-of-DXY conventions](../tables/t3_method.md) |
| 4 · Hong Kong | [Calendars and marks](../tables/t4_sources.csv) | [Foreign windows and full-gap retention](../tables/t4_method.md) |
| 5 · India | [Nifty, ECB, flows and Brent](t5_sources.csv) | [Dates and flow reconciliation](../tables/t5_notes.md) |
| 6 · Rolls | [Calendars and target tables](../tables/t6_sources.csv) | [Nearby series and index dates](../tables/t6_notes.md) |
| 7 · ISM | [Survey, clock and quotes](../tables/t7_sources.csv) | [Release groups and exact endpoints](../tables/t7_windows.md) |
| 8 · Minutes | [Fed dates and votes](t8_calendar.csv) and [intraday archives](t8_bars.py) | [Clocks and policy classification](../tables/t8_windows.md) |
