# C05 trend reconciliation and independent TL1 audit

Use TL1 primary for the medium horizon and TL1 short for the buffered short horizon, subject to a verified session close. Keep A51 5/35 for the raw cross, A51 50/200 for the slower regime and TM1 for its existing ensemble consumers. A58 and A51 5/35 encode the same underlying trend comparison. Count them once. This is a proposed reading convention only.

- The latest published TL1 short and A51 5/35 signs differ for 0/42 mapped instruments. Their observation dates differ for 28. The last common date per pair is in [attribution.csv](attribution.csv).
- On aligned sessions the short definitions disagree on **1,095/19,828 (5.52%)**. The TL1 buffer alone explains 1,037 disagreements and different input bars alone explain 57. Both effects contributed on 1 date and offset on 156 others. The decomposition inserts the unbuffered 5/35 sign on the TL1 closes between the two signs.
- The public-input TM1 replay disagrees with TL1 primary on **4,972/18,499 (26.88%)** and with TL1 short on **6,817/18,499 (36.85%)**. The private TM1 rows, symbol overrides and fallback decisions are unobserved. No live service or SQL was used.
- TL1 prefix tests reproduced every label and all numeric fields within tolerance on 2,520 asset sessions. Direct comparison with the published snapshot has continuous-field exceptions below.

## Reading the evidence

The [state table](states.csv) starts from all 142 A51 rows. Its A51 and TL1 signs are the actual published labels. TM1 is an offline replay. A58 is the requested as-quoted trend formula in the A58 task specification. Its historical archive is unavailable. The separate `A58_implied_at_A51` column reports only the algebraic implication of a published A51 5/35 state. It never enters a historical comparison.

Each source has its own cutoff, observation date and lag. The unprefixed ones belong to A51. TM1 and A58 cutoffs mark the public inputs used in the replay. TM1 lag uses the pinned TL1 clock for the mapped market. The three A51 ETF rows with TM1 mappings are retained for inspection, and each TM1 model enters the aggregate table once via the TL1 mapping. The two retained German yields come from the A51 indicator snapshot, even where the A49 index is unavailable.

[Pairwise counts](disagreement.csv) cover (2024-12-14, 2026-12-14] in New York session dates. Each pair uses only exact common dates after warmup. A three-state comparison treats neutral versus directional as disagreement. A missing observation contributes no denominator. Short histories, especially hourly FX after the 252-session TM1 warmup, have less than two years of effective overlap. `available` lists replayable definitions, `matched_n` uses their full intersection and `any_diff_pct` counts days with at least two different directions on that intersection. Coverage differs by asset.

| Key | Measurement and orientation |
|---|---|
| M | TM1 signed state. Combine MA, time-series momentum and carried channel breaks with equal weights and the TM1 neutral band. Merge ordinary and strong directions. Preserve literal state in `TM1_raw`. |
| P | TL1 arithmetic SMA20 minus SMA100, sign only. |
| S | TL1 arithmetic SMA5 minus SMA35 with a half ATR20 buffer in FX and a quarter elsewhere. Carry the prior side inside the band. ATR20 averages true ranges arithmetically. Close-only yields use absolute daily differences. |
| F | A51 daily arithmetic 5/35 direction. Wilder ATR14 scales the displayed spread without changing its sign. |
| L | A51 daily 50/200 direction. |
| A | A58 T(5,35,SMA), independently evaluated as six times the latest five-session sum versus the preceding thirty-session sum. Decimal recheck around ties. A58 counts the cross day as age zero. TL1 starts at one. |

