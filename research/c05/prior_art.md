# Public design references

Each reference informs a display or validation choice. The build needs no paid data feed, vendor formula or external runtime code.

- [Tickmill’s synopsis of Goldman Sachs positioning](https://www.tickmill.com/blog/institutional-insights-goldman-sachs-sp500-positioning-key-levels-11226) — The desk tracks pivots and conditional estimates across horizons. Show signed distances and the number of public model rules that would change. Holdings, leverage and actual flows remain unknown.
- [TradingView Technical Ratings](https://www.tradingview.com/support/solutions/43000614331-technical-ratings/) — A table groups moving averages and oscillators across timeframes. Show three completed signs and family votes so repeated variants cannot dominate a family.
- [StockCharts percentage above a moving average](https://chartschool.stockcharts.com/table-of-contents/market-indicators/percent-above-moving-average) — Participation has an explicit denominator. Report the fraction in each TL1 state, its matched change, ranks and the count of eligible names.
- [OANDA Currency Strength](https://www.oanda.com/us-en/oanda-labs/currency-strength/) — Base and quote orientation determines the sign. Use the same New York roll and aggregate each currency across peers over three horizons with own-history z-scores.
- [Multi-Timeframe RSI Percentile Map on TradingView](https://www.tradingview.com/script/9wnid0S6-IND002-Multi-Timeframe-RSI-Percentile-Map/) — The community implementation illustrates rolling ranks by horizon. Compare current RSI and extension with the same instrument’s earlier observations.
- [TA-Lib](https://github.com/TA-Lib/ta-lib) — The open-source indicator library is a reference for smoothing, warm-up and boundary cases. Retain the tested desk kernels and explicitly document A51’s flat RSI convention.
- [Carver’s PySystemTrade example](https://github.com/robcarver17/pysystemtrade/blob/master/examples/introduction/asimpletradingrule.py) — The example scales an exponential crossover by volatility. Keep that model family separate from the SMA labels and state the sign convention before comparing it with TM1.
