# FX continuity at a seven-day limit

**25,535 of 536,524 selected rows (4.8%) cross a gap longer than seven calendar days.** 18 of the 65 pairs with a selection are affected. Of 37,256 available pair and window combinations, 36,058 still have at least one eligible historical date. Repeated dates across lengths, ranks and metrics count separately in the row totals.

**A +20 label counts completed rolls. Missing weekdays can stretch the horizon.** These current 120-change windows span the most weekdays. [USDTWD through 2026-12-11](wide/charts/USDTWD.png) spans 205 weekdays (one match, +20 in 44 calendar days and +60 in 140). [USDTRY through 2026-12-11](wide/charts/USDTRY.png) spans 200 weekdays (5 matches, +20 in 28–82 calendar days and +60 in 84–173). [USDTHB through 2026-12-11](wide/charts/USDTHB.png) spans 177 weekdays (one match, +20 in 38 calendar days and +60 in 114). [Elapsed time by pair](#elapsed-time-by-pair) gives the exact range for each card.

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

## Elapsed time by pair

The [default volatility cards](wide/chart_index.csv) use 120 observed changes where possible. The weekday columns count Monday through Friday, including holidays, after the starting close through the endpoint. The last two columns count all calendar days from each historical endpoint through the indicated observation. Ranges span the selected matches before the seven-day check. A single match supplies no dispersion estimate.

| Pair and last roll | Changes | Current weekdays | Prior weekdays | Matches | Days to +20 | Days to +60 |
|---|---:|---:|---:|---:|---:|---:|
| [USDTWD · 2026-12-11](wide/charts/USDTWD.png) | 120 | 205 | 211 | 1 | 44 | 140 |
| [USDTRY · 2026-12-11](wide/charts/USDTRY.png) | 120 | 200 | 124–220 | 5 | 28–82 | 84–173 |
| [USDTHB · 2026-12-11](wide/charts/USDTHB.png) | 120 | 177 | 163 | 1 | 38 | 114 |
| [EURHUF · 2026-12-11](wide/charts/EURHUF.png) | 120 | 153 | 120–124 | 5 | 28–31 | 84–87 |
| [USDHUF · 2026-12-11](wide/charts/USDHUF.png) | 120 | 153 | 120–150 | 5 | 28–34 | 84–94 |
| [NOKJPY · 2026-12-14](wide/charts/NOKJPY.png) | 120 | 127 | 123–135 | 5 | 28–30 | 84–88 |
| [EURMXN · 2026-12-14](wide/charts/EURMXN.png) | 120 | 126 | 120–140 | 5 | 28–33 | 84–92 |
| [USDMXN · 2026-12-14](wide/charts/USDMXN.png) | 120 | 126 | 124–134 | 5 | 28–34 | 88–99 |
| [CHFNOK · 2026-12-14](wide/charts/CHFNOK.png) | 120 | 125 | 123–133 | 5 | 28–30 | 84–86 |
| [GBPNOK · 2026-12-14](wide/charts/GBPNOK.png) | 120 | 125 | 122–138 | 4 | 28–30 | 84–86 |
| [NOKSEK · 2026-12-14](wide/charts/NOKSEK.png) | 120 | 125 | 122–135 | 5 | 28–30 | 85–88 |
| [NZDNOK · 2026-12-14](wide/charts/NZDNOK.png) | 120 | 125 | 122–144 | 5 | 28–32 | 84–89 |
| [CADNOK · 2026-12-14](wide/charts/CADNOK.png) | 120 | 123 | 122–135 | 5 | 28–31 | 84–88 |
| [EURNOK · 2026-12-14](wide/charts/EURNOK.png) | 120 | 123 | 120–123 | 5 | 28 | 84 |
| [USDNOK · 2026-12-14](wide/charts/USDNOK.png) | 120 | 123 | 120–123 | 5 | 28–31 | 84–97 |
| [AUDNOK · 2026-12-14](wide/charts/AUDNOK.png) | 120 | 122 | 121–140 | 5 | 28–29 | 84–89 |
| [GBPSGD · 2026-12-14](wide/charts/GBPSGD.png) | 120 | 122 | 121–128 | 5 | 28–31 | 84–90 |
| [CHFJPY · 2026-12-14](wide/charts/CHFJPY.png) | 120 | 121 | 120–124 | 5 | 28–29 | 84–86 |
| [AUDCAD · 2026-12-14](wide/charts/AUDCAD.png) | 120 | 120 | 120–122 | 5 | 28 | 84–85 |
| [AUDCHF · 2026-12-14](wide/charts/AUDCHF.png) | 120 | 120 | 120–139 | 5 | 28–29 | 84–92 |
| [AUDCNH · 2026-12-14](wide/charts/AUDCNH.png) | 120 | 120 | 120–126 | 5 | 28–31 | 84–88 |
| [AUDJPY · 2026-12-14](charts/AUDJPY.png) | 120 | 120 | 120–122 | 5 | 28 | 84 |
| [AUDNZD · 2026-12-14](wide/charts/AUDNZD.png) | 120 | 120 | 120–124 | 5 | 28–30 | 84–86 |
| [AUDSEK · 2026-12-14](wide/charts/AUDSEK.png) | 120 | 120 | 121–136 | 5 | 28–31 | 84–91 |
| [AUDSGD · 2026-12-14](wide/charts/AUDSGD.png) | 120 | 120 | 120–126 | 5 | 28–32 | 84–91 |
| [AUDUSD · 2026-12-14](charts/AUDUSD.png) | 120 | 120 | 120–129 | 5 | 28 | 84–87 |
| [CADCHF · 2026-12-14](wide/charts/CADCHF.png) | 120 | 120 | 120–122 | 5 | 28 | 84–87 |
| [CADJPY · 2026-12-14](wide/charts/CADJPY.png) | 120 | 120 | 120–123 | 5 | 28–31 | 84–87 |
| [CADSEK · 2026-12-14](wide/charts/CADSEK.png) | 120 | 120 | 120–137 | 5 | 28–32 | 84–91 |
| [CHFSEK · 2026-12-14](wide/charts/CHFSEK.png) | 120 | 120 | 121–134 | 5 | 28–32 | 85–88 |
| [EURAUD · 2026-12-14](wide/charts/EURAUD.png) | 120 | 120 | 120–122 | 5 | 28 | 84–88 |
| [EURCAD · 2026-12-14](wide/charts/EURCAD.png) | 120 | 120 | 120–129 | 5 | 28–30 | 84–91 |
| [EURCHF · 2026-12-14](wide/charts/EURCHF.png) | 120 | 120 | 120–122 | 5 | 28–29 | 84–88 |
| [EURCNH · 2026-12-14](wide/charts/EURCNH.png) | 120 | 120 | 121–124 | 5 | 28–31 | 84–90 |
| [EURGBP · 2026-12-14](charts/EURGBP.png) | 120 | 120 | 120–123 | 5 | 28 | 84–87 |
| [EURJPY · 2026-12-14](wide/charts/EURJPY.png) | 120 | 120 | 120–123 | 5 | 28 | 84 |
| [EURNZD · 2026-12-14](wide/charts/EURNZD.png) | 120 | 120 | 120–135 | 5 | 28–30 | 84–93 |
| [EURSEK · 2026-12-14](wide/charts/EURSEK.png) | 120 | 120 | 120–123 | 5 | 28–30 | 84–89 |
| [EURSGD · 2026-12-14](wide/charts/EURSGD.png) | 120 | 120 | 120–131 | 5 | 28–29 | 84–87 |
| [EURUSD · 2026-12-14](charts/EURUSD.png) | 120 | 120 | 120–123 | 5 | 28 | 84 |
| [EURZAR · 2026-12-14](wide/charts/EURZAR.png) | 120 | 120 | 120–122 | 5 | 28–32 | 84–88 |
| [GBPAUD · 2026-12-14](wide/charts/GBPAUD.png) | 120 | 120 | 120–122 | 5 | 28–31 | 84–88 |
| [GBPCAD · 2026-12-14](wide/charts/GBPCAD.png) | 120 | 120 | 121–123 | 5 | 28–29 | 84–88 |
| [GBPCHF · 2026-12-14](wide/charts/GBPCHF.png) | 120 | 120 | 120–123 | 5 | 28 | 84–86 |
| [GBPJPY · 2026-12-14](wide/charts/GBPJPY.png) | 120 | 120 | 120–124 | 5 | 28–29 | 84–86 |
| [GBPNZD · 2026-12-14](wide/charts/GBPNZD.png) | 120 | 120 | 120–125 | 5 | 28–33 | 84–91 |
| [GBPSEK · 2026-12-14](wide/charts/GBPSEK.png) | 120 | 120 | 121–137 | 5 | 28–32 | 84–88 |
| [GBPUSD · 2026-12-14](charts/GBPUSD.png) | 120 | 120 | 120–124 | 5 | 28 | 84 |
| [GBPZAR · 2026-12-14](wide/charts/GBPZAR.png) | 120 | 120 | 123–134 | 5 | 28–32 | 84–88 |
| [NZDCAD · 2026-12-14](wide/charts/NZDCAD.png) | 120 | 120 | 120–121 | 5 | 28–29 | 84–89 |
| [NZDCHF · 2026-12-14](wide/charts/NZDCHF.png) | 120 | 120 | 120–129 | 5 | 28 | 84–86 |
| [NZDJPY · 2026-12-14](wide/charts/NZDJPY.png) | 120 | 120 | 120–130 | 5 | 28–32 | 84–88 |
| [NZDSEK · 2026-12-14](wide/charts/NZDSEK.png) | 120 | 120 | 122–147 | 5 | 28–32 | 84–88 |
| [NZDUSD · 2026-12-14](wide/charts/NZDUSD.png) | 120 | 120 | 120–123 | 5 | 28–31 | 84–89 |
| [SEKJPY · 2026-12-14](wide/charts/SEKJPY.png) | 120 | 120 | 121–152 | 5 | 28–30 | 85–90 |
| [SGDCNH · 2026-12-14](wide/charts/SGDCNH.png) | 120 | 120 | 120–127 | 4 | 28–29 | 84–89 |
| [SGDJPY · 2026-12-14](wide/charts/SGDJPY.png) | 120 | 120 | 120–123 | 5 | 28 | 84 |
| [USDCAD · 2026-12-14](charts/USDCAD.png) | 120 | 120 | 120–121 | 5 | 28 | 84–87 |
| [USDCHF · 2026-12-14](wide/charts/USDCHF.png) | 120 | 120 | 120–122 | 5 | 28 | 84 |
| [USDCNH · 2026-12-14](charts/USDCNH.png) | 120 | 120 | 125–139 | 5 | 28–35 | 84–105 |
| [USDHKD · 2026-12-14](wide/charts/USDHKD.png) | 120 | 120 | 121–131 | 5 | 28–38 | 84–102 |
| [USDJPY · 2026-12-14](charts/USDJPY.png) | 120 | 120 | 120–122 | 5 | 28–29 | 84–85 |
| [USDSEK · 2026-12-14](wide/charts/USDSEK.png) | 120 | 120 | 120–129 | 5 | 28–30 | 84–92 |
| [USDSGD · 2026-12-14](wide/charts/USDSGD.png) | 120 | 120 | 120–127 | 5 | 28–31 | 84–97 |
| [USDZAR · 2026-12-14](wide/charts/USDZAR.png) | 120 | 120 | 120–135 | 5 | 28–32 | 84–91 |

## What was checked

- All 752 daily widths from 5 to 756 changes were evaluated for every pair. Fixed windows and turn lengths appearing in the core dashboard are covered by the same numeric widths. The turn itself is not redated.
- Both endpoints require the full lookback and the 60-return scale inside one segment. The entire next 60 observed sessions must stay inside the historical segment. Its final close must precede the start of both current inputs. The original freshness cutoff is unchanged.
- Eligibility counts use dates and valid trailing scales. The recomputed 14-day counts are checked against each published distance method. At seven days, the search counts all surviving eligible dates before spacing. Retained selections are the existing picks that still pass, without substitutions or reranking. The seven-day limit still permits missing weekdays.

- The [hourly audit](fx_continuity_hourly.csv) counts valid primary Yahoo hours before daily cleaning for fallback and missing pairs. The denominator covers every weekday roll fully inside the time range, including holidays. Older provider epochs are excluded.

[Pair summary](fx_continuity.csv) · [Every width](fx_continuity_windows.csv.gz) · [Flagged ranks and affected horizons](fx_continuity_flags.csv.gz) · [Code](../code/fx_continuity.py)
