# D12b · Coverage by test

[Verdicts](verdicts.md) · [Code and data audit](code/README.md) · [Frozen rules](frozen.md)

“Done” describes execution, regardless of the direction of the result. “Partial” identifies a missing input or window. Each chance test uses 19,999 shuffles plus the original assignment. The BH adjustment is shared across the three items.

| Item | Test | Status | Coverage and limits |
|---|---|---|---|
| 1 · Brent / Nifty | 1. Prior research | done | Three public oil and Indian equity studies. None tests the exact year-turn rule. |
| 1 · Brent / Nifty | 2. Fresh evidence | done | 13 pre-2002 Sensex starts, 275 non-January Nifty starts and five markets over 25 common Januaries. Pool weights each year once. Early BSE bases precede the oil signal. |
| 1 · Brent / Nifty | 3. Chance and FDR | done | 198 January comparisons, 594 statistics. Raw 0.200%, search 26.465%, BH q 79.395%. |
| 1 · Brent / Nifty | 4. Matched controls | done | Seven nearest same-trend pairs. Five pass the 1 SD limits on prior Nifty and concurrent S&P 500. Both below-trend triggers lack close controls. |
| 1 · Brent / Nifty | 5. Fragility | done | Six cut-offs and five horizons on both contracts, 25 year omissions. One public CO1/CO2 archive matches all 50 original front marks and supplies both ranks for 25 starts. |
| 1 · Brent / Nifty | 6. Path | done | All seven hits, 35 NSE high/low bars and pre-window ATR(20). Intraday ordering is unknown. |
| 1 · Brent / Nifty | 7. Today | done | 24 Dec front and second marks, exact and cent thresholds, dated expiries and 31 Dec ranks. The trigger remains provisional. |
| 2 · ISM / US 10y | 1. Prior research | done | Four public studies, including a 10-year futures response and a regime check. Their regressions do not estimate the frozen tail frequency. |
| 2 · ISM / US 10y | 2. Fresh evidence | done | All four comparisons run. Pre-2019 ZN and services cash agree, flash ZN through Mar 2026 does not. The mirror was already visible in D12. October 2026 services lacks cash marks. |
| 2 · ISM / US 10y | 3. Chance and FDR | done | 1,385 comparisons, 5,540 statistics. Raw 0.360%, search 100%, BH q 100%. |
| 2 · ISM / US 10y | 4. Matched controls | done | Nine distinct ordinary controls. Eight prior five-close changes match exactly and one is 1 bp away. |
| 2 · ISM / US 10y | 5. Fragility | partial | Full 60-minute and close grids, with and without 2019. At 30 minutes only two ordinary cash releases have exact marks. Separate ZN prices cover all nine misses. |
| 2 · ISM / US 10y | 6. Path | done | Cash excursions in bp and prior ^TNX ATR for all 9 hits, matched controls and remaining ordinary releases. Hourly highs and lows can miss brief reversals. |
| 2 · ISM / US 10y | 7. Today | done | 5 Jan 2027 holiday-adjusted date, TradingView snapshot 26 Dec 02:59:51 UTC and conditional threshold from 240 earlier ForexFactory errors. The live consensus remains provisional. |
| 3 · Thai trade / USDTHB | 1. Prior research | done | Three public studies cover trade surprises and FX. None tests this exact Thai customs window. |
| 3 · Thai trade / USDTHB | 2. Fresh evidence | partial | Both Thai halves and three foreign calendars tested. No foreign miss has all required active quotes. ECB two-fixing-day windows are weaker evidence only. |
| 3 · Thai trade / USDTHB | 3. Chance and FDR | done | 190 comparisons, 760 statistics. Raw 22.965%, search 100%, BH q 100%. |
| 3 · Thai trade / USDTHB | 4. Matched controls | done | All 19 misses have ordinary RV20 controls. Seven also have paired intraday DXY marks. Earlier daily net returns are separate. |
| 3 · Thai trade / USDTHB | 5. Fragility | done | Four cut-offs at exact 60 minutes, the D12 first-hour convention and both 17:00 NY closes. Ordinary counts shown for each cell. |
| 3 · Thai trade / USDTHB | 6. Path | done | All 19 completed paths have THB and ATR excursions, one-month realised daily moves and matched ordinary paths. Full following-day candles verify extrema. |
| 3 · Thai trade / USDTHB | 7. Today | done | The 25 Dec forecast, actual, first hour, last changing indication and 28 Dec endpoint are documented. The missing holiday close excludes the release from scoring. |

Each item has one SVG and CSV event ledgers. The [search inventory](tables/search_family.csv) and [FDR results](tables/chance.csv) cover all three. The [digest](codex_research.json) uses the original signal counts and the latest dated input for each item.
