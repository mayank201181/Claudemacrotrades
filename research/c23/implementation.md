# C23 | Freeze and verification record

**The first run used 0.5 ATR, the full history and the final §8 basket and curve definition.** The accompanying 1 ATR run is descriptive. No outcomes had been computed with an earlier rule or a shorter sample. The definition changes all preceded the [protocol and analysis code commit](https://github.com/mayank201181/Claudemacrotrades/commit/c9d59794e7fd4b03017cfe95aefc56302177d946) at 10:43:31 UTC on 26 December 2026. Its parent is the owner’s [latest instruction commit](https://github.com/mayank201181/Claudemacrotrades/commit/be3c7fb71fc23030dc5058e19cb80cfe2740d904).

## Changes after the freeze

- A synthetic weekly report test originally asked for a Tuesday report on the 11 November 2025 holiday. It now uses the reporting week’s actual Monday date. The positions code and estimated release schedule did not change.
- The daily-versus-contract check gained separate header quote diagnostics. The post-freeze metals audit varies initialisation and treatment of valid ties only to reconcile the desk counts. Those diagnostics left the tapes, eligibility and rules intact.
- The descriptive trigger rows now also require both forward observations at each horizon for a paired comparison and all observations for the complete-panel comparison. The inferential calculation enforced paired availability from its first run. Raw unpaired rows remain available. Indicator-only rows now carry zero price-exit proxy count. The sensitivity table now counts its own proxy flags instead of leaving that field out.
- Added display fields, per-market comparators and durations, dated primary arms, monthly currency weights, stress-specific source and first case year, and regime context on secondary clocks. The extra currency table uses the same market-day populations and frozen weighting rules. Only the 18 pooled contrasts in [primary.csv](primary.csv) were tested. Both card build entry points now include the complete context.
- Before the metals correction, recomputed primary, placebo and period files matched the first run byte for byte for both margins where applicable. Secondary regime views left all existing card groups unchanged.

## 26 December 2026 · data correction requested after results

The original [published run](https://github.com/mayank201181/Claudemacrotrades/tree/4778297ddc7a40207b5a729ccc56be8eac90caad/research/c23) used estimated overnight links. The owner found a real drop on 30 October 2014 that the links took out. The [correction was recorded](https://github.com/mayank201181/Claudemacrotrades/commit/81b578dc351d80ed69ad218712e00a48905ea9f6) before repeating the work. See [the dated change](data_correction.md), [all 18 results both ways](primary_before_after.md) and [the signed case check](card_checks.md).

- Re-extracted both histories with raw gold, silver and copper fronts for changes and scale, leaving about one month of carry at a monthly switch. Brent kept the prior adjustment. Added same-date check columns, overnight flags, and exact-age benchmarks for the market on each card. Repaired a local flag name collision in the new Brent context table, covered by a two-stay regression test.
- [Checks against the original commit](code/correction.py) compare the unchanged columns of all five windows for every stay, both margins. All dates, ages, outside counts, end types, raw records, eligible days, and the rarity and hazard files match. [Saved fingerprints](before_correction/fingerprints.json) also cover card membership, rankings, active range ages, prior denominators and the interesting flags. Row-level metal comparisons include 2,644 observations across five windows at the main margin and 2,130 at one ATR.
- Both runs use the same timing shifts in the 18 primary contrasts. The wider margin has only descriptive comparisons. The largest effect change was 0.099 percentage points. The seasonal contrast at highs over ten sessions changed sign and moved from D to C. That was the only grade change. Each original arm count was retained.

## Reproducibility

- A separate checkout rebuilt the correction from cached provider responses in 14 minutes 46 seconds. All 96 generated results compared byte for byte, including 45 CSVs, 37 compressed tables, ten generated Markdown reports, three charts and `today.json`. The manually written notes, pre-correction inputs, earlier literature list and archived HTTP header evidence are outside this comparison. Reading the stay CSV with round-trip float precision removes a last-digit inconsistency previously seen in three after-exit summaries.
- The [standalone recount](code/audit/check_primary.py) recovered every primary comparison from the published dated entries, then p, q and grade from the shift results. Repeating it on the original revision also verified the identical sequence of 2,000 offsets. The [case check](code/audit/check_original.py) matched 1,448 market and class group counts, 15,998 prior case rows including oscillator clocks and both sampling windows, and the tags and identifiers on 207,014 regime rows and 13,380 views. The same observations recur across windows and views.
- The [switch audit](code/audit/check_rolls.py) converted the original Yahoo epochs independently in New York. It agreed on all 6,601 SI, 6,599 GC and 6,610 HG front closes from August 2000, and 4,831 Brent closes from July 2007. Recomputing both volatility scales and all five horizons on 32,739 metal dates including the 1975 London prefixes matched the [paired table](metals_move_check.csv.gz). Of 491 Brent observations repeated across class views, 82 crossed a large removed gap in at least one reported window.
- A new CPython 3.12.14 environment installed from [requirements](code/requirements.txt) passed 78 tests. All 25 daily-core tests also passed with site packages disabled. The [reproduction guide](README.md) includes the commands for a cache-free review and a full replay.

## Independent checks

| What was checked | Method | 0.5 ATR | 1 ATR |
|---|---|---:|---:|
| 170 included histories, from 1975 where available, [source manifest](data_sources.csv) | Hash and endpoint checks on every input. Recalculate true range, proxy flags and volatility | 1,446,281 sessions | 1,446,281 sessions |
| [Dated stays](stays.csv), all five windows, same panel | [Scalar sequence replay](code/verify_history.py) with direct strikes, censoring and first eligible entries | 114,519 | 90,709 |
| Valid signed moves from entry, last inside and confirmation, same panel | Independent 60-change windows and endpoint differences | 1,705,122 | 1,349,561 |
| [Candidate rows](primary_dates.csv.gz), including censored outcomes, same panel | Rebuild arm means, cluster sizes and paired coverage from dates | 35,829 | 32,206 |
| [Market comparisons](market_controls.csv.gz), same panel | Compare full weighted distributions against scalar normal and matched shares | 17,000 | 17,000 |
| [Sparse cells](thin.csv.gz), same panel | Count combinations independently. Check every date vector, sample size, move count and direction count | 193,653 | 198,931 |
| Exact probabilities in sparse cells, same panel | Every 977th row, all observed horizons, cross-check using SciPy binomial test from rounded inputs | 994 | 1,020 |
| [Timing placebos](placebo.csv.gz), same panel | [Direct modular reindexing](code/verify_results.py) compared with every FFT result. SciPy independently checks the 18 adjusted probabilities | 36,000 values | Outside family |

- [Full-history replay](history_checks.csv) and [1 ATR replay](one_atr/history_checks.csv) give the start year and sources for each market. The two margins reuse the same data. Do not treat them as separate histories.
- [Ten hand checks](card_checks.md) show exact entry and confirmation dates and all 40 subsequent moves, plus both paths for the additional silver example. Independent replay checks also covered the historical card dates, the [regime rows](regime_cases.csv.gz), seasonal flags, analogue endpoints and the [data receipts](input_receipts.csv). See [evidence timing](evidence_sources.md) and [source checks](sources.md) for where vintage precision is limited.
- Everything is measured through 24 December 2026. The study reads existing code, manifests and owner-supplied inputs elsewhere in the repository. Provider responses and temporary arrays stay outside the checkout. No SQL or live job changes are part of this research.
