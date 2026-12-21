# 1 · Sterling after UK GDP revisions

**Grade B · Treat a +0.8% print as a weak signal.** The short EURGBP result on any upgrade clears both placebo tests. Four large revisions from March 2021 through September 2022 explain **92.6%** of the summed holdout gain. Every held upgrade was on the last weekday of a quarter in British summer time. The nulls match the release clock and, for one test, month and weekday. Neither matches quarter-end flows. Tuesday 22 December differs on timing as well as probable revision size.

[One-screen Tuesday note](note.md) · [Frozen rule](rules.md) · [All variants and samples](summary.csv) · [Payoff](payoff.csv) · [Event returns](events.csv)

![Net short EURGBP return after each UK quarterly GDP upgrade. The four large early holdout gains dominate.](../charts/i01_gdp.png)

## Does the upgrade survive?

Fixed positions are **short EURGBP**, **long GBPUSD** and **short gilt duration** even on downgrades. Entries for spot are release +30 minutes and exits are the same day at 17:00 NY. The BoE 2y zero is a separate prior daily mark to release-day diagnostic, in bp of yield change less 1 bp. Its window starts before the news. All FX results below are percent after 1.2 pips. HAC uses seven calendar days. The held sample is the last 30% of complete dates **within each series**, rounded up. The stability check reuses dates already scanned in D07.

| Any upgrade | Net wins/n | Hit | Mean | Median | HAC t | Matched / shuffled rank |
|---|---:|---:|---:|---:|---:|---:|
| EURGBP in sample | 12/16 | 75.0% | +0.121 | +0.081 | 1.55 | 91.8 / 81.6 |
| **EURGBP holdout** | **6/7** | **85.7%** | **+0.317** | **+0.245** | **2.33** | **100.0 / 99.7** |
| GBPUSD in sample | 7/16 | 43.8% | +0.037 | −0.062 | 0.44 | 82.2 / 57.4 |
| GBPUSD holdout | 6/7 | 85.7% | +0.103 | +0.096 | 0.98 | 88.1 / 73.0 |
| 2y gilt daily in sample | 8/16 | 50.0% | −0.036 | −0.232 | −0.04 | 83.6 / 85.9 |
| 2y gilt daily holdout | 3/7 | 42.9% | −1.013 | −0.500 | −1.10 | 34.8 / 41.5 |

- **Holdout 31 Mar 2021–30 Sep 2026.** The gross EURGBP move averaged −0.331%, with a −0.259% median. The net short beat all 1,000 matched means and 997/1,000 shuffled means (one-sided p = 0.001 and 0.004). Each of seven month-weekday cells had six non-events. The shuffle pool had 360 non-events plus seven actual dates. Across all [279,936 possible matched draws](../null_audit.csv), just 14 equal or exceed the holdout mean. This conditions on the original six non-events per cell. The raw one-sided HAC p is 0.0293. The [114-variant correction](../variants.csv) gives q = 0.2086, above 10%. None of the 63 UK variants passes.
- **Transfer to Tuesday.** The +0.1 pp variant’s own held dates begin 23 Dec 2016. Only three of its six dates used today’s 07:00 London release, all in summer. Its 5/6 hit rate came with a **0.76×** average win/loss ratio, one loss and a **6.18-pip** total cost break-even. Remove its best case and the mean falls to +0.020%. No historical +0.2 pp upgrade appears. All six larger revisions were +0.3 to +0.7 pp in 2020–22.
- **Cross-market check.** The held daily 2y yield change on upgrades averaged −0.013 bp gross. A front-end selloff is a poor assumption. Cable’s held mean on +0.1 pp revisions was −0.041% despite four wins in six.

**What would change the grade?** A stronger result after costs on new, directly quoted upgrades that clears joint BH and keeps both other passes would support A. Winter dates away from quarter-end would make it relevant to Tuesday’s setup.

## Revision controls

Short EURGBP from +30 minutes to 17:00 NY. Each sample cell is wins/n, net mean %, median % and HAC t. Ranks are held net-mean percentiles. Buckets overlap and their sample cutoffs differ.

| Revision | In sample | Holdout | Matched / shuffled |
|---|---|---|---:|
| ≥ +0.2 pp | 4/4 · +0.363 · +0.277 · 2.54 | 2/2 · +0.750 · +0.750 · 3.40 | 100.0 / 100.0 |
| +0.1 pp | 7/11 · +0.078 · +0.062 · 0.80 | 5/6 · +0.058 · +0.060 · 1.19 | 68.5 / 62.5 |
| Unchanged | 12/24 · −0.080 · −0.040 · −0.79 | 5/11 · −0.083 · −0.053 · −0.87 | 22.5 / 28.4 |
| Any downgrade | 7/11 · +0.112 · +0.025 · 0.71 | 3/5 · +0.010 · +0.002 · 0.12 | 65.0 / 62.8 |
| −0.1 pp | 6/9 · +0.114 · +0.025 · 0.74 | 2/4 · −0.045 · −0.064 · −0.55 | 51.0 / 41.8 |
| ≤ −0.2 pp | 1/2 · +0.103 · +0.103 · 0.14 | 1/1 · +0.233 · +0.233 · — | 82.1 / 85.7 |

