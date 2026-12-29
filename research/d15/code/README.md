# Reproduce the 29 December scan

The published CSV files contain the dated cases and comparisons. The large vendor files stay in the ignored `.cache/` directory. Use Python 3.12 with the [versions used](requirements.txt). Run from the repository root. These Git reads fetch the pinned public inputs and earlier research into the local object store. No other branch is checked out.

```sh
git fetch --no-tags origin codex-inputs astra/c10-mof-intervention astra/c12-preevent astra/c24-big-day-odds-20261226 astra/c32-curves-links-20261227 astra/c33-shock-library-20261227
export D="$PWD/research/d15"
export MPLCONFIGDIR="$D/.cache/mpl" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
python "$D/code/common.py"
```

The scripts address earlier studies by immutable commit, even if a branch advances. The [source ledger](../common_sources.csv) records UTC fetch times and SHA-256 checksums of common responses. Calendar snapshots, current-year histories and vendor corrections can change. A rolling URL can eventually lose an old observation. A full data refresh needs the original public responses or comparable access to them. The digest and ranking are editorial selections from the dated tables.

## Closes and information times

- **Sample cut** is the completed 28 Dec 2026 close in each venue. No 29 Dec trade enters a 28 Dec close. Dates are market dates. The forward calendar runs from 29 Dec 2026 through 29 Jan 2027. A December snapshot is provisional for a January release.
- **US rates** use Treasury daily par yields from 1990, with Federal Reserve H.15 for earlier observations and as a cross-check. US 2y begins on 1 Jun 1976, US 10y on 2 Jan 1962. The two-tenor blank on Columbus Day 2010 is a bond holiday. Both series end on 28 Dec. For 22 through 28 Dec the 22nd, 23rd, 24th and 28th have observations and 25–27 Dec are closed. A local-market holiday can differ.
- **Shared USDJPY** uses the last print in the hour ending 17:00 New York for 1999–2004. The MT5 archive is seven hours ahead of New York wall time in those years. Against the Fed H.10 noon rate, the median absolute error is smallest at noon compared with 11:00 and 13:00 in each of the 12 year and daylight-time groups. OANDA daily bars from 2005 through Sep 2026 have a 17:00 New York opening stamp. Assign them to the following local date. Yahoo hourly bars starting at 16:00 local supply the October–December tail, through 28 Dec. No daily Yahoo FX stamp enters this common series. The international FX grid has the same open dates as US rates for the final seven-day audit. [Tokyo](../t02_marks.csv) has a separate clock.
- **Positioning** uses CFTC Traders in Financial Futures, futures only, leveraged funds long less short in the contract's native direction. Long JPY is the opposite direction to long USDJPY. Data before the first public release on 23 Jul 2010 are ineligible as contemporary observations. The historical backfill can first inform a percentile on 3 Dec 2010. Use [C12 publication gates](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/tff_calendar.csv) through the 14 Dec 2026 report, then the CFTC's own 16 and 21 Dec headers published on 18 and 23 Dec. The 21 Dec positions are the latest available at the cut. The annual files can include revisions and the common release calendar is an approximation for non-FX contracts. The last published report can be old during a publication delay.
- **Comparability** uses the exact observation grid in each topic. A scheduled closure contributes no session. An unresolved expected mark stays missing. For windows crossing New Year use the last scheduled close on or before 31 Dec for the split and flag an unavailable close. Venue clocks, source substitutes, roll and publication caveats are in the topic notes. Nearest dates are historical descriptions, with no subsequent outcome used as a predictor.

## State and distance

