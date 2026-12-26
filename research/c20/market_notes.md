# What moved around the releases?

**Claims had the cleanest Treasury response. Chicago's late signal got the surprise right 55 times on dates clear of nearby high-impact US releases. TY moved in the implied direction in just 21 of those 55 hours.** All comparisons here are descriptive. Neither market moves nor the supplementary timing checks enter any signal, grade or discovery test.

## Reading the market evidence

- [Event changes](tables/market_events.csv) give the observable return, preceding drift and matched control for every release, benchmark, instrument and horizon. The time is UTC. The holiday flag uses the publisher's local date, 24 December through 2 January inclusive. Daily start and end dates identify sessions in the instrument's market.
- [Market medians](tables/market_summary.csv) preserve the sign of the market move. Above and below require more than half a prior surprise standard deviation. Near includes both boundaries. Insufficient history gets its own count. The full-sample and holiday comparisons include every available window, including that warm-up. A seasonal benchmark always stays in its own row.
- The [calendar comparison](tables/market_holiday.csv) includes [additional unquoted releases](tables/market_without_survey.csv) exactly once. This answers whether a release moves more at year-end even if no survey was archived. No unquoted observation enters a surprise bucket.
- A positive FX return means a stronger local currency against USD. Revalue the reciprocal for USD/JPY, USD/CNH, USD/KRW and USD/INR. Yield changes are in basis points. TY uses ticks of 1/64 point and JGB ticks of 0.01 point. Equity indices, copper and the dollar index use percentage changes.
- [Right versus wrong](tables/market_leans.csv) multiplies each move by the model's call and the instrument response sign in `polarity`. Positive means the market moved in the direction implied by the call. Stronger data point to higher local FX, equities, copper, USD and yields, and lower bond futures. Reverse the US signs for claims and the KOSPI sign for CPI. A print exactly on the benchmark is a non-hit in the forecast test and a separate tie in this market comparison.
- `pre_aligned` is the fraction of measured pre-moves strictly in that direction. `priced` and `unpriced` compare the ensuing moves after positive versus zero or negative aligned drift. A missing pre-move enters neither subset. Hourly drift is the immediately preceding hour. Daily drift is the previous completed close-to-close change. Aligned drift alone cannot establish survey incorporation, dealer inventory, option pricing or investor positioning.

## Which clock counts?

1. Use the closing quote of the last complete bar before publication. Require that mark and a continuous hour of bars to the exact endpoint. A grid missing the release minute cannot be rounded to the nearest bar. Exclude [clocks disputed by more than 15 minutes](tables/market_disputed.csv), including Chicago on 30 September 2020, from the intraday comparison. Keep the undisputed date for daily analysis.
2. Compare the same instrument and feed with the nearest earlier non-overlapping session at the same local time within seven calendar days. Drop dates with a C20 release in the same country, even if it lacked a forecast. A daily control interval cannot span one of those publications. A missing control leaves the event in the outright median. Use `matched` against `ordinary` for identical counts. A control can also be the prior daily return.
3. Separately show prior close to first post-print close, capped at the release's local date or following calendar day. No Friday-after-close observation carries through to Monday. A daily change can include overnight news, other data and roll effects. Asian cash indices are usually shut immediately before their releases. NY FX uses the 17:00 New York cut, including daylight saving. Retain only completed observations through 24 December 2026.
4. [Co-releases](tables/market_isolation.csv) flag another C20 print within an hour or inside the same daily interval. For paired Japanese and Chinese reports, agreement and disagreement require both surprises outside their near bands on the same benchmark. A common market window appears once per release. Never add those sample sizes across simultaneous releases.
5. Median absolute movement is a measure of realised response. Directional medians can cancel even when absolute moves are large. Holiday and other dates differ in the size of the underlying surprise and in venue availability. The comparison cannot identify bid-offer depth.

## Asia and the holiday window

- Japanese IP on its own had little directional effect on the yen. Without a retail release in the same hour, the yen's median first-hour gain was 0.021% on 24 beats and 0.018% on 45 misses.
- All 72 AUD hours with a Chinese non-manufacturing consensus overlapped the manufacturing print. The two reports' effects cannot be separated in those windows.
- On Chinese manufacturing releases with a survey the median absolute first-hour AUD move was 0.046% on seven holiday dates against 0.111% otherwise. CNH moved 0.027% on five holiday dates against 0.060% otherwise. Both samples are too small to infer a persistent holiday effect.

## US overlap and pre-release checks

The [supplementary screen](tables/market_us_screen.csv) removes other US releases studied here and other USD events tagged high impact by the pinned ForexFactory calendar in the hour before through the first hour after the timestamp, excluding the right endpoint. The target itself is exempt. Dates extending past archive coverage remain unknown. `event_clear` screens the release. `pair_clear` also screens its previously chosen control, without rematching. [Overlap by date](tables/market_us_overlap.csv) names the competing events. Lower-impact releases can still coincide.

