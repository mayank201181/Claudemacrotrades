# What was present on the first eligible day from age 21?

[Same public panel](data_sources.csv) starting in 1975 where available, through 24 December 2026. Yahoo and Dukascopy closes, LBMA, EIA, Treasury, Fed, ECB and other official fixings. Separate series start later. The second sample includes entries from 2000. † marks counts with some estimated exit ranges.

Each row compares qualifying stays with other stays where the same signal was observable. Presence counts include right-censored moves. **Up from a low or down from a high** ten sessions later is the bounce. The change in percentage points subtracts each market’s usual bounce rate first. A blank means there was no valid comparison. These are descriptive rows. Only the two seasonal contrasts per horizon in [primary.csv](primary.csv) enter the tests.

The first table uses the same price age on each side of the comparison. The [full scan](tests.csv) also has separate indicator ages, first triggers, later first hits, all two-family combinations, other ages, horizons and eras. [Stress checks](scan_stress.csv.gz) omit classes, crosses and the best two years for every such day-21 evidence split, plus the other price buckets for RSI and MACD.

## 0.5 ATR · lows

| At entry | 1975 present / known | n | With / without | Δ pp | 2000 present / known | n | With / without | Δ pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RSI | 597 / 3,168 | 595† | 50.4% / 48.9% | +1.4 | 372 / 2,125 | 370† | 56.2% / 51.5% | +4.5 |
| MACD | 305 / 1,082 | 299† | 65.2% / 52.7% | +11.1 | 293 / 1,053 | 287† | 65.2% / 52.8% | +11.0 |
| Both | 138 / 1,082 | 138† | 67.4% / 54.5% | +12.0 | 133 / 1,053 | 133† | 66.9% / 54.6% | +11.5 |
| Only RSI | 37 / 1,082 | 37† | 43.2% / 56.6% | −12.9 | 37 / 1,053 | 37† | 43.2% / 56.7% | −12.8 |
| Only MACD | 167 / 1,082 | 161† | 63.4% / 54.9% | +7.0 | 160 / 1,053 | 154† | 63.6% / 54.9% | +7.2 |
| Season supports | 275 / 2,313 | 266† | 48.1% / 50.7% | −4.7 | 210 / 1,695 | 202† | 53.0% / 53.0% | −2.2 |
| Season opposes | 221 / 2,313 | 219† | 42.5% / 51.3% | −7.4 | 139 / 1,695 | 137† | 45.3% / 53.7% | −6.7 |
| 10-session season supports | 170 / 2,313 | 162† | 43.2% / 51.0% | −9.7 | 130 / 1,695 | 123† | 48.0% / 53.4% | −7.6 |
| 10-session season opposes | 142 / 2,313 | 141† | 46.8% / 50.7% | −2.5 | 96 / 1,695 | 95† | 48.4% / 53.3% | −3.3 |
| 20-session season supports | 159 / 2,313 | 155† | 55.5% / 50.1% | +2.8 | 127 / 1,695 | 123† | 59.3% / 52.5% | +4.3 |
| 20-session season opposes | 119 / 2,313 | 118† | 40.7% / 51.0% | −8.6 | 71 / 1,695 | 70† | 44.3% / 53.4% | −6.9 |
| Five paths support | 167 / 2,805 | 167† | 55.1% / 49.6% | +4.3 | 139 / 1,941 | 139† | 57.6% / 52.2% | +4.5 |
| Five paths oppose | 63 / 2,805 | 62† | 53.2% / 49.9% | +3.7 | 40 / 1,941 | 39† | 56.4% / 52.5% | +4.0 |
| 20-day move improves | 2,387 / 3,163 | 2,374† | 48.5% / 51.4% | −2.6 | 1,605 / 2,120 | 1,593† | 51.4% / 55.3% | −3.6 |
| 20 vs 100 supports | 3 / 3,155 | 3 | 33.3% / 49.2% | −12.7 | 3 / 2,112 | 3 | 33.3% / 52.3% | −15.6 |
| Positioning could unwind | 163 / 370 | 163† | 55.8% / 53.4% | +1.7 | 163 / 370 | 163† | 55.8% / 53.4% | +1.3 |
| Opposite positioning tail | 16 / 370 | 16† | 50.0% / 54.7% | −3.7 | 16 / 370 | 16† | 50.0% / 54.7% | −3.1 |
| High realised volatility | 1,363 / 3,131 | 1,358† | 49.1% / 48.9% | −0.7 | 890 / 2,091 | 885† | 54.2% / 50.5% | +2.5 |
| Low realised volatility | 1,768 / 3,131 | 1,757† | 48.9% / 49.1% | +0.7 | 1,201 / 2,091 | 1,191† | 50.5% / 54.2% | −2.5 |
| Range narrows | 1,598 / 3,168 | 1,586† | 49.4% / 49.1% | +0.1 | 1,049 / 2,125 | 1,038† | 52.7% / 52.0% | +0.4 |
| Alone | 121 / 3,143 | 120† | 43.3% / 49.4% | −5.6 | 76 / 2,123 | 75† | 45.3% / 52.6% | −6.2 |
| At least one peer | 3,022 / 3,143 | 3,002† | 49.4% / 43.3% | +5.6 | 2,047 / 2,123 | 2,028† | 52.6% / 45.3% | +6.2 |

