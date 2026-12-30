# D14 · Audit and reproduction

[Scan](../stands_out.md) · [Forward windows](../window.md) · [Nearest examples](../nearest.md) · [Coverage and sources wanted](../completeness.md) · [Dated checks](../tables/validation.csv) · [Receipt index](../tables/source_receipts.csv)

## Verify the published results

Run from `research/d14` in the repository. The offline check uses the Python 3.12 standard library. Redrawing needs pandas, NumPy and Matplotlib. No network access is used by these four commands.

```sh
python3 -B code/verify.py
python3 -B code/charts.py
python3 -B code/matches.py
python3 -B code/coverage.py
```

- [verify.py](verify.py) compares the task file to the requested SHA-256, checks CSV shape, recomputes a headline for each topic from its dated records, checks clock ordering, disclosure lag, nearest ranks, complete paths, year-end arithmetic, chart headers, local links and digest fields. It verifies the recorded counts against the [validation table](../tables/validation.csv). The original main revision was `b6efcb91ac675fd4ab9645bc52fb9753e946f843`. The task file must still be that version. Use `--data --write` to regenerate the counts after a data rebuild.
- [charts.py](charts.py) reads only the published tables. Optional arguments are one or more topic numbers. [coverage.py](coverage.py) assembles the shared disclosures and the twelve reviewed `NN_check.tsv` files.
- The validation counts are labelled observations across instruments and horizons. One date may carry several labels. These counts are neither unique events nor independent observations. The nearest-set counts include only nonempty common-panel groups. Some topic-specific tables cover additional outcomes, horizons or instruments.

## Clocks and measurement

