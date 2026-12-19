# C13 forward-return research

[Study](study.md) · [Current rows](coverage.csv) · [Statistics](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c13-forward-research/research/c13/forward_table.csv) · [Markets](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c13-forward-research/research/c13/mapping.csv) · [Events](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c13-forward-research/research/c13/events.csv) · [Excursions](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c13-forward-research/research/c13/excursions.csv) · [Joint events](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c13-forward-research/research/c13/joint_events.csv)

## Reading one row

Use `coverage.csv` to find an observation in the pinned public editions. Each outcome has a `cell`.
Match that number in `forward_table.csv` for all three horizons. The desk list in this file is the
published edition. New desk builds apply the two-seat rule before adding forward statistics. The
scanner and moves can contribute events even when none survives the combined desk ranking.

The first outcome supplies the compact comparison and the five-day desk suffix. Countries
defaults to local FX (DXY for the US) and Hybrid to the joint move. The disclosure lets
you switch to the local equity index or 10y yield, where applicable, or either Hybrid leg.
Changing that market affects only the open grid. The 2d / 5d / 10d choice applies to the
whole table and persists across tabs. A zero count displays “No matches” and leaves the
desk text unchanged.

An observation belongs to exactly one band, based on the displayed C11 score. Lower bounds are
inclusive and upper bounds exclusive, except 100 belongs to the last band. The five requested bands
are 60–75, 75–90, 90–95, 95–99 and 99–100. A separate `<60` bucket covers lower-ranked rows that can
still appear on a tab. No widening, borrowing a neighbouring band or silently substituting the entire
history on a sparse cell.

- Each cell pools instruments with the same tab, study or metric, signal, direction, outcome role,
  quote unit and band. A Technicals metric includes its frame. CFTC uses participant group.
  Countries includes the indicator and print vs three-month change. Hybrid separates joint,
  excess-joint and correlation signals. A single market can contribute a small fraction of its
  **row type**. An uncovered market can still show the pooled sample in the same unit.
- `mapping.csv` maps a published ID and instrument to a fixed outcome tape, with its source, units,
  first and last dates, session count and qualifications. A missing tape contributes no observations.
  For Hybrid, join `joint_events.csv` on `event` for the tenor in sessions and the two leg mappings
  (`map_a` and `map_b`). The same pair can change anchor, side and strike over time. Sides are +1
  for up and −1 for down. Strikes are threshold changes in each leg's mapped unit. Joint outcomes
  use the intersection of leg calendars. A zero threshold leaves the percentage of strike
  undefined, so only the individual legs can contribute on those dates.
- `events.csv` contains one retained, measurable outcome per record. Join `map` to the market map and
  `cell` to the statistics. `obs_date` is the signal's reference date, `entry_date` the eligible close
  date, and `bar_utc` the actual H4 cut where applicable. `r2/r5/r10` are signed endpoint changes in
  the mapped units. `excursions.csv` shares the unique `event` identifier. Its raw excursions use the
  same unit and horizon. Only derived values are exported. Event, map and cell identifiers are
  local to one rebuild.
- In `forward_table.csv` unqualified returns are in horizon σ. Columns ending in `_raw` are percent,
  bp or percent of paired strike. `share_up` is 100 × up / n. Flats count in n only. `q25/q75`
  and `worst` refer to terminal returns. Worst means the largest return against the indicated side,
  so a low signal uses the maximum market return. `hits` counts Hybrid observations where both
  signed moves reached their respective strike at the horizon. `entry_dates` counts distinct
  dates in the cell. A large cross-sectional count can represent very few separate episodes.
- `base_*` describes all eligible daily starts in the same instruments and entry years. Each
  instrument-year contributes once per cell and horizon, irrespective of how many signals it
  produced. For joint outcomes the instrument also includes the two signed strikes. The base
  uses the same risk and calendar checks, with overlapping unconditional starts. `first_*` and
  `second_*` split the ordered event sample at the middle observation, moving all ties on that
  date into the second half. The split is descriptive.

## Clocks, units and signs

The candidate stream freezes the native C11 selection before the outcome code reads future closes.
Within each source and instrument, keep the first signal and suppress the next nine trading sessions
across **all** studies, directions and bands. Technicals D, W and H4 share one clock. If several
signals qualify on the same market date, intraday alerts come first in bar order and ties use the
strongest score. Use the C11 `x.instrument` identifier. Countries usually keys a country and an
indicator together, with common identifiers for repeated FX fixes and FAO. Parallel targets
use their own session calendars. An unordered Hybrid pair shares a lock across tenors and signs.
Different signals can share market returns. For instance, several national consumption series
can each point to EUR/USD on the same date.

