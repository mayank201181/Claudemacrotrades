# What followed similar attention scores?

**There was little directional follow-through.** Among 1,422 directional comparisons with scores of at least 60 and 20 or more events at every horizon, **1,394 (98%)** stayed inside the usual range at 2, 5 and 10 trading days. Another 27 changed classification by horizon. None showed continuation at all three. Just one showed reversal.

**That reversal rests on four dates.** After extremely low household consumption prints scoring 75–90, local FX rose a median +1.24σ, +1.16σ and +0.97σ at 2, 5 and 10 days. At 5d, 26 of 28 rose. The first 12 observations returned a median +1.16σ and the last 16 returned +0.79σ. All fell in September and December 2020 after an assumed 180-day publication delay. Ten reused EUR/USD. This gives little evidence of repeatability. More broadly, 19 of the 28 comparisons outside the usual range at any horizon had fewer than 20 distinct five-day entry dates.

| Trading days | Continuation | Reversal | Nothing |
| --- | ---: | ---: | ---: |
| 2 | 2 | 9 | 1,411 |
| 5 | 7 | 12 | 1,403 |
| 10 | 4 | 6 | 1,412 |

A comparison pools a row type, direction, outcome, unit and score band. **Nothing** means the median fell inside the interquartile range of same-horizon returns for the same markets and years. Outside it, agreement with the signal means **continuation** and disagreement **reversal**. The [research CSV](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c13-forward-research/research/c13/forward_table.csv) holds the unconditional figures. Below 20 observations the sample is **thin**.

Of 3,939 types and outcomes, 945 qualified in at least one of the five bands from 60 to 100. The 99 direction-free comparisons are excluded from the table above. Up is favourable for their excursions. Of 1,055 additional qualifying comparisons below 60, 1,049 read nothing throughout and six were mixed.

## Four tab seats below 75

All 30 CFTC and 29 Trend rows had five-day observations, including 32 below 60. The six-tab desk rebuilt for 17 December gave these four seats in the 60–75 band. All four read nothing at 5d. Figures pool similar signals across markets. Flats count only in n. Excursions are medians measured in the signal direction.

| Seat and signal | Score | 5d n | Up / down | Mean σ | Median σ | MFE / MAE σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CFTC · VIX dealers drop | 74.5 | 29 | 9 / 19 | −0.09 | −0.23 | +0.46 / −0.18 |
| CFTC · Platinum commercials extreme high | 72.6 | 130 | 57 / 71 | −0.10 | −0.05 | +0.32 / −0.46 |
| Trend · US 2s10s momentum flips up | 60.7 | 90 | 38 / 45 | −0.10 | 0.00 | +0.32 / −0.44 |
| Trend · AS51 5/35 strength drops | 60.4 | 258 | 139 / 119 | +0.05 | +0.09 | +0.40 / −0.43 |

## Ten most and ten least informative types

[Rankings](rank.py) use the band with the most five-day observations per type, preferring the lower band on ties. For the largest shifts, take the smallest absolute difference from the matched median over the three horizons when all differences have the same sign. For the smallest departures, minimise the largest absolute difference. Even a high ranking can sit inside ordinary variation.

Triples run 2d / 5d / 10d. A single n covers all three. Dates are distinct 5d entry dates. Halves give the earlier and later 5d medians in σ. N means nothing, R reversal. The first column includes the CSV cell number. Hybrid A and B denote the anchor and partner, with ↓ for a down strike.

### Largest common shifts

