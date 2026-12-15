# Which past episodes shared the current readings?

**SPX at 2026-12-14 · Down M0.** Index vs its five-session mean was −1.94%. The fast mean sat −3.60% from the 35-session mean. 0 of nine equity markets were above their own five-session mean. The [desk branch](desk_state.md) uses a separate trend calculation.

**Two ways to compare.** The first set uses both loss cutoffs (72 dates). The wider selection starts afresh from 75 chart, macro and event dates. In each set, compare the readings on days when SPX subsequently ended flat or higher after 31 sessions with readings before all negative endings. The rows use only available values. Read the counts before drawing any parallel.

[Initial readings](diagnostic_now.csv) · [Every split including severe declines](diagnostic_summary.csv) · [Dated inputs by match](diagnostic_matches.csv.gz) · [First week](early.md) · [Overlay index](diagnostic_charts.csv)

## A58 trend and momentum

The historical comparison uses [C01’s definition](https://github.com/mayank201181/Claudemacrotrades/blob/c6cfd84df28b3c2a50497035727c343dff599985/research/c01/definitions.md). T is the direction of SMA5 minus SMA35. M0 means the close stayed on the trend side of SMA5. M2 means an opposing close broke the previous five-session high or low. M1 is the remaining countertrend case. Missing extremes leave the state blank. The current TL1 count and this reconstruction use different universes. [State counts](technical_states.csv).

|Same state today|Matches|Flat/up|Down|Much worse|Median +5|Median end|
|---|---:|---:|---:|---:|---:|---:|
|CORE|8|6|2|0|+0.42%|+3.97%|
|CORE_WEAK|7|5|2|0|+0.43%|+6.15%|
|EXTENDED|29|23|5|1|+1.66%|+3.23%|
|EXTENDED_WEAK|26|21|4|1|+1.90%|+5.24%|
|DROP|43|22|13|8|+1.52%|+0.33%|
|SHOCK|102|62|23|17|+0.80%|+2.51%|
|BOTH|41|22|12|7|+1.52%|+0.93%|

## Comparing the readings

Each row shows today, the two historical medians with sample counts, and the closer median. “Inside” records which middle 50% ranges contain today. **Both** means the ranges overlap here. **Neither** means today is unusual or between them. **Thin** means fewer than three histories on either side. The final column repeats the distance comparison for the wider sample. A near tie can still label a row. These readings share markets and dates. Do not tally them as votes.

### Technicals

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|SPX SMA5 vs SMA35 (%)|−3.60|2026-12-14|−4.91 (42) | −4.52 (30)|Falling | Falling|Rebound|
|SPX vs SMA5 (%)|−1.94|2026-12-14|−2.80 (42) | −3.09 (30)|Rebound | Neither|Rebound|
|SPX vs SMA200 (%)|−5.29|2026-12-14|−7.68 (41) | −7.62 (30)|Falling | Both|Falling|
|SPX below one-year high (%)|−10.67|2026-12-14|−16.63 (41) | −15.98 (30)|Falling | Neither|Falling|
|Downtrend with M0 (0/1)|1.00|2026-12-14|1.00 (22) | 1.00 (19)|Tied | Both|Tied|
|Above prior five highs in a downtrend (0/1)|0.00|2026-12-14|0.00 (22) | 0.00 (19)|Tied | Both|Tied|
|SPX · five sessions (%)|−3.29|2026-12-14|−4.99 (42) | −5.43 (30)|Rebound | Neither|Rebound|
|SPX · 20 sessions (%)|−7.63|2026-12-14|−8.89 (42) | −9.02 (30)|Rebound | Neither|Rebound|
|SPX · five vs previous five (pp)|−1.63|2026-12-14|−4.70 (42) | −5.21 (30)|Rebound | Neither|Rebound|
|SPX vs prior five closing highs (%)|−3.77|2026-12-14|−5.18 (42) | −5.70 (30)|Rebound | Neither|Rebound|
|SPX vs prior five closing lows (%)|−0.88|2026-12-14|−1.84 (42) | −2.18 (30)|Rebound | Neither|Rebound|
|Nine markets · above SMA5 (of 9)|0.00|2026-12-14|0.50 (6) | 0.00 (6)|Falling | Both|Rebound|
|Nine markets · SMA5 above SMA35 (of 9)|1.00|2026-12-14|0.00 (6) | 0.00 (6)|Tied | Neither|Rebound|

### Volatility

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|Realised · 21 sessions (vol)|27.26|2026-12-14|20.28 (42) | 20.06 (30)|Rebound | Neither|Falling|
|Realised · 21 less 63 (vol)|6.33|2026-12-14|2.03 (42) | 2.22 (30)|Falling | Neither|Rebound|
|Realised · five-year rank (pctile)|91.59|2026-12-14|81.23 (40) | 83.57 (24)|Falling | Falling|Falling|
|VIX (vol)|24.61|2026-12-14|30.80 (12) | 30.03 (12)|Falling | Neither|Falling|
|VIX · five-day change (vol)|1.35|2026-12-14|5.51 (12) | 8.10 (12)|Rebound | Neither|Rebound|
|VIX less VIX3M (vol)|−0.45|2026-12-14|1.95 (8) | 2.09 (8)|Rebound | Neither|Rebound|
|VIX less trailing RV21 (vol)|−2.65|2026-12-14|8.50 (12) | 11.04 (12)|Rebound | Neither|Falling|

### Dollar

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|DXY · five-day change (%)|1.22|2026-12-14|−0.29 (18) | 0.26 (16)|Falling | Neither|Rebound|
|DXY · 21 days (%)|2.66|2026-12-14|−0.33 (18) | 0.90 (16)|Falling | Falling|Rebound|
|AUDJPY · five days (%)|−1.06|2026-12-14|−2.98 (8) | −2.21 (8)|Falling | Neither|Rebound|
|EURUSD · five days (%)|−1.18|2026-12-14|−0.01 (8) | −0.32 (8)|Falling | Rebound|Rebound|
|USDJPY · five days (%)|0.92|2026-12-14|−1.08 (8) | −1.27 (7)|Rebound | Neither|Rebound|
|GBPUSD · five days (%)|−1.16|2026-12-14|−0.95 (8) | −1.58 (8)|Rebound | Both|Falling|
|DXY beyond move in US 2Y · 21 days (pp)|3.02|2026-12-14|−0.06 (12) | 0.42 (12)|Falling | Neither|Rebound|
|USDJPY beyond US–Japan 2Y · 21 days (pp)|1.76|2026-12-11|−2.36 (4) | 0.85 (6)|Falling | Falling|Rebound|

### Cycle

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|Copper · 20 days (%)|−12.68|2026-12-14|−3.47 (11) | −2.25 (10)|Rebound | Neither|Rebound|
|Brent · 20 days (%)|−11.54|2026-12-14|−2.88 (7) | −7.49 (8)|Falling | Falling|Rebound|

### Rates

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|US 2Y · five-day change (bp)|−7.00|2026-12-14|−14.00 (12) | −6.00 (12)|Falling | Falling|Falling|
|US 10Y · five-day change (bp)|−15.00|2026-12-14|−14.00 (12) | −9.50 (12)|Rebound | Both|Falling|
|US 2s10s (bp)|14.00|2026-12-14|109.00 (12) | 30.00 (12)|Falling | Neither|Rebound|
|US 2s10s · 20-day change (bp)|−13.00|2026-12-14|0.50 (12) | 8.50 (12)|Rebound | Neither|Falling|

### Leadership

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|Nasdaq 100 vs SPX · 5 days (%)|1.44|2026-12-14|−1.67 (12) | −1.79 (13)|Rebound | Neither|Falling|
|Nasdaq 100 vs SPX · 20 days (%)|0.54|2026-12-14|−1.75 (12) | −3.04 (13)|Rebound | Neither|Falling|
|Semiconductors vs SPX · 5 days (%)|2.19|2026-12-14|−2.00 (12) | −3.06 (11)|Rebound | Neither|Rebound|
|Semiconductors vs SPX · 20 days (%)|−5.18|2026-12-14|−3.58 (12) | −7.22 (11)|Rebound | Both|Rebound|
|Banks vs SPX · 5 days (%)|−3.46|2026-12-14|−0.78 (12) | −2.75 (11)|Falling | Falling|Rebound|
|Banks vs SPX · 20 days (%)|−8.28|2026-12-14|−2.57 (12) | −2.86 (11)|Falling | Neither|Rebound|
|Russell 2000 vs SPX · 5 days (%)|−0.57|2026-12-14|−0.35 (12) | −0.40 (13)|Falling | Both|Rebound|
|Russell 2000 vs SPX · 20 days (%)|1.67|2026-12-14|0.57 (12) | −1.69 (13)|Rebound | Rebound|Falling|
|Equal weight vs SPX · 5 days (%)|−0.22|2026-12-14|−0.11 (8) | −0.04 (8)|Rebound | Both|Falling|
|Equal weight vs SPX · 20 days (%)|2.74|2026-12-14|−0.75 (8) | 0.26 (8)|Falling | Falling|Falling|
|Utilities ETF vs SPX · 5 days (%)|−1.30|2026-12-14|3.56 (11) | 2.84 (10)|Falling | Neither|Rebound|
|Utilities ETF vs SPX · 20 days (%)|3.62|2026-12-14|5.24 (11) | 5.88 (10)|Rebound | Falling|Rebound|
|EM ETF vs SPX · 5 days (%)|0.61|2026-12-14|−0.93 (8) | 1.16 (8)|Falling | Falling|Rebound|
|EM ETF vs SPX · 20 days (%)|0.34|2026-12-14|−3.48 (8) | 1.10 (8)|Falling | Falling|Rebound|
|Technology / utilities · 5 days (%)|2.08|2026-12-14|−4.49 (11) | −3.44 (10)|Falling | Neither|Rebound|
|Technology / utilities · 20 days (%)|−6.00|2026-12-14|−5.74 (11) | −10.21 (10)|Rebound | Both|Rebound|

### Credit

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|HYG / LQD · 5 days (%)|−0.84|2026-12-14|−1.77 (8) | −0.95 (8)|Falling | Both|Rebound|
|HYG / LQD · 20 days (%)|−2.22|2026-12-14|−3.36 (8) | 0.15 (8)|Rebound | Rebound|Rebound|
|GZ corporate spread (bp)|108.47|2026-11-30|189.81 (18) | 146.54 (16)|Falling | Neither|Rebound|
|GZ corporate spread · change in 3m (bp)|20.55|2026-11-30|1.27 (18) | 6.17 (16)|Falling | Neither|Falling|
|Excess bond premium (bp)|−7.23|2026-11-30|12.27 (18) | −1.40 (16)|Falling | Both|Falling|
|Excess bond premium · change in 3m (bp)|15.24|2026-11-30|−3.78 (18) | 8.03 (16)|Falling | Falling|Falling|

### Correlations

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|SPX vs NDX · 20 days (ρ)|0.98|2026-12-14|0.95 (12) | 0.95 (13)|Falling | Neither|Falling|
|SPX vs NDX · 60 days (ρ)|0.96|2026-12-14|0.93 (12) | 0.93 (13)|Falling | Neither|Rebound|
|SPX vs NDX · 252 days (ρ)|0.94|2026-12-14|0.89 (12) | 0.90 (13)|Falling | Falling|Rebound|
|SPX vs DXY · 20 days (ρ)|0.15|2026-12-14|0.06 (18) | 0.15 (16)|Falling | Both|Falling|
|SPX vs DXY · 60 days (ρ)|−0.00|2026-12-14|0.04 (18) | −0.03 (16)|Falling | Both|Rebound|
|SPX vs DXY · 252 days (ρ)|−0.25|2026-12-14|0.11 (18) | 0.02 (16)|Falling | Neither|Rebound|
|SPX vs US10Y · 20 days (ρ)|0.44|2026-12-14|0.53 (12) | 0.28 (12)|Rebound | Both|Rebound|
|SPX vs US10Y · 60 days (ρ)|0.27|2026-12-14|0.43 (12) | 0.32 (12)|Falling | Both|Falling|
|SPX vs US10Y · 252 days (ρ)|−0.13|2026-12-14|0.35 (12) | 0.13 (12)|Falling | Neither|Rebound|
|SPX vs COPPER · 20 days (ρ)|0.56|2026-12-14|0.47 (11) | 0.10 (10)|Rebound | Neither|Rebound|
|SPX vs COPPER · 60 days (ρ)|0.57|2026-12-14|0.31 (11) | 0.19 (9)|Rebound | Neither|Rebound|
|SPX vs COPPER · 252 days (ρ)|0.50|2026-12-14|0.24 (10) | 0.25 (9)|Falling | Neither|Rebound|

### Positioning

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|SPX · leveraged funds (pctile)|96.10|2026-12-08|47.10 (3) | 60.00 (6)|Falling | Neither|Falling|
|NDX · leveraged funds (pctile)|94.80|2026-12-08|29.70 (3) | 48.10 (6)|Falling | Neither|Falling|
|DXY · leveraged funds (pctile)|45.20|2026-12-08|74.85 (4) | 75.85 (6)|Rebound | Neither|Rebound|
|EUR · leveraged funds (pctile)|0.00|2026-12-08|35.45 (4) | 40.00 (6)|Rebound | Neither|Falling|
|JPY · leveraged funds (pctile)|84.50|2026-12-08|23.20 (4) | 19.05 (6)|Rebound | Neither|Falling|
|VIX · non-commercial (pctile)|71.60|2026-12-08|53.95 (6) | 73.50 (7)|Falling | Falling|Falling|
|SPX · non-commercial (pctile)|71.00|2026-12-08|59.50 (4) | 84.15 (6)|Rebound | Falling|Rebound|
|NDX · non-commercial (pctile)|73.20|2026-12-08|45.15 (4) | 59.70 (6)|Falling | Falling|Rebound|
|US 2Y · non-commercial (pctile)|88.40|2026-12-08|62.90 (11) | 37.40 (9)|Rebound | Neither|Falling|
|US 10Y · non-commercial (pctile)|45.80|2026-12-08|71.60 (11) | 11.60 (9)|Rebound | Rebound|Rebound|
|WTI · managed money (pctile)|5.20|2026-12-08|45.80 (4) | 21.90 (7)|Falling | Neither|Falling|
|Copper · managed money (pctile)|34.80|2026-12-08|59.00 (4) | 49.00 (7)|Falling | Falling|Falling|
|Gold · managed money (pctile)|17.40|2026-12-08|54.85 (4) | 47.10 (7)|Falling | Both|Falling|

### Flows

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|Broker receivables (pctile)|15.00|2026-09-30|77.50 (10) | 35.00 (9)|Falling | Falling|Falling|
|US equity ETF assets (pctile)|85.00|2026-09-30|55.00 (8) | 70.00 (8)|Falling | Both|Rebound|
|US equity mutual fund assets (pctile)|15.00|2026-09-30|10.00 (10) | 35.00 (9)|Rebound | Rebound|Falling|
|Money market fund assets (pctile)|15.00|2026-09-30|65.00 (10) | 30.00 (9)|Falling | Falling|Rebound|
|Foreign US equity buying (pctile)|85.00|2026-09-30|75.00 (10) | 65.00 (9)|Rebound | Rebound|Rebound|
|Foreign Treasury buying (pctile)|75.00|2026-09-30|65.00 (10) | 75.00 (9)|Falling | Both|Falling|
|Foreign purchases of Japan shares (pctile)|32.05|2026-12-05|8.97 (4) | 29.49 (7)|Falling | Falling|Rebound|
|Japan bond flows (pctile)|95.51|2026-12-05|78.21 (4) | 59.62 (7)|Rebound | Neither|Falling|
|India portfolio outflow (pctile)|80.00|2026-06-30|20.00 (3) | 52.50 (6)|Falling | Neither|Falling|
|Korea portfolio outflow (pctile)|95.00|2026-06-30|70.00 (3) | 30.00 (6)|Rebound | Neither|Rebound|

### Countries

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|US real policy proxy (pp)|1.02|2026-09-30|0.54 (8) | −0.82 (8)|Rebound | Rebound|Falling|
|US debt service (% income)|14.20|2026-03-31|16.75 (8) | 14.70 (8)|Falling | Falling|Rebound|
|US CLI change · 3m (pts)|0.14|2026-10-01|−0.25 (11) | −0.13 (9)|Falling | Both|Rebound|
|G7 CLI change · 3m (pts)|0.17|2026-10-01|−0.28 (11) | −0.19 (9)|Falling | Both|Rebound|
|US jobless gap (pp)|0.00|2026-10-01|0.38 (10) | 0.17 (10)|Falling | Falling|Tied|
|US industrial output YoY (%)|0.96|2026-09-01|−0.07 (10) | 0.60 (10)|Falling | Falling|Rebound|
|US CPI YoY (%)|3.74|2026-09-01|2.72 (11) | 3.24 (10)|Falling | Falling|Falling|

### Funding

|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|
|---|---:|---|---:|---:|---|---|---|
|AA financial paper less bill (bp)|12.00|2026-12-11|28.00 (12) | 9.00 (11)|Falling | Falling|Rebound|
|AA financial paper less bill · five prints (bp)|13.00|2026-12-11|6.00 (12) | −2.00 (11)|Rebound | Neither|Rebound|
|EFFR less IORB (bp)|−1.00|2026-12-11|−4.00 (2) | −7.00 (4)|Thin | —|Thin|
|EFFR less IORB · five prints (bp)|0.00|2026-12-11|0.00 (2) | 0.00 (4)|Thin | —|Thin|
|SOFR less IORB (bp)|−2.00|2026-12-11|−2.00 (1) | −7.00 (1)|Thin | —|Thin|
|SOFR less IORB · five prints (bp)|−3.00|2026-12-11|1.00 (1) | 0.00 (1)|Thin | —|Thin|

## What can be compared

- **Information clock.** This section uses end-of-day information across markets. It permits the New York FX close and later US rate prints. It cannot explain an intraday move. Market returns use paired closes, without substituting missing FX hours. The [change histories](companions.md) use transaction dates to track subsequent price changes. These diagnostics use publication dates where available.
- **Positioning.** [Leveraged funds](cftc.md) and legacy non-commercial positions are different investor groups. Weekly TFF ranks require 156 reports. The TFF futures-only series stops before the new release cadence. A historical weekly comparison expires after 14 days. The [public desk screen](desk_state.md) can be newer.
- **Flows.** [Metadata, lags and sources](flow_sources.csv). The Financial Accounts figures are quarterly transactions, measured relative to the latest 20 quarters. The weekly Japan figures use 156 observations. Older quarterly releases, country balances and Japanese flows can reflect later revisions. The Korea and India portfolio balances include debt. The Taiwan and India daily snapshots do not have a comparable history here.
- **Rates and credit.** A rise in Treasury yields has a positive sign. USDJPY beyond US–Japan 2Y is a separate comparison against pre-period sensitivity. HYG/LQD includes duration, ETF distributions and credit. GZ and EBP are revised measures. CP versus bills [includes bill effects](funding.md). OAS source restrictions are described in the [credit notes](../credit_notes.md).
- **Macro and correlation.** The C01 edition clocks can lag the current month. The [macro state](../phase3/macro_state.md) displays an alternative allowing revisions. Here, correlation uses changes between shared observation dates. The desk tests adjacency separately. The two calculations need not match.
- **Coverage.** Current observation and eligibility dates, usable history and expiry conventions appear in [the dated input ledger](diagnostic_now.csv). The [branch inventory](desk_coverage.csv) records how much older evidence survives in each public branch.
