# C26 · New York, Asia and the next western session

Start with [the five findings](verdict.md), [today's screen](today.json) and [the completion and audit record](completeness.md). The design and code were [frozen](frozen.md) before any event results. All prices stay outside this directory. The latest New York close is 24 December 2026. The historical panel admits known Asian observations through 25 December. Only the snapshot stops at 17:00 New York on the 24th.

## Find a result

| File | What to read |
|---|---|
| [pairs.csv](pairs.csv) | 10 New York sources × 22 eastern markets × full, through 2018 and from 2019. Includes all requested combinations. Each observation count belongs to its own window. |
| [west.csv](west.csv) | All 72 main western windows, including two without a usable forecast. Raw sign follows the source without fitting. Mean beta and its positive fraction cover all shock dates with a fitted slope, even if the response is missing. |
| [coverage.csv](coverage.csv) | Maps integer `pid` to source, target, window, kind, inclusion group and counts. Includes alternate clocks. `n_open` means a calibrated opening gap in the east and a calibrated session in the west. |
| [tests.csv](tests.csv) · [pools.csv](pools.csv) | Full graded family and the subset pooled across all targets. E.g. `160.day.all`, `161.day.all` and `east.direct.ALL.day.all` are the Nasdaq–Nikkei print, 10:00 check and pooled Asian day. |
| [events.csv.gz](events.csv.gz) · [holiday_dates.csv.gz](holiday_dates.csv.gz) | Source and receipt dates, z, forecast, residual, outcomes, news and first crossing. The second file expands each delayed or multiple-session receipt. Join on `pid` plus `event` = `source_date`. |
| [responses.csv.gz](responses.csv.gz) · [convergence.csv.gz](convergence.csv.gz) | Per-pair eastern accounting by state and period. Include small cells, uncalibrated observations and counts even where a grade is unavailable. |
| [absorption.csv](absorption.csv) · [late.csv](late.csv) · [rank_stability.csv](rank_stability.csv) | Same-path opening shares, target ranks and common-market Spearman coefficients. Missing ranks reflect the pre-set count or total-move floor. |
| [gap_pools.csv](gap_pools.csv) · [synchronous.csv](synchronous.csv) | First crossing, both legs' contributions, ending miss and the separate same-hours Singapore check. |
| [first_hour.csv](first_hour.csv) · [hour_pairs.csv](hour_pairs.csv) · [fx_clock.csv](fx_clock.csv) · [source_clock.csv](source_clock.csv) | Paired delayed index checks, three FX timestamps and a decomposition of cash equity reversals. `first_hour.csv` covers the available direct, proxy and par source clocks. Its “all hours” rows include unmatched dates. |
| [payoffs.csv](payoffs.csv) · [drop_classes.csv](drop_classes.csv) · [thin.csv](thin.csv) | Net quantiles and conditional win/loss sizes for scored single-market sessions, exclusions on either side of each pool, and 3–9-date single-market graded samples in each period. |
| [universe.csv](universe.csv) · [markets.csv](markets.csv) · [retrievals.csv.gz](retrievals.csv.gz) | One daily inventory line per name, all 144 data series with exact coverage and clocks, and the public download manifest with UTC times and SHA-256. The hash in markets is of the normalized local file. |
| [costs.csv](costs.csv) · [roll_days.csv](roll_days.csv) · [news_sources.csv](news_sources.csv) | Round trips, reference instruments and units, dates and type of roll exclusions, and archive coverage by country and source. |
| [blind_reconciliation.csv](blind_reconciliation.csv) | Independent calculations against the published event ledger, including differences before display rounding. |

The largest CSVs exceed GitHub's preview allowance. Standard gzip readers open the compressed tables. `NaN` or a blank means missing, uncalibrated, censored or inapplicable. Zero counts and zero outcomes retain their numerical meaning.

## Clocks in order

One New York date maps to the first **strictly later** eastern session. In the other direction use the same date or next eligible western date. Local zones move with daylight saving time. A weekday delay or more than one source session carries a flag. The event date is the largest absolute source z in the closure. The forecast uses the sum of **all** source z values during the closure. An unobserved needed z invalidates the forecast. Scheduled missing prints stay missing.

| Market | Local clock and ordering |
|---|---|
| US 5Y, 10Y, 30Y | Cboe Treasury indices 08:20–15:00 New York normally, with vendor short-day labels. Close before regular US equity close. Only 10Y is an event source. |
| US 2Y | Treasury par assessment near 15:30 New York, allowed until 18:00 for availability. A separate close-to-close relationship. On the earliest Sydney opens the release bound can coincide with the opening. No pre-open execution claim. The TU/ZT sensitivity ends at 15:00 New York. |
| S&P 500, SOX, Nasdaq 100, Russell 2000 | 09:30–16:00 New York, with half-days. S&P 500, SOX and Nasdaq 100 are sources. Use screened cash openings. |
| VIX and MOVE | VIX regular open to Cboe close, normally 16:15 New York, to 14 April 2016. Use 09:00 where modern hourly marks exist. No standardized NY VIX shock between 15 April 2016 and 10 April 2024. Both regime levels enter only on a later date. |
| Brent, copper, gold | NY windows begin 08:00 and end 14:00, 13:00 and 16:00 respectively, capped at 13:00 on US equity half-days. Dukascopy CFDs for the first two, spot for gold. True front-future intraday comparisons stay separate. |
| WTI, US natural gas, TTF, silver and the three daily commodity checks | Dated futures bars with a 17:00 New York availability convention. Not used to order moves within the western day. |
| EUR, JPY, GBP, CHF, AUD, NZD, CAD, SEK, NOK, CNH, SGD, MXN, ZAR and DXY | 17:00 New York is 05:00 or 06:00 the following day in Singapore. Six synchronous legs give DXY. Exact Dukascopy BID hours. Only JPY, AUD, CNH and SGD contribute to the three-mark FX calculation. THB uses the two Singapore marks. |
| KRW, TWD, INR, MYR, THB, IDR, PHP and BRL | Active observed NY 17:00 marks where present. No use of a daily Yahoo FX candle for any return in the tests. Domestic and regional clocks are distinct below. BRL is inventory only. |
| ASX 200 and Australia 10Y | Sydney cash opens from 10:00, staggered, and closes by 16:15. The RBA assessment is published weekly with a lag. Allow ten receiving sessions before using prior outcomes in estimation or controls. |
| Nikkei, TOPIX and Japan 10Y | Tokyo cash 09:00 to 15:00, then 15:30 from 5 November 2024. MoF 15:00 assessment is released at 09:30 next business day. Allow two receiving sessions. JGB futures separately approximate 09:00–15:00 Tokyo using an inferred UK archive clock. |
| KOSPI and USD/KRW | Seoul open 09:00 ordinarily, domestic close 15:00 and 15:30 since August 2016. BOK ECOS opening and regular closing fields, no use of a later overnight extension. |
| TAIEX and USD/TWD | Taipei cash 09:00–13:30. Quoted currency opening to the 16:00 domestic close. The 09:xx Economic Daily and CNA dispatches follow the actual open. [Checks](twd_open_checks.csv) verify 353 dispatches against prior closes on 267 days, including 67 with both sources. |
| CSI 300, Hang Seng, HSCEI | 09:30–15:00 Shanghai and 09:30–16:10 Hong Kong including auction, 10:00 Hong Kong opening before March 2011. |
| STI, JCI, Nifty | Singapore cash 09:00–17:05, Jakarta 09:00–16:15, India usually 09:15–15:30 with earlier historical conventions. |
| USD/JPY, USD/CNH, USD/AUD, USD/SGD, USD/THB | 08:00–17:00 Singapore, corresponding to 00:00–09:00 UTC. DXY, gold and the S&P, Brent and copper CFDs have the same Singapore window for simultaneous revaluation only. |
| USD/MYR, USD/INR | BNM 09:00 and 17:00 Kuala Lumpur references after the peg. RBI interbank opening and closing fields in Mumbai. Indian hours vary, e.g. 10:00–14:00 from April 2020 and 09:00–15:30 from April 2022. Details in markets. |
| USD/IDR, USD/PHP | CBC 16:00 Taipei observations give regional daily responses only. Separate Yahoo local hours and synthetic BNM crosses have no verified domestic venue. No claim about the onshore opening. |
| DAX, Euro Stoxx 50, FTSE 100, Germany 2Y/10Y, UK 10Y | Exchange closes by about 17:40/17:50 central Europe and 16:35 London before regular New York cash close. German fitted bonds and BoE par curves are dated inventory, with no verified intraday sequencing. The Bund response uses the separate timed CFD. |
| Bovespa | São Paulo cash, seasonal close convention up to 18:00 local. Inventory only. No ordering assumption versus the New York cash close. |

**West after Asia.** Start Europe at 08:00 London for Tokyo, Seoul and JGB, 10:00 after Hong Kong and 11:00 after Singapore FX. Each Asian source has closed before its corresponding European window begins. Europe ends at 09:00 New York, except US 10Y at 08:00. The US 10Y then uses the Cboe window. US cash equities start 09:30. The preceding S&P window is a CFD. DXY and USD/AUD run 09:00–17:00 New York, copper 09:00–13:00 and the Bund CFD 09:00 New York to 22:00 Frankfurt. Windows are distinct. The interval before the first European observation is outside the measured response.

## Reading the estimates

- Returns are log price changes or yield differences in bp. FX is always foreign currency per dollar. Negative log returns on fixed-income futures align them with rising yields. A unit is 1.2533 times the prior 21 absolute moves averaged over complete sessions, floored as in [costs](costs.csv). The local target scale uses the preceding close-to-close history, liquid FX uses prior NY 17:00 closes and western windows use their own history.
- `shock` is the largest signed shock by absolute value. `x` is the combined shock. `pred` equals `beta × x` with a slope from the prior 250 completed valid pairs, including an intercept in estimation. A fit spanning over 550 days is excluded. `side` is the predicted sign. `raw_*` uses the anchor shock sign instead. A calibrated gap and day use `side`. The event ledger gives actual signed moves before alignment. Only add or compare legs on common paths.
- `next1` and `next5` run from the receiving close. `after` runs from the opening print through D+4, `after5` to D+5. `open_to_close` describes the gross sign. `day_weak` and `five_weak` flag small samples or weak denominators. An opening fraction is a ratio of means. Negative values or values above one can occur. A strong offset can make the denominator very small.
- `direct` omits source and target proxies, regional and unverified clocks, delayed checks and daily source changes. `timed` adds timed proxies. `par` is US 2Y daily. `future` is an intraday front contract. `daily` as a lane is an alternate daily source, while `daily` as a kind is a target tape. `local` and `kl` are sensitivity panels. Official yield targets have only `close`, `close_next` and `close_next5` tests.
- The [public news sources](news_sources.csv) identify major releases and policy dates. `news` is retrospective. `known` uses the prior day's C14 schedule or a release strictly before the opening. Values are 1 for flagged, 0 for monitored without a flag and −1 for insufficient coverage. Negative status needs both monitored schedules or at least three dates over 90 days, with one in the prior 40. No release surprise enters.
- `residual` = observed gap minus forecast. For large misses and broken links, positive outcomes point toward closing it. `first_cross` is 1 for an eastern checkpoint, 2 for a source checkpoint, 0 for no observed closure through D+5 and blank if censored or unavailable. `when` is zero at the first local close, a half-step for an intervening source mark and an integer at later local closes. `fixed_target5` measures where the target alone ends versus the initial forecast.
- `target_part` and `source_part` are contributions in target units, including the original beta on the source leg. In convergence tables `source5` averages this translated source contribution. The graded `*_source` legs and `source5_net` instead measure source returns in source units after charging source costs where applicable. `source_clock.csv` splits the original cash-source change at the next available cash open on paired dates. Neither component receives a new test. The first mark precedes detection of the miss.
- `tests.csv` uses each outcome's actual endpoint. For `to18` it must finish before 2019. For `from19` the source date must be in 2019 or later. For eastern response and convergence summaries the common early cutoff is D+5. For ranks and absorption it is D+4. Full results include straddlers.
- `hit` is the fraction of positive net date means. `paired_net` and `matched` are the two sides on the subset with eligible controls. Their difference is `edge`. For `paired_hit` and `matched_hit` the fraction of wins is computed across observations within date and then averaged across dates on that same subset. Controls use the prior five eligible completed ordinary dates at most, in the same period and state, matching source sign, tested direction, condition and target volatility. Details and the 1,095-day limit are in the freeze.
- `p` uses a common 2,000-draw circular timing null, with nonzero weekday shifts within years. `mean_null_n` records the average available dates after shifting. `q` adjusts the entire eligible family by Benjamini–Hochberg in each period. `fdr` needs at least 20 dates plus both full and early q at or below 10%. `both` needs positive net on at least 10 dates in each period. `beats` needs positive net and matched advantage on at least 10 and half of all dates. A requires all three gates, B two. Fewer than ten dates or nonpositive net caps the grade at C. Reversed gross sign takes precedence as D.
- Fees use the greater of the assumed minimum and 2.5 times the [25 December 2026 one-way comparison](https://raw.githubusercontent.com/robcarver17/reports/7ec0e3598dcb89d045ccdbcaad73734541370c95/Costs_report), rounded up to 0.1 bp with duration conversion for yields. This is a uniform ex-post stress. Opening gaps and unsplit first closes are observed information and incur no fee. A forward leg incurs one round trip, or one per separate intraday-only source re-entry. These estimates exclude unavailable liquidity and actual execution constraints.
- `drop_best` removes each test's two largest annual contributions to total signed net, `drop_crises` removes 2008 and 2020 together, `no_carry` excludes carried observations. Asset exclusions remove both sides. A single pair disappears when either member's class is removed. Thin rows store pipe-separated arrays in identical order. `p_fair_sign` is a two-sided fair-coin reference and `p_shift_period` is the timing placebo. These small samples establish no proof.

## Reproduction

A lightweight check of the published tables needs no downloads. Run from the repository root with Python 3.12 and the [pinned dependencies](requirements.txt).

```sh
python -m pytest -q -p no:cacheprovider research/c26
python research/c26/validate.py
```

For a full replay use this checkout, the main-tree helpers from `c662d83`, the public calendar object pinned in `news.py` and an external work directory. The shell script intentionally writes all output to the work directory. It will not overwrite the published tables.

```sh
git fetch origin codex-inputs
export C26_WORK="$(mktemp -d /tmp/c26.XXXXXXXX)"
python3.12 -m venv "$C26_WORK/venv"
. "$C26_WORK/venv/bin/activate"
python -m pip install -r research/c26/requirements.txt
bash research/c26/reproduce.sh
```

- The original run cached dated responses in `raw/` and the C13 hourly extracts in `c13/` under an external work directory. An exact rebuild needs those original responses. Public endpoints can revise history, Yahoo's 729-day window rolls, and static pins or the independent hourly digest can deliberately stop a changed replay. [Retrievals](retrievals.csv.gz) provide identifiers and hashes without redistributing price histories.
- In an existing cache, `public.py` checks each response against its sidecar digest on read. `reproduce.sh` builds validated bars, the test records, shared placebo paths, scores and descriptive outputs. `independent.py` reads raw equity payloads and the public cost report without importing any study module. `validate.py DIRECTORY --blind` reruns it in a fresh process against the same original public downloads.
- Reused main's C13 price checks, C14 calendar and pins, analogs rate and roll helpers and hybrid FX guards. Adapted clock, corroboration and source handling from the C19 (`eba8be1`), C20 (`0f2aefc`) and C23 (`b4c4555`) draft code. The C18 dollar study (`5ebdd80`) was also inspected. Historical draft results were not imported.
