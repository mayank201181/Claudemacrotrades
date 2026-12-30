# C51 · Announced official FX programmes

[Five-line result and charts](verdict.md) · [Filterable inventory](inventory.csv) · [Scope and independent check](completeness.md) · [Design fixed before prices](frozen.md)

The population is dated announcements, including changes of pace. A mandate, an implementing notice and an extension can refer to the same money. The 579 pre-price rows in [programmes.csv](programmes.csv) include exclusions, pauses and the current holdout. The timing study starts with 93 scheduled rows. Norway's separate change study starts with 167 monthly changes. Use the `n` column in [tests.csv](tests.csv) for the number of distinct dates actually measured.

**Two vintages.** [Inventory](inventory.csv) joins the latest dated evidence to all four windows for 624 unique IDs. It takes 540 unaltered records and 84 [archive records](archive_programmes.csv). The 39 marked `revisited` have both accounts side by side in the original file. The remaining 45 are marked `added`. Only pre-price fields entered the tests. The [archive notes](evidence/archive_notes.md) identify changed dates, suspended programmes and residual gaps.

Filter `inventory.csv` by currency. Each row uses one vintage for terms and outcomes. `frozen_sample` and `frozen_tests` identify how the original was classified and which test windows it contributed to before any later discoveries. The eight returns are signed to the programme level. See [Norway](norway.csv) for the separate change-sign tests. Use [events](events.csv) for the exact graded sample.

## Reproduction

Run in a checkout of this revision from the repository root. Python 3.12.14 on Linux was used. `C51_HOME` must be an absolute directory outside the checkout. Give each build its own cache, or rerun in the same cache **after** the previous process exits. Raw responses, copied loader modules and the independent working directory remain there.

```bash
export C51_HOME=/workspace/scratch/c51
export MPLCONFIGDIR="$C51_HOME/mpl"
export OPENBLAS_NUM_THREADS=1
python3.12 -m venv "$C51_HOME/venv"
source "$C51_HOME/venv/bin/activate"
python -m pip install -r research/c51/requirements.txt

# Only if the four historical objects are missing locally. No branch switch.
git fetch --no-tags origin 5ebdd803ee0c5f39d6aea6764f5180e471320acc b4c4555ac7683de6496729f564091696234231bc 9565b1ed99593c02856414964d0bfcf63778697b 67229f64175e53949064ba67393f031543ee02de

# One initial public download, or substitute the --offline command below with a populated cache.
python -m research.c51.run
python -m research.c51.run --offline
python -m research.c51.audit --raw
python -m pytest -q research/c51
```

- `run` checks that a design has been committed and verifies the canonical input before acquisition and after enrichment. It produces the numbered analyses in order. `audit` reconciles the saved results and writes the coverage, case list and research metadata. `--raw` also replays the independent calculations and cross-checks the December quotes. Without raw files, `python -m research.c51.audit` checks the committed tables against one another and the independent summary.
- The base was `185fdff5bb341f5155bea20ec61d61da073ba4df`. Main supplies C13's `_ny_closes`, `technicals.feeds.fx_closed`, the Dukascopy checks and CFTC clock code. [acquire.py](acquire.py) extracts only the C25 FX loader and the C24 design, fetch and COT modules with `git show`. C25 reads the C18 source pins. C24 uses the C23 contract map and release calendar. [design.py](design.py) holds the four revisions in fetch order. The [codex-inputs tree](https://github.com/mayank201181/Claudemacrotrades/tree/7347b50e9ea982b251341c058608c93cbc1b2d0a) contained no dated SEK surface or replacement notice library.
- The manual evidence is a fixed input, including official texts, issuer reprints, translations, reported times, schedule terms, actual sale totals and later disclosures. Replaying never asks a search engine to reselect cases. The pre-price commit is `9c3b8271bae83ee79a6773c66d7b9944ae4e12ca`. [list.sha256](evidence/list.sha256) covers all fields preceding `sample`, serialized with the CSV header, UTF-8 and LF. Replacing an original field invalidates the run. A new release or revised price history calls for a new vintage.
- [retrievals.csv](retrievals.csv) gives public URLs, UTC collection times, response digests and available spans for the numerical data. HTTP success alone does not imply usable observations. Check [coverage](coverage.csv), [initial issues](evidence/first_run_issues.csv) and [replay gaps](unavailable.csv). Some feeds roll their histories or revise them. An online refresh can differ from the original, especially the final hourly bars, the physical oil assessment and current-year CFTC vintages. Use the original cache for an exact replay. The repository contains no raw price history.