| Cell · reading → outcome | Band | n | Dates | Median σ | Halves | Read |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 1265 · Consumption low → FX | 75–90 | 28 | 4 | +1.24 / +1.16 / +0.97 | +1.16 / +0.79 | RRR |
| 2197 · Monetary base growth low vs broad money → equities | 60–75 | 50/49/49 | 43 | −0.38 / −0.33 / −0.17 | −0.54 / 0.00 | NNN |
| 420 · Car sales high → equities | 99–100 | 26 | 3 | −0.95 / −0.59 / −0.12 | −0.45 / −0.66 | RRN |
| 402 · Car sales low → equities | 60–75 | 21 | 17 | −0.24 / −0.20 / −0.31 | +0.08 / −0.20 | NNN |
| 887 · Nonfinancial corporate credit growth low → equities | 60–75 | 33 | 27 | −0.19 / −0.28 / −0.15 | −0.23 / −0.28 | NNN |
| 2124 · 2y less policy rate low → 10y yield | 60–75 | 25 | 25 | +0.52 / +0.25 / +0.38 | +0.02 / +0.42 | NNN |
| 1165 · 3m export change low → equities | 60–75 | 23 | 16 | −0.25 / −0.36 / −0.34 | −0.61 / −0.36 | NNN |
| 13031 · Scanner upper Bollinger streak → rates | 90–95 | 26 | 23 | +0.31 / +0.42 / +0.58 | +0.63 / +0.35 | NNN |
| 4866 · Manufacturing confidence low → equities | 75–90 | 23 | 10 | −0.36 / −0.20 / −0.02 | −1.33 / +0.44 | NNN |
| 790 · Consumer confidence high → FX | 60–75 | 20 | 20 | −0.25 / −0.33 / −0.48 | −0.90 / −0.09 | NNN |

### Smallest departures

| Cell · reading → outcome | Band | n | Dates | Median σ | Halves | Read |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 65 · Analogs turnover surge → rates | 60–75 | 1618/1618/1615 | 1478 | 0.00 / 0.00 / 0.00 | 0.00 / 0.00 | NNN |
| 54 · Analogs turnover drop → rates | 60–75 | 1454/1453/1452 | 1345 | 0.00 / 0.00 / 0.00 | 0.00 / 0.00 | NNN |
| 66 · Analogs distance low → rates | 60–75 | 442 | 419 | 0.00 / 0.00 / 0.00 | +0.09 / −0.03 | NNN |
| 11256 · Hybrid ρ flip → A ↓ rates | 60–75 | 130 | 117 | 0.00 / 0.00 / 0.00 | +0.23 / −0.01 | NNN |
| 12779 · Trend momentum flips down → rates | 60–75 | 78 | 73 | +0.01 / 0.00 / 0.00 | −0.10 / +0.24 | NNN |
| 11281 · Hybrid joint drop → B ↓ price | 75–90 | 5558/5557/5553 | 2409 | +0.01 / +0.02 / +0.04 | −0.02 / +0.06 | NNN |
| 11305 · Hybrid joint drop → A ↓ rates | 60–75 | 251 | 224 | 0.00 / 0.00 / +0.01 | 0.00 / 0.00 | NNN |
| 57 · Analogs dispersion drop → rates | 60–75 | 1040 | 992 | 0.00 / 0.00 / 0.00 | 0.00 / 0.00 | NNN |
| 11840 · Technicals 4H Donchian 20 low → price | 60–75 | 48 | 48 | +0.01 / +0.03 / +0.04 | −0.03 / +0.07 | NNN |
| 76 · Analogs dispersion surge → rates | 60–75 | 1057 | 1007 | 0.00 / 0.00 / 0.00 | 0.00 / 0.00 | NNN |

## Limits and sources wanted

- Through **16 December 2026**, 855,968 / 855,251 / 854,406 measured outcomes include separate legs and country markets. The ten-session spacing rule leaves common dates and correlated exposures. The halves are descriptive. Each σ uses the instrument’s prior 60 daily changes scaled by √h.
- The public histories include revisions, proxy prices, asynchronous closes and assumed publication delays. A print measures an unusual reading in the available vintage. It does not measure a consensus surprise. Returns exclude carry, fees and execution slippage.
- At 5d, 408 of 483 [tab rows](coverage.csv) had n ≥ 20, 66 were thin and nine had no matches. The biggest gaps were daily sovereign yields (5 of 24 economies available), swaps and first-release histories. See [Sources wanted](README.md#sources-wanted), [mapping](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c13-forward-research/research/c13/mapping.csv) and [methods](README.md).
