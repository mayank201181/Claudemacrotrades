# C04 · What the historical paths say

- **My lean is a stabilisation attempt over the next few weeks. A durable rebound through January has much weaker support.** [The scenario note](phase5/synthesis.md) runs from 14 Dec 2026 through 29 Jan 2027.
- **Three endings.** Of 72 dates matching both losses in raw and volatility units, 42 ended flat or higher, 15 ended with smaller losses and 15 lost at least one local horizon SD. The overall median was +1.66%. The median low was −4.70%. [Dated paths](phase5/case_paths.html#All-1).
- **The choice of resemblance matters.** For the 120-session SPX path, 20-session medians were +7.44% on volatility-adjusted changes, −4.58% on shape and −0.31% on the six-market basket’s SPX leg. [Check nearby lengths](phase5/tenor_context.md).
- **Economy and investment.** The first two complete US equity paths in the full macro comparison were [2023-10](phase3/macro_paths.html#FULL-SPX) (+15.54%) and [2018-09](phase3/macro_paths.html#FULL-SPX) (−13.97%) after three months. [Economic differences](phase3/macro_contrast.md) and [cash-flow comparisons](phase4/capex_charts.md) explain where the match breaks down.
- **First checkpoint.** SPX stood above its five-day mean at the fifth close in 30/42 recoveries and 11/30 negative endings. [First-week observations](phase5/early.md) separate those five sessions from the remaining move. [Public desk cross-check](phase5/desk_balance.md).

## PRIOR RESEARCH

**A close historical match can describe a state. The harder test is whether it beats the same asset's drift and random histories at the next forecast date.** The closest positive precedents change the target, the universe or both.

- **FX evidence is mixed.** [Diebold and Nason](https://doi.org/10.1016/0022-1996(90)90006-8) lost the in-sample error gains on ten weekly USD rates out of sample. [Mizrach](https://doi.org/10.1002/jae.3950070511) found one fragile improvement in three EMS currencies. [Fernández-Rodríguez et al.](https://doi.org/10.1016/s0169-2070(99)00003-5) found better directional accuracy using related currencies, one day ahead under managed exchange rates.
- **Paths and calendar.** [Nakagawa et al.](https://onlinelibrary.wiley.com/doi/10.1002/ecj.12140) reported gains for monthly TOPIX clusters. [US stock twins](https://doi.org/10.1111/fima.12002) and [same-month seasonality](https://www.sciencedirect.com/science/article/abs/pii/S0304405X0700195X) draw on the cross-section of individual stocks. Each market here must supply its own history. [Van den Dool](https://tellusjournal.org/articles/10.3402/tellusa.v46i3.15481) explains why the closest state can remain distant as dimensions increase.
- **Macro and market states.** [Dendramis et al.](https://academic.oup.com/jrsssa/article/183/3/801/7056445) improved forecasts of macro variables, especially during crises. [Mulliner et al.](https://people.duke.edu/~charvey/Research/Published_Papers/P176_Regimes.pdf) found value in both similar and dissimilar months for six US equity factors. [Two Sigma](https://www.twosigma.com/wp-content/uploads/2021/10/Machine-Learning-Approach-to-Regime-Modeling_.pdf) and [AQR](https://www.aqr.com/-/media/AQR/Documents/Journal-Articles/JPM-Exploring-Macro-Economic-Sensitivities.pdf) document recurring conditions and exposures. Those results leave near-term direction on a single instrument open.
- **Event clocks.** First-hike and first-cut studies condition on [subsequent hiking speed](https://www.schwab.com/learn/story/take-hike-rate-hikes-and-market-impacts) or [a later recession](https://www.schroders.com/en-us/us/institutional/insights/how-do-stocks-bonds-and-cash-perform-when-the-fed-starts-cutting-rates-/). Neither is known at the event. [Volatility adjustment](https://www.federalreserve.gov/pubs/feds/2004/200469/200469pap.pdf) also weakens the [presidential premium](https://onlinelibrary.wiley.com/doi/10.1111/1540-6261.00590). Many Fridays can belong to the same cycle.
- **Earlier tests.** [C01](https://github.com/mayank201181/Claudemacrotrades/blob/c6cfd84df28b3c2a50497035727c343dff599985/research/c01/study.md) reported zero PASS among 36,918 conditional tests, with 1,758 controls making 38,676 trials. [A49](https://github.com/mayank201181/Claudemacrotrades/blob/54d4739b5406689566a13c9ce4058c8af0eb1d0b/technicals/family_results.csv) and the [A58 protocol](https://github.com/mayank201181/Claudemacrotrades/blob/54d4739b5406689566a13c9ce4058c8af0eb1d0b/astra_tasks/A58_trend_momentum_states.md) supply bar and state conventions. No earlier grid was rerun. C04 is descriptive and assigns no statistical grade.

[Evidence register](prior_research.csv) · 37 works, including the scoring and multiple-testing references. The 14–15 December 2026 UTC review used Exa for 29 completed searches (145 results, 138 distinct URLs) and opened 53 distinct URLs including direct checks. The register marks abstract-only access and the restricted Meese–Rose 1990 text.

## Method and coverage

Information cutoff **14 December 2026, 23:53:42 UTC**. Use the date printed on each row. The question is which observed histories resemble this one and what came next. There is no historical forecast simulation, hypothesis test, success grade, price target or position recommendation. Selection and outcome groups are deliberately visible. A hand-picked milestone can be known only in hindsight.

[Definitions](definitions.md) · [Source spans](coverage.csv) · [Verification](checks.csv) · [Release hashes](manifest.json) · [Other methods](methods_catalogue.md)

|Evidence|What was compared|What to open|
|---|---|---|
|Market paths|244 of 326 inventory rows have matches. 171,388 asset and length pairs, 168,076 with five volatility matches.|[Base markets](phase1/analogs_now.md) · [All lengths](phase1/wide/analogs_now.md) · [Overnight clocks](phase1/divergence_now.md)|
|Long history|34 series comparisons, 14,190 retained histories across 2,838 panels. 24 separate annual comparisons.|[Native periods](phase2/history.md) · [Annual JST](phase2/jst_world.md)|
|Economic states|11 definitions, 55 selections on 37 dates, 2,258 complete market paths.|[Monthly states](phase3/macro_state.md) · [Dated inputs](phase3/state_now.csv)|
|Investment and events|8 booms, 7 distinct equity windows and 42 documented milestones. 6,367 policy or political paths.|[Issuer comparisons](phase4/capex_comparison.md) · [Price matches](phase4/boom_paths.md) · [Event clocks](phase4/event_time.md) · [Timing cautions](phase4/event_cautions.md)|
|Synthesis|803 references on 619 US equity dates. 84 additional monthly paths. 146 public desk entries and 104 reconstructed measures. 2,208 of 4,760 requests have an observed companion continuation. [Phone edition](phase5/brief.html) with 321 panels.|[Daily evidence](phase5/daily_evidence.md) · [Monthly evidence](phase5/monthly_evidence.md) · [Other markets](phase5/companions.md)|

The large daily search evaluated 1,056,043,425 eligible endpoint and length pairs. The three distance views retained 2,545,345 references. Neighbouring lengths often select the same dates. Correlation and standardised Euclidean distance are two expressions of one ranking. A broad set of comparisons can give a misleading impression of independent agreement.

## Interpreting the scenarios

The common SPX horizon is 31 NYSE sessions. A loss of one trailing horizon SD equals 7.44% at the current volatility. A fixed 5% alternative classifies 15 of these 72 as severe. In the main comparison 28 crossed their own severe threshold at a close and 4 of these finished flat or up. A path low and a terminal loss answer different questions.

|Realised group|n|After 5 closes|After 20|At horizon|Lowest close|
|---|---:|---:|---:|---:|---:|
|[Flat or higher](phase5/case_paths.html#Rebound-1)|42|+1.98%|+4.34%|+5.49%|−1.29%|
|[Smaller loss](phase5/case_paths.html#Continue-1)|15|+0.01%|−1.89%|−2.30%|−6.49%|
|[Much worse](phase5/case_paths.html#Worse-1)|15|−2.80%|−13.11%|−16.49%|−20.47%|

Columns are separate medians. The calendar study ends at the actual historical month-end. The daily study applies the same number of US closes to every comparison. The monthly and annual cases retain their own local assets and cannot be counted as independent short-horizon votes. [Calendar comparison](phase5/seasonal.md).

## UNFINISHED and limits

- **FX with no qualifying daily history (10).** EURBRL, EURINR, EURKRW, USDBRL, USDCNY, USDIDR, USDINR, USDKRW, USDMYR, USDPHP. Missing hours break the required New York day. The separate [Friday KRW illustration](phase1/fx_continuity.md) cannot establish a clean 60-session comparison.
- **Rates with no qualifying daily history (29).** AU10Y30Y, AU2Y30Y, AU30Y, AU5Y10Y30Y, AU5Y30Y, DE10Y, DE10Y30Y, DE2Y, DE2Y10Y, DE2Y30Y, DE2Y5Y, DE2Y5Y10Y, DE30Y, DE5Y, DE5Y10Y, DE5Y10Y30Y, DE5Y30Y, UK10Y30Y_ZC, UK10Y_ZC, UK2Y10Y_ZC, UK2Y30Y_ZC, UK2Y5Y10Y_ZC, UK2Y5Y_ZC, UK2Y_ZC, UK30Y_ZC, UK5Y10Y30Y_ZC, UK5Y10Y_ZC, UK5Y30Y_ZC, UK5Y_ZC. Missing maturities also remove slopes and butterflies. The UK par yield and the zero-coupon nodes use different conventions.
- **Equities with no qualifying daily history (43).** AETF, CHINEXT, CSI300, DJUSEN, DJUSFN, DJUSSW, DJUSTC, DJUSUT, FMETF, GSO, HSTECH, IPSA, IXC, IXE, IXI, IXM, IXR, IXRE, IXT, IXU, IXV, IXY, KOSPI200, MERVAL, PSEI, SET, SPCOMM, SPDISCRET, SPENERGY, SPENERGYTR, SPFINANCE, SPHEALTH, SPINDUSTRIAL, SPMATERIALS, SPSTAPLES, SPTECH, SPTECHTR, SPUTIL, SSE50, SX7E, TA125, TASI, WIG20. A tracking fund has its own ticker and can differ from the index through tracking, currency, fees and dividends.
- **Distribution limits.** ICE and Moody’s spread paths remain local. The public credit-selected charts show SPX on those dates. The [JST material](phase2/jst_sources.md) has noncommercial terms. See [credit notes](credit_notes.md).
- **Historical holes.** Some early rail years predate usable share quotes. Several historical companies have isolated valuation or concentration observations. The paired concentration snapshot has no observed continuation. The [data gaps](phase4/boom_gaps.csv) and [evidence ledger](phase4/boom_evidence.csv) distinguish absent facts from zeros.
- **Timing.** Revised production, credit, earnings and fiscal histories can differ from the tape at the time. Some early closes are predecessor indices or retrospectively constructed references. The desk files use observable commit clocks. See [branch gaps and stale observations](phase5/desk_state.md) and [diagnostic lags](phase5/diagnostic_now.csv).
- **Updating.** Corporate statement windows, historical events and identified tariff dates are fixed source records. They require a new verified document to advance. The weekly program updates market clocks and public feeds as available. Fresh network access to all publisher exports could not be confirmed in this environment. [Source register and exact requests](sources_wanted.md).
