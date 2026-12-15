# FX continuity at a seven-day limit

**25,535 of 536,524 selected rows (4.8%) cross a gap longer than seven calendar days.** 18 of the 65 pairs with a selection are affected. Of 37,256 available pair and window combinations, 36,058 still have at least one eligible historical date. Repeated dates across lengths, ranks and metrics count separately in the row totals.

The audit covers 75 direct spot pairs through 2026-12-14T23:53:42+00:00. 45 of 45 G10 pairs retain some support. DXY has its own exchange clock. All FX rolls still require 24 observed hours ending at 17:00 New York. The seven-day rule is an additional sensitivity check on the [atlas](method.md).

**Pairs without a qualifying window under the seven-day rule**  EURBRL, EURINR, EURKRW, USDBRL, USDCNY, USDIDR, USDINR, USDKRW, USDMYR, USDPHP, USDTWD.

## USDKRW on a shorter clock

The tape contains 175 completed rolls, 0 on Mondays. The longest sequence covering every weekday has 4 rolls. A break after more than seven calendar days divides the history into 25 segments, with 80 rolls in the last and 80 in the longest. The standard search requires at least 121 closes within the historical segment before checking separation from the current path.

The [primary hourly feed](fx_continuity_hourly.csv) has 0 complete Mondays out of 104 covered. The required Sunday 17:00 bar was valid in 0 of those weeks. The 2026-12-14 session supplied 22 valid hours. Missing New York hour starts were 17:00, 18:00. No earlier close substitutes for them.

**Separate illustration.** The last qualifying Friday path uses 4 observed changes on 2026-12-04, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11. Earlier Friday paths must share precisely these calendar offsets and have an actual close seven days later, strictly before the current window. No missing close is filled. The following week may have a different number of intermediate observations.

11 eligible endpoints run from 2026-08-21 to 2026-11-20 in 1 segment. At most 4 complete lookback and continuation intervals share no dates. The endpoints are 50 observed sessions apart. The atlas spacing of 60 observations allows at most 1 selection.

The single closest path runs from 2026-10-30 through 2026-11-06 (Pearson correlation +0.873). USDKRW moved -2.09% through the next Friday, 2026-11-13. Positive means more won per dollar. Correlation compares closing levels through the match. The earlier date wins a tie. Only this short illustration omits the 60-return volatility scale and uses a one-week calendar continuation. The other paths overlap. They supply no independent hit rate or forecast.

[Dated overlay](fx_continuity_krw.png) · [All eligible templates](fx_continuity_krw.csv)

## Where selected rows cross a gap

A row can cross gaps in several places. The union counts each such row once.

| Pair | Selected | Current | Historical | Following | Union | Share |
|---|---:|---:|---:|---:|---:|---:|
| USDTWD | 613 | 39 | 317 | 398 | 613 | 100.00% |
| USDTRY | 5,445 | 4,605 | 710 | 1,256 | 5,021 | 92.21% |
| USDTHB | 1,004 | 97 | 0 | 235 | 332 | 33.07% |
| SEKJPY | 3,150 | 0 | 837 | 0 | 837 | 26.57% |
| AUDCAD | 11,280 | 1,815 | 691 | 0 | 2,506 | 22.22% |
| AUDCHF | 11,280 | 1,785 | 485 | 6 | 2,276 | 20.18% |
| USDHKD | 11,280 | 0 | 2,253 | 1 | 2,254 | 19.98% |
| GBPCAD | 11,280 | 1,770 | 417 | 7 | 2,194 | 19.45% |
| CADCHF | 11,280 | 1,785 | 138 | 108 | 2,031 | 18.01% |
| GBPAUD | 11,280 | 1,785 | 137 | 2 | 1,924 | 17.06% |
| EURCAD | 11,280 | 1,785 | 115 | 0 | 1,900 | 16.84% |
| AUDNZD | 11,280 | 0 | 825 | 221 | 1,046 | 9.27% |
| USDZAR | 11,280 | 0 | 992 | 27 | 1,019 | 9.03% |
| USDMXN | 11,280 | 0 | 894 | 63 | 896 | 7.94% |
| EURMXN | 9,165 | 0 | 372 | 0 | 372 | 4.06% |
| CADJPY | 11,280 | 0 | 225 | 0 | 225 | 1.99% |
| EURHUF | 6,045 | 0 | 87 | 0 | 87 | 1.44% |
| EURAUD | 11,280 | 0 | 0 | 2 | 2 | 0.02% |

## What was checked

- All 752 daily widths from 5 to 756 changes were evaluated for every pair. Fixed windows and turn lengths appearing in the core dashboard are covered by the same numeric widths. The turn itself is not redated.
- Both endpoints require the full lookback and the 60-return scale inside one segment. The entire next 60 observed sessions must stay inside the historical segment. Its final close must precede the start of both current inputs. The original freshness cutoff is unchanged.
- Eligibility counts use dates and valid trailing scales. The recomputed 14-day counts are checked against each published distance method. At seven days, the search counts all surviving eligible dates before spacing. Retained selections are the existing picks that still pass, without substitutions or reranking. The seven-day limit still permits missing weekdays.

- The [hourly audit](fx_continuity_hourly.csv) counts valid primary Yahoo hours before daily cleaning for fallback and missing pairs. The denominator covers every weekday roll fully inside the time range, including holidays. Older provider epochs are excluded.

[Pair summary](fx_continuity.csv) · [Every width](fx_continuity_windows.csv.gz) · [Flagged ranks and affected horizons](fx_continuity_flags.csv.gz) · [Code](../code/fx_continuity.py)
