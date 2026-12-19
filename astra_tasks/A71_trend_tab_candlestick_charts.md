TASK A71: CANDLESTICK CHART FROM EVERY TREND TAB ROW (REUSE THE TECHNICALS CHART, DO NOT BUILD A NEW ONE)

Repo: https://github.com/mayank201181/Claudemacrotrades (public). Start from main at commit 93c74f0b or later (19 Dec 2026). Read STATUS.md, README.md, AGENTS.md and docs/history.md first. Live app: https://macro-desk-lake.vercel.app (tab "Trend"; compare with tab "Technicals" and tab "Historical data"). Open DRAFT pull requests only, branch astra/a71-*; we verify, run Codex review and merge.

WHY. On the Trend tab the PM taps a market row and gets the detail card (trend/momentum state, MA20/100/200 in ATR, RSI, RV, 52w range, flip ladder). He wants one more tap from that card to open the candlestick chart for that market, with the usual horizon buttons on top: 1M, 3M, 6M, 1Y, 2Y, 5Y, 10Y, 20Y, Max. The Technicals tab already has exactly this chart. This task is wiring, not a new chart.

0. REPO FACTS (do not rediscover)
- site/technical-charts.js exposes window.MacroDeskCharts = {mount, open}. open(asset, options) shows the full-screen chart sheet (horizons 1M..20Y + ALL, daily/weekly, pinch zoom, SMA/Bollinger/Ichimoku overlays, back button closes it). See how site/technicals.js calls it (chartButton(), chartOptions(asset), the data-chart click handler near line 849): options carry load, build (technicals index build_id), owner, catalog, trigger.
- Candles come from site/chart-data.js (window.MacroDeskChartData.load), private Vercel Blob behind the Supabase session; anonymous calls get 401. Keep it that way. Never put candles or prices on a public branch or in the public trend-data files.
- Lightweight Charts 5.3.0 is vendored under site/vendor/. Do not add another chart library or CDN.
- The Trend grid and its row card live in site/trend.js (grid PR #725). Data: trend-data branch ta_summary.json, rows[] keyed by r.asset (150 rows at 19 Dec).
- trend.js already maps Trend ids to Technicals ids: venues {AS51:ASX200, TWSE:TAIEX, JGB10Y:JP10Y, EUR10Y_AAA:EU10Y, SILVER:SILVER_FUT, UST2Y:US2Y, UST5Y:US5Y, UST10Y:US10Y, UST30Y:US30Y}, h4ids {NKY:N225, GOLD:GOLD_FUT, ...}, r.technical_id where present, and joint{} for ratio/spread rows. Reuse one mapping; do not add a third copy.
- Coverage we measured on 19 Dec: 131 of 150 Trend ids are Technicals ids as is; the alias maps cover NKY, AS51, TWSE, GOLD, SILVER, JGB10Y, EUR10Y_AAA, UST2Y/5Y/10Y/30Y. Left without a direct candle series: the 8 ratio/spread rows COPPER_GOLD, GOLD_SILVER, NDX_SPX, HSI_SPX, KOSPI_SPX, US_DE_10Y, US_JP_10Y, US_JP_2Y (and SPX_UTEN if present). Re-check this list on the day.
- The Historical data tab (site/history-chart.js, private Blob, sign-in only) holds longer daily OHLC per series. Technicals candles may be shorter than 20Y for some series.

1. BUILD (one draft PR, site/ only unless step 3 needs a data change)
- In the Trend row detail card, add a clear "Chart" button (same icon and class as Technicals' ti-chart-button) in the card header next to the market name. Tapping it calls MacroDeskCharts.open for the mapped asset. Do not change what a row tap does today (it still opens the card); the chart is the second tap, as the PM asked. Optional: the same small chart icon beside the ticker in the pinned Market column, only if it does not widen that column on a phone (390 px).
- trend.js must load technical-charts.js/chart-data.js lazily or rely on index.html already loading them (check); the Trend tab must not get slower to first paint.
- Default horizon when opened from Trend: 6M daily. Keep the horizon chips 1M 3M 6M 1Y 2Y 5Y 10Y 20Y Max (rename ALL to Max only if Technicals agrees; one label for both tabs).
- Rates rows are yields (e.g. EUR5YESTR, US10Y): candles in yield, axis in %, changes in bp, as Technicals already does for unit 'bp'. Check one DTCC-derived swap row (EUR5YESTR) where daily OHLC may be print ranges: label it as Technicals does, never invent OHLC.
- Overlays: add a "Trend MAs" overlay set matching the Trend card (MA20, MA100, MA200, and MA5/MA35 for the 5/35 trend), off by default. Use the chart's own tape; do not plot the public flip distances as prices.

2. LONGER HISTORY (Max and 20Y must mean something)
- For each of the 150 rows, report bars available in the Technicals candle store vs the Historical data store (first date, last date). Where History is longer, let the Trend chart (and Technicals' chart, same code path) use History bars for horizons beyond the Technicals range, with a dashed splice marker and a note, the way history-chart.js already marks splices. Same close convention required (FX 17:00 New York); if the two tapes disagree at the splice by more than 0.5 ATR, do not splice: show Technicals only and say "longer history in Historical data".
- No new data job unless unavoidable; if one is needed, say why before building it.

3. RATIO AND SPREAD ROWS
- For the 8 rows in section 0, build the series on the fly from the two legs on aligned dates (ratio for X_Y equity/metal ratios, difference in bp for US_DE/US_JP yield spreads), using the same leg ids trend.js already uses in joint{}. Show it as a close-only line (not candles: OHLC of a ratio from leg OHLC is not a real bar), say so in the chart note, and still offer the horizon chips.
- Where a leg is missing or the dates do not overlap, show the button disabled with a title saying which leg is missing. Never hide the row.

4. TESTS AND CHECKS
- Extend the existing local render test route (tests/technicals_render.cjs and tests/technicals/technicals_layout.py; Chromium at /opt/pw-browsers/chromium) with a Trend case: open a row card, tap Chart, sheet opens with 9 horizon chips; back button closes the sheet and leaves the card open; signed-out state shows the sign-in message, not an error.
- A coverage table in the PR body: Trend id -> chart source (Technicals / Technicals+History / computed ratio / none) for all rows. Target: every row has a chart; list any that do not, with the reason.
- Phone check at 390x844: the sheet fits, chips wrap on one or two lines, pinch zoom works, no horizontal scroll on the Trend table.
- No numbers in PR text or logs beyond counts and dates (public repo).

5. GUARDRAILS
DRAFT PRs astra/a71-* only. Do not merge, mark ready, or push to main or any data branch. No workflow runs, no SQL, no Supabase or Vercel settings changes, no logins or test accounts, no new secrets. Do not circumvent any source block. If you need something only the PM can give, stop and list it in one message.

6. DELIVER: the draft PR link(s), the coverage table, and a short note of anything you could not do and why.
