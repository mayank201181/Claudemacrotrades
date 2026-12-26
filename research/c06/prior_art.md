# Dashboard comparisons

Public guides, dashboards and open code checked before the audit. Commercial products inform the display only. Every proposed comparison can use public inputs or fields already available to the view.

Years refer to the publication, dataset update or project creation. Undated guides carry n.d. Page text was checked through Exa. The linked pages are examples of presentation, not evidence of current prices or release schedules.

## G1 · Technicals and Trend

- [Technical Ratings](https://www.tradingview.com/support/solutions/43000614331-technical-ratings/) (TradingView, n.d.). Timeframe columns separate moving averages from oscillators. Show the completed bar and calculation family next to each signal so the reader can distinguish disagreement from a later intraday cut.
- [TA-Lib Functions](https://tradex-app.github.io/TradeX-chart/reference/indicators_talib/) (TradeX Chart, n.d.). Chart overlays and oscillators have distinct parameters and output types. Identify the input series, frame and lookback in the chart legend and preserve gaps during warm-up.
- [Stock Market Indices](https://github.com/sedzinfo/golemstockindices) (sedzinfo, 2026). A public index board puts relative performance, volatility and distance from highs together. Pair each extreme with a dated volatility comparison and an eligible peer count.

## G2 · Seasonality

- [Seasonality Charts](https://help.stockcharts.com/charts-and-tools/other-charting-tools/seasonality-charts) (StockCharts, 2024). A monthly histogram puts the frequency of positive years beside the average return. Give the numerator, eligible years and signed magnitude for the same complete window.
- [Learn using seasonals](https://www.tradingview.com/support/solutions/43000745201-learn-using-seasonals/) (TradingView, n.d.). Each year follows a separate path on a common calendar axis. Show the current year only through its last session and distinguish the full-year comparison set.

## G3 · Analogs

- [Historical analogs](https://www.alertachart.com/help/en/historical-analogs) (AlertaChart, n.d.). A divider separates matched history from the continuation, with optional volatility matching. Label each episode with start, cut and end. Explain how scale enters distance separately from the plotted path.
- [Historical Pattern Matching](https://github.com/TeknoTrader/Historycal-Pattern-Matching) (Nicola Chimenti, 2026). A public Streamlit tool contrasts time warping and correlation on normalized paths. Name the distance measure and show which dates line up. Keep overlays descriptive and exclude outcome scores.
- [Historical Graph](https://www.koyfin.com/help/charts-and-graphs/) (Koyfin, 2020). Multiple series can be transformed for comparison on one chart. Put each leg’s transformation, weight and reference date beside the overlay.

## G4 · Countries

- [Central bank policy rates dashboard](https://data.bis.org/topics/CBPOL/tables-and-dashboards) (BIS, n.d.). Country series are comparable in a global policy-rate panel. Display the instrument and effective date with change from the preceding decision, in basis points.
- [Economic Calendar](https://www.tradingview.com/support/solutions/43000759911-economic-calendar-track-all-major-market-events/) (TradingView, n.d.). Release time, country, actual, forecast and previous print appear together. Separate publication time from observation period. Include previous and revised values where the official release provides both.
- [MacroForecastbyCM](https://github.com/ChiragMirani/macro-dashboard) (Chirag Mirani, 2026). An open release calendar links dated forecasts, public comparisons and results. Record source and cutoff for each comparator. Leave unavailable comparisons blank and explain why.

## G5 · Hybrid and Vol

- [FX Options Vol Converter](https://www.cmegroup.com/education/articles-and-reports/fxo-vol-converter-user-guide) (CME Group, n.d.). The guide defines quoted pairs, inverted contracts, call-minus-put skew and the settle view. Label the call currency, tenor, delta convention and quote cutoff. Keep transaction proxies separate from comparable surface quotes.
- [Volatility Term Structure Tool](https://www.cmegroup.com/tools-information/quikstrike/quikstrike-volatility-term-structure-tool-user-guide.html) (CME Group, n.d.). ATM settlements are overlaid with the previous week by expiry. Match maturities and display the prior observation date and change in vol points.
- [Correlation heatmap and matrix](https://www.oanda.com/us-en/oanda-labs/correlation/) (OANDA, n.d.). Signed correlations are arranged by reference instrument and window. Keep leg orientation, sign, paired observations and lookback visible together.
- [Term Structure Data and Charts](https://www.cboe.com/tradable_products/vix/term_structure) (Cboe, n.d.). Option expirations and the calculation timestamp anchor the curve. Distinguish interpolation to constant tenor from a particular expiry and surface the timestamp.

## G6 · Drivers, laggards and flows

- [Factor analytics](https://quantbert.github.io/qrt/stats/factors.html) (qrt, n.d.). Rolling exposures and contributions are computed from aligned return panels. Separate beta from realized contribution and state the common sample and last paired session.
- [Institutional behavior indicators](https://globalmarkets.statestreet.com/research/portal/insights/indicators) (State Street Markets, n.d.). Demand, holdings and weights are presented as different measures. Label each public flow proxy by coverage, units and reporting period. Do not impute an institutional stock from a flow.
- [Relative Performance (A/B)](https://www.koyfin.com/help/relative-performance-relative-strength/) (Koyfin, 2021). Relative charts identify the series and reference benchmark. Name the basket and sign on each laggard so residuals cannot be mistaken for outright moves.

## G7 · CFTC and Positioning

- [Commitment of Traders Report User Guide](https://www.cmegroup.com/tools-information/quikstrike/quikstrike-cftc-commitment-of-traders-report-user-guide.html) (CME Group, n.d.). Open interest can be inspected by participant group. Expose gross legs with net and share of open interest. Use the regulator’s current release calendar, as the guide describes the old cadence.
- [Legacy — Futures Only](https://publicreportinghub.cftc.gov/Commitments-of-Traders/Legacy-Futures-Only/6dca-aqww) (CFTC, 2026). Legacy open interest splits commercial, non-commercial and non-reportable positions. Use report family, futures scope, contract code and position date in joins.
- [TFF — Futures Only](https://publicreportinghub.cftc.gov/Commitments-of-Traders/TFF-Futures-Only/gpe5-46if) (CFTC, 2026). Financial futures separate dealers, asset managers, leveraged funds and other reportables. Keep the participant definition visible alongside the report date and the weekly sampling rule.

## G8 · Alt data and Asia flows

- [PortWatch data and methodology](https://portwatch-imf-dataviz.hub.arcgis.com/pages/data-and-methodology) (IMF PortWatch, n.d.). The update log describes changes to coverage, port boundaries and estimated activity. Flag series breaks and provisional dates before comparing changes across years.
- [Chokepoints Monitor](https://worldbank.github.io/alternative-data-for-crisis/notebooks/disruptions-business-trade/chokepoints-monitor.html) (World Bank Data Lab, 2026). Related passages are compared across routes using vessel classes and transit measures. Show the comparator route, unit and matched period to distinguish rerouting from a change in total activity.
- [Trading by Type of Investors](https://www.jpx.co.jp/english/markets/statistics-equities/investor-type/07.html) (Japan Exchange Group, 2026). The publisher documents changes to market coverage and combined value and volume files. Read the table’s unit and weekly period explicitly, and label investor class and covered venues.

## G9 · History, YTD and Health

- [Download Data Help](https://alfred.stlouisfed.org/help/downloaddata) (St. Louis Fed, ALFRED, n.d.). The user can select vintage dates and separate revised observations. Carry the history cutoff and observation date through the display and the export.
- [Handle missing data in Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/guides/missing-data/) (Grafana Labs, n.d.). An absent series can be distinct from an empty query or a failed query. Keep an unknown or expired watchdog state visible even if the last good snapshot was green.
- [Data Units in FRED](https://www.stlouisfed.org/publications/page-one-economics/2021/11/15/data-units-in-fred) (Diego Mendez-Carbajo, St. Louis Fed, 2021). Transformations change the interpretation of the same series. Keep units, period anchor and comparison formula in the export and period selector.

## G10 · Digests, books, questions, voices and review

- [Custom News Screens](https://www.koyfin.com/help/custom-news-screens/) (Koyfin, 2022). News views can be scoped by subject and source. Keep edition, source and observation time together in each view, including an empty selection.
- [Track Record](https://www.metaculus.com/questions/track-record/) (Metaculus, n.d.). Questions predicted, questions scored and a baseline score are reported separately. Separate eligible, resolved and scored counts for each horizon and show the matched baseline.
- [View notification history](https://grafana.com/docs/grafana-cloud/observe-and-act/alert-and-measure-reliability/alerting/monitor-status/view-notification-history/) (Grafana Labs, n.d.). Delivery history lets an operator distinguish a sent notification from a failure. Give each expected edition a visible delivery state, last accepted date and reason when unavailable.
