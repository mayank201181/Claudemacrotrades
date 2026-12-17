# D03 · Evidence and reproduction

[Return to the scan](../stands_out.md) · [Digest](../codex_research.json)

The CSVs preserve the derived observations available on 17 December 2026. Each includes event dates, horizons or reference months. A blank return means an observation was missing or its horizon had yet to finish. These are descriptive samples. No hypothesis tests or performance claims are attached.

## Reproduce without downloads

Run from the repository root with Python 3.12. The first command checks the ledgers, digest and report links. The loop prints the summaries and redraws all eight figures. `t3_dates.py` is imported by the shipping script.

```bash
python -B research/d03/code/check.py
for scan in research/d03/code/t{1_hikes,2_banks,3_brent,4_semis,5_expiry,6_usd,7_rates,8_orders}.py
do
    MPLBACKEND=Agg python -B "$scan"
done
```

Versions used for replay were pandas 2.2.3, NumPy 2.3.5, Matplotlib 3.10.8, requests 2.32.3 and lxml 6.1.1. Source extraction also used openpyxl 3.1.5, xlrd 2.0.1 and pyarrow 26.0.1.

For a public source rebuild, give each script a separate cache directory outside the checkout. Use `--cache DIR` for topics 1 and 3, and `--fetch --cache DIR` for the others. The scripts contain the series identifiers, URLs, pinned archive revisions and calendars. The first two keep the manually checked dated evidence in their CSVs. The third uses the curated dates and vessel classifications in [t3_dates.py](t3_dates.py). Rebuilds overwrite derived fields. Rolling histories, especially hourly bars, can expire or change. Retain the committed rows to reproduce this vintage.

## 1. Hikes