**Current account.** Of 75 main finals, 74 had a simultaneous row, including 23/23 upgrades. The [archived rescheduling notice](https://github.com/tut-svaga/mvp_xauusd_bot/blob/ca6c40cc458c58ed61fea89ff48b0193caa69d1a/data/economic_data/trade/current_account.csv) puts the exception 20 days later, on 25 October 2011. The 5 October downgrade without that release returned −0.268% short the cross, −0.063% long cable and +0.446 bp for the daily gilt diagnostic. The 15 concurrent downgrades averaged +0.103% on the cross. No isolated upgrade identifies the GDP contribution. The all-upgrade and co-release tests share observations. Small differences in null ranks come from separate random seeds.

**Earlier check.** The [2007 calendar](https://github.com/msanzsanz/PFM_EconomicNewsImpact/blob/4ca4a1631da55f4120affe0953cd0518f9ea3087/data/raw/forexfactory_2007.csv) adds one downgrade (+0.122% net short EURGBP) and three unchanged releases (1/3 wins, mean −0.189%, median −0.288%, t −1.86). All had matching current-account rows. There is no earlier upgrade to test. The [UK vintage archive](https://github.com/aeturrell/real-time-data/tree/d01432bcbc9c14444861573acb817ea0afe96824) checks the amounts but dates the earlier growth vintages only to the month.

## Stability and current state

[Robustness](robustness.csv) for net short EURGBP on upgrades. Removing 31 March 2022 leaves +0.208% held (5/6) and +0.145% overall (17/22). The 2010s are notably weaker than the 2020s. All pre-event features stop at the previous NY close.

| Main sample split | Net wins/n | Mean | Median |
|---|---:|---:|---:|
| 2000s / 2010s / 2020s | 2/2 · 8/12 · 8/9 | +0.323 · +0.033 · +0.346 | +0.323 · +0.070 · +0.245 |
| Prior five closes up / flat or down | 9/11 · 9/12 | +0.255 · +0.113 | +0.114 · +0.085 |
| Above both 50/200 / below both | 8/10 · 5/7 | +0.288 · +0.071 | +0.336 · +0.077 |
| Above 50 only / above 200 only | 2/3 · 3/3 | +0.206 · +0.056 | +0.245 · +0.043 |

[Friday 18 Dec, 17:00 NY](state.csv) · EURGBP **0.83542**, +0.072% in five sessions, below 0.83670 and 0.85483 (50/200). A Monday close at or below the 14 Dec mark of 0.836475 would put Tuesday in the flat/down bucket. GBPUSD **1.27707** was down 1.160%. The fitted BoE 2y was **4.4828% on 17 Dec**, stale by one day. Leveraged EURGBP futures were −6,715 contracts on 16 Dec, 18.2nd percentile over three years, published 18 Dec. Concentrated shorts can suffer if the external balance disappoints. Contract rolls can distort the net change.

## Coverage and sources wanted

- [Prior studies and public code](prior_research.csv) establish that revisions can be predictable and prices can respond in minutes. None of the reviewed work establishes drift after a UK final revision. The [calendar](calendar.csv) uses the 21 Dec Trading Economics, 20 Dec FXStreet and 18 Dec Myfxbook snapshots. They can share upstream inputs. The November first estimate agrees with OECD’s December vintage.
- **Sources wanted** · Direct Dukascopy minute bids and offers (HTTP 503 archive timeout and 429 chart block), a matched intraday 2y gilt, and exact pre-2007 clocks. The [source checks](source_checks.csv) include BoE September and December MPC pages (403). [Prior searches](prior_search_receipts.csv) also record BoE search, index and sitemap and NBER w8959/w11312 (403), the unavailable BIS list and an absent gilt repository README (404).
- [Dated inputs](sources.csv) · D07 OANDA EURUSD divided by GBPUSD and standalone GBPUSD. A single unchanged event on 12 Jul 2010 failed the five-minute cutoff, with the last cable bar starting 57 minutes before the cut. Of 74 usable main finals, five had different final minute stamps across the legs. All bar starts were within three minutes. [Minute checks](minute_checks.csv) show the reserve dates and every rejection. [Control cells](cells.csv) document both nulls.
- **Costs are assumptions.** The [FX model](https://github.com/pradeepMmurjwani/ToriTrendlineStrategy) assigns 1.2 pips round trip to each traded pair. Execution in the cross is assumed direct although the indicative level comes from two legs. A wide NY roll can erase the small-print return. The [gilt model](https://github.com/JonathanChan2006/uk-rates-rv-backtester) uses 0.5 bp each way. Neither source measures these event spreads.
