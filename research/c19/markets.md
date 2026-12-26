# What moved before and after ISM

Use the [payoff table](tables/market_payoff.csv) for direction and asymmetry, [pricing table](tables/market_pricing.csv) for pre-release drift, [time splits](tables/market_splits.csv) for stability and [event ledger](tables/market_events.csv) for each date. These are descriptive results conditional on the survey rules. Other releases can share the window. Classifying drift with the final lean is retrospective. The archive does not show when the last poll was known, and drift alone cannot identify what investors expected.

## Reading the columns

- Each row is for **one** series, vintage, rule and asset. `first` uses first prints. Every `revised` result uses a model or input set that permits revised regional histories. The market study uses the final pre-release information set. Event months identify the survey period. The clock and year split use the release date.
- One yield bp is 0.01 percentage points. One price bp is a simple 0.01% change in that tape. TU and TY are futures **price** bp. Neither measures yield bp. TY also has 1/64 point ticks in the event ledger. There is no conversion from ticks to yield using an assumed duration.
- `raw` keeps the market sign. `abs` measures move size. `aligned` multiplies by the forecast side and by −1 for the two Treasury futures. On an upside call, a rise in yields, a fall in Treasury futures, a stronger dollar or a higher S&P 500 therefore scores positively. The equity sign assumes growth dominates discounting. All amounts are gross per observed release, without costs. Zero changes count separately.
- `right`, `wrong` and `tie` partition the calls by realized surprise, independent of price direction. A tie means the release met the poll. `ordinary` is all releases with an absolute surprise below one past SD. `lean ordinary` restricts that group to calls, so a signed comparison is possible. `no lean` requires an available forecast inside the band. A missing model carries no direction. The three unsigned baselines report raw and absolute moves.
- `priced` means strictly positive aligned drift into ISM. `unpriced` includes zero. Both require a valid start and finish. `both` pools these two groups. Missing drifts are never treated as zero. Empty subsets are omitted in the pricing and split files. Each horizon has its own denominator.

## Clocks and instruments

All timestamps use New York daylight-saving rules. A pre-release mark is the close of the last complete bar ending at the release boundary, excluding the release interval. Require an uninterrupted hour of bars thereafter, including a valid pre-bar. No interpolation. Hourly bars supply +60 only. The same-session close is measured from that same pre-bar. A missing close does not remove valid intraday marks.

| Label | Instrument and timing | Source and limitation |
|---|---|---|
| TY | CBOT 10y futures, 5 min, 15:00 NY | D12b archive, Chicago end labels shifted back five minutes to bar opens. Last date 10 Apr 2026. |
| TU | CBOT 2y futures, 5 min, 15:00 NY | Same archive and clock as TY. No intraday cash 2y assumed. |
| DX | US Dollar Index futures, 5 min, 15:00 NY | Same archive, NY end labels. 15:00 is the end of its quoted regular session. Futures basis can differ from cash. |
| US10Y | Cash Treasury yield, hourly to 17:00 NY or 5 min to 15:00 NY | D12b TradingView from Jan 2019 to Sep 2026, then Yahoo ^TNX from 29 Oct 2026. No bars joined across providers within a path. |
| DXY | Cash index, hourly or 5 min, daily index close | D12 DX-Y.NYB. Hourly history begins in Mar 2024. Prefer 5 min in the short Yahoo overlap from late Oct 2026. |
| SPX | S&P 500 cash, 5 min, daily index close | D12 index bars first, then complete blocks of five 1 min index bars where D12 has no path. Extension starts 4 Jan 2010. No ETF or CFD splice. |

- Drop US manufacturing on 2 Jun 2014, when corrections overlapped the reaction window. Exclude the exceptional archived clocks on 3 Aug 2015 for manufacturing and 5 Mar 2014 for services. No automatic substitution of 10:00.
- `regional` starts immediately before the final exactly timed regional or Chicago release in the input ledger and ends immediately before ISM. `regional_5` starts five minutes later to exclude the first reaction. Services also has a separate same-period manufacturing release anchor, `mfg` and `mfg_5`. An excluded manufacturing date cannot become that anchor.
- Each path touches **at most two sessions including both dates**. Count the union of cash S&P sessions and any additional dated daytime session on that instrument. A holiday gap is allowed only when neither showed a session. An earlier or rounded Chicago timestamp never fills in for an unavailable 09:45 mark. The gap to services often prevents any drift estimate.
- Exclude futures bars without positive volume. Contract IDs and roll adjustments are undocumented. As a sensitivity, omit February, May, August and November regional anchors for Treasury futures and any dollar-futures drift touching March, June, September or December. These broad screens do not prove contract continuity.
- The [clock checks](tables/market_clocks.csv) use midday bars away from the ISM hour, separately for EST and EDT. TY vs ZN replicates D12b’s 0.930 and 0.944 correlations. TU vs ZN gives 0.642 and 0.648. DX vs a separate dollar-index CFD gives 0.951 and 0.955, with a second sign check against inverse euro futures. The CFD is used only to test clocks. Every ±5 and ±60 minute shift performs worse. ZN has 398,572 physical rows against 281,561 in its stale metadata.
- The 1 min SPX end labels match D12 within 0.05 index points on over 99.9% of overlapping midday marks in both clock regimes. Shifting by one minute takes agreement below 6%. Reject sessions where the first open differs from the daily open by more than 0.05 and any constituent close outside the daily range by more than 0.05. The daily index close includes the final closing calculation.

## Reproduction

[Public receipts](tables/market_sources.csv) give endpoints, retrieval times and byte digests. [Source checks](code/markets_data.py) reuse [D12b](https://github.com/mayank201181/Claudemacrotrades/tree/5d029abea1c24619fb5ced2683fc6d3b383eecb8/research/d12b) and [D12](https://github.com/mayank201181/Claudemacrotrades/tree/4cda3f50f4bffda443337e70f429acc256d8f292/research/d12). The [reconciliation](tables/market_reconciliation.csv) compares coincident marks in their original units after applying the C19 clock exclusions. The [study](code/markets.py) checks counts and total signed moves against right/wrong/tie, early/late and priced/unpriced partitions.

From `research/c19/`, run `python -B code/markets.py --saved` to rebuild the summary CSVs from saved events and predictions. For a cold replay, fetch the two linked Git revisions and run `python -B code/markets.py`. Static files are digest checked. Yahoo can revise or retire rolling data, so the event ledger is the dated fallback. No raw tapes are committed.