| Pair | Assets | Differing dates / common dates |
|---|---:|---:|
| M / P | 38 | 4,972/18,499 (26.88%) |
| M / S | 38 | 6,817/18,499 (36.85%) |
| M / F | 37 | 6,598/17,494 (37.72%) |
| M / L | 37 | 5,342/16,870 (31.67%) |
| M / A | 37 | 6,598/17,494 (37.72%) |
| P / S | 42 | 5,808/21,238 (27.35%) |
| P / F | 41 | 5,795/19,828 (29.23%) |
| P / L | 41 | 4,530/19,024 (23.81%) |
| P / A | 41 | 5,795/19,828 (29.23%) |
| S / F | 41 | 1,095/19,828 (5.52%) |
| S / L | 41 | 7,652/19,024 (40.22%) |
| S / A | 41 | 1,095/19,828 (5.52%) |
| F / L | 118 | 21,564/53,904 (40.00%) |
| F / A | 118 | 0/57,491 (0.00%) |
| L / A | 118 | 21,564/53,904 (40.00%) |

### Where disagreements come from

- **Sign and units.** Positive means a higher quoted pair or yield. USD/xxx up represents USD strength and xxx/USD up represents USD weakness. TM1 computes on minus the yield in bp. Compare its rate states with the opposite sign. Reading raw TM1 as yield-up would give 2,884/2,982 (96.71%) differences against primary, versus 644/2,982 (21.60%) after normalization. TL1 par yields use percentage points and the Technicals rate inputs use bp. Positive rescaling preserves these signs.
- **Model versus data.** On identical TL1 inputs the full TM1 ensemble differs from primary on 4,930/18,499 (26.65%). Restricting TM1 to its own 20/100 component gives 52/18,499 (0.28%) from log versus arithmetic averaging and TM1 tie tolerance. Moving that full ensemble from the TL1 bars to the TM1 replay inputs changes 591/18,499 (3.19%). These counterfactuals can overlap.
- **Instrument.** TM1 uses adjusted USO, BNO, UNG, GLD, SLV and CPER for the corresponding TL1 front contracts. ETF return, adjustment, holiday, underlying future and roll can differ. A51 CSI300 is cash, TL1 uses a rescaled 510300.SS history, and the public TM1 proxy uses that ETF without assuming the live symbol override. US Treasury par yields proxy the four FRED downloads that returned HTTP 503. They cannot verify a FRED vintage.
- **Clock.** Every desk FX bar in the main table is built from hourly observations on the New York roll. TM1 legacy USDINR and USDIDR daily bars were excluded and USDCNH uses the NY clock in the table. [clock.csv](clock.csv) separately changes only the hourly sampling convention to the first London hour before 03:00. USDCNH's documented legacy clock changes 16/476 (3.36%) ensemble signs. INR and IDR are timing sensitivities only. A51 and TL1 also differ in holiday handling and whether a same-day regular quote supplements a missing daily close. A Yahoo daily futures quote after the evening reopening can refer to a new session. Matching date stamps do not establish identical prices.

### Coverage

118 rows have enough recovered inputs for A51 and A58 signs. 116 agree at the published cutoff and 2 end earlier (DAX, SX5E). The A58 task universe covers 104 rows here, with unavailable histories for DE10Y, DE2Y. All other A51 rows are marked `extension`. Among all rows the unavailable histories are CAD5YCORRA, CLP5YICP, COP5YIBR, CSI300, DE10Y, DE2Y, EUR5YESTR, EUR5YEURIBOR6M, FTXIN9, GBP5YSONIA, HUF5YIRS, INR5YMIBOR, KRW5YCD91D, MOVE, MXN5YFTIIE, MYR5YKLIBOR3M, PLN5YWIBOR6M, SET, SGD5YSORA, THB5YTHOR, TWD5YTAIBOR3M, USD5YSOFR, XAGUSD, XAUUSD. The mapped TL1 series without comparable A51 history is CSI300.

[Supplemental checks](supplemental.csv) accepted 7/14 candidates only after the market identity and date matched, plus the rounded published RSI14, both MA directions and both durations. This checks the endpoint. It cannot certify every auction in a historical hourly proxy. German sovereign, local swaps and MOVE lack verified accessible archives in this environment. A rejected alternative never replaces the desk source.

