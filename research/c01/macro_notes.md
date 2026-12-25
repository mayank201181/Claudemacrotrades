# Event time and source coverage

The strategy joins on `available_utc`. The monthly `reference` is the first calendar day of the observation month. `release` identifies the publication or, for the older CLI snapshots, the end of the publication month. File timestamps and retrieval times do not set historical eligibility.

| Input | Entries including warm-up | First eligible UTC date | Last eligible UTC date | Gaps and precision |
|---|---:|---|---|---|
| US CLI | 303 | 2001-02-01 | 2026-12-01 | Two exact ties |
| OECD total CLI | 257 | 2001-02-01 | 2023-01-01 | One tie. Aggregate publication ended |
| US CPI | 335 | 1999-02-19 | 2026-12-10 | One correction event and two undefined changes |
| Fed | 228 | 1999-05-18 | 2026-12-09 | 79 target changes and 149 unchanged decisions |

## Growth

* [OECD Short-term economic statistics revisions](https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/USA+OECD.M.LI_AA...?format=csvfile&startPeriod=1998-01) supplies the amplitude-adjusted monthly CLI as published in each edition. For each newly reported latest month, take its level less the level three months earlier **in that same first available edition**. Require all four reference months. No later revision replaces the observed change. The initial snapshot contributes only its latest observation.
* The archive identifies the edition month. The conservative clock is midnight UTC following the later of the edition month and the calendar month after the reference month. This can delay an observation that was released earlier in the month. No gap is bridged with a more recent edition of history. A zero change remains unclassified.
* For the two last eligible observations, [US](https://fred.stlouisfed.org/series/USALOLITOAASTSAM) and [OECD total](https://fred.stlouisfed.org/series/OECDLOLITOAASTSAM), `day_FRED_update` records the distributor's update date. [Release evidence](macro_current_dates.csv) also checks the less rounded three-month changes. The archive's rounded changes and conservative clock govern eligibility. The aggregate ends with the November 2022 observation. It expires under the 100-day rule.
* A newer US observation falls inside the full-month lag. [OECD's dataflow metadata](https://sdmx.oecd.org/public/rest/dataflow/OECD.SDD.STES/DSD_STES@DF_CLI/4.1?references=all) and [update page](https://www.oecd.org/en/data/datasets/oecd-composite-leading-indicators-clis.html) date this publication. The private `released_not_usable.csv` isolates it from the study.

## Inflation

* [BLS CPI-U, all items, US city average, unadjusted](https://data.bls.gov/timeseries/CUUR0000SA0?years_option=all_years) supplies the index. For reference month m calculate `100 × (I[m]/I[m−12] − I[m−6]/I[m−18])`. The [BLS correction policy](https://www.bls.gov/opub/hom/cpi/presentation.htm) treats unadjusted CPI-U as final when issued, subject to error corrections. No comprehensive ALFRED first-print value panel was obtained.
* [ALFRED release 10](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=10), [BLS historical dates](https://www.bls.gov/bls/histreleasedates.pdf) and the [current schedule](https://www.bls.gov/schedule/news_release/cpi.htm) anchor publication dates. Releases use 08:30 New York. ALFRED includes some separate seasonal-factor updates. For the early duplicate days the BLS history identifies the CPI release. For later duplicate February dates use the full January publication, checked against [historical timestamps](https://raw.githubusercontent.com/shilewenuw/FileHost/master/cpi.csv) and [BLS archive pages](https://www.bls.gov/bls/news-release/cpi.htm). The historical timestamp list is a cross-check only.
* For the [2000 correction](https://www.asc.ohio-state.edu/mcculloch.2/ts/revision.htm), the eight original BLS announcements supply the first prints until the correction was announced. Apply the correction at New York day-end because the exact time was unavailable. The [source register](macro_evidence.csv) identifies each release.
* BLS reports October 2025 as unavailable. No announcement is manufactured. April and October 2026 therefore have no computable change. Each missing change explicitly clears the classification until the next eligible release.

## Fed cycle

* [Current FOMC records](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) and [historical records](https://www.federalreserve.gov/monetarypolicy/fomc_historical.htm) identify the statements. Use the published article dateline. One URL's digits disagree with the [dated statement](https://www.federalreserve.gov/newsevents/press/monetary/20070618a.htm). Published embargo times exist for 90 included decisions. For the other 138, “For immediate release” supplies a day only, so 16:00 New York is an explicit conservative proxy. Earlier intraday availability may be lost.
* Reconcile each upper target change against the [Board's target table](https://www.federalreserve.gov/monetarypolicy/openmarket.htm) and [archive](https://www.federalreserve.gov/monetarypolicy/openmarket_archive.htm). All moves match the published basis points. The effective date coincides with 46 announcements and follows 33 by one day. Record the decision at its announcement. Include extraordinary rate changes. Exclude six other statements with neither a meeting decision nor a target change.

## Reproduction

Run from the repository root, with a private directory for the source bytes.

```sh
python research/c01/macro.py --root /workspace/work/c01/macro --mode fetch
python research/c01/macro.py --root /workspace/work/c01/macro --mode replay
python research/c01/macro_audit.py --root /workspace/work/c01/macro
```

* `macro_probe.py` and `macro_clock.py` preserve source discovery and the statement timing audit. The direct FRED and ALFRED probes returned HTTP 503 gateway resets. Exa's indexed public text supplied the CPI documents, release calendar and latest eligible CLI update receipts. [Evidence](macro_evidence.csv) hashes each captured response, so several URLs can share a checksum. The BLS and ALFRED entries are excerpts of the named public documents. Complete raw price histories and web responses stay outside Git.
* `macro_calendar.py` parses the archived text. Its `--root` points at the raw directory. Use `--list exceptions` and `--list january` for the archived announcement URLs. The files named in the evidence register are UTF-8 text responses, with the ALFRED list and BLS historical release table in one response. The index and correction note share another. Use `--output` and `--cli-dates` to regenerate the two derived ledgers.
* A fresh checkout without those archived responses uses the [derived CPI changes and timestamps](macro_cpi_events.csv) and [CLI release receipts](macro_current_dates.csv). Upstream pages can change. The original run and two clean macro replays used the captured responses. The audit checks the 269 private source hashes, regenerates the CPI ledger, verifies all monthly comparison legs and announcement lags and compares the six output tables byte for byte. It requires the original archive.