Use a completed observation close, or the first available session after a known release or an assumed
publication delay. A dated target can roll to its next observed close by at most seven calendar days.
H4 needs an exact session and enters at the completed four-hour bar. A horizon ends h observed
market sessions after entry. Reject risk or forward windows spanning a gap over 14 calendar days.
A recent event can have a 2d result and no 5d or 10d result. Blank means unavailable.
Daily markets close at different local times. The comparison uses dated observations, even if
one leg has already settled by the time the second leg closes. This matters particularly for
Hybrid and scanner PAIR_DIV. The change from those two closes can differ from an executable
return after seeing both. Same-day US Treasury observations use the day's indicative quote.

- Let `R(t,j)` be the change from entry to close j. Prices use `100 × (Pj − Pt) / |Pt|`, including
  the negative April 2020 WTI settlement. Yields use bp differences. The tiny rounding step on
  bp deltas removes floating-point dust on flat curve spreads.
- `sd60` is the sample standard deviation of the last 60 completed one-day changes through the
  entry close, with denominator 59. H4 stops at the prior daily close. Require 60 valid changes
  and nonzero volatility. Divide each event's raw return and both excursions by `sd60 × √h`
  **before** aggregating. The ratio of two pooled medians would give a different statistic.
- Up/down counts and terminal returns always use the outcome's own quote. Positive side means
  high, surge or an upward transition. Negative means low, drop or a downward transition.
  For side `s`, MFE is `max(0, s × R(t,j))` and MAE is `min(0, s × R(t,j))` over j = 1…h.
  Both figures are medians across events. This measures subsequent daily closes only. Intraday
  extremes and the potentially earlier settlement of the H4 entry session are excluded.
- `direction=0` means **up is favourable by convention**. Examples include Analogs match metrics,
  ADX strength, range compression, neutral event flags and composite VIX flips. Explicit directional
  crosses retain their votes. TM1 bond transitions are converted to yield direction.
- A sample under 20 is `thin`. Otherwise the read is `nothing` for direction-free signals or a
  median inside the matched unconditional σ interquartile range. Outside it, the sign of the
  median against the indicated direction gives `continuation` or `reversal`. The website carries
  this word in the tooltip, counts and both half medians. Only the research CSV carries the
  unconditional figures.

## Reconstruction by source

| Source | What enters and what can differ from an archived screen |
| --- | --- |
| CFTC | Merge the public chart and CFTC futures-only releases, including semiweekly observations. Score the native winning group. Wait for the public release and a tradable settlement. Known delays, shutdowns and unavailable first prints are handled in `cftc.py`. FX is long the CFTC currency, with exact reciprocals where required. Futures or ETF price proxies are itemised in the map. |
| Trend | TL1 state changes and TM1 transitions use completed prefixes. Up to 1,260 prior sessions and completed NY bids can give different ranks from shorter vendor charts. The release clock for lagged yields is shared with Analogs. A new FLIP carries the signed transition. For the old edition, the dated TL1 states identify recoveries such as −2 to −1. |
| Technicals | Use the live study, event catalogue, family and winner rules, with the relevant D, W or NY-grid H4 history. Spot FX uses NY 17:00. Genuine zero-range settlements still count as sessions. A bar without verified intraday ranges cannot supply a range study. |
| Analogs | Rebuild the 120-session reference on each eligible day. Compare to the same weekday's prior weekly matches only. Matched historical continuations have to be complete before the reference window. No projected credit or basket history. |
| Countries | Rebuild the dated comparisons from the current vintage. Require matching public inputs and a verified endpoint for supplements. Use the local currency long vs USD, or DXY for US indicators, and the local equity index. Add 10y bp for rates, money and credit. FAO food maps to DBA. Indicator direction is arithmetic in each reported outcome quote. |
| Hybrid | Refit strikes on matured windows at each cutoff, then run the 1Y scorer, top 200 plus 40 related, before the pair cooldown. Measure legs in price or yield units. Each leg's strike direction defines its favourable excursion. For the joint move, divide each signed change by its own positive threshold and take 100 × the smaller ratio. At 100 both hit. Use the fixed contract on 60 prior daily changes for joint σ. The minimum can be structurally negative. |
| Scanner and moves | Preserve the source flags and daily caps. PAIR_DIV follows the first quoted leg. Scanner CFTC uses the displayed price convention. The moves replay uses completed closes, with no archived second-fetch receipt or contract-selection log. A forming UTC crypto day cannot qualify at the NY cut. |

