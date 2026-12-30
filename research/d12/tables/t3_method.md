# Thai customs releases

## Survey coverage

The [pinned source ledger](../code/t3_sources.csv) and [release table](t3_events.csv) give URLs, dates, event IDs and the observed price clocks. Release time T is in UTC, seven hours behind Bangkok.

- **29 Sep 2014 to 25 Jun 2026** · Investing calendar in XAUUSD-Calendar-Agent, annual files 2007–26, UTC+8 as in C03. All 126 THB “Custom-Based Trade Data (USD)” entries with both fields. The other 29 actuals have no survey in the archive. This is retrospective data. First-publication times and survey vintages cannot all be independently verified. The separate “Trade account” series was excluded.
- **24 Jul to 25 Dec 2026** · TradingView via the worrawoot-git calendar, country TH, source MOC, “Customs-Based Trade Data*”, six observations. At the 25 Jun overlap, Investing had −$6.60bn and TradingView −$6.12bn. The longer archive takes precedence at overlap.
- **25 Dec** · Event 1001701393203. TradingView's 24 Dec 21:59:23 UTC snapshot had −$11.10bn forecast and no actual. The 25 Dec 22:54:48 UTC snapshot had −$14.77bn actual. In the dated Perps-news archive, Sina at 03:38:20 UTC (b44fa5149788ee6847f9) also reported −$11.10bn consensus. Jin10 at 04:21:28 UTC reported −$9.99bn. Use the pre-release snapshot.
- **Classification** · Actual minus survey in USD bn divided by the sample SD of all earlier dated errors, minimum two. No subtraction of average error. For negative balances, z ≤ −1 is larger and z ≥ 1 is smaller, including forecasts of a surplus that came in as deficits. Ordinary includes both signs with absolute z below one. Two warm-up rows and 22 non-deficit tails enter the all-print base and appear separately in the [summary](t3_summary.csv).

## Market clocks

- **USDTHB** · OANDA one-minute bars through Nov 2026 and Yahoo THB=X five-minute bars for Dec 2026. Use completed bars only. Start at the last bar ending in [T−10m, T], then measure to the last in [T+30m, T+60m] and cumulatively to 17:00 New York on the release date and next FX session. The observed first endpoints were 49–60 min after T. There was no D0 on 26 Dec 2016. No release window crosses 31 Dec.
- **Dating** · OANDA daily candles labelled by their 17:00 New York opening date are assigned the next calendar date. December uses Yahoo 16:00–17:00 New York hourly bars. No Yahoo daily FX stamps. [22–25 Dec checks](t3_tail.csv) show USDTHB through 25 Dec, DXY and US 2y through 24 Dec. On 25 Dec every five-minute close from 05:10 through 17:00 New York was 34.02. This indication is in the event file only. The last changing mark was well after the first-hour reaction.
- **Net** · Difference of simple USDTHB and DXY percentage returns, in percentage points. From Mar 2024, Yahoo DX-Y.NYB hourly via AFRP and Yahoo, supplemented by Kubula 15-minute bars and Yahoo five-minute bars where available. Start at T or the last completed hour within 30 minutes before T, then to one hour later (30 or 60 minutes after T), same and next 17:00 New York. Pair USDTHB within two minutes of each intraday DXY mark, with the first quote no later than the DXY start and the endpoint within T+30 to T+60. Actual times are in [events](t3_events.csv). Missing required dates stay blank, including the 25 May 2026 DXY close and 27 Nov 2026 pre-release DXY.
- **Daily net fallback** · With no usable intraday DXY, use prior FX session to D0 or the following FX close. USDTHB 17:00 New York less DXY at its native close on those same dates. These are asynchronous and include overnight moves. D+1 requires D0 on both legs. No substitution from an earlier US session. All usable fallback windows run from Sep 2014 to Jan 2024. Up / n, signed median and median absolute size in pp follow.

| Deficit surprise | Prior → same close | Prior → next close |
|---|---:|---:|
| Larger | 6/10 · +0.003 · 0.279 | 6/10 · +0.244 · 0.377 |
| Smaller | 1/1 · +0.553 · 0.553 | 0/1 · −0.228 · 0.228 |
| Ordinary | 46/71 · +0.081 · 0.271 | 38/68 · +0.073 · 0.297 |
| All | 60/104 · +0.054 · 0.271 | 52/100 · +0.034 · 0.333 |

## State at the prior FX close

[C12 features](t3_pre.csv) for 24 Dec 2026 include 5/21-close USDTHB changes of −0.441% and −0.476%, above both 50/200-day means, 20-session realised volatility at 0.922 times its prior 252-session median, and US 2y changes of +4/+22 bp over 5/21 available prints. No baht contract in 2014–26 CFTC TFF archives. [Splits](t3_splits.csv) count every available reaction by state. [Five nearest](t3_nearest.csv) use the four available C12 blocks across prior releases with complete raw outcomes. No surprise or subsequent price enters distance.

## November imports and records

- The MOC [trade archive](../code/t3_sources.csv) via AsiaDecoded/Asia-vitals was processed 23 Dec 2026. World total exports less imports, Jan 1991 to Oct 2026, plus the November release. Strict new nominal USD lows, with Jan 1991 unrankable. [Ten records](t3_records.csv), nine observed next months. Eight narrowed and remained deficits. The base is [every deficit followed by an observed month](t3_deficits.csv), counting any improvement including a surplus. Recent records cluster and earlier monthly balances can be revised.
- Perps-news, 25 Dec 2026, UTC. CLS at 05:24:31 (aac75f5499cc8ce23560) reports $50.5bn imports and $35.7bn exports, rounded. TradingView MOC event 1001701393202 reports +68.1% YoY. The implied import rise is about $20.5bn, calculated as 50.5 × (1 − 1/1.681). Sina 04:16:20 (b1997b7243ca25d3db85) and Jin10 04:21:28 (9dcbc063111fd8592f85) cite Ministry figures of +104% YoY for fuel, +93% for capital goods and +65.5% for raw materials. These are growth rates. The broader categories cannot identify electronics or gold contributions.

## Sources wanted

The Ministry of Commerce trade portal (tradereport.moc.go.th) is outside the allowlist. November 2026 world totals and crude and refined oil rows in the public archive are zero placeholders. Comparable MOC gold, energy and electronics import values for Nov 2025 and Nov 2026 are needed for dollar contributions and shares. An earlier intraday DX-Y.NYB archive and original pre-release polls would improve timestamp coverage.
