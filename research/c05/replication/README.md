# C05 Technicals replication

The baseline publisher and independent calculation agreed on **every A51 reading, state, current flag, duration, text and confluence field** and every A49 live marker, age and risk multiple on identical inputs. [Per-field differences](max_diffs.csv) separate that replay from the direct comparison with the public release at 2026-12-14T22:10:34.311753+00:00.

## Identical-input replay

Recomputed 23 A51 studies and 552 A49 rule-direction-timeframe combinations over 60 full trailing observations per instrument. This gives 117 daily and 103 weekly series. The replay uses the last available native observations through each published cutoff, including stale series, and simulates a fresh functional release on every prefix.

| Group | Daily cuts | Weekly cuts |
|---|---:|---:|
| Commodities | 480 | 480 |
| FX Asia/EM | 1,800 | 960 |
| FX G10 | 2,760 | 2,760 |
| Indices | 1,140 | 1,140 |
| Metals | 60 | 60 |
| Rates | 780 | 780 |

- **Differences.** 25 of 22,261,200 comparisons differ at public precision. 13,905,831 have observations on both sides. Missingness differs on 0. Counts include individual flags and whole flag lists, so they are dependent checks.
- **Tie verification.** Exact ranks support the publisher for 2 A49 bandwidth rank differences. The other 23 differences are repeated weekly 5/35 cross-down ages off by one bar. A whole-bp comparison on US2Y30Y resolves the 2024-05-17 tie in the publisher's favour. Separately, the exact calculation finds 4 ranks where both floating implementations split a tie. Largest impact 0.96 percentile points. No squeeze threshold changed. See [source and precision checks](sources.json).
- **Method.** The oracle uses TA-Lib, direct trailing-window arrays, scalar TD and SuperTrend references from the existing independent tests, and its own rule expansion, states, ages, card text and family votes. The comparator calls the original production kernels on each prefix. Calendar eligibility is checked separately. ATR20 on A49 uses Wilder smoothing and the first candle's own range. A51 uses Wilder ATR14 for most distances, ATR10 for Keltner and SuperTrend bands and requires a previous close. TL1 uses arithmetic ATR20. Close-only rows have no synthetic extremes.
- **Source checks.** Rebuilt 7,020 daily observations on 117 instruments from hourly FX, exchange bars and official series. 0 differences and 0 missing dates. FX uses 24 hourly slots ending at 17:00 New York. Yahoo's thin-hours convention carried the previous observation in 2,954 explicitly empty slots, so those slots have no fresh vendor quote. A quote rising means its base appreciated against its terms currency. Yields rise in bp and US slopes subtract the shorter maturity on the same date. See [DST, quote inversion and unit probes](calendar.json).
- **Weekly construction.** 37,330 reconstructed weeks agree exactly on dates and candles for recovered histories. Both calendar implementations use exchange_calendars where applicable, with a weekday assumption where no venue is configured. Synthetic holiday and mixed-history probes found two baseline failures outside this sample. [Fixed probes](calendar_fixed.json) check both.

## Snapshot comparison

The public branch supplies one release at its tip. Different source vintages, history lengths and retained native candles can alter a date-matched comparison. Original private histories are unavailable. No assertion about archived releases follows from the simulated prefixes.

| A51 differences | Reading | State | Flag list | Flag ages | Duration | Text |
|---|---:|---:|---:|---:|---:|---:|
| D across 109 assets | 213 | 3 | 8 | 526 | 162 | 164 |
| W across 102 assets | 73 | 2 | 2 | 358 | 149 | 142 |

Across A49 and A51, 1,979/351,857 comparisons differ, including 528 on missingness. All A51 state, current flag and net discrepancies are confined to AU10Y, JP10Y. Net differs by at most 1 family. A49 live, age or transition discrepancies occur on US10Y, US2Y, US30Y, US5Y. Those sovereign histories were reacquired as wholly official, close-only observations. This is consistent with differences from retained mixed histories. Attribution remains unresolved. Duration and prior flag ages can also depend on archive length. [Directional exceptions](direction_exceptions.csv) identify each affected asset and field.