[Conditional counts](tables/market_us_directions.csv) show positive and flat moves separately for each call direction and for both together. [Chicago timing](tables/market_chicago_clock.csv) splits the pre-hour into its first 55 and final five minutes for TY and DX. These are post-freeze attribution checks. A concentration in the last bar cannot establish who saw the number when.

- Chicago's late model was right on 55 of 77 clear dates with exact TY and DX hours. TY moved in the indicated direction on 21 of those 55 correct calls. For the 42 clear event-control pairs, the median signed TY move was +2 ticks in the final five minutes before the timestamp versus −1 in the corresponding control bar, then −1 over the post-print hour. DX leaned the expected way before 48 of the 77 releases and after 39.
- Claims moved TY by a median +3 ticks above forecast, −3 below and zero near on clear dates. For matched clear pairs the median absolute move was 5 ticks against 4 in the earlier ordinary hour. TY's regular tape opens just ten minutes before a standard claims release. Its preceding-hour diagnostic requires a separately complete ZN window and covers only 76 of the calendar rule's 362 TY calls. DX lacks a full pre-hour at that clock.
- The futures histories finish in April 2026. Later exact five-minute cash yield and dollar index observations are separate short samples. US10Y and DXY daily histories provide longer comparisons. Neither cash returns nor futures ticks are substituted for the other.

## Public data and replication

[Receipts](tables/market_sources.csv) contain the dated source URLs, hashes and fetch times. [Coverage](tables/market_coverage.csv) gives the available marks by tape. The span can contain gaps. [Clock checks](tables/market_clocks.csv) compare the stated alignments against shifted alternatives. [Rejected bars](tables/market_exclusions.csv) record invalid and inactive Dukascopy observations. The raw provider files stay in the local cache.

| Source | Instrument and treatment |
|---|---|
| [Dukascopy](https://freeserv.dukascopy.com/) | UTC bid bars for JPY, AUD and CNH and the copper CFD. Require valid candle bounds, plausible instrument range and activity. Remove conflicting duplicates. The CNH chart returned out-of-range levels during December 2025. No holiday hour was inferred from those data. A separate Yahoo window supplies the 31 December NY close. |
| [UTC archive](https://github.com/xinlut/fx_dataset/tree/9f0c71614109c2ec64649dc5fac4be82be950b93) and [AUD bid archive](https://github.com/EPSOFT/Database-Currency-Pair/tree/d34d6497b2fcf9e2f1b6ea13fd2ed22f4ad708ea) | Backfill complete historical windows only. The UTC five-second archive covers 2007–12 JPY and 2013–15 CNH here. Its quote side is unspecified. Aggregate the last observation within each five-minute interval, with no carry across empty intervals. AUD uses the recorded offset for 2010–12. Verify five-minute and hourly changes against the overlapping Dukascopy bars. |
| [TY and DX](https://github.com/nl2992/MATH5360_Final_Project/tree/51afcb113e2139577df1b1408463231b2e1e0eaf/data) and [ZN and EUR futures](https://github.com/DexWilder/algo-lab/tree/3d4a27fdb14982ba25fee2dac2f05a0a071eba83/data/processed) | TY ends in Chicago time and DX in New York time. Test five-minute open-to-close changes in EST and EDT against New York start labels for ZN and sign-inverted EUR futures. The stated alignment beats ±5 and ±60 minutes in each case. ZN contributes missing TY pre-drift only, calculated within one contract series. |
| [Japanese bond futures](https://github.com/robcarver17/pysystemtrade/blob/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/JGB.csv) and [Ministry of Finance](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv) | Use the full-size 10-year contract's 23:00 end-of-day date label through March 2024. Exclude contract switches and missing MoF sessions. Changes correlate about −0.89 with contemporaneous MoF 10-year yield changes and near zero shifted by a session. |
| Yahoo Finance chart series in the receipts | Unadjusted closes for HSCEI, KOSPI, Nifty, front copper, US 10-year yield and DXY. Recent exact bars for copper, rates, DXY and FX. HG futures rolls can affect daily changes. Copper CFD is a separate intraday proxy. Ignore daily FX snapshots with uncertain cuts. Build 17:00 NY marks from active hourly bars. |
| [Fed H.10 Korea](https://www.federalreserve.gov/releases/h10/hist/dat00_ko.htm) and [India](https://www.federalreserve.gov/releases/h10/hist/dat00_in.htm) | The longer KRW and INR reference series are noon New York fixings. Keep separate from close and hour results. INR had no qualifying exact hour or paired NY close on dates with a usable forecast. The additional 15:30 India mark uses hourly quote endpoints. For a 16:00 local release it requires the next calendar day's mark. |

Run after the forecast panel is built, from `research/c20/`.

```sh
python -B code/markets.py
python -B code/markets_us.py
python -B code/markets_check.py
```

The first command can use `--from-ledger` to replay the stored return windows when historical intraday data have rolled off the provider. It checks the benchmark classification against the rebuilt forecast panel. Source and clock receipts describe the original collection. A fresh provider pull can differ through revisions and retention. The offline checks cover missing bars, close order, day limits, quote direction, contract rolls, US daylight saving, ties, all conditional medians and overlap screens.