[Events](t1_events.csv) · [Code and public URLs](t1_hikes.py) · [BIS policy rates](https://stats.bis.org/api/v1/data/WS_CBPOL/D.US+JP+XM+GB+AU+NZ+CA/all?startPeriod=1998-01-01&endPeriod=2026-12-16&detail=dataonly&format=csv) · [InterestRateDecision.com](https://interestratedecision.com/) [dated decisions](https://raw.githubusercontent.com/Interest-Rate-Decision/central-bank-interest-rates/de549a3c5aaaf9f5611b1cd0d31aa8a09550f68a/data/decisions.csv) since 2008.

Screen the last prior quote for ≥70% of the eventual hike. The ratio depends on the delivered size. A 25bp move can qualify when the market expected more. Fixed-tenor spreads can cover several decisions or only part of a month after the meeting. The quote precedes the announcement by one calendar day except for the 6 Oct 2009 and 6 Apr 2010 RBA decisions, which use the last quoted session before a holiday.

| Pricing measure at prior close | Qualifying / priced | Construction |
|---|---:|---|
| One-month OIS or front Fed funds | 74/90 | GBP, AUD, CAD, JPY against last published overnight fixing. ZQ strips elapsed days using H.15 EFFR and the old rate through decision day. |
| ECB OIS | 9/10 | EMMS one-to-three-month average less last published €STR. |
| One-month money | 75/105 | Bank bills, liability curve, interbank term rate or US financial CP less policy and a trailing basis. |
| Canadian three-month zero | 5/6 | Same adjustment using 90 days. Can span the following meeting. |
| Event price | 10/10 | Prior UTC day’s archived Polymarket leader for a hike or +25bp. Price ≥0.70 on a delivered 25bp hike. Selective coverage. |

For the basis, use the median term spread over policy from the trailing year of completed, constant-policy 30- or 90-day periods, at least 20 quotes. Eight 2000–02 RBNZ hikes and 4 Jun 2002 BoC lack usable prior pricing. Pre-2008 dates use BIS effective dates except for ECB announcement records and the BoJ zero-rate transition. Assume 09:00 Auckland for early NZ releases. Skip a simultaneous NY 17:00 FX mark. The UK marker uses the latest matched 15 Dec OIS and SONIA, with SONIA published the following day. Historical screens instead use the overnight fixing observable at the prior close.

**Sterling cross-checks.** Eight of the 15 BoE one-month OIS cases were in 2022. Two hikes coincided with ECB hikes, on 15 Dec 2022 and 2 Feb 2023. Excluding those two, from the prior 17:00 NY close to the 17:00 close one session after the decision, GBP/USD fell 10/13 times (median −0.64%) and GBP/EUR fell 11/13 (−0.32%). For all ten 25bp BoE hikes in the OIS sample, GBP/USD fell 7/10 (−0.59%) and GBP/EUR fell 8/10 (−0.19%) in that same window.

**Next-day guidance by bank.** The article date is the next calendar day in the cited publication’s archive. A directional label requires an explicit reading of the path, a pause or a continuation signal. Conflicting reads stay mixed. Some citations are headline records only. Press coverage is selective and written after prices moved. The only hawkish BoE observation, 22 Sep 2022, also captures the [23 Sep fiscal event](https://github.com/meghana009/CSCI499-Volisense/blob/0e07d1b5ea128c758f39f4b0f19073f146464e92/Filtered%20CSV-20240913T034913Z-001/Filtered%20CSV/fdata2022-09-23_1603.csv#L724) at +1. See `press_date`, `press_read`, `press_src` and `press_src_2` on each row.

Medians from the last pre-decision close to the day-0, +1 and +5 closes in observed sessions for each asset, Jan 2000–16 Dec 2026. Positive FX means home appreciation. Fed uses DXY. Each n applies to all six cells. Missing bank-direction combinations have zero classified observations.

| Bank | Press | n | Home FX % · 0 / +1 / +5 | Local 2y bp · 0 / +1 / +5 |
|---|---|---:|---:|---:|
| BoC | dovish | 1 | −0.21 / +0.35 / +0.58 | −8.0 / −2.0 / +2.0 |
| BoE | dovish | 6 | −1.70 / −1.82 / −1.40 | −9.9 / −9.7 / −1.0 |
| BoE | hawkish | 1 | −0.10 / −3.72 / −1.33 | +14.0 / +59.3 / +98.6 |
| BoJ | dovish | 1 | −0.59 / −0.91 / −0.85 | −1.9 / +4.4 / +8.4 |
| BoJ | hawkish | 1 | +0.05 / +1.01 / +0.56 | +1.4 / +0.1 / +2.5 |
| ECB | dovish | 1 | −0.99 / −0.62 / −1.23 | −9.0 / −7.1 / −16.7 |
| ECB | hawkish | 4 | −0.14 / +0.05 / −0.45 | +12.5 / +23.1 / +33.4 |
| Fed | dovish | 7 | −0.69 / −0.65 / −0.63 | −7.0 / −7.0 / −7.0 |
| Fed | hawkish | 10 | −0.06 / +0.73 / +1.40 | +3.0 / +0.5 / +2.0 |
| RBA | hawkish | 1 | −0.05 / −0.75 / +1.70 | −3.7 / +4.5 / +17.8 |
| RBNZ | hawkish | 1 | +0.32 / +0.33 / +0.37 | +16.0 / +17.0 / +23.0 |

NY 17:00 FX uses OANDA-labelled session bars, with Yahoo hourly endpoints for December 2026 CAD and NZD. Ten early events only have H.10 NY noon FX in separate `noon_fx` columns. The 2y series are government yields or fitted zeros by local date. Early EUR uses the German two-year series, then the ECB AAA zero. CAD uses a fitted zero before 2006 and a benchmark thereafter. NZ B2 omits 11 qualifying 2y windows in 2004–07 and 2014. CAD and NZD yield histories end before +5 for 9 Dec 2026. There is no substitution across tenors.

## 2. BSP and Taiwan CBC

[Decisions and poll citations](t2_events.csv) · [Sources and returns](t2_banks.py). Dates refer to announcements. The 2016 BSP corridor rebase is excluded. Philippine changes reconcile to BIS. Taiwan rates reconcile to a public CBC-derived change log and quarterly rate table. The [Weiland and Yeo calendar](https://raw.githubusercontent.com/henryrweiland/Central-Bank-Meeting-Dates/944e8194ca42e0a3026c7fafffef737976799d22/individual_central_banks/cbrc_meeting_dates.csv) confirms 51 dates. The Q4 2012 hold appears in the ledger without a guessed session. The [governor’s 12 Dec testimony](https://github.com/g0v/ly-gazette/blob/89c99742781ae0bd9179be0407f7b259a1b7ab18/8/2/FIN/15.md#L686-L692) identifies only the following week.

Use a Reuters or Bloomberg poll when the median is quoted or follows from the distribution. Keep reported expectations without a recoverable median separate. Surprises equal actual change minus median change, in bp. Past medians cover seven BSP and nine CBC decisions. The 17 Dec polls use reported majority counts. Local indices use PSEi records and TWSE closes. Each market uses its own observations strictly before and after decision day. Policy decisions can occur after the local cash close.

Through November 2024, [ECB PHP per EUR divided by USD per EUR](https://data-api.ecb.europa.eu/service/data/EXR/D.PHP+USD.EUR.SP00.A?startPeriod=2009-12-01&endPeriod=2026-12-16&format=csvdata) and [H.10 TWD](https://www.federalreserve.gov/releases/h10/hist/dat00_ta.htm) use 14:15 Central European and noon New York reference marks respectively. From December 2024 use the last hourly quote ending by 17:00 NY. Of 63 prior, +1 and +5 endpoints for completed decisions using hourly bars, 14 ended early. Each row records actual times.

## 3. Gulf shipping

[Report-level events](t3_brent.csv) · [Curated dates](t3_dates.py) · [Brent windows](t3_brent.py). The evidence columns distinguish the alert clock, incident date and publication date. The selection covers regional tanker and LNG incidents and targeted attempts. Use `session_weight=1` to count a single price move per day 0. For confirmed contact or seizure use `hit_session_weight=1`, which reselects that subset before deduplication. A positive day 0 requires a strictly higher cent-rounded close than the prior session. Count any subsequent close through +5 or +20 at or below the prior mark for “by”, or only the last close for “at”. Both require a full window. The prompt NYMEX proxy agrees with the individual February 2027 contract on 14–16 Dec.

## 4. SOX

[Episodes](t4_episodes.csv) · [Open episode](t4_open_rebound.csv) · [Code](t4_semis.py). The first 5% recovery fixes the reference close. After a 10% success while still at least 20% down, rearm on an undercut of the previous low or after leaving and re-entering a 20% drawdown. After a failure a new low can immediately arm another episode. The two ICE BofA OAS archives agree on 311 common observations. Use the last six available observations on SOX trading days strictly before the signal to measure five changes. This avoids using the signal day’s credit close.

## 5. December expiry

[Annual Friday endpoints](t5_windows.csv) · [Code](t5_expiry.py). Each date rolls back independently to the latest available session. The F−1 moving average includes that Friday’s close. The regime split for the preceding week is retrospective. The partial 2026 row has no future prices or completed expiry-week return. The two-week SPX figure compounds the two weekly returns within each year before taking a median.

## 6. Year-end USD

[All annual windows](t6_annual.csv) · [Code](t6_usd.py). Each entry year uses the same DXY session dates across currencies. The entry is the last DXY close on or before 17 Dec. Exits are the final December DXY close and tenth January DXY close. Both returns start at the entry. A decline requires a strictly negative USD return. December and January outcomes use separate denominators. Invert EUR/USD, GBP/USD and AUD/USD levels before computing percentage changes. For broker prices the ledger shows the start of the final one-minute bar, normally 16:59 NY. The daily bar and final minute were checked against one another. CNH starts in 2011. Earlier rows remain empty. KRW, INR and IDR use ECB crosses.

## 7. US 2y

[Signal closes](t7_signals.csv) · [Meeting intervals](t7_meetings.csv) · [Code](t7_rates.py). Treasury rates and changes in the CSV are in bp. Use the target point, then the top of the range. Include the first hike close and every session with a hike as the last action until the first cut. A five-session lookback can begin before the hike. A rally on a decision date belongs to the interval starting that day. The next vote is scheduled, with emergency moves recorded separately. Seven overlapping signals precede the 3 Jan 2001 emergency cut and 31 Jan scheduled cut. Unresolved outcomes are excluded horizon by horizon. The [15 Dec CME probabilities](https://raw.githubusercontent.com/kennistical/pf-market-data/4c859aef9567bea1c8ea6de297febc1e22f7b211/data/history/FedWatch.csv) use the 27 Jan 2027 row with a 425–450bp target.

## 8. Taiwan orders

[Reference months](t8_monthly.csv) · [Code](t8_orders.py). All four y/y rates use the same reference month and the month twelve months earlier. Korea uses cumulative exports through day 20. Taiwan exports are full-month MoF totals, and SOX uses the final NY close. The Taiwan archive identifies MOEA dataset 6845 and MoF dataset 8378. The longer fit uses all 118 complete common months from Jan 2017 through Oct 2026, with an intercept. RMSE divides the sum of squared fitted residuals by n before taking the square root. MAE averages absolute fitted residuals. The shorter fit starts when y/y growth can also be calculated from the separate preliminary Korea series. Both use revised histories and describe in-sample tracking. Ministry guidance is separate from survey consensus.

## Public positioning

[Code](positioning.py) · [CFTC financial futures](https://www.cftc.gov/files/dea/history/fut_fin_txt_2026.zip) · [Disaggregated futures](https://www.cftc.gov/files/dea/history/fut_disagg_txt_2026.zip) · [Release schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm).

Run `python -B research/d03/code/positioning.py --cache DIR` for the two public annual releases. Holdings on 14 Dec were published 16 Dec 2026 at 15:30 NY. Rank net contracts as a share of open interest from smallest to largest within the 50 reports through 14 Dec 2026. These are futures-only accounts. Cash positions, options and offsetting basis trades are outside the measure.

| Leveraged funds | Net contracts 8 Dec | Net contracts 14 Dec | 14 Dec net / OI | Rank of 50 |
|---|---:|---:|---:|---:|
| GBP | +7,144 | −6,549 | −1.87% | 1 |
| JPY | −644 | −20,884 | −4.43% | 42 |
| DXY | −3,780 | +2,465 | +4.65% | 38 |
| AUD | +8,728 | +15,590 | +3.24% | 3 |
| US 2y | −1,123,673 | −1,175,088 | −29.41% | 39 |
| S&P 500 | −212,747 | −142,243 | −5.55% | 50 |