## 0.5 ATR · highs

| At entry | 1975 present / known | n | With / without | Δ pp | 2000 present / known | n | With / without | Δ pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RSI | 976 / 4,562 | 974† | 47.6% / 44.9% | +2.6 | 684 / 3,493 | 682† | 50.9% / 45.5% | +5.3 |
| MACD | 524 / 2,402 | 523† | 47.6% / 45.0% | +2.0 | 494 / 2,246 | 493† | 46.5% / 45.2% | +0.7 |
| Both | 320 / 2,402 | 320† | 51.2% / 44.7% | +6.4 | 298 / 2,246 | 298† | 50.3% / 44.8% | +5.5 |
| Only RSI | 159 / 2,402 | 159† | 45.3% / 45.6% | −0.0 | 140 / 2,246 | 140† | 48.6% / 45.3% | +3.3 |
| Only MACD | 204 / 2,402 | 203† | 41.9% / 45.9% | −5.1 | 196 / 2,246 | 195† | 40.5% / 46.0% | −6.4 |
| Season supports | 234 / 3,210 | 232† | 48.7% / 46.7% | +0.0 | 155 / 2,641 | 153† | 50.3% / 47.1% | +1.4 |
| Season opposes | 635 / 3,210 | 635† | 41.4% / 48.2% | −3.8 | 546 / 2,641 | 546† | 41.4% / 48.9% | −4.7 |
| 10-session season supports | 155 / 3,210 | 153† | 46.4% / 46.9% | −2.0 | 106 / 2,641 | 104† | 50.0% / 47.2% | +1.3 |
| 10-session season opposes | 358 / 3,210 | 358† | 42.2% / 47.5% | −2.9 | 302 / 2,641 | 302† | 42.4% / 48.0% | −3.4 |
| 20-session season supports | 120 / 3,210 | 119† | 52.9% / 46.6% | +3.7 | 78 / 2,641 | 77† | 54.5% / 47.1% | +5.0 |
| 20-session season opposes | 438 / 3,210 | 438† | 42.5% / 47.6% | −1.7 | 383 / 2,641 | 383† | 42.8% / 48.1% | −2.3 |
| Five paths support | 138 / 3,993 | 138† | 44.9% / 46.3% | −3.2 | 104 / 3,157 | 104† | 42.3% / 47.0% | −6.8 |
| Five paths oppose | 197 / 3,993 | 197† | 45.2% / 46.3% | +1.5 | 171 / 3,157 | 171† | 45.6% / 47.0% | +0.6 |
| 20-day move improves | 3,419 / 4,557 | 3,413† | 44.4% / 48.6% | −4.3 | 2,615 / 3,488 | 2,609† | 45.4% / 50.0% | −4.5 |
| 20 vs 100 supports | 3 / 4,546 | 3† | 100.0% / 45.3% | +55.6 | 3 / 3,477 | 3† | 100.0% / 46.4% | +54.2 |
| Positioning could unwind | 215 / 553 | 215† | 48.8% / 44.8% | +3.0 | 215 / 553 | 215† | 48.8% / 44.8% | +3.1 |
| Opposite positioning tail | 23 / 553 | 22† | 50.0% / 46.2% | +4.9 | 23 / 553 | 22† | 50.0% / 46.2% | +4.5 |
| High realised volatility | 2,106 / 4,507 | 2,102† | 46.5% / 44.5% | +0.7 | 1,510 / 3,441 | 1,506† | 48.5% / 44.9% | +2.0 |
| Low realised volatility | 2,401 / 4,507 | 2,398† | 44.5% / 46.5% | −0.7 | 1,931 / 3,441 | 1,928† | 44.9% / 48.5% | −2.0 |
| Range narrows | 2,224 / 4,562 | 2,218† | 45.2% / 45.7% | −0.3 | 1,719 / 3,493 | 1,713† | 45.8% / 47.3% | −1.4 |
| Alone | 137 / 4,526 | 137† | 45.3% / 45.5% | −0.3 | 81 / 3,491 | 81† | 44.4% / 46.6% | −3.2 |
| At least one peer | 4,389 / 4,526 | 4,377† | 45.5% / 45.3% | +0.3 | 3,410 / 3,491 | 3,398† | 46.6% / 44.4% | +3.2 |

