# Positioning visible at the 30 December 2026 cutoff

**Equity-index futures show a split between managers and funds.** In S&P E-minis, leveraged funds added 59,741 net shorts from 21 to 28 December as asset managers added 39,506 net longs. Leveraged funds were near the bottom of their three-year distribution while managers were near the top. That creates potential for short covering through the bounce high or manager de-risking on a renewed break. Neither is an observed net market-wide directional bet. Nasdaq mini positioning looks much less stretched on this measure.

These are CFTC Traders in Financial Futures, futures only. The latest report measures **28 December** and is dated **30 December**, stale by two calendar days at the close. The public posting has a date without a verified intraday timestamp. Use it as current context after publication, never as input to the historical signals. The [dated reports](../cases/positions_sources.csv) cross-check all open interest, manager and leveraged long/short counts against annual files. [Net contracts](../cases/positions.csv) exclude spreading. [22–30 Dec release audit](../cases/positions_audit.csv) distinguishes days without a release from a new observation.

| Contract | Leveraged net | Change from 21 Dec | % OI · percentile | Asset manager net | Change from 21 Dec | % OI · percentile |
|---|---:|---:|---:|---:|---:|---:|
| E-mini S&P 500 | −435,924 | −59,741 | −23.26% · 4 | +939,191 | +39,506 | +50.10% · 94 |
| Nasdaq mini | −9,491 | +466 | −3.65% · 83 | +73,766 | +965 | +28.36% · 67 |
| CME Nikkei, JPY | +163 | −107 | +0.75% · 22 | +5,666 | −238 | +26.12% · 83 |
| VIX | −9,665 | +5,575 | −3.18% · 77 | −2,748 | −21,891 | −0.90% · 50 |
| 10y T-note | −2,696,935 | −89,703 | −42.91% · 7 | +3,256,758 | +13,984 | +51.82% · 98 |
| 10y Eris SOFR | −108,206 | +462 | −40.60% · 81 | +11,789 | 0 | +4.42% · 90 |

Ranks use the midrank of net contracts as a share of open interest against all reports in the trailing three calendar years through 28 December, 158 observations per contract from 2 January 2024. Percentiles are within contract and participant group. The CME Nikkei contract covers only a fragment of the market. VIX futures are separate from cash volatility and options.

**Rates pain point.** Short Treasury futures can reflect a hedged cash-futures basis position. A rally led by Treasuries could widen the swap spread even during heavy issuance. The Eris contract observes one listed market. Aggregated futures positions do not reveal dealer hedges, matched-DV01 spread books, the swapped proportion of new issues or how much receiving is in the price. Avoid subtracting contract counts across the two legs. [Timing and execution](t04_evidence.md) · [calculation](../code/positioning.py)
