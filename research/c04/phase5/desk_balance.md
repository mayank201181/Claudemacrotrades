# Where the public desk picture fits

At 2026-12-14T23:53:42+00:00. The [public files as captured](desk_state.md) establish what the screens displayed. The historical comparisons use separately reconstructed measures with explicit dates. Some match the desk definition closely. Others provide context for markets where the branch retains a short history.

**Comparison group.** Both loss thresholds. A reading resembles one side more clearly when today lies in that side’s middle half and outside the other side’s middle half, with at least three observations each. The alternative set starts with all chart, macro and event histories, then removes nearby dates. The same episode can appear in both sets. A closer median alone can be misleading.

[Dated readings and sample counts](diagnostics.md) · [Every underlying comparison](diagnostic_summary.csv) · [Disclosure dates and URLs](desk_state.csv) · [Funding](funding.md) · [Positioning](cftc.md)

## How the indicators line up

The number in each pair is the sample median. Counts are in parentheses. “Overlap” means today falls in both middle halves. “Outside” means it falls in neither. “Thin” leaves the reading unassigned.

|Measure|Now|Before rebounds|Before losses|Closest distribution|Wider set|
|---|---:|---:|---:|---|---|
|SPX SMA5 vs SMA35 (%)|−3.60|−4.91 (42)|−4.52 (30)|Losses|Outside|
|SPX vs SMA200 (%)|−5.29|−7.68 (41)|−7.62 (30)|Overlap|Losses|
|Nine markets · above SMA5 (of 9)|0.00|0.50 (6)|0.00 (6)|Overlap|Overlap|
|SPX · five vs previous five (pp)|−1.63|−4.70 (42)|−5.21 (30)|Outside|Overlap|
|Realised · five-year rank (pctile)|91.59|81.23 (40)|83.57 (24)|Losses|Outside|
|VIX less VIX3M (vol)|−0.45|1.95 (8)|2.09 (8)|Outside|Rebound|
|SPX · leveraged funds (pctile)|96.10|47.10 (3)|60.00 (6)|Outside|Outside|
|NDX · leveraged funds (pctile)|94.80|29.70 (3)|48.10 (6)|Outside|Outside|
|VIX · non-commercial (pctile)|71.60|53.95 (6)|73.50 (7)|Losses|Overlap|
|US 10Y · non-commercial (pctile)|45.80|71.60 (11)|11.60 (9)|Rebound|Rebound|
|Foreign purchases of Japan shares (pctile)|32.05|8.97 (4)|29.49 (7)|Losses|Overlap|
|Foreign US equity buying (pctile)|85.00|75.00 (10)|65.00 (9)|Rebound|Rebound|
|US equity ETF assets (pctile)|85.00|55.00 (8)|70.00 (8)|Overlap|Overlap|
|SPX vs NDX · 252 days (ρ)|0.94|0.89 (12)|0.90 (13)|Losses|Overlap|
|SPX vs DXY · 252 days (ρ)|−0.25|0.11 (18)|0.02 (16)|Outside|Outside|
|SPX vs US10Y · 60 days (ρ)|0.27|0.43 (12)|0.32 (12)|Overlap|Overlap|
|DXY · 21 days (%)|2.66|−0.33 (18)|0.90 (16)|Losses|Outside|
|DXY beyond move in US 2Y · 21 days (pp)|3.02|−0.06 (12)|0.42 (12)|Outside|Outside|
|USDJPY beyond US–Japan 2Y · 21 days (pp)|1.76|−2.36 (4)|0.85 (6)|Losses|Rebound|
|US CPI YoY (%)|3.74|2.72 (11)|3.24 (10)|Losses|Losses|
|US CLI change · 3m (pts)|0.14|−0.25 (11)|−0.13 (9)|Overlap|Rebound|
|HYG / LQD · 20 days (%)|−2.22|−3.36 (8)|0.15 (8)|Rebound|Rebound|
|HYG / LQD · 5 days (%)|−0.84|−1.77 (8)|−0.95 (8)|Overlap|Rebound|
|GZ corporate spread · change in 3m (bp)|20.55|1.27 (18)|6.17 (16)|Outside|Outside|
|Excess bond premium · change in 3m (bp)|15.24|−3.78 (18)|8.03 (16)|Losses|Losses|
|AA financial paper less bill (bp)|12.00|28.00 (12)|9.00 (11)|Losses|Rebound|
|SOFR less IORB (bp)|−2.00|−2.00 (1)|−7.00 (1)|Thin|Thin|
|EFFR less IORB (bp)|−1.00|−4.00 (2)|−7.00 (4)|Thin|Thin|

## Positioning, breadth and the dollar