## 1 ATR · lows

| At entry | 1975 present / known | n | With / without | Δ pp | 2000 present / known | n | With / without | Δ pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RSI | 552 / 3,222 | 550† | 49.8% / 48.5% | +1.3 | 336 / 2,213 | 334† | 53.6% / 51.5% | +2.0 |
| MACD | 296 / 1,155 | 291† | 66.0% / 52.9% | +11.7 | 284 / 1,123 | 279† | 65.9% / 53.2% | +11.5 |
| Both | 125 / 1,155 | 125† | 66.4% / 55.0% | +10.5 | 120 / 1,123 | 120† | 65.8% / 55.3% | +9.7 |
| Only RSI | 39 / 1,155 | 39† | 46.2% / 56.6% | −9.6 | 36 / 1,123 | 36† | 41.7% / 56.9% | −14.1 |
| Only MACD | 171 / 1,155 | 166† | 65.7% / 54.6% | +9.7 | 164 / 1,123 | 159† | 66.0% / 54.8% | +9.9 |
| Season supports | 289 / 2,350 | 281† | 49.5% / 50.2% | −2.9 | 227 / 1,756 | 220† | 54.5% / 52.5% | −0.3 |
| Season opposes | 221 / 2,350 | 220† | 44.1% / 50.8% | −5.3 | 145 / 1,756 | 144† | 43.8% / 53.6% | −8.3 |
| 10-session season supports | 180 / 2,350 | 173† | 45.1% / 50.6% | −7.5 | 142 / 1,756 | 136† | 50.0% / 53.0% | −5.2 |
| 10-session season opposes | 145 / 2,350 | 144† | 47.2% / 50.3% | −1.7 | 100 / 1,756 | 99† | 46.5% / 53.2% | −5.2 |
| 20-session season supports | 172 / 2,350 | 168† | 57.1% / 49.6% | +4.9 | 140 / 1,756 | 136† | 61.0% / 52.1% | +6.4 |
| 20-session season opposes | 117 / 2,350 | 117† | 41.9% / 50.6% | −7.1 | 73 / 1,756 | 73† | 42.5% / 53.2% | −8.8 |
| Five paths support | 178 / 2,848 | 178† | 54.5% / 49.1% | +4.3 | 150 / 2,015 | 150† | 56.7% / 51.8% | +4.0 |
| Five paths oppose | 61 / 2,848 | 60† | 50.0% / 49.4% | +1.3 | 39 / 2,015 | 38† | 55.3% / 52.1% | +3.7 |
| 20-day move improves | 2,458 / 3,217 | 2,445† | 48.1% / 50.7% | −2.1 | 1,679 / 2,208 | 1,667† | 51.2% / 53.7% | −2.1 |
| 20 vs 100 supports | 9 / 3,207 | 9† | 44.4% / 48.6% | −2.4 | 5 / 2,198 | 5† | 40.0% / 51.8% | −7.9 |
| Positioning could unwind | 156 / 385 | 156† | 55.1% / 54.4% | +0.0 | 156 / 385 | 156† | 55.1% / 54.4% | −0.4 |
| Opposite positioning tail | 18 / 385 | 18† | 61.1% / 54.4% | +7.5 | 18 / 385 | 18† | 61.1% / 54.4% | +8.1 |
| High realised volatility | 1,480 / 3,183 | 1,475† | 49.2% / 48.0% | +0.2 | 1,015 / 2,178 | 1,010† | 54.4% / 49.3% | +3.8 |
| Low realised volatility | 1,703 / 3,183 | 1,692† | 48.0% / 49.2% | −0.2 | 1,163 / 2,178 | 1,154† | 49.3% / 54.4% | −3.8 |
| Range narrows | 1,597 / 3,222 | 1,587† | 48.0% / 49.4% | −1.6 | 1,086 / 2,213 | 1,077† | 51.3% / 52.4% | −1.5 |
| Alone | 136 / 3,195 | 136† | 43.4% / 48.8% | −5.0 | 87 / 2,210 | 87† | 42.5% / 52.2% | −8.6 |
| At least one peer | 3,059 / 3,195 | 3,038† | 48.8% / 43.4% | +5.0 | 2,123 / 2,210 | 2,104† | 52.2% / 42.5% | +8.6 |

## 1 ATR · highs