The public close books are the first source. OHLC-dependent studies also use official curves, verified
hourly bids or Yahoo exchange candles. Dated H.10 and ECB reference fixes are separate proxies on
selected uncovered FX pairs, never substituted into a NY-close study. Price tapes can differ on
holiday, roll and local closing conventions. Where a Fed H.10 fix **generates** a Hybrid reading,
use the latest common observation from the weekly batch and wait for the first common close
after the release day. A fix used only as a subsequent FX outcome is dated at
the fixing. Japan, UK, ECB and RBA official observations use their
publication calendars where applicable. Countries uses explicit **assumed** lags in `countries.clock`
when the original release instant is unavailable, including 75 days for most monthly data, 120 days
for slower monthly families, 180 days for quarterly data and 270 days for quarterly credit. Current
vintages may contain revisions. This cannot recreate a historical first-release database.

Two price checks apply before scoring and measuring paths. CPER drops a flat, zero-volume
ETF candle if its close moves over 20% from the preceding accepted close. This removes
4 December 2014 and 2 February 2015. JSE All Share drops a close more than tenfold away
from its trailing median and ignores a tenfold intraday range. This removes the 23 July 2025
close and retains the next close while dropping its corrupted low from range studies.
Neither check reads a later price.

## Sources wanted

Nine primary rows in the pinned tabs have no five-day observations. France’s 10y spread to
Bunds and Malaysia’s retail petrol price lack verified histories. India’s two TIC flow changes
and Taiwan’s port cargo drop had no prior qualifying readings in the 75–90 band. The four
Technicals groups had candidates before spacing. There were 10 for USDINR weekly 5/35,
one for USDCNY daily Donchian 55, 17 for copper weekly MACD and two for TWD 5y weekly
Bollinger. None survived the shared ten-session rule. All 36 tab rows scoring below 60 had at least
20 five-day observations. See [the pinned coverage](coverage.csv).

The map records missing daily series and unverified signal histories. A blank outcome or a
short rolling window stays visible. The main gaps in the December edition are as follows.

- Daily 10y sovereign closes outside Australia, the euro area AAA curve, Japan, the UK and the US.
  In particular, the Bundesbank BBSSY series is needed for Bunds, the US–Germany spread and the
  French spread input. The Frankfurt fixing and euro-area AAA curve have different exposures.
  Monthly OECD rates can reconstruct a monthly indicator but cannot measure daily paths.
- Verified cash closes for SET, PSEi and FTSE China A50, the actual ICE MOVE series, MNB HUF swaps
  and the 15 DTCC swap histories. Yahoo supplied no usable daily series for those indices and
  the MOVE identifier failed the desk's instrument check. The CSI 300 and Hang Seng Tech have
  shorter coverage from complete intraday grids. Stooq required access or a challenge. Yahoo
  search returned HTTP 429. No access challenges were followed.
- An exact daily three-month SOFR price history. Yahoo SR3 had no usable daily observations.
  ZQ is a fed funds contract with different tenor and basis. The map lists the other equity,
  volatility and commodity price proxies. Returns exclude dividends, fees and FX carry.
- Original publication timestamps and first prints, especially Malaysia's petrol price and
  FAO food. The latter has a DBA mapping but lacks a verified signal history. FRED returned
  HTTP 503, the Bank of England's SONIA request returned 403, and Cboe's VIX file redirected
  (307). The affected historical inputs remain absent unless a separate public series matched
  the dashboard checks.
- Longer public close books for 20 FX crosses and pairs in Analogs, including USD/THB and USD/TWD.
  These had too little history to yield a measured event. Scanner and moves also lack a dated
  log of the second fetch and the contract chosen on each historical run.
- Other unavailable country publishers included `api.statistiken.bundesbank.de`, `cpx.cbc.gov.tw`,
  `data.bnm.gov.my`, `data.snb.ch`, `olinda.bcb.gov.br`, `ppac.gov.in`, `rbnz.govt.nz`,
  `storage.data.gov.my`, `tablebuilder.singstat.gov.sg`, `vipmbr.cpc.com.tw`, `www.bankofcanada.ca`,
  `www.chinamoney.org.cn`, `www.fao.org`, `www.ndc.gov.tw` and `www.rbi.org.in`.

## Reproduce and refresh

Linux, Python 3.12, a C++17 compiler and the repo's public data providers are required for a rebuild.
Use a new working directory outside the checkout. Public branch inputs for this study are pinned
in [editions.json](editions.json). External publishers can revise history and retained hourly windows
roll. Remote data branches can also prune old commits. The committed CSVs support a local audit
without downloads.

