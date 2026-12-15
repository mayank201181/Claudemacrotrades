# Historical CFTC positioning

All 1,300 overlapping leveraged-fund net positions and open-interest observations match the [desk history](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/d5822896965eaa81a8d2dbdbeacfc741ed1df1d5/hist.json). The latest ranks and publication clock agree with the [public table](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/d5822896965eaa81a8d2dbdbeacfc741ed1df1d5/cftc.json). An independent rolling rank reproduced all 4,107 usable percentiles. Cutoff 2026-12-14T23:53:42+00:00.

| Market | TFF code | First report | First usable UTC day | First full window, UTC day | Available readings | Net on 2026-12-08 | Percentile |
|---|---|---|---|---|---:|---:|---:|
| SPX | 13874+ | 2010-06-15 | 2011-06-24 | 2013-06-07 | 804 | -212,747 | 96.1 |
| NDX | 20974+ | 2010-06-15 | 2011-06-24 | 2013-06-07 | 804 | -2,147 | 94.8 |
| DXY | 098662 | 2006-06-13 | 2010-12-03 | 2010-12-03 | 833 | -3,780 | 45.2 |
| EUR | 099741 | 2006-06-13 | 2010-12-03 | 2010-12-03 | 833 | -81,580 | 0.0 |
| JPY | 097741 | 2006-06-13 | 2010-12-03 | 2010-12-03 | 833 | -644 | 84.5 |

## What is compared

[CFTC futures only](https://publicreporting.cftc.gov/resource/gpe5-46if.csv?%24select=report_date_as_yyyy_mm_dd%2Ccftc_contract_market_code%2Clev_money_positions_long%2Clev_money_positions_short%2Copen_interest_all&%24where=cftc_contract_market_code+in%28%27097741%27%2C%27098662%27%2C%27099741%27%2C%2713874%2B%27%2C%2720974%2B%27%29&%24order=report_date_as_yyyy_mm_dd%2Ccftc_contract_market_code&%24limit=50000) supplies leveraged-fund long minus short contracts. The two US indexes use the CFTC consolidated series in E-mini equivalents. The agency combines fungible contracts and includes micros after its methodology update. Adding individual market lines would count positions twice. Positive DXY means long the dollar index. Positive EUR or JPY means long that currency against USD. Futures hedges and basis positions can obscure directional intent.

The current observation ranks against at most the last 156 weekly reports, itself included. Each window requires more than 52 observations spanning more than one calendar year. The percentile is 100 × (average rank − 1) / (count − 1), rounded to one decimal. Early partial windows carry their counts and a false `full_3y` flag.

## When positions were knowable

- Join backward on `known_utc`. The routine clock follows the [desk calculation](https://github.com/mayank201181/Claudemacrotrades/blob/54d4739b5406689566a13c9ce4058c8af0eb1d0b/cftc_live/build.py) at 20:30 UTC on Friday, at least three federal business days after the position date. This is conservative during daylight time. The [agency schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm) uses 15:30 Eastern. A federal holiday can shift the routine estimate.
- The [special announcements](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm) date the historical TFF publication to 2010-12-03. Backfilled FX observations contribute only to comparison windows available from that release. The same archive supplies the revised backlog table, individual delayed releases, mourning closures and selected report corrections.
- During the [shutdown beginning in 2013](https://www.cftc.gov/PressRoom/PressReleases/6745-13), the first catch-up report enters at the announced restart. The intervening reports enter together on the expected normal release day. During the [shutdown beginning in 2018](https://www.cftc.gov/PressRoom/PressReleases/7864-19), the model uses the announced Tuesday/Friday plan. Only the latest report per asset at any one timestamp is retained.
- These are reconstructed publication times. The official archive is revised and does not supply every original vintage. The data are suitable for dated context, with uncertainty near delays and revisions. Check report age around long closures.
- This historical panel ends before the [change to twice-weekly reporting](https://www.cftc.gov/PressRoom/PressReleases/9336-26) announced for 2026-12-16. A rolling 156-report window would no longer span three years. The reader stops at that change.

## Receipts

The [Python reader](../code/history_cftc.py) saves its cutoff-specific archive outside the checkout. The later download time differs from the report and modeled publication dates.

| Source | Retrieved UTC | SHA-256 |
|---|---|---|
| [TFF](https://publicreporting.cftc.gov/resource/gpe5-46if.csv?%24select=report_date_as_yyyy_mm_dd%2Ccftc_contract_market_code%2Clev_money_positions_long%2Clev_money_positions_short%2Copen_interest_all&%24where=cftc_contract_market_code+in%28%27097741%27%2C%27098662%27%2C%27099741%27%2C%2713874%2B%27%2C%2720974%2B%27%29&%24order=report_date_as_yyyy_mm_dd%2Ccftc_contract_market_code&%24limit=50000) | 2026-12-15T01:01:28.369905+00:00 | `b1ee69457e6159921df5d210825098be9311f16f76eab8cb1d75b42593d6b920` |
| [announcements](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm) | 2026-12-15T01:01:28.807820+00:00 | `2657feb70283df17c22e166c2be3161b71a063326b89bb2d3e6407212a9c57ca` |
| [change](https://www.cftc.gov/PressRoom/PressReleases/9336-26) | 2026-12-15T01:02:34.328047+00:00 | `aeed8b73d42f601a14de4106c72799954ebbf70a458a4ea0c837e5c1796e735f` |
| [desk_hist](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/d5822896965eaa81a8d2dbdbeacfc741ed1df1d5/hist.json) | 2026-12-15T00:30:38.592398+00:00 | `24069a7c121fc24c00f3007c05905e4511bea521ee773d69e8f1079fa66104cf` |
| [desk_table](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/d5822896965eaa81a8d2dbdbeacfc741ed1df1d5/cftc.json) | 2026-12-15T00:28:07.358246+00:00 | `f0372c7f33edbe02030231061943003407f38d8b05af8d7868ab9172d2897bfc` |
| [schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm) | 2026-12-15T01:01:28.620120+00:00 | `f661d263d5eea4a94ffd681da2df23135c6c391d7b80940e439106c12b893308` |
| [shutdown1](https://www.cftc.gov/PressRoom/PressReleases/6745-13) | 2026-12-15T01:02:10.373012+00:00 | `aa64aa0c5d3529f7d7d13830cac92b037154eeefd46d558500e6db9617144a5d` |
| [shutdown2](https://www.cftc.gov/PressRoom/PressReleases/7864-19) | 2026-12-15T01:02:10.509226+00:00 | `c13abf9256308c9f9f4bca71c5a54f71ef1cd9af2c602cb28158fc5515acc4e1` |