[Coverage](coverage.csv) gives native cut dates, source and SHA-256 receipts. Daily endpoint comparisons omit ASX200, DAX, HSCEI, HSI, N225, STI, SX5E, TAIEX. The weekly endpoint comparison omits USDTRY. Some FX series have no released weekly endpoint. 21 instruments had no acquired input and 4 had insufficient daily history. A missing retrieval can reflect a source outside this sample.

All 828,991 [static checks](static_checks.csv) agree on the 142 release shards, transposed studies, leaderboards, brief, units, suppressed stale signals, catalogue and frozen statistics. The original A49 trial statistics are frozen inputs. The grading gates were reapplied independently. The smallest available q was 0.21272364, so no row reached the placebo gate. 12,696 rows across 23 assets have no frozen assessment and carry the legacy NO EDGE fallback with missing sample sizes. No new trials were run.

## Futures and release integrity

- [Roll decompositions](futures_rolls.csv) use the unique dated contract matching at least three consecutive trailing daily candles. They measure the strip change as the incoming contract's own change plus its prior-day gap versus the strip. Each component uses the previous arithmetic ATR20. Opposite signs occurred on BRENT, GOLD_FUT, NATGAS. The outgoing delivery is independently confirmed for GOLD_FUT, WTI. Elsewhere the incoming match supports a possible switch, with the outgoing month or a missing scheduled session unresolved.
- [Hourly overlap](overlap.csv) compares the full 18:00–17:00 New York strip with the daily series over 60 sessions per contract. High and low comparisons allow relative error 1e-8 and absolute error 1e-10. An hourly last trade can differ from a daily settlement. The trace shows exact hourly OHLC matches to dated contracts, with ? for no complete match. BZ mixes deliveries inside the session. HG and SI hourly and daily months differ.
- The [corrected release guard](guard.csv) accepts provisional observations on GOLD_FUT, NATGAS, WTI and withholds BRENT, COPPER, SILVER_FUT. It rejects every early observation and a deliberately altered dated-leg close. The checks apply to the recorded release day. They cannot guarantee the next roll.
- [Window definitions](window.json) compare the actual latest-bar opposition rule with a permanent reset after any intervening reversal. The default counts two bars. [Findings](findings.csv) distinguish implementation changes from measurement-only issues.

## Reproduce

Use baseline `eed500e1b9c5bb4d12012614fe01866e47274f96`, Technicals release `e45a674ba0ea5776791c3fcd9a7f1a564c99bf84`, seed 20261215, and Python 3.12 with the baseline test dependencies plus TA-Lib==0.8.4. Keep this research directory alongside the baseline code at its repository-relative path. Run from the repository root with D set to the Technicals branch checkout, C to a fresh scratch directory outside Git, and F to the audit-fixes checkout. Reacquired public feeds can revise observations or retire delivery months. Keep raw inputs outside publication paths.

```sh
export PYTHONPATH=.
# D, C and F must be absolute paths
R="$PWD/research/c05/replication"
python research/c05/collect_technicals.py "$D" "$C"
python research/c05/collect_sovereign.py "$D" "$C"
python "$R/compare.py" "$D" "$C/tech" "$C/prefix" --workers 2
python "$R/summarize.py" "$D" "$C/tech" "$C/prefix" "$R"
python "$R/sources.py" "$D" "$C" "$R/sources.json"
python "$R/calendar_probes.py" "$D" "$R/calendar.json"
python "$R/window.py" "$D" "$C/tech" "$R/window.json"
python "$R/futures_rolls.py" "$D" "$C/native" "$R/futures_rolls.csv"
python "$R/overlap.py" "$C" "$D" "$R/futures_rolls.csv" "$R/overlap.csv"
(cd "$F" && python "$R/calendar_probes.py" "$D" "$R/calendar_fixed.json")
(cd "$F" && python "$R/overnight_check.py" "$C" "$D" "$R/overlap.csv" "$R/guard.csv")
python "$R/report.py" "$PWD" "$D" "$R"
```

[Summary](summary.json) records seed, code hashes and build IDs. [Aggregates](by_group.csv) and [field maxima](max_diffs.csv) count null pairs in checked, two observed values in paired, and unilateral nulls in missing_mismatch. Numeric maxima use pairs only. Categorical, boolean and list comparisons use exact mismatch counts and have no numeric maximum.