- **Trend and turns.** The raw A58 state is Down M0. On this subset 22 of 41 ended flat or up, 12 ended with smaller losses and 7 with much larger losses. TL1 on the desk reads SPX Down primary, Trend down for 33 sessions, Momentum down (-1 to -2) (2026-12-14) and NDX Down primary, Trend down for 40 sessions, Momentum down (-2 to -1) (2026-12-14). The magnitude can improve while the sign stays negative.
- **Crowding.** The SPX and NDX leveraged net readings are high even against their own histories (p96.1 and p94.8 on 2026-12-08). A large existing directional short to squeeze is hard to establish from these aggregates. Relative rank, net exposure and gross leverage answer different questions.
- **Dollar.** USD +16.9bn net, +1.4bn weekly, 3y p94 (2026-12-08). The DXY contract has a separate leveraged percentile of 45.2. 21-session USD change vs fitted EUR +3.54% vs +0.21%, 2y spread change +10.59 bp (2026-12-11 · stale). 21-session USD change vs fitted JPY +2.20% vs +0.51%, 2y spread change +16.20 bp (2026-12-11 · stale). The residuals above use earlier betas. They neither establish safe-haven demand nor identify a causal policy shock.
- **Volatility.** 21d RV at 5y p91.9, 21d less 63d RV +6.47 vol points (5y p94.6) (2026-12-14). The desk term print was -0.97 vol points (2026-12-11 · stale). The daily atlas measures −0.45 points on 2026-12-14 using both available closes. The two printed dates matter.
- **Co-movement.** Trailing year daily correlation +0.938, 250 matched changes (2026-12-14). A broad equity move can generate many similar US growth-stock paths in the same event. The 60-session SPX versus Treasury yield coefficient is shorter and uses yield differences.

## Flows, economy and credit

- **Asia.** Taiwan +24.91 TWD bn, TWSE foreign and mainland ex foreign dealers (2026-12-14). India +1,741.99 INR crore, provisional FII/FPI combined cash exchanges (2026-12-14). Korea +1,162.00 KRW bn, KOSPI foreign purchases less sales, 11 sessions behind (2026-11-27 · stale). Japan -260.80 JPY bn, weekly inward equities and fund shares (2026-12-05). The first two observations do not establish a regional flow trend. Japan has weekly comparisons. The quarterly US flow rows measure transactions and cannot confirm the latest cash session.
- **Cycle.** US activity on the public weekly index reads 3.1300, -0.6300 pp from 2026-09-05 (2026-12-05). US core CPI reads 2.9000, +0.5000 pp from 2026-08-01, date labels the month (2026-11-01). China manufacturing PMI reads 49.4000, -0.4000 points from 2026-08-31 (2026-11-30). The monthly vintage comparison above uses headline prices and earlier reference months.
- **Financing.** NFCI reads -0.4220, +0.1160 sd from 2026-09-04 (2026-12-04). Against the observation three months earlier, the GZ spread changed +20.5 bp and its excess premium changed +15.2 bp. The [funding table](funding.md) separates financial paper, overnight transactions and collateral effects. There are too few observations to infer that today’s reserve spreads discriminate reliably.

## Calendar cross-check

The first two rows per market use the same historical calendar dates. The last pair narrows the sample to earlier losses over both horizons. As-of losses need not be as large as today’s.

|Index|Prior condition|Endpoint|n|Higher|Median|Range|
|---|---|---|---:|---:|---:|---|
|SPX|[All years](seasonal.html#SPX_all_2025_2021)|2026-12-31|98|72|+1.01%|−3.90% to +8.48%|
|SPX|[All years](seasonal.html#SPX_all_2025_2021)|2027-01-29|98|67|+2.33%|−6.38% to +14.84%|
|SPX|[5d and 20d losses](seasonal.html#SPX_both_2021_2013)|2026-12-31|23|17|+1.37%|−3.58% to +5.05%|
|SPX|[5d and 20d losses](seasonal.html#SPX_both_2021_2013)|2027-01-29|23|14|+0.41%|−6.38% to +11.45%|
|NDX|[All years](seasonal.html#NDX_all_2025_2021)|2026-12-31|41|29|+1.25%|−11.27% to +17.07%|
|NDX|[All years](seasonal.html#NDX_all_2025_2021)|2027-01-29|41|28|+3.62%|−11.13% to +31.79%|
|NDX|[5d and 20d losses](seasonal.html#NDX_both_2021_2002)|2026-12-31|11|8|+1.76%|−11.27% to +4.04%|
|NDX|[5d and 20d losses](seasonal.html#NDX_both_2021_2002)|2027-01-29|11|6|+3.49%|−6.66% to +10.52%|

[Seasonal comparisons](seasonal.md) keep the actual month-end in each past year. SPX paths in [scenarios.csv](scenarios.csv) end after a fixed number of sessions. The two may disagree even on the sign.