| At entry | 1975 present / known | n | With / without | Δ pp | 2000 present / known | n | With / without | Δ pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RSI | 883 / 4,472 | 880† | 46.9% / 45.1% | +1.8 | 619 / 3,415 | 616† | 50.2% / 45.4% | +4.8 |
| MACD | 472 / 2,303 | 470† | 46.6% / 44.0% | +2.1 | 446 / 2,160 | 444† | 45.3% / 44.2% | +0.7 |
| Both | 282 / 2,303 | 281† | 49.8% / 43.8% | +6.0 | 264 / 2,160 | 263† | 48.7% / 43.8% | +5.0 |
| Only RSI | 159 / 2,303 | 159† | 43.4% / 44.6% | −1.1 | 140 / 2,160 | 140† | 47.1% / 44.2% | +2.9 |
| Only MACD | 190 / 2,303 | 189† | 41.8% / 44.7% | −4.1 | 182 / 2,160 | 181† | 40.3% / 44.8% | −5.5 |
| Season supports | 239 / 3,162 | 237† | 45.6% / 47.3% | −3.7 | 156 / 2,586 | 154† | 46.8% / 47.3% | −2.7 |
| Season opposes | 606 / 3,162 | 606† | 42.1% / 48.3% | −2.9 | 529 / 2,586 | 529† | 42.2% / 48.6% | −3.4 |
| 10-session season supports | 169 / 3,162 | 167† | 43.1% / 47.4% | −5.8 | 117 / 2,586 | 115† | 47.0% / 47.3% | −2.0 |
| 10-session season opposes | 342 / 3,162 | 342† | 45.0% / 47.4% | +0.3 | 292 / 2,586 | 292† | 45.5% / 47.5% | +0.4 |
| 20-session season supports | 120 / 3,162 | 119† | 47.9% / 47.1% | −2.0 | 74 / 2,586 | 73† | 47.9% / 47.3% | −2.4 |
| 20-session season opposes | 429 / 3,162 | 429† | 42.4% / 47.9% | −1.9 | 383 / 2,586 | 383† | 42.3% / 48.2% | −2.7 |
| Five paths support | 134 / 3,914 | 134† | 47.0% / 46.3% | −1.2 | 104 / 3,084 | 104† | 45.2% / 46.9% | −3.7 |
| Five paths oppose | 185 / 3,914 | 185† | 44.3% / 46.4% | +0.7 | 160 / 3,084 | 160† | 45.0% / 46.9% | +0.3 |
| 20-day move improves | 3,413 / 4,466 | 3,408† | 44.2% / 49.7% | −5.1 | 2,602 / 3,409 | 2,597† | 44.8% / 50.9% | −5.6 |
| 20 vs 100 supports | 4 / 4,456 | 4† | 50.0% / 45.4% | +5.8 | 4 / 3,399 | 4† | 50.0% / 46.2% | +4.0 |
| Positioning could unwind | 209 / 537 | 209† | 51.2% / 41.4% | +8.8 | 209 / 537 | 209† | 51.2% / 41.4% | +8.9 |
| Opposite positioning tail | 28 / 537 | 27† | 51.9% / 44.9% | +8.1 | 28 / 537 | 27† | 51.9% / 44.9% | +7.8 |
| High realised volatility | 2,148 / 4,416 | 2,143† | 46.8% / 44.1% | +1.3 | 1,546 / 3,365 | 1,541† | 48.3% / 44.4% | +2.3 |
| Low realised volatility | 2,268 / 4,416 | 2,266† | 44.1% / 46.8% | −1.3 | 1,819 / 3,365 | 1,817† | 44.4% / 48.3% | −2.3 |
| Range narrows | 2,165 / 4,472 | 2,159† | 43.9% / 46.9% | −2.9 | 1,646 / 3,415 | 1,640† | 44.5% / 47.8% | −3.3 |
| Alone | 131 / 4,438 | 131† | 46.6% / 45.5% | +0.8 | 77 / 3,413 | 77† | 46.8% / 46.2% | −0.6 |
| At least one peer | 4,307 / 4,438 | 4,294† | 45.5% / 46.6% | −0.8 | 3,336 / 3,413 | 3,323† | 46.2% / 46.8% | +0.6 |

## Timing and scope

- CFTC reports start in 2000 on [mapped contracts](cftc_sources.csv). A three-year history is required. Before coverage begins, the position flag is unknown. The whole and recent columns therefore coincide for that input.
- Separate 10- and 20-session seasons can differ. The primary comparison requires coverage at both horizons and support from at least one without opposition from the other. Five paths means unanimity at 60 sessions. Only two different evidence families can enter a pair.
- The price age is the first eligible observation from 21, including any break before that close. Magnitude, volatility, analogue and positioning observations have separate clocks. [Source and release notes](evidence_sources.md) explain the coverage differences. Matched excess, effective months and 2–9 case cells are in the [guide](README.md).