## Independent checks

- [tl1_diffs.csv](tl1_diffs.csv) separates baseline code rerun on each recovered prefix from direct snapshot checks. The latter cover 1,260 dated history entries plus all latest rows, changes, reversals, freshness and the text report. The original release provides only its last thirty state observations. Historical publisher checks rebuild the last sixty prefixes per instrument using the original build routine and each observation's local evening cutoff. Input identity and source metadata come from the same source capture. Independent logic uses rolling windows, vectorized crossings and a separate momentum recursion.
- The largest absolute numerical gap on those identical prefixes is 6.3504757e-14 at a tolerance of 1e-10. For the published release, the exact input vintage is unavailable. The differing fields are listed here and by asset in [tl1_exceptions.csv](tl1_exceptions.csv). No directional label, state history or report mismatch occurred. Reacquisition and different usable history lengths can change these quantities. Attribution to any one vendor revision cannot be established.

| Published field | Differences | Max absolute difference |
|---|---:|---:|
| `rows.er60` | 8/42 | 0.0026411818 |
| `rows.er60_median` | 16/42 | 0.0021485661 |
| `rows.er_median_years` | 4/42 | 0.1 |
| `rows.spread_atr` | 11/42 | 0.0067392481 |

- [sessions.csv](sessions.csv) separately rebuckets the source hourly observations. 0 baseline H/L/C discrepancies occurred. Sessions missing the final New York hour by asset were USDINR 19, USDIDR 20, USDBRL 2. Of 1080 FX sessions, 181 included prints during the Friday 17:00 to Sunday 17:00 closure. Excluding them changes 33 candles. Comparing the baseline expected dates to venue calendars found 25 skipped opens and 28 expected closures in the sampled spans. Brent BZ=F uses the NYMEX calendar.
- [er_median.csv](er_median.csv) compares TL1's documented field name with the conventional even-sample median. [stress.json](stress.json) records seed 20261215 and deterministic counterexamples. Appending a close-only suffix changed 158/166 earlier momentum states under the pinned code. Uniform histories avoid this defect.
- [tm1_diffs.csv](tm1_diffs.csv) checks the independent Python state, score and components against the untouched pure TypeScript implementation on 18,500 instrument dates across 38 assets. All state differences and numerical maxima were zero. The exercise covers the state ensemble, separate from the Carver sizing forecasts.

### Detailed TM1 replay

The [field comparison](tm1_fields.csv) adds status, age, lag, volatility, stretch, events, FX barriers and Carver calculations to the ensemble check. The [coverage receipt](tm1_coverage.json) includes every instrument's last 60 observations. The union of their session dates produces 67 pseudo-runs at the TL1 reference time of day from 2026-09-11T23:47:24+00:00 through 2026-12-14T23:47:24+00:00. A closed venue can have the same observation on consecutive runs, so these row counts include repeats.

| Section | Rows | Largest absolute difference |
|---|---:|---:|
| meta | 67 | 0 |
| states | 2,546 | 6.43e-13 |
| events | 1,243 | 1.292e-13 |
| barriers | 3,996 | 7.276e-12 |
| forecasts | 2,546 | 5.329e-14 |

The Python and TypeScript outputs had 0 differences in 364,021 field comparisons, including nulls. Numerical tolerance was 1e-09. This includes 181,188 exact formatted string comparisons for META, STATE, EVENT, BARRIER and FORECAST. The per-field table leaves the numerical maximum blank for strings and all-null fields. Python uses rolling windows, an independent EW variance seed, a separate pooled correlation calculation and the complementary error function for touch probabilities. The test takes configured hit-rate and multiplier tables as fixed parameters. It verifies their use without re-estimating them.