- Price cutoff **25 Dec 2026** inclusive. The [series register](../tables/market_dates.csv) records input clocks, last dates, counts, nulls and the 22–25 Dec check. Separate calendars and source notes in each topic identify missing stretches. Later policy or service notices only inform the forward calendar. The [shared public receipts](../tables/source_receipts.csv) give URL, UTC time, byte count and SHA-256. Topic source files supplement that list. [Unavailable inputs](../tables/sources_unavailable.csv) includes failed shared requests. The [coverage register](../completeness.md#sources-wanted) also identifies official sources that were inaccessible or lacked usable histories.
- For dated shocks, D0 is the first eligible local closing mark. Start at the preceding close. +1 and +2 are cumulative through one and two further sessions unless marked as separate legs. For episodes use the qualifying close through the fifth, tenth or twentieth following session as specified. For CFETS, d0, d4 and d19 refer to the first, fifth and twentieth subsequent NY closes from the observation-date mark. Longer windows around dated news are background, **not caused by the event**.
- Release windows use the completed bar at the release boundary, then exact +30 and +60 endpoints where available. The futures 15:00 NY reference coincides with +60 for a 14:00 announcement. Exact, coarse and daily fallback observations are identified separately. The next close is suppressed beyond two calendar days. [Claims](../topics/01.md) use actual less consensus and a trailing dispersion for each survey, excluding the current value. [Minutes](../topics/08.md) use a disclosed language comparison without numerical surprise scores.
- [Bar clocks](clocks.py) date New York FX by the completed 17:00 bar, with a dealer archive then hourly marks. [USDTWD for restrictions](markets.py) uses hourly New York closes from 2 Jan 2025. In 486 comparisons, changes in the daily label correlated 0.930 with the previous weekday and 0.027 with the same label. The earlier daily series is shifted one weekday back, still approximate. Other studies use the ECB reference or Fed H.10 noon rate and document the relevant splice. The C12 supplement uses the displayed quote. Several local-currency and peer panels invert or rebase it explicitly.
- An explicit blank is retained. [Paths](paths.py) require all slots from start to endpoint, with no consecutive gap over 12 calendar days. Session and exchange checks flag absent dates separately. Proxy holidays and unreported historical omissions remain limitations. Returns in percent compound, yield changes in bp add. The last December observation on that market is the split mark. A December month-end start has a zero first leg. Longer deal paths split at each turn. Separate turn files show leg dates, including lookbacks. Medians across different paths need not compound.

## Prior conditions

The [C12 implementation](https://github.com/mayank201181/Claudemacrotrades/tree/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code) supplies the state conventions and CFTC release calendar. See [states.py](states.py) and [condition.py](condition.py).

- Historical state ends one completed mark before the event or qualifying close. Common controls include 5- and 21-mark changes, signs against trailing 50 and 200 means, US two-year yield changes over 5 and 21 observations, and 20-return volatility divided by the median over the preceding 252 volatilities. Rate moves use differences in bp. All source legs must be present. Topic 10 also provides domestic front-end states. Current or prospective targets carry their own dates. Some historical-only series have no current target.
- The latest usable CFTC Traders in Financial Futures report uses futures-only leveraged fund longs less shorts. Weekly change requires observations 5–9 days apart. Three-year midrank requires at least 52 observations. The 21 December position was published on 23 December. Earlier local fixes use information available by the previous US date. A missing mapping stays blank. Check contract direction before comparing to USD/local or a cross.
- Each `NN_splits.csv` reports n, positive count and median for the selected group, the full comparable-date base and the same-state base. Absolute medians are separate. Zero is never positive. The reference column specifies the pool. For 01 and 08, intraday splits also show ordinary releases, all releases with the same state and ordinary releases with the same state on each row. Specialized panels match more closely on instrument, length, calendar or event type. Those are the headline comparisons. Thin-case chance is a binomial tail at the stated frequency, purely descriptive. Shared days, recurring policy cycles and simultaneous markets invalidate literal independence.
- For each asset, `NN_targets.csv` gives the comparison state. `NN_state_paths.csv` gives dated reactions and December legs. `NN_formation_turns.csv` covers cross-year 5- and 21-observation lookbacks. `NN_prior_nearest.csv` ranks **before** requiring forward prices. `NN_nearest.csv` shows the closest cases with all indicated horizons observed. Five matches are returned when available. C12 averages squared standardized distances within momentum, trend, yield, volatility and positioning, then across available blocks. Missing entries incur a unit penalty. Require at least three matched blocks. No return direction or magnitude enters the ranking.
- Topic-specific tables include intraday results for claims and minutes, direct ratio recovery for chips, option marks for volatility, intervention and macro states for FX, auction comparisons, local yields, relative currency legs and a same-instrument pool for year-end lows. Use the links in [coverage](../completeness.md).

## Rebuilding the research panels

The committed tables are the reproducible snapshot. The large raw downloads are excluded. Full regeneration additionally needs the original public bytes listed in receipt files, relevant git objects and Python packages. Live calendars, vendor corrections and archive availability can change. The manually reviewed news and policy ledgers are inputs. Do not regenerate a selection by searching on the outcome.

[window.py](window.py) checks the Treasury and Fed timestamps, calendars and US cash endpoints against the published source records. [positions.py](positions.py) recomputes the public TFF snapshot from existing contract mappings. [matches.py](matches.py) composes the selected dated paths and prior moves from the published files.

This run used Python 3.12, pandas 2.2.3, NumPy 2.3.5, SciPy 1.17, Matplotlib 3.10.8, PyArrow 27, lxml 6.1, requests 2.32, xlrd, openpyxl, exchange_calendars 4.13.4 and pdftotext. Cache paths are inside the ignored `.work/` directory. [common.py](common.py) checks URL and checksum on cached reads. [receipts.py](receipts.py) rechecks the shared cache. Source-specific checks are separate.

The read-only git inputs include C12 above, [C33 intraday pins](https://github.com/mayank201181/Claudemacrotrades/tree/b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba/research/c33), [C29 deals](https://github.com/mayank201181/Claudemacrotrades/tree/85e0eaee1f104a1478f2aaca121d048fb825d427/research/c29), [C54 policy actions](https://github.com/mayank201181/Claudemacrotrades/tree/392f7abc1493ba43be4a78aa095e8f3039d9786c/research/c54), [D12 minutes](https://github.com/mayank201181/Claudemacrotrades/tree/4cda3f50f4bffda443337e70f429acc256d8f292/research/d12) and the [26 Dec survey snapshot](https://github.com/mayank201181/Claudemacrotrades/tree/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys). Source scripts specify full pins. The archived and modern price panels never join returns across vendors by silently dropping an intervening blank.

The table gives the order within each topic. Names refer to Python files under this directory without the .py suffix. Run `python3 -B code/condition.py N` for each topic number N between the two columns. The two freeze scripts for topics 04 and 12 need their saved venue calendars. Topic 05 uses topic 08's publication calendar.

| Topic | Source checks, fixed selections and primary paths | Further tables and checks after shared states |
|---|---|---|
| 01 | t01_calendar, t01_current, t01_reactions, t01_scan | t01_state, t01_intake |
| 02 | t02 with the policy and response ledgers | t02_audit, optionally with archived source directory |
| 03 | t03_sources and t03 with the dated ledger | Shipment, open and buyback tables in t03 |
| 04 | t04_verify, t04_freeze, t04_gaps, t04_links, t04_layers | t04_states, t04_turns, t04_checks |
| 05 | t05_exchange or saved closures, t05_freeze | t05, t05_expiry, t05_states, t05_verify |
| 06 | t06_freeze, t06 | t06_check |
| 07 | t07_grid, t07_sources, t07 | Fix, policy and clock checks in t07 |
| 08 | t08_inputs, t08_calendar, t08_read, t08_quotes | t08_stats |
| 09 | t09_sources, t09_list, t09_auction, t09_marks | t09_stats |
| 10 | t10_freeze, t10_rates, t10_plan, t10 | t10_check |
| 11 | t11_freeze, t11 | t11_check |
| 12 | venues or saved closures, t12_freeze, t12 | t12_state, t12_check |

For a fresh common-state pass over the existing ledgers, the command is `python3 -B code/condition.py 1 2 3 4 5 6 7 8 9 10 11 12`. The source audit and retrieval files differ from the offline checks. Never replace an exceptional or missing source with a guessed print.
