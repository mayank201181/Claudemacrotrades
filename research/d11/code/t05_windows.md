# Weekly initial claims · release and holiday clocks

[Scan](../stands_out.md) · [Surprises](t05_surprises.csv) · [Prices and dates](t05_windows.csv) · [Intraday bars](t05_bars.csv) · [Sources](t05_sources.csv) · [State splits](t05_states.md)

## Actual less survey, in thousands

1,037 calendar entries from 4 Jan 2007 to 23 Dec 2026. The first 12 surveyed weeks set the initial scale. The 18 Nov 2025 entry has no survey and is unclassified. The 1,024 eligible releases run from 29 Mar 2007 to 23 Dec 2026. Divide the surprise by the sample SD of earlier surveyed surprises over the trailing three calendar years, minimum 12 observations. This leaves the pandemic extremes in the scale until they roll off. Strong means z ≤ −1, ordinary means −1 < z < +1 and all includes the 95 large positive surprises. Keep first prints. Revisions to the previous week never enter the surprise.

- **History.** The exact USD “Unemployment Claims” series in amedrycki/ForexFactoryScraper ends on 3 Dec 2026. The 10 and 17 Dec actuals and consensus come from the post-release Forex Factory records ff_147027 and ff_147028 in QuarkFX’s 14 and 21 Dec snapshots. Historical calendar rows lack independent pre-release timestamps.
- **Latest.** The 21 Dec QuarkFX file still listed Thursday. The newer Forex Factory week, TradingView before the release (GitHub commit 0f7965aa at 07:15 UTC), TradingView afterwards and Myfxbook mfb_319400 identify **Wed 23 Dec, 08:30 ET**, 181k actual versus 190k consensus. The 24 Dec placeholder has no print. The 17 Dec release was 181k versus 195k, −1.44 SD.
- **Clocks.** Calendar times are New York local dates at 08:30, except the 29 Jun 2023 archive at 08:32. For H the 5m or 15m marks bracket the release at 08:30 and 09:30. Coarser bars run 08:20 → 09:20 for ^TNX or 08:00 → 09:00 for DXY, so include 10 or 30 pre-release minutes. SPX cash opens at 09:30. No 2y intraday series was verified.
- **D0** runs from H’s start to the 15:00 ^TNX or 17:00 DXY close where those clips exist. Otherwise use the prior close to the release-day close. **Next** uses that day’s daily mark to the next daily mark on the same series, within two calendar days of the release. This avoids mixing ^TNX and CMT levels. [Daily data](market_coverage.csv) use Treasury constant maturities usually near 15:30, SPX at 16:00 or early close and the DXY vendor daily mark. A closed market adds no zero.
- **Coverage.** The [D10 event clips](https://github.com/mayank201181/Claudemacrotrades/blob/b02281d02cef6b4d55212afa5a958dc34f024bd7/research/d10/code/t02_bars.csv) begin on 27 Feb 2025 for these releases and select mornings with other data. Kubula-xu’s published market archive adds every claims date from 16 Jul 2026 for ^TNX and 30 Jul for DXY. The two series’ archived timestamps are UTC bar starts. D10 five-minute clips take precedence over coarser bars. The same-clock overlaps were checked. All daily series have 22–24 Dec observations. The intraday history is short and other news can dominate.

## Market reaction · 29 Mar 2007–23 Dec 2026

Each cell shows **median signed change · median absolute change · rises / n**. Flat outcomes count in n. Each all-prints column is the same-window base within its panel. H, D0 and Next follow the clocks above. The last eligible next-day mark is 24 Dec 2026.

| Market · window | Strong ≤−1σ | Ordinary | All prints |
| --- | ---: | ---: | ---: |
| 2y bp · D0 | 0.0 · 2.0 · 51/105 | 0.0 · 2.0 · 333/824 | 0.0 · 2.0 · 413/1,024 |
| 2y bp · Next | 0.0 · 2.0 · 45/101 | 0.0 · 2.0 · 319/800 | 0.0 · 2.0 · 399/993 |
| 10y bp · H | +0.4 · 1.3 · 3/6 | −0.8 · 2.0 · 7/24 | −0.4 · 1.8 · 11/31 |
| 10y bp · D0 | +1.0 · 3.0 · 56/105 | 0.0 · 3.0 · 367/824 | 0.0 · 3.0 · 459/1,024 |
| 10y bp · Next | 0.0 · 4.0 · 48/101 | 0.0 · 4.0 · 364/800 | 0.0 · 4.0 · 444/993 |
| DXY % · H | +0.09 · 0.15 · 4/5 | 0.00 · 0.10 · 11/23 | +0.04 · 0.11 · 16/29 |
| DXY % · D0 | +0.01 · 0.26 · 53/105 | 0.00 · 0.29 · 412/824 | +0.01 · 0.29 · 515/1,024 |
| DXY % · Next | +0.07 · 0.27 · 57/101 | −0.01 · 0.28 · 381/796 | 0.00 · 0.28 · 480/989 |
| SPX % · D0 | +0.07 · 0.49 · 61/105 | +0.11 · 0.55 · 450/824 | +0.11 · 0.54 · 563/1,024 |
| SPX % · Next | +0.18 · 0.50 · 61/101 | +0.09 · 0.53 · 443/796 | +0.10 · 0.53 · 553/989 |

### Intraday observations by exact New York clock

| Market · start → end ET | Strong ≤−1σ | Ordinary | All prints |
| --- | ---: | ---: | ---: |
| 10y bp · 08:20 → 09:20 | +0.8 · 0.8 · 3/5 | −1.0 · 2.1 · 7/23 | −0.4 · 1.8 · 11/29 |
| 10y bp · 08:20 → 15:00 | +1.8 · 1.8 · 4/5 | −2.0 · 3.3 · 6/23 | −0.6 · 2.7 · 10/29 |
| 10y bp · 08:30 → 09:30 | −2.2 · 2.2 · 0/1 | −0.4 · 0.4 · 0/1 | −1.3 · 1.3 · 0/2 |
| 10y bp · 08:30 → 15:00 | −0.2 · 0.2 · 0/1 | +0.4 · 0.4 · 1/1 | +0.1 · 0.3 · 1/2 |
| DXY % · 08:00 → 09:00 | +0.08 · 0.24 · 1/2 | −0.04 · 0.10 · 4/13 | −0.03 · 0.11 · 6/16 |
| DXY % · 08:00 → 17:00 | +0.30 · 0.30 · 1/2 | −0.09 · 0.11 · 4/13 | −0.05 · 0.12 · 6/16 |
| DXY % · 08:30 → 09:30 | +0.09 · 0.09 · 3/3 | +0.09 · 0.09 · 7/10 | +0.09 · 0.09 · 10/13 |
| DXY % · 08:30 → 17:00 | −0.08 · 0.08 · 1/3 | +0.12 · 0.25 · 5/10 | −0.01 · 0.24 · 6/13 |

## Holiday releases

Use the last release before Christmas from 18–24 Dec, the single print after Christmas and before New Year from 26–31 Dec, and the first after New Year from 2–8 Jan. The middle two labels select the same release in each completed December. Count it once. These are release weeks. For example the 23 Dec 2026 report covered the week ending 19 Dec, according to Myfxbook. Seasonal story unknown.

**Next week above consensus** means positive actual less that week’s own survey 6–8 calendar days after the release. A tie is not positive. A strong print reverses on this definition when the next print is above consensus. There is no observed follow-up for 23 Dec 2026, or adjacent week after 25 Sep 2025. This is a discrete survey comparison with no price path between releases.

| Release · next week above survey | Strong ≤−1σ | Ordinary | All prints |
| --- | ---: | ---: | ---: |
| All weeks | 44/104 | 354/823 | 449/1,022 |
| Before Christmas | — (n=0) | 5/15 | 6/19 |
| After Christmas / before New Year | 1/5 | 7/14 | 8/19 |
| After New Year | 1/2 | 9/17 | 10/19 |

| Released | Holiday | Actual / survey k | z | 10y D0 bp | Next release | Next surprise k |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2008-12-31 | After Christmas / before New Year | 492 / 575 | −4.42 | +14.0 | 2009-01-08 | −78 |
| 2009-01-08 | After New Year | 467 / 545 | −3.81 | −5.0 | 2009-01-15 | +12 |
| 2009-12-31 | After Christmas / before New Year | 432 / 460 | −1.30 | +5.0 | 2010-01-07 | −15 |
| 2010-12-30 | After Christmas / before New Year | 388 / 416 | −1.25 | +3.0 | 2011-01-06 | +9 |
| 2016-12-29 | After Christmas / before New Year | 265 / 277 | −1.01 | −2.0 | 2017-01-05 | −27 |
| 2017-01-05 | After New Year | 235 / 262 | −2.26 | −9.0 | 2017-01-12 | −19 |
| 2025-12-31 | After Christmas / before New Year | 199 / 219 | −1.79 | +4.0 | 2026-01-08 | −5 |

### Before Christmas

| Market · window | Strong ≤−1σ | Ordinary | All prints |
| --- | ---: | ---: | ---: |
| 2y bp · D0 | — (n=0) | 0.0 · 1.5 · 7/16 | +0.5 · 1.5 · 10/20 |
| 2y bp · Next | — (n=0) | −0.5 · 1.5 · 3/12 | 0.0 · 1.5 · 5/16 |
| 10y bp · H | — (n=0) | −0.4 · 0.4 · 0/1 | −0.4 · 0.4 · 0/1 |
| 10y bp · D0 | — (n=0) | +0.7 · 2.0 · 9/16 | +0.7 · 2.0 · 11/20 |
| 10y bp · Next | — (n=0) | 0.0 · 2.0 · 5/12 | 0.0 · 2.0 · 5/16 |
| DXY % · H | — (n=0) | +0.41 · 0.41 · 1/1 | +0.41 · 0.41 · 1/1 |
| DXY % · D0 | — (n=0) | −0.07 · 0.26 · 7/16 | −0.05 · 0.19 · 9/20 |
| DXY % · Next | — (n=0) | −0.02 · 0.13 · 6/12 | −0.07 · 0.11 · 7/16 |
| SPX % · D0 | — (n=0) | +0.38 · 0.51 · 10/16 | +0.26 · 0.47 · 12/20 |
| SPX % · Next | — (n=0) | +0.42 · 0.65 · 9/12 | +0.42 · 0.52 · 12/16 |

### After Christmas / before New Year

| Market · window | Strong ≤−1σ | Ordinary | All prints |
| --- | ---: | ---: | ---: |
| 2y bp · D0 | +2.0 · 2.0 · 4/5 | +0.5 · 2.0 · 7/14 | +1.0 · 2.0 · 11/19 |
| 2y bp · Next | −1.0 · 3.5 · 1/4 | −2.0 · 2.5 · 3/12 | −2.0 · 2.5 · 4/16 |
| 10y bp · H | — (n=0) | — (n=0) | — (n=0) |
| 10y bp · D0 | +4.0 · 4.0 · 4/5 | −2.5 · 3.0 · 3/14 | −1.0 · 3.0 · 7/19 |
| 10y bp · Next | −1.5 · 6.0 · 2/4 | −1.5 · 3.5 · 4/12 | −1.5 · 4.0 · 6/16 |
| DXY % · H | — (n=0) | — (n=0) | — (n=0) |
| DXY % · D0 | −0.06 · 0.35 · 2/5 | −0.04 · 0.27 · 5/14 | −0.06 · 0.31 · 7/19 |
| DXY % · Next | −0.07 · 0.45 · 2/4 | −0.21 · 0.31 · 3/12 | −0.20 · 0.31 · 5/16 |
| SPX % · D0 | −0.15 · 0.74 · 1/5 | +0.11 · 0.58 · 8/14 | −0.03 · 0.64 · 9/19 |
| SPX % · Next | +0.09 · 0.33 · 2/4 | −0.26 · 0.26 · 2/12 | −0.19 · 0.26 · 4/16 |

### After New Year

| Market · window | Strong ≤−1σ | Ordinary | All prints |
| --- | ---: | ---: | ---: |
| 2y bp · D0 | −3.0 · 4.0 · 1/2 | 0.0 · 2.0 · 8/17 | 0.0 · 2.0 · 9/19 |
| 2y bp · Next | −1.5 · 6.5 · 1/2 | −1.0 · 3.0 · 5/17 | −1.0 · 3.0 · 6/19 |
| 10y bp · H | — (n=0) | — (n=0) | — (n=0) |
| 10y bp · D0 | −7.0 · 7.0 · 0/2 | +2.0 · 4.0 · 9/17 | 0.0 · 4.0 · 9/19 |
| 10y bp · Next | +0.5 · 4.5 · 1/2 | −1.0 · 3.0 · 8/17 | −1.0 · 4.0 · 9/19 |
| DXY % · H | — (n=0) | — (n=0) | — (n=0) |
| DXY % · D0 | −1.02 · 1.02 · 0/2 | +0.48 · 0.53 · 12/17 | +0.34 · 0.54 · 12/19 |
| DXY % · Next | +1.03 · 1.03 · 2/2 | −0.01 · 0.27 · 8/17 | +0.09 · 0.30 · 10/19 |
| SPX % · D0 | +0.13 · 0.21 · 1/2 | −0.10 · 0.40 · 7/17 | −0.08 · 0.34 · 8/19 |
| SPX % · Next | −0.89 · 1.24 · 1/2 | +0.18 · 0.65 · 9/17 | +0.18 · 0.65 · 10/19 |

## Market paths crossing 31 December

Entries below are individual changes, in the market’s stated units. The final observed close on or before 31 Dec splits the path. When the release is in December, the second leg ends at the next close. When the first January print starts from the previous year’s last close, the first leg is empty, the second ends on release day and the final column of changes is the incremental next day. The two-day cap still applies.

| Market | Released | Start | 31 Dec mark | To mark | From mark | Jan D0 → Next | End |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2y bp | 2008-12-31 | 2008-12-30 | 2008-12-31 | +1.0 | +12.0 | — | 2009-01-02 |
| 2y bp | 2014-01-02 | 2013-12-31 | 2013-12-31 | — | +1.0 | +2.0 | 2014-01-03 |
| 2y bp | 2014-12-31 | 2014-12-30 | 2014-12-31 | −2.0 | −1.0 | — | 2015-01-02 |
| 2y bp | 2020-01-02 | 2019-12-31 | 2019-12-31 | — | 0.0 | −5.0 | 2020-01-03 |
| 2y bp | 2025-01-02 | 2024-12-31 | 2024-12-31 | — | 0.0 | +3.0 | 2025-01-03 |
| 2y bp | 2025-12-31 | 2025-12-30 | 2025-12-31 | +2.0 | 0.0 | — | 2026-01-02 |
| 10y bp | 2008-12-31 | 2008-12-30 | 2008-12-31 | +14.0 | +21.0 | — | 2009-01-02 |
| 10y bp | 2014-01-02 | 2013-12-31 | 2013-12-31 | — | −4.0 | +1.0 | 2014-01-03 |
| 10y bp | 2014-12-31 | 2014-12-30 | 2014-12-31 | −3.0 | −5.0 | — | 2015-01-02 |
| 10y bp | 2020-01-02 | 2019-12-31 | 2019-12-31 | — | −4.0 | −8.0 | 2020-01-03 |
| 10y bp | 2025-01-02 | 2024-12-31 | 2024-12-31 | — | −1.0 | +3.0 | 2025-01-03 |
| 10y bp | 2025-12-31 | 2025-12-30 | 2025-12-31 | +4.0 | +1.0 | — | 2026-01-02 |
| DXY % | 2008-12-31 | 2008-12-30 | 2008-12-31 | +0.51 | +0.65 | — | 2009-01-02 |
| DXY % | 2014-01-02 | 2013-12-31 | 2013-12-31 | — | +0.74 | +0.20 | 2014-01-03 |
| DXY % | 2014-12-31 | 2014-12-30 | 2014-12-31 | +0.31 | +0.90 | — | 2015-01-02 |
| DXY % | 2020-01-02 | 2019-12-31 | 2019-12-31 | — | +0.48 | −0.01 | 2020-01-03 |
| DXY % | 2025-01-02 | 2024-12-31 | 2024-12-31 | — | +0.83 | −0.40 | 2025-01-03 |
| DXY % | 2025-12-31 | 2025-12-30 | 2025-12-31 | +0.04 | +0.14 | — | 2026-01-02 |
| SPX % | 2008-12-31 | 2008-12-30 | 2008-12-31 | +1.42 | +3.16 | — | 2009-01-02 |
| SPX % | 2014-01-02 | 2013-12-31 | 2013-12-31 | — | −0.89 | −0.03 | 2014-01-03 |
| SPX % | 2014-12-31 | 2014-12-30 | 2014-12-31 | −1.03 | −0.03 | — | 2015-01-02 |
| SPX % | 2020-01-02 | 2019-12-31 | 2019-12-31 | — | +0.84 | −0.71 | 2020-01-03 |
| SPX % | 2025-01-02 | 2024-12-31 | 2024-12-31 | — | −0.22 | +1.26 | 2025-01-03 |
| SPX % | 2025-12-31 | 2025-12-30 | 2025-12-31 | −0.74 | +0.19 | — | 2026-01-02 |

**Sources wanted** · A longer direct intraday history for Treasury yields and DXY. Yahoo ^TNX hourly returned HTTP 429.