[BIS WS_CBPOL](https://stats.bis.org/api/v1/data/WS_CBPOL/D.US+JP+XM+GB+AU+NZ+CA+CH+CN+KR+IN+TW+ID+SG/all?startPeriod=2026-06-17&endPeriod=2026-12-14&detail=dataonly&format=csv) supplied 12 policy-rate areas. Missing area codes were SG, TW. The oldest final observation was IN on 2026-10-19, 56 calendar days before 2026-12-14. TM1 uses the latest available observations without a per-area recency check. An observation gap does not itself establish a policy change.

Both implementations selected observations dated no later than each cutoff. There were 865 non-null carry calculations and 2,538 non-null trends. An absent rate leaves FX carry blank. These inputs are later data vintages with no guarantee of historical publication timing. The fixed inputs, proxies and NY17 convention above validate the arithmetic only. No live monitor rows or private histories were accessed.

## Reproduce

Pinned main `eed500e1b9c5bb4d12012614fe01866e47274f96`, trend-data `56112c9f0bab07ff4cffe1b75776beaf8fac30f3`, technicals-data `e45a674ba0ea5776791c3fcd9a7f1a564c99bf84`. Use Python 3.12 with the baseline research dependencies, pandas, NumPy, holidays and exchange_calendars, plus Node 24 for the pure TypeScript differential. Set T to a checkout of pinned main, D to the directory containing the two branch checkouts and C to working storage outside all checkouts. Start here in the reconciliation directory. Public endpoints can revise observations, restrict access or retire data.

```sh
python collect_tl1.py --repo "$T" --labels "$D/trend-data/labels.json" --cache "$C/tl1"
python collect_tm1.py --repo "$T" --labels "$D/trend-data/labels.json" --cache "$C/tm1"
python collect_policy.py --labels "$D/trend-data/labels.json" --cache "$C/tm1-policy"
R="$PWD/.."
(cd "$T" && PYTHONPATH=. python "$R/collect_technicals.py" "$D/technicals-data" "$C")
(cd "$T" && PYTHONPATH=. python "$R/collect_sovereign.py" "$D/technicals-data" "$C")
python collect_extra.py --repo "$T" --cache "$C" --data "$D/technicals-data"
python tl1_check.py --repo "$T" --cache "$C/tl1" --release "$D/trend-data" --out .
python session_check.py --repo "$T" --cache "$C/tl1" --out .
python tm1_check.py --repo "$T" --cache "$C" --release "$D/trend-data" --out .
python tm1_detail.py --repo "$T" --cache "$C" --release "$D/trend-data" --out .
python reconcile.py --repo "$T" --cache "$C" --data "$D" --out .
python stress.py --repo "$T" --cache "$C/tl1" --release "$D/trend-data" --out .
python report.py --repo "$T" --data "$D" --out .
```

## New summary checks

[check_summary.py](check_summary.py) checks the new E1 code separately. It independently computes true ranges, extension and volatility ranks, A51-style RSI ranks, spell ages, range position and completed calendar periods. It also checks CFTC and laggard orientation, label parity and the confluence changes against fresh evaluations of truncated histories. The [counts](summary_checks.json) include checks for correctly missing fields on short inputs.

[check_ladder.py](check_ladder.py) tests the E2 ladder by applying a single hypothetical next quote between successive rungs and beyond the outermost rung. It compares every model direction and the entire cumulative reversal set, then varies that quote on both sides of the delayed 12-1 boundary. [Coverage](ladder_checks.json) separates latest-sixty-session replays from seeded synthetic paths with missing ranges, signed observations and ties.

Set I to an assembled C05 checkout and P to a private scratch directory outside source control. Reuse the public inputs above.

```sh
(cd "$I" && PYTHONPATH=. python "$R/verify_pipeline.py" "$C" "$D" "$P")
PYTHONPATH="$I" python check_summary.py --cache "$C" --data "$D" --demo "$P" --out summary_checks.json
PYTHONPATH="$I" python check_ladder.py --cache "$C" --data "$D" --demo "$P" --out ladder_checks.json
```