[Common code](common.py) adapts [C12](https://github.com/mayank201181/Claudemacrotrades/tree/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code) functions `fx.state`, `tff.state` and `neighbours.ranked` to the fields in the brief. Signs follow the displayed asset and no FX inversion is implicit. Use the last eligible close before the event, or the labelled provisional target date.

| Fields | Construction and split |
|---|---|
| w5, w21 | Simple return from 5 or 21 sessions earlier, positive versus nonpositive |
| ma50, ma200 | Signed distance to the trailing arithmetic mean including the pre-close, above versus at or below |
| y5, y21 | Two-year yield minus its value 5 or 21 prints earlier in bp, positive versus nonpositive. End lag at most five calendar days and elapsed time at most 12 or 40 days. US by default, local where noted |
| rv | Sample SD of 20 daily log returns scaled by √252 divided by the median of its prior 252 values, above one versus at or below one |
| pos, pctile | Last released net contracts and trailing three-calendar-year percentile with half weight on ties and at least 52 releases, above zero or the 50th percentile versus the complement |

For yields the move, mean gap and volatility inputs use bp changes. Earlier local closes use the previous US date for US inputs where specified. For each candidate, divide each difference from the target by that historical field's sample SD. Average squared differences within the five blocks above, average those blocks equally and take the square root. Omit target blanks and constant fields. A missing candidate field costs one squared unit. Require three shared blocks. Sort by distance, then most recent date when supplied. Take five dates, or fewer when coverage runs out. Some topics also provide a calendar-matched reference.

These are descriptive comparisons. A small-cell chance figure is a binomial reference under independent draws at the quoted base frequency unless otherwise stated. Related dates, common shocks, overlapping control windows and the choice of contrasts can make it too optimistic. There is no independent confirmation in this scan.

## Build order

Run each named Python file in `research/d15/code/` in the order shown, after `common.py`. Detailed event definitions and date checks live beside the results.

| Topic | Programs | Further checks |
|---|---|---|
| 1 | t01_inputs.py → t01_calendar.py → t01_marks.py → t01_scan.py → t01_chart.py → t01_report.py | First-vintage payroll reconciliation, release clock, price return identities and separate gold comparison |
| 2 | t02_inputs.py → t02_report.py | Japanese bank holidays against the JGB calendar, MoF daily totals against quarterly disclosures, split-leg identity |
| 3 | t03_sources.py → t03_scan.py → t03_chart.py → t03_report.py → t03_check.py | Named volatility workbook overlaps, C32 reconstruction, annual holes and episode spacing |
| 4 | t04_inputs.py → t04_calendar.py → t04_rates.py → t04_scan.py → t04_chart.py | Needs T01 and T03. Prior to the first and last report, deferred-contract coverage and month-end sensitivity |
| 5 | t05_report.py | Calls t05_events.py and t05_scan.py after topics 1, 3 and 4. Separate goods release, forecast revision and first official GDP clocks |
| 6 | market.py → t06_search.py → t06_scan.py → t06_report.py | Pinned archive replay, manual reading list, complete ten-year low window, role, policy and FX comparisons |
| 7 | meetings.py → t07_freeze.py → t07_scan.py → t07_paths.py → t07_report.py | After market.py. Joint calendars, missing marks, two FX clocks, meeting and non-December controls |

Run `python "$D/code/check_priority.py"` after those builds. This independently samples the USDJPY minute files at 239 payroll timestamps, verifies the 2008 and 2019 shutdown lows, recomputes the S&P size counts, and checks 3,755 net-position and percentile pairs and 750 Fed-date rate changes at each tenor of the lookback against C12. The last observed payroll-day quote ends exactly at 17:00 on 207 dates, one minute earlier on 28 and two earlier on four. All 239 match the daily close. The check also injects a missing close and tests the early-close publication gate and the distance penalty.

Run `python "$D/code/check_growth.py"` to recalculate the pricing, GDPNow, statement and year-end counts from the output files alone.

## Cross-country prices and policy dates

[Receipts](../market_sources.csv) · [Series spans](../market_coverage.csv) · [22–28 Dec individual checks](../market_audit.csv) · [FX date comparisons](../market_fx_dates.csv) · [Meeting coverage by year](../market_meeting_audit.csv)

- **Clock.** A reference fixing is an available same-date public mark. Domestic closes and 17:00 New York can differ. Retain the original date of BIS XRU through 21 Dec. Where missing, use a cross from the two ECB euro references, then a Federal Reserve H.10 noon observation where available. The ECB publishes through 28 Dec, H.10 through 24 Dec. For offshore CNH the daily OANDA file runs through 10 Dec. An open at 17:00 New York belongs to the following local date.
- **Daily coverage.** Start with weekdays excluding 1 January and 25 December with at least four of GBP, JPY, CAD, CHF, AUD, EUR and SGD reported by BIS. For the unpublished tail require 22, 23, 24 and 28 Dec explicitly. The serial-high study uses a joint H.10 and BIS grid through 1999 to reflect historical US reporting holidays. Quoted days can include a domestic holiday. A single missing currency on an eligible date stays missing unless replaced with a second observation. No return or low uses a shorter path after deleting blanks.
- **Yahoo FX.** Take hourly bars ending in the same FX session no later than 17:00 New York, at most 16 hours old, with age shown. For seven currencies with long gaps, an older daily stamp was assigned to the previous weekday only after comparing against the same-session hourly panel. Median absolute deviations improve for all seven. The result of that comparison in 2025–26 cannot establish every older stamp. Omit VND single-day jumps over 7.5% which reverse to within 2.5% of the previous mark the next session. Topic 7 additionally checks six VND holes against separately dated daily quotes. Its own [grid report](../t07_coverage.csv) records the replacements.
- **Policy.** Use the pinned [C47 calendar](https://github.com/mayank201181/Claudemacrotrades/blob/615082a77a5d25da468872cf380563243a3119c9/research/c47_inputs/events.csv) for Asian dates. Direction follows the effective BIS policy instrument from the last print on days −8 through −2 to the last on +1 through +4, with unknowns for missing boundaries and the 19 Aug 2016 Indonesian series change. This distinguishes effective dates from announcement dates. For Korea, India and Thailand, check against and fill from actual TradingView decisions through the 26 Dec snapshot. No extrapolation of policy levels for 22–28 Dec. Taiwan has calendar dates only and Vietnam is absent.
- **Other countries.** Use Copom numbered meetings 55–273 from 2001, excluding duplicated or unnumbered earlier changes. Use Banxico notices from 2003, including earlier liquidity-target tightening or easing before the target-rate regime. Parse the Turkish decision date in each available meeting summary, separate from the publication day. Both June 2006 dates in the combined summary are retained. Direction before 2011 and across a skipped meeting is unknown. [Decision by decision](../market_meetings.csv) · [Construction](meetings.py).

The time of retrieval in the ledgers can postdate the close. Late reports of past events do not backfill a contemporary price. Some archives expose only a publication day or an updated historical series. The separate clock and coverage notes identify these limits.