Optional source checks, independent of any return calculation

```bash
python -m research.c51.evidence.prepare_norway --out "$C51_HOME/notices.csv"
python -m research.c51.evidence.verify_rbi research/c51/evidence/rbi_evidence.csv research/c51/programmes.csv
python -m research.c51.evidence.speeches "$C51_HOME/speeches"
```

The Norway parser also accepts `--api PATH` for the unmodified Norwegian export. RBI verification uses curl and a pinned public transcription mirror, or `--cache DIR` with body-hash-named files. The BIS checker validates 28 annual zip files against the [speech manifest](evidence/bis_archives.csv). The latest annual archive can grow.

## Reading the evidence

| File or field | Meaning |
|---|---|
| [Prior work](prior_research.csv) | Paper, study or repository, link, sample, result and comparison. Only the comparison was completed after pricing. |
| `id`, `parent_id`, `programme_role`, `kind` | One dated mandate, step, schedule or distinct leg. Linked schedules can overlap. Avoid adding caps, implementation and replenishment to each other. |
| `news`, `hour`, `zone`, `time_basis`, `news_ny` | Local dateline, time and its quality, then the first NY session closing after it. Scheduled hours, proxy timestamps and bounds are labelled. An absent hour remains uncertain. |
| `start`, `end`, `plan_end` | First execution date or identified proxy, reported end, then the horizon used in the tests. Suspensions never shorten the original window. Check `horizon_basis`, `start_status` and the term dates for later confirmations. |
| `sign`, `daily_m`, `pace_ccy` | +1 means demand for the domestic currency, −1 means supply, zero means no signed level. Pace is a magnitude in millions. The text distinguishes fixed flows, ranges, auction amounts, maxima and estimates. Norway's separate change sign follows `delta_nok_m`. |
| `original`, `source`, `sentence` | Issuer wording includes preserved copies and reprints. A “no” marks an official series, retrospective reconstruction or secondary lead. A source sentence can support fewer fields than the whole row. Check additional links, basis and notes. |
| [Screens](screens.csv) | Additional proposals, interventions, financing and policy mandates screened, with reasons, including the SNB, RBNZ, RBA, CNB, UK Treasury, Korean NPS and Japan's GPIF. |
| [Later notices](evidence/recovered_notices.csv) · [Additional screens](evidence/archive_screens.csv) | Pinned at `ace6863e` before replaying the later evidence. [Four stages](archive_stages.csv), [reported endpoints](archive_reported_ends.csv) and [features](archive_features.csv) follow the original definitions. The `_archive_only` suffix isolates descriptive single-market summaries and thin cases. |
| [Norway](evidence/norway_notes.md) · [Latin America](evidence/latam_notes.md) · [Sweden](evidence/sweden_terms.csv) | Country provenance. See also the [RBI evidence](evidence/rbi_evidence.csv), [forward auctions](evidence/turkey_forwards.csv) and [calendar](evidence/calendar.csv). |

