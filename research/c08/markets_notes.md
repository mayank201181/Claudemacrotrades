# Non-FX histories and equity turns

**DESCRIPTIVE · 2026-12-16 cut.** 34 cash indices in 30 economies, 16 yields, VIX and 3 futures. [Coverage](markets_coverage.csv) gives the observed sample, valid ranges, source links, latest observation eligible for confirmation, counts and SHA-256 of each dated high, low, close and availability table.

| Decline | Confirmed peaks | Troughs | Stabilisations | Open episodes |
|---|---:|---:|---:|---:|
| ≥15% | 924 | 915 | 915 | 9 |
| ≥10% | 1,697 | 1,681 | 1,681 | 16 |

An independent scan of cumulative highs and sliding windows recovered all 7,813 [calendar entries](events/equity.csv), including the first recognition dates. Prefix replays immediately before and on a seeded recognition day in each of 68 index and threshold combinations produced identical known rows. The threshold samples overlap. An economy can have multiple indices and an index can have several declines before it regains a former high.

## Cash indices and futures

- Reuse [C04 cash histories](https://github.com/mayank201181/Claudemacrotrades/blob/08c2989f3e15f18dacade5fdb538ee58a260e86b/research/c04/cash_notes.md) and its same-instrument Yahoo Finance reader. Require a completed exchange session. Drop invalid closes and repeats from the third identical close in that source. For an absent daily endpoint use only a verified closing field checked on one- and five-minute captures. For Asian prior-close fields both intervals must agree with the provider’s reported change and span that price on the prior session. The high and low remain empty where the range cannot be verified. The Cboe download was unreachable, so the VIX index comes from the same Yahoo feed. All histories reflect the latest vendor version. Early index backcasts and recalculations can differ from what was seen at the time.
- Compare common dates to the [pinned C04 packed histories](https://github.com/mayank201181/Claudemacrotrades/blob/4866f55022cd7a2a725ebf8080a0cc8ec16080cc/index.json) before adding longer archives. Check the asset digest first. Across 36 instruments, 319,217 of 319,218 common observations match after removing a constant scale or yield origin within 0.1 bp relative or 0.001 bp of yield. The field `c04_agree_common` gives the individual numerators and denominators. One available close per date enters the screen.
- Restore the early [Nikkei monthly archive](https://indexes.nikkei.co.jp/en/nkave/archives/data) as in C04. Keep the published Korean, Taiwanese, Japanese and Indian weekend sessions in equity dating. Use the [NSE Nifty archive](https://raw.githubusercontent.com/nishanthreddyr24-netizen/nifty50-volatility-var/8153d4ad65878f669891597afb76aedcd596b7d0/data/processed/nifty50_nse_1990_2026.csv) from launch. The KOSPI extension comes from Tristan Burr (2026), [Multi-Crisis Quantitative Volatility Framework](https://github.com/Tristan-Burr/garch-modeling-financial-crises) (MIT). Require at least 99% of common closes within 0.1 bp after checking units. The longer Euro Stoxx file missed that agreement threshold and contained weekend records. Keep the C04 Euro Stoxx sample. DAX includes reinvested dividends. SPX includes predecessor data.
- The TWSE endpoint could not be reached. Use [TWSE FMTQIK via Mia1688](https://raw.githubusercontent.com/Mia1688/TW_VIX_CBAS/b49f2093060ba70a0338a92d38fa39ef8fa4192e/data/taiex.csv) and attach C04 ranges only where closes agree. Yahoo Japan and the exchange archive did not yield a full TOPIX tape. Use C04’s [cash reference file](https://raw.githubusercontent.com/kohta-MGU/2026_DataVisualization/7215388021cf5863ff69bac551d10f34df8877f1/Lecture06/topix.csv). The CSI website was unreachable and the daily quote returned a snapshot. Use the [published CSI 300 cash OHLC](https://raw.githubusercontent.com/dongzhaohe321418-lab/csi300-spmo-index/c85b24f1f6ed69e8b615ebbe42f7e66b29b4c830/output/performance/csi300_ohlc.csv) in a constant rebasing, then append later dates from [an independent archive](https://raw.githubusercontent.com/okankoken/Copper_Prediction_with_Machine_Learning/6c85e7313e274e3940759e5c66e7f188ed0aba4f/data/raw/equities/China_CSI300_Historical_Data.csv) only after at least 99% overlap agreement to 0.1 bp on a single scale. The archive’s model portfolio is excluded.
- SET and PSEi lacked usable long public daily chart responses. The exchange and Investing endpoints were unreachable. Use the archived Yahoo SET close, archived PSEi and IPSA histories and Yuanta VNINDEX observations linked in the coverage file. Exclude a restricted SET high and low archive. The public mirrors show observations, with no guarantee of completeness or original publication time. Only derived calendar and summary data are distributed. Publisher terms still apply.
- Use Brent BZ=F, gold GC=F and copper HG=F. A change can reflect a contract roll. No attempt to splice spot markets into those histories. US denotes the futures venue.

## Rate clocks and gaps

- Follow [C04 sovereign curves](https://github.com/mayank201181/Claudemacrotrades/blob/08c2989f3e15f18dacade5fdb538ee58a260e86b/research/c04/curves_notes.md) and [release schedules](../../history/release_times.md). The [Federal Reserve H.15](https://www.federalreserve.gov/datadownload/Output.aspx?filetype=csv&label=include&lastObs=&layout=seriescolumn&rel=H15&series=bf17364827e38702b42a58cf8eaa3f78&type=package) prefix uses a conservative 14 calendar days. From 1990 apply one calendar day to Treasury par yields because scheduled publication can follow the 17:00 New York roll. The same sources supply the three-month node. Yields in the cache are percentage points.
- The [Ministry of Finance](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm) reports Japanese constant maturities. The [historical release notices](https://github.com/mayank201181/Claudemacrotrades/blob/08c2989f3e15f18dacade5fdb538ee58a260e86b/research/c04/rates_notes.md) bound early backfills. Use the next Japanese banking day, no earlier than 2010-03-02. For observations before 2002-08-01 use 2010-06-23. Earlier Japanese history can enter market-date comparisons. Stale backfills cannot generate desk turns. RBA F2 is weekly. Require two intervening NSW business days through the Friday release, postponing a holiday Friday to the next business day.
- The [ECB AAA two-year spot curve](https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?startPeriod=2004&format=csvdata) uses the next TARGET day. The BoE historical workbook returned HTTP 403. The Bundesbank, Bank of Canada, SNB and RBNZ endpoints were unreachable. Use the [pinned official-source mirror](https://raw.githubusercontent.com/danielprudhomme/fx-yields-2y/155254a99b88206e47d5b2c93a57f1d7f0762478/README.md) with observed rows from JSON only. Exclude its forward-filled CSV. The UK nominal spot curve and Canadian benchmark use the next local business day. The Swiss curve is released in monthly batches on the first banking day of the new month. For German Svensson and New Zealand government observations assume one and three local business days respectively. The latter archive updates by hand. Actual historical posting times for the mirror are unknown.
- [FBIL via SovereignDesk](https://raw.githubusercontent.com/adityashukla2615/sovereigndesk/e59bf2eb2ac3cebb039a739494d97cd1191ca023/data/seed/fbil/gsec/par/2Y.csv) supplies the Indian par curve. Verify its seed digest and use the contiguous daily block after the last break exceeding 14 calendar days. Allow 14 calendar days for use. These schedule buffers are assumptions where exact historical times are unavailable. Revisions could still affect comparisons.
- MAS and ChinaBond were unreachable directly. Use the archived [MAS SGS daily benchmark](https://raw.githubusercontent.com/Terrigible/Stock-Market-Returns/c664356284c7b624b549c0f0a58929ed0cbd896d/data/SGS%20-%20Historical%20Prices%20and%20Yields%20-%20Benchmark%20Issues.csv) and check it against [another MAS export](https://raw.githubusercontent.com/BukSeong/pg975/d9fe1f8a60a80aed6e99a98b1fa9e947f33ca195/data/macro/sg2y.csv). The SGS methodology changes around 2000 from modal closing bid prices to average closing bid rates. MAS SGS benchmark, exact independent export overlap 2860/2860.
- Read the two-year node in the [archived ChinaBond annual sheets](https://raw.githubusercontent.com/rainx/cn_treasury_curve/232d4e317a5472b8f8e2bebeddc9b0cad4863e23/cn_treasury_curve/xlsx/2002.xlsx) before appending later dates from the [secondary archive](https://raw.githubusercontent.com/BukSeong/pg975/d9fe1f8a60a80aed6e99a98b1fa9e947f33ca195/data/macro/chinabond_cn_gov_2y_daily.csv). ChinaBond two-year node through 2016-01-29, then Eastmoney via AKShare secondary proxy, exact overlap 269/269. The direct Eastmoney data service was unreachable. Retain observed interbank weekend dates. Assume one local business day for both SG2Y and CN2Y, never before the following weekday in China. These are publication proxies. The historical posting times and revisions are unknown.
- Use the Indonesia Government Securities Yield Curve in [Leonardo Valentino Kosasih’s archive](https://github.com/leonv1602/scraping-ibpa-data/tree/73b588336ee990e874745fb8f19fbe1562f43553). Read the two-year IBPA yield, converted to percentage points. Discard the archive’s calculated spot rates. Verify every file against its Git object and check the tenor and units against a seeded sample of dated PHEI table captures using Poppler. PHEI IGSYC two-year node, 753 reports, 752 dates after deduplication, 25/25 dated PDF matches. Assume one Indonesian business day before use.
- The Korean Treasury site was unreachable and a longer mirror restricted reuse. Use only observed dates in the [ECOS archive](https://raw.githubusercontent.com/jiwonkobiz/CMRC-IB_Daily-News-Run/5548c5eeb5cff0dedd6f0fd6d8a256ebfdffaecb/data/store.json), verify the two-year series code and [recent reports](https://raw.githubusercontent.com/jiwonkobiz/CMRC-IB_Daily-News-Run/5548c5eeb5cff0dedd6f0fd6d8a256ebfdffaecb/data/latest.json) and exclude holiday carries. Bank of Korea ECOS 817Y002 two-year Treasury, thin history, 10 recent matches. The 88 observations from 2026-08-10 are too few for desk proxy selection. Allow one Korean business day before use.
- AsianBondsOnline, TPEx, ThaiBMA and the Bank of Thailand rate portal were unreachable. The [TPEx mirror](https://raw.githubusercontent.com/Jesuisgino/taiwan-bond-yields-collection/6cdb955d0a5931e30d9aa6bf8aef7681c60f5541/taiwan_bond_yields_2024.csv) stops in 2024 with long unchanged runs and negligible overlap with the New York USDTWD history. No usable comparable two-year archives for Taiwan or Thailand. No replacement with a different tenor or a synthetic curve point.
- JP2Y has a gap of 460 calendar days between observed dates.
- AU2Y has a gap of 108 calendar days between observed dates.
- NZ2Y has a gap of 372 calendar days between observed dates.

## Endpoints preceding the cut

Age measures calendar days since the final observation. Weekends, local holidays, publication schedules and archive limits all contribute. For confirmation, the latest eligible observation can be earlier.

| Instrument | Final observation | Age in days |
|---|---|---:|
| TOPIX | 2025-01-31 | 684 |
| CN2Y | 2026-07-16 | 153 |
| SET | 2026-07-17 | 152 |
| SG2Y | 2026-10-06 | 71 |
| PSEI | 2026-10-08 | 69 |
| IN2Y | 2026-10-19 | 58 |
| CSI300 | 2026-11-09 | 37 |
| IPSA | 2026-11-09 | 37 |
| CH2Y | 2026-11-30 | 16 |
| NZ2Y | 2026-12-02 | 14 |
| AU2Y | 2026-12-09 | 7 |
| ASX200 | 2026-12-15 | 1 |
| CA2Y | 2026-12-15 | 1 |
| COPPER | 2026-12-15 | 1 |
| EU2Y | 2026-12-15 | 1 |
| JP2Y | 2026-12-15 | 1 |
| JSE40 | 2026-12-15 | 1 |
| UK2Y | 2026-12-15 | 1 |

## Replay

At the repository root run `python research/c08/markets.py --fetch` with the [pinned revisions](revisions.json) available locally. For an offline audit run `python research/c08/markets.py --replay` with the same private cache. Receipts verify response bytes. Fresh downloads can differ because vendors revise history and intraday endpoints roll. The builder checks regenerated files against the frozen study before replacing any existing inputs.