```sh
python -m pip install -r research/c13/requirements.txt
python -m research.c13.verify
python -m research.c13.rank
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m research.c13.build --work /tmp/c13-study --as-of 2026-12-16 --pins research/c13/editions.json
python -m research.c13.verify /tmp/c13-study/results
python -m research.c13.rank /tmp/c13-study/results
```

`--measure-only` reuses saved same-cutoff replay streams under the specified work directory.
Omit `--pins` and `--as-of` for a new edition. The first Sunday job builds in temporary storage.
Only `results/forward_table.json` enters `attention-data`. The publisher rejects future dates,
an older edition, a missing source or a loss of more than one quarter of any tab's five-day history.
The daily desk publisher preserves the table while replacing its two files. On the main-branch
jobs, readers prefer the newest valid dated aggregate between that branch and the committed fallback.
An unavailable table leaves the C11 ranking and row jumps intact.

The live `fwd` field contains `as_of, band, role, unit, direction, h2, h5, h10` plus the 5d defaults
`n, read` and optional `others` for additional targets. Each horizon includes `n, up, down, share_up,
mean, median, mfe, mae`, the four raw estimates, `first_n, first_med, second_med, read` and joint
`hits` where applicable. The packed field order is defined by `attention.forward.PACKED`.
An absent cell expands to a thin sample with zero counts and null estimates.

## After similar by volatility regime

The monthly replay also splits each populated cell by the two independent
[Analogs volatility states](../../analogs/README.md#after-each-match). It
reuses the hash-checked VIX and Treasury par 10y books captured by C13.
The comparison uses the strictly previous US session, with separate trailing
three-year terciles for VIX and 21-session realised volatility of 10y yield
changes. The conditioning date is the public signal day **before** rolling
entry over a holiday. For both CFTC sources this means the estimated
release day. For a 4H bar, the cut is also bounded by the New York date of
the completed bar, even if its exchange session label is ahead. Hybrid
uses the first common session on which C13 ranks the pair. That can be later
than the release date of a lagged input.

The split is descriptive. It never enters the score, selection, spacing,
direction or continuation/reversal label. For each outcome role and horizon
the panel shows n and the median signed terminal return in horizon σ.
The six buckets refer to calm/mid/stress for each axis separately. An unknown
state reduces only that axis’s classified n. The pooled comparison still uses
all measurable paths. Horizons missing even one required close never enter
their bucket. Dates and venue-specific session counts identify the last usable inputs,
which can lag the monthly table cutoff.

The optional `fwd.regimes` holds `observed` source dates and `paths` in 2, 5, 10
session order. Each horizon stores six interleaved count/median pairs, VIX
first, then rates. An empty bucket holds `[0, null]`. The replay logs
`public_day`, `vix_tercile`, and `rates_tercile` in temporary event files so
`research.c13.verify` can recompute the splits. No source prices are added.
Older tables keep their pooled comparisons. The next regular monthly build
creates the optional aggregate. If it does not fit the existing reader limit
the publication keeps the original aggregate and reports that omission.

## Offline publication checks

For the browser tests, set `PUBLIC` to a directory of **complete** public snapshots, named
`cftc`, `trend`, `technicals`, `technicals-h4`, `countries`, `analogs`, `hybrid` and `attention`.
Use the corresponding commits in `editions.json`. Set `WORK` to a separate temporary directory.
The check copies those editions, verifies the publications and rebuilds the six-tab desk at
the recorded timestamp. The two stand-alone feeds have no public sidecars. Their replays and
the original combined desk observations are covered in the research tables.

```sh
python -m pytest --import-mode=importlib tests/test_c11_*.py tests/test_c13_*.py tests/test_hybrid_attention.py
python -m research.c13.check_editions "$PUBLIC" "$WORK/editions"
npm ci --prefix tests
npm install --prefix tests --no-save --package-lock=false playwright@1.62.1
tests/node_modules/.bin/playwright install chromium
node tests/c11_attention.test.cjs
node tests/c13_attention.test.cjs
node tests/c11_attention_browser.cjs "$PUBLIC" "$WORK/editions" "$WORK/c11"
node tests/c13_attention_browser.cjs "$WORK/editions" "$WORK/c13"
```

> The large CSVs (events, excursions, joint events, forward table, mapping; ~150 MB) stay on branch `astra/c13-forward-research` and are not merged to main. The site and jobs read `attention-data/forward_table.json`.