**Turnover.** The BIS [triennial turnover file](https://data.bis.org/static/bulk/WS_DER_OTC_TOV_csv_col.zip) gives global, net-net, currency-against-all daily USD millions. Use spot and outright forwards only, instruments B and E, leg 2 TO1. `prior_pct` uses the latest strictly earlier survey, `same_year_pct` the start year and `news_year_pct` the publication year. Values are in percentage points. A 0.10 reading means one tenth of one percent. No interpolation or substitution of domestic-desk turnover for the currency. The [2019](https://www.bis.org/publications/commentary-otc-derivatives/statistics-rpfx19-fx-annex.pdf), [2022](https://www.bis.org/publications/commentary-otc-derivatives/statistics-rpfx22-fx-annex.pdf) and [2025](https://www.bis.org/publications/commentary-otc-derivatives/statistics-rpfx25-fx-annex.pdf) annexes do not resolve all missing instrument splits. `fx_conversion_date` records the lagged mark. With no dated news, a pre-start conversion is descriptive only.

## Clock audit

[clocks.csv](clocks.csv) compares a vendor's observation dated *d* with the second source on weekdays *d−1*, *d* and *d+1*. Keep only the common intersection of all three comparisons. The metric is median absolute log price difference in bp. Identify a minimum only with at least 20 common dates. A smaller previous-day error warns that a daily label can move the result by a session.

| Examined against reference | Common | Previous | Same | Next |
|---|---:|---:|---:|---:|
| Yahoo daily EURUSD vs OANDA | 5,585 | 5.53 | 18.62 | 39.31 |
| Yahoo daily USDNOK vs OANDA | 5,585 | 9.21 | 27.24 | 55.57 |
| Yahoo daily USDSEK vs OANDA | 5,579 | 8.79 | 25.96 | 52.72 |
| OANDA direct EURSEK vs USD legs | 5,617 | 23.40 | 0.23 | 23.43 |
| OANDA direct EURNOK vs USD legs | 5,617 | 27.63 | 0.34 | 27.66 |

- Yahoo **daily** FX is confined to that audit. Active Yahoo **hourly** closes agree best on the same date with Dukascopy for all three USD legs above. The main hierarchy is OANDA from 2005 through November 2026, active Dukascopy then active Yahoo hours, with C25 early-minute and synchronous Nordic cross checks. All FX legs in [coverage.csv](coverage.csv) share 17:00 New York, including DST changes. No previous-day FX fill.
- European rate observations precede the US equity close. ECB 10y convergence yields are full-month means, used only as retrospective context. BIS policy rates use effective dates. ACWI is the US-listed adjusted close, normally 16:00 New York, then FX at 17:00. The EIA European Brent physical assessment is a dated outcome with later public reporting. It is excluded from control selection and pre-event states. No futures price is used. [rolls.csv](rolls.csv) has a header and zero rows. CFTC positions are contract counts with publication lags.
- A missing New York close cannot be supplied by an untimed fix. [fix_diagnostic.csv](fix_diagnostic.csv) keeps post-start BIS reference-rate checks segregated from the entire test family. The intraday exercise uses the **hour containing** a release on direct EUR bids. Its endpoints and bid side differ from those in the main NY calculation.

## Reading the outcomes

Positive `gross_bp` is the move with the programme. `quoted_pair_bp` and `eur_nok_bp` use market quote direction. `z` divides by a lagged normal day at entry. `mean_score` also deducts the round trip and divides by √sessions. `worst_bp` is the lowest signed cumulative close including the entry. It can miss an intraday loss. `worst_close_bp` in an aggregate is the worst **terminal** outcome. Individual stages each pay a round trip and should not be added.

| Question | Tables |
|---|---|
| Which windows worked? | [tests](tests.csv) contains the 18 pooled rows and two time splits. Grades and the three plain-language fields belong to the pooled rows. [events](events.csv) is the underlying set. `exNO_` reuses it with NOK removed. [controls](controls.csv) contains each earlier match. |
| What was excluded? | [stages](stages.csv) has five windows including the fixed-20 diagnostic, for both portfolios and all 579 records. [stage coverage](stage_coverage.csv) reconciles the four planned windows, by market. Simultaneous tickets collapse across countries only after this step. |
| What explains the patterns? | [features](features.csv), [position coverage](position_coverage.csv) and [drivers](drivers.csv) include unknowns. [markets](markets.csv), [thin](thin.csv) and [pooled cases](cases.csv) retain sparse comparisons. The coin calculation assumes independent signs. The primary inference uses common date shifts. |
| What if assumptions change? | [sensitivity](sensitivity.csv), [alternative windows](alternative_windows.csv), [reported ends](reported_ends.csv), [costs](costs.csv) and [spread checks](spreads.csv). Only the frozen family receives grades. |
| Sweden and Norway | [Swedish history](sweden.csv), [components](nordic_components.csv), [Norway windows](norway.csv), [groups](norway_groups.csv), [shorter controls](norway_control_cut.csv), [release hours](release_hours.csv) and [hourly summary](norway_hours.csv). |
| What is priced to date? | [today](today.json), [current quotes as changes](current.csv), [cross-checks](current_audit.csv), [elapsed cases](elapsed.csv) and [comparisons](elapsed_summary.csv). The cutoff is the last common NY close. Future dates carry confirmation or estimate labels. |

The [research metadata](codex_research.json) refer to the 17 ex-Norway basket starts. `base_rate` is the share of dates on which the **mean** of the matched paths cleared costs, 6/17. The event analogue is 10/17. The 12/17 in the headline is a gross directional count.
