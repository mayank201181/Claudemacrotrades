# D14b | Confirmation run · 28 December 2026

[Verdicts and tables](verdicts.md) · [Coverage by test](completeness.md) · [Record for ingestion](codex_research.json) · [Precommitted rules](protocol.md)

D14 examined twelve topics, each with many splits. These three findings were selected afterward. No finding clears the within-topic search and joint false-discovery thresholds. The [brief](../../astra_tasks/D14b_confirm_2026-12-28.md) fixes the events, directions and maximum horizons.

## What to open

| Item | Main inputs and dated observations | Tests and paths |
|---|---|---|
| 1 · Two-year auctions | [Sale register](tables/1_coupon.csv), [US rates](tables/1_us_sales.csv), [D14 replication](tables/1_d14_replay.csv), [December sessions](tables/1_december.csv) | [Matches](tables/1_matches_all_moves.csv), [grid](tables/1_fragility.csv), [TU and cash](tables/1_paths.csv), [dealer marks](tables/1_asia.csv), [chance](tables/1_chance.csv) |
| 2 · FX | [Monthly panel](tables/2_panel.csv), [constituents](tables/2_members.csv), [years](tables/2_years.csv), [D14 clock](tables/2_lag_years.csv), [early calendar](tables/2_h10_check.csv) | [Matches](tables/2_matches.csv), [grid](tables/2_fragility.csv), [five fixes](tables/2_paths.csv), [scales](tables/2_path_scales.csv), [carry](tables/2_funding_years.csv), [chance](tables/2_chance.csv) |
| 3 · Fed minutes | [Every release and asset](tables/3_minutes.csv), [other hours and days](tables/3_controls.csv), [European releases](tables/3_foreign.csv), [dealer quotes](tables/3_dealer.csv) | [Matched pairs](tables/3_matched.csv), [grid](tables/3_fragility.csv), [28 hike cases](tables/3_hike_paths.csv), [chance](tables/3_chance.csv) |

- **Units.** Rates in the auction ledgers are percent levels or yield changes in bp. TU concession columns measured in ticks use a constant 1/256 price point throughout. One such unit is 0.390625 bp of par. Positive concession means price down. Minutes use signed price changes in points, or bp of entry price. The latter differ slightly from bp of par. FX columns are percent returns or percentage-point contributions.
- **Clocks.** New York time governs the US events. Reference FX fixes vary by currency and history. The final DXY close can be later. Files beginning with `2_lag_` retain the original earlier US dollar clock. The unsuffixed item 2 tables use the stated final-close condition. Missing numerical fields indicate unavailable or inapplicable data. True zeroes count as zeroes.
- **Turn and roll.** A year-crossing rate move adds its December and January bp legs. For returns, multiply their gross factors. FX starts at the last local December fixing, making the first spot leg zero. Financing can accrue before 31 December. No primary US event or scored next-session comparison crosses the year. Continuous futures lack delivery identifiers, so the independent roll mapping stays separate from the intraday prices.
- **Scoring.** Count one US sale per week and tenor, one FX basket per month and one minutes release per asset. The primary hit counts use gross signs. Excursions and net endpoints deduct the stated charge once. Weekly calendars, related comparisons and multiple currencies do not create extra votes. The [three p-values](tables/joint.csv) use the conservative larger search p where two nulls apply.

## Verify locally without network access

From the repository root on this branch, with Python 3.12, NumPy, pandas and SciPy installed, run the following.

```bash
cd research/d14b
python -B code/verify.py
```

The checks use only checked-in files. They rederive the sale week counts, validate the all-move assignment, reconstruct FX baskets and the 80 grid cells per clock, check split-leg and path arithmetic, recompute minutes classifications and all 48 size cells, and independently check the raw randomization tails. They also verify the three grades, JSON schema, chart dimensions, Markdown links and CSV shapes. The exact univariate checks do not reproduce the maximum-statistic simulation. The full replay below does. With the original retrieval cache present, `python -B code/verify.py --sources` also compares the cached response bytes with their SHA-256 receipts, including the 176 Treasury documents.

## Audit trail

