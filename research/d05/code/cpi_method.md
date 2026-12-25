# Korea CPI | Day-18 reconstruction

**Keep the 31 Dec print separate from the old-basket estimate.** The [18 Dec calendar archive](https://github.com/AsiaDecoded/Asia-vitals/blob/64aff6ec0f0dd23d7bb14e99e60aa4a4f192b215/pipeline/release_calendar.json) reports 07:00 Singapore time and flags the first 2025-base release. A change of index scale alone cancels in y/y growth. A change of weights, coverage or historical observations can move the print. The [November source](https://github.com/AsiaDecoded/Asia-vitals/blob/64aff6ec0f0dd23d7bb14e99e60aa4a4f192b215/data/kr/cpi/release.json) still uses 2020 = 100 with 2022 expenditure weights. New weights and a verified December analyst median are missing. C03's calendar is provisional. The other [dated public schedules](cpi_sources.csv) do not supply a poll.

## What changes the estimate

[Monthly bridge](cpi_bridge.csv) · estimates and realized rates in percent. A flat month means the November 2026 level divided by December 2025, less one. Add each December m/m move times its November share times the flat-month gross ratio. Contributions below are percentage points of headline y/y, calculated before rounding.

| Input | From November to December, existing basket | Headline pp |
|---|---|---:|
| Base roll | Nov 2.730% y/y to 2.407% if flat, after Dec 2025's 0.316% m/m drops out | −0.323 |
| Core | +0.243% m/m excluding food and energy. Flat-month core of 2.706% becomes 2.955% y/y | +0.194 |
| Fresh food | 1–18 Dec vs full Nov matched produce +9.18%, mapped to fresh CPI +4.02% m/m | +0.146 |
| Remaining food | +0.311% m/m, median implied residual, Feb 2023–Nov 2026 (n=46) | +0.035 |
| Petroleum | 1–18 Dec gasoline mean −0.58% vs full Nov. Assuming the last quote holds from 19–31 Dec gives −1.17% vs Nov and fitted petroleum CPI −1.31% m/m | −0.057 |
| Utility energy | Electricity, city gas and district heating all flat m/m under the seasonal rule | 0.000 |

- **Fresh food is the swing factor.** If fresh CPI stays flat m/m instead of +4.02%, headline falls to 2.58% y/y with other inputs unchanged. The [15-item national retail sample](cpi_produce.csv) covers 11.8 of 37.9 fresh basket points per 1,000. Cucumbers and green onions contribute 4.12pp of the 9.18% sample rise. A shift of one percentage point of prior-December basket share from petroleum to core would lower headline by roughly 0.05pp at the projected +7.75% and +2.96% category rates. This is a sensitivity only.
- **Fuel and tariffs.** National gasoline averaged KRW 1,844.02/litre over 15 recorded prices on 1–18 Dec versus 1,854.69 in November. The 18 Dec mark was 1,817.58. Diesel can diverge. Two secondary tariff tables show the same +KRW 5/kWh electricity fuel adjustment for Q4 and December. The 1 Dec table lists Seoul heating gas at KRW 22.5268/MJ before VAT. It cannot establish a nationwide freeze. The model uses each utility's calendar-month median m/m from Jan 2018–Nov 2026, including seasonal tier changes and eight prior Decembers.
- **Core.** The trailing 12-month rate converted to its monthly equivalent gives +0.237%. The December effect adds 0.012pp. The 1–18 Dec USDKRW average (14 observations at 17:00 NY) fell 2.29% vs the full September NY noon average. The fitted FX effect is −0.006pp. Fit 12 month intercepts and one FX slope to m/m core less the preceding 12-month geometric monthly mean over Jan 2012–Nov 2026 (n=179). The monthly effects cannot align Lunar New Year across years. The FX slope measures association.

## Reconstruction and error

The [input register](cpi_sources.csv) records dated files, public revisions and original hashes. The [shared market sources](market_sources.csv) document H.10 and Yahoo FX. Calculations use national Ministry of Data and Statistics CPI via ECOS 901Y009/010. The OECD `_T` and `_TXCP01_NRG` annual changes agree within 0.000001pp for all 46 matched months. Unrounded y/y figures come from published index levels. First-print calendars commonly display one decimal.

- Reconstruct relative expenditure using each index divided by its 2022 mean, times its published weight. Normalize the preceding month's values over core, food and non-alcoholic drinks, petroleum, electricity, city gas and district heating. Split food into fresh and a residual. Using realized components reproduces all-items m/m within 0.015pp over Feb 2023–Nov 2026. The residual captures category and chain-link differences.
- Each month's [aT KAMIS](cpi_sources.csv) signal combines matched item price changes, observed days 1–18 vs all observed days in the prior month. Renormalize the 2022 CPI item weights over matched items. Use national, non-imputed surveys through Oct 2025, grade 04 retail thereafter. Average same-unit seasonal Napa cabbage and radish varieties per day. Of 3,284 overlapping item-days, 3,220 match exactly. The rest reflect grade or variety differences and revisions. Across the 46 matched months and December setup, 14–15 items qualify. Fresh fish and most imported fruit are missing.
- For gasoline use the observed day 1–18 average for 18 calendar days and the last quote available by day 18 for the balance, all relative to the previous month's observed average. Map the produce and gasoline signals separately to fresh and petroleum CPI m/m by linear fits with intercepts over Feb 2023–Nov 2026 (n=46). One percentage point of the produce signal maps to 0.467pp of fresh CPI. The gasoline slope is 1.038.
- Coefficients, medians and errors use current-vintage histories in sample. Publication and revision histories differ. Errors are estimate minus realized y/y, with identical observation cuts. The carry comparator repeats the prior month's y/y. The three December headline errors were −0.02, −0.16 and −0.04pp, respectively. The apparent precision should not be extrapolated through a basket revision.

| Feb 2023–Nov 2026, pp | n | Mean error | MAE | RMSE | Prior y/y MAE |
|---|---:|---:|---:|---:|---:|
| Headline | 46 | +0.015 | 0.127 | 0.158 | 0.285 |
| Ex food and energy | 46 | +0.014 | 0.116 | 0.175 | 0.161 |

## What traded after prior releases

[Events](cpi_events.csv) · [State splits](cpi_splits.csv) · [Seven nearest by asset, all months and December only](cpi_nearest.csv)

Use the [C03 KR_CPI release ledger](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/events.csv) for Jan 2012–Nov 2026, n=179, each at 08:00 Seoul. The survey field is retrospective for 167. C03 flags 12 pre-release quotes. Do not read all 179 as tradable consensus surprises.

| Median move, prior mark to first mark after release | USDKRW % (n) | KOSPI % (n) |
|---|---:|---:|
| All releases | −0.010 (179) | +0.015 (178) |
| Positive preceding five-mark return | −0.028 (85) | −0.091 (90) |
| Negative preceding five-mark return | +0.005 (94) | +0.296 (88) |
| December CPI only, positive week | −0.275 (3) | +1.406 (4) |
| December CPI only, negative week | −0.047 (11) | −0.019 (10) |

USDKRW uses Federal Reserve H.10 NY noon fixes throughout the historical responses. KOSPI uses [Naver Seoul closes](exports_sources.csv). D0 is the first available mark after the release, +1 and +5 count further observed sessions, all relative to the prior mark. KOSPI's 2 Oct 2017 first mark was eight days late, so exclude all horizons. Exclude +5 only on 2 Oct 2025 as the endpoint was 14 calendar days from D0. Each of 14 December KOSPI windows extends into January. The [KRX schedule archive](cpi_sources.csv) shows 30 Dec as the last 2026 trading day and 4 Jan as the next open.

Use [common.py](common.py) for C12 pre-state and distance. Local 2y yields begin 10 Mar 2021. The second ECOS archive corroborates 1,415 matching closes. No corresponding CFTC leveraged-funds series was available. For older events a missing 2y coordinate incurs the shared distance penalty. Only one of seven all-month USDKRW neighbours has both yield changes. At the provisional 18 Dec cutoff USDKRW had risen 1.36% over five sessions and 0.80% over 21. Its 17:00 NY December marks differ from the historical noon clock. KTB 2y fell 2.9bp over five observations and 9.3bp over 21. Recheck after the 30 Dec close.

Rebuild from research/d05 after the common inputs and C03/C12 snapshots with `PYTHONPATH=work/deps python code/cpi.py`. This loads public pins, cross-checks prices, computes the bridge and conditional tables, and redraws the chart.
