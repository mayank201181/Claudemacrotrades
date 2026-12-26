# C23 | Freeze and verification record

**The first run used 0.5 ATR, the full history and the final §8 basket and curve definition.** The accompanying 1 ATR run is descriptive. No outcomes had been computed with an earlier rule or a shorter sample. The definition changes all preceded the [protocol and analysis code commit](https://github.com/mayank201181/Claudemacrotrades/commit/c9d59794e7fd4b03017cfe95aefc56302177d946) at 10:43:31 UTC on 26 December 2026. Its parent is the owner’s [latest instruction commit](https://github.com/mayank201181/Claudemacrotrades/commit/be3c7fb71fc23030dc5058e19cb80cfe2740d904).

## Changes after the freeze

- A synthetic weekly report test originally asked for a Tuesday report on the 11 November 2025 holiday. It now uses the reporting week’s actual Monday date. The positions code and estimated release schedule did not change.
- The daily-versus-contract check gained separate header quote diagnostics. The post-freeze metals audit varies initialisation and treatment of valid ties only to reconcile the desk counts. No tape, inclusion decision, calendar, roll, margin, test or primary sample was changed.
- The descriptive trigger rows now also require both forward observations at each horizon for a paired comparison and all observations for the complete-panel comparison. The inferential calculation enforced paired availability from its first run. Raw unpaired rows remain available. Indicator-only rows now carry zero price-exit proxy count. The sensitivity table now counts its own proxy flags instead of leaving that field out.
- Added display fields, per-market comparators and durations, dated primary arms, monthly currency weights, stress-specific source and first case year, and regime context on secondary clocks. The extra currency table uses the same market-day populations and frozen weighting rules. Only the 18 pooled contrasts in [primary.csv](primary.csv) were tested. Both card build entry points now include the complete context.
- The recomputed primary, placebo and period files matched the first run byte for byte for both margins where applicable. Secondary regime views left all existing card groups unchanged.

## Independent checks

| What was checked | Method | 0.5 ATR | 1 ATR |
|---|---|---:|---:|
| 170 included histories, from 1975 where available, [source manifest](data_sources.csv) | Hash and endpoint checks on every input. Recalculate true range, proxy flags and volatility | 1,446,281 sessions | 1,446,281 sessions |
| [Dated stays](stays.csv), all five windows, same panel | [Scalar sequence replay](code/verify_history.py) with direct strikes, censoring and first eligible entries | 114,519 | 90,709 |
| Valid signed moves from entry, last inside and confirmation, same panel | Independent 60-change windows and endpoint differences | 1,705,122 | 1,349,561 |
| [Candidate rows](primary_dates.csv.gz), including censored outcomes, same panel | Rebuild arm means, cluster sizes and paired coverage from dates | 35,829 | 32,206 |
| [Market comparisons](market_controls.csv.gz), same panel | Compare full weighted distributions against scalar normal and matched shares | 17,000 | 17,000 |
| [Sparse cells](thin.csv.gz), same panel | Count combinations independently. Check every date vector, sample size, move count and direction count | 193,682 | 198,943 |
| Exact probabilities in sparse cells, same panel | Every 977th row, all observed horizons, cross-check using SciPy binomial test from rounded inputs | 994 | 1,020 |
| [Timing placebos](placebo.csv.gz), same panel | [Direct modular reindexing](code/verify_results.py) compared with every FFT result. SciPy independently checks the 18 adjusted probabilities | 36,000 values | Outside family |

- [Full-history replay](history_checks.csv) and [1 ATR replay](one_atr/history_checks.csv) give the start year and sources for each market. The two margins reuse the same data. Do not treat them as separate histories.
- [Ten hand checks](card_checks.md) show exact entry and confirmation dates and all 40 subsequent moves. Independent replay checks also covered the historical card dates, the [regime rows](regime_cases.csv.gz), seasonal flags, analogue endpoints and the [data receipts](input_receipts.csv). See [evidence timing](evidence_sources.md) and [source checks](sources.md) for where vintage precision is limited.
- Everything is measured through 24 December 2026. The only files used outside the C23 folder in the repository are existing code, manifests and owner-supplied inputs. No SQL or live job changes are part of this research.