1. Fetched main `629ee4e89aa65de798f75177de2ae10b26e0c3cc` and checked the brief's SHA-256 against `6410004482925b2e8bea73551ec72fd7c1b93f1a75edf311b20f2aee08e895ac` before reading it.
2. [D14](https://github.com/mayank201181/Claudemacrotrades/tree/22ca15b480eb0335e13619b2680cf48082cf42a1/research/d14) supplies the original calendars, markets, prices, state screens, formation and response code. Its pinned public input revision is `7347b50e9ea982b251341c058608c93cbc1b2d0a`. The additional source files are public. The input branch has no intraday TU archive. A second fetch confirmed the same task digest at main `81f6751`. The later D14 tip `4f4c2fa` adds ordinary comparison columns, calendar material and presentation changes. The source tables and analytical functions consumed here are unchanged.
3. [b6d2ade](https://github.com/mayank201181/Claudemacrotrades/commit/b6d2ade664333aa099f02793ee65b31e81fe3a6b) fixed the protocol and analytical programs before the calculations. The first results commit, [1345eef](https://github.com/mayank201181/Claudemacrotrades/commit/1345eef09b18b9f44846015d97f87ed3471473d3), contains item 1 and its D verdict. Items 2 and 3 were evaluated after that commit.
4. The following source checks were committed before their supplemental runs. They did not replace a frozen test. `e85df59` adds unscheduled Fed moves and the pre-1986 blank-fixing calendar. `a9d32ff` covers missing FX funding inputs. `a63f0d2` adds older high–low scales and restored-calendar paths. See [FX rules](code/fx_rules.md) and [minutes mechanics](code/minreadme.md).
5. The minutes code now uses the exact 23:00:00 mark in the independent contract panel. It excludes bond holidays with no prints on either source, flags substitute scales and rounds very small residuals at break-even on net paths. Original signed hits, eligibility, shuffles, fragility and grades did not change. The [refunding audit](tables/3_treasury_audit.csv) and [October timestamp checks](tables/3_october_clock.csv) add source evidence only. The [Treasury publication timestamp](tables/1_cash_quote.csv) and refreshed [March futures price](tables/1_quote.csv) are separate from the historical calculations.

## Source replay

From the repository root, the sequence below reconstructs the analytical files when the vintage inputs remain accessible. Use a separate checkout to preserve this snapshot. Tested with Python 3.12, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, Matplotlib 3.10.8 and PyArrow 27.0.0, plus Git, tar, system time zones and Poppler's `pdftotext`. The chart and computation scripts run headlessly. All caches below are local to this directory.

```bash
set -e
git fetch origin astra/d14-daily-20261228 codex-inputs
git cat-file -e 22ca15b480eb0335e13619b2680cf48082cf42a1^{commit}
cd research/d14b
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$PWD/.cache/mpl"
python code/archive.py
python code/sale_inputs.py
python code/sale.py
python code/sale_fed.py
python code/sale_snapshot.py
python code/fx_inputs.py
python code/fx.py
python code/fx_calendar.py
python code/fx_early_paths.py
python code/fx_carry.py
python code/fx_ranges.py
python code/fx_plot.py
python code/minutes.py --fetch
python code/minutes.py
python code/minplot.py
python code/minmetadata.py
python code/decision.py
python code/verify.py
```

### Limits on exact re-creation

- [Archive pins](tables/1_sources.csv) include two public mirrors of US auction results and a FRED DGS2 archive. The [retrieval log](tables/1_receipts.csv) preserves failed direct FRED calls. Prices were compared against the Fed H.15 release and Treasury daily curves. Public auction registers and TreasuryDirect notices come from the pinned mirrors and D14. Some original official sites were outside the permitted source list.
- [FX receipts](tables/2_sources.csv), [funding receipts](tables/2_funding_sources.csv), [historical bid candles](tables/2_duka_sources.csv) and [minutes receipts](tables/3_sources.csv) distinguish source copies from derived rows. Time-limited downloads may expire. Yahoo supplies only a rolling intraday history. The two quote tickers are dated snapshots. The refresh option in [sale_snapshot.py](code/sale_snapshot.py) is restricted to the run date. No later quote should replace the archived mark.
- The source replay reuses downloaded files under `.cache/` when present. Later official releases, revised prices, changes in remote metadata or vendor limits can prevent an exact refetch. The CSV ledgers preserve the measured cases, matches and counts for offline inspection. The written report, coverage register and JSON are reviewed snapshots.
