# Early New York FX marks and the D03 clock

**Treat the 2002–04 D03 winter close as approximate.** In every one of 18 pair-year comparisons during US standard time the daily quote is nearer the independently timed 16:00 NY price than 17:00. The main panel preserves D03's 17:00 label and prices. The separate minute-bar history through 31 March 2005 allows a clock sensitivity check without changing those records.

## What enters the main panel

Take the last available one-minute close from the hour **16:00 inclusive to 17:00 exclusive by minute start**, weekdays in America/New_York. A 16:59 bar ends at the cut. Keep the minute start, lag in whole minutes since that bar ended and a flag for lag above five minutes. Actual last-tick time inside the minute is unknown. A missing hour remains absent. Invert USDJPY and USDCAD after sampling to obtain USD per unit of home.

* [FXCM MT4 archive, 11 Sep 2019](https://github.com/LimiNode/fxcm_history_quotes/tree/b9664f7fa5ca3c2918efd5cb0fbc8edaf6e12f67) supplies GBPUSD, USDCAD, AUDUSD and NZDUSD. The [storage recipe](https://github.com/LimiNode/fxcm_history_quotes/blob/b9664f7fa5ca3c2918efd5cb0fbc8edaf6e12f67/bin/build_storage.bat) converts the source clock to GMT. Read the [published QHS4 layout, 15 Oct 2026](https://github.com/LimiNode/xquotes_history/blob/228deeab9a73f517dec74528ca2b7aec7e55dff1/README.md#L117-L148) directly. Unix day keys and 1,440 minute slots per day identify GMT starts. Four little-endian uint32 prices use a scale of 100,000. Require nonzero closes, valid OHLC ranges and unique minutes. Only dictionary bytes from the pinned C++ header enter the Python zstd reader. No third-party executable runs.
* [Pepperstone MT5 archive, 13 Sep 2026](https://github.com/drnuruzzaman/dianur_fx/blob/31380b2137709fdfbcd29c243e3dd562f8b471d6/README.md#L7980-L7985) supplies EURUSD and USDJPY. The archived timestamps represent broker wall time. Subtract seven hours to get NY wall time for the years supplying marks. This mapping varies by vintage, so each year and daylight regime is checked separately. Require positive tick volume.
* [Coverage and missing weekdays](early_coverage.csv) span **4 Jan 1999 through 6 May 2002**, except CAD through 7 May and NZD from 3 Jan 2000 through 23 Sep 2002. Earlier NZD data have only a daily observation. The **29 Oct 2004** JPY hole in D03 has a 16:59 MT5 bar, the sole additional day. The resulting 5,026 quotes include 547 with lag above five minutes, maximum 59. The longest gap between available dates within each early run is four calendar days, five for NZD. AUD has 16:59 bars throughout 6–15 Feb 2002 on weekdays. No early quote replaces an existing D03 price.

These are retrospective broker archives. Historical backfills, quote sides, stale prices and broker changes can move tiny returns across zero. The [alternative ASCII archive](https://github.com/fre-max/Forex_Data/tree/388664198069111ac2211d2ef4310710e79802e8/forex_data) has gaps including 7–15 Feb 2002 AUD and an isolated 31 May 2000 GBPUSD print at 16:54 NY inconsistent with both adjacent prices and MT4. It supplies no panel marks.

## Clock checks

[Yearly clock tests](early_clocks.csv) compare each pair with the [Federal Reserve H.10 noon New York rate](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip). On common dates take the last bar starting strictly before 11:00, 12:00 and 13:00 NY, at most 45 minutes before each cut. The median absolute difference in bp is the median of 10,000 × |bar close / reference − 1| in original quote orientation. Require at least 40 common dates and noon uniquely closest. All 48 pair-year-season checks for the input years pass. These are timestamp diagnostics. H.10 does not supply any 17:00 price.

[Daily overlap](early_overlap.csv) uses the same statistic against the [D03 daily bars](fx_sources.csv) at **16:00, 17:00 and 18:00 NY** on dates having all three hourly closes. For each cut use the last bar starting within its previous hour. Split EST and EDT. Ties at four decimals appear with a pipe. [Control checks](early_controls.csv) repeat the noon test for the comparison feeds. For Yahoo hourly closes the exact preceding hourly bar is required. A smaller median can reflect quote-side differences as well as clock time.

| Common-date test window | Finding |
|---|---|
| First D03 date by pair in 2002 through 31 Dec 2004 | 16:00 nearest for all 18 EST pair-years. During EDT, 17:00 nearest for 17 of 18, with NZD tied at 16:00 and 17:00 in 2002. |
| 1 Jan 2005 through 31 Dec 2006 | 17:00 nearest for all 24 pair-year-season comparisons. |
| 1 Jan through 31 Dec 2018 | Only the two MT5 summer clocks pass the noon check. Exclude the ten failed reference clocks from interpretation. This is the final complete year in the MT4 archive. |
| 2 Jan through 1 Dec 2026, Yahoo hourly vs D03 | 17:00 nearest in 9 of 12 comparisons. AUD in both seasons and NZD in EST are marginally nearer 18:00 by 0.21–0.39 bp. |
| 2 Dec through 10 Dec 2026, Yahoo hourly vs D03 | Only six or seven dates per pair have all three cuts. The all-hours test misses the last JPY day. See [the direct 17:00 comparison](fx_overlap.csv) for the wider overlap. |

## Replay

From `research/c12`, run `python code/early_fx.py` to build `work/early.csv`. Add `--overlap` after populating the `code/fx.py` cache to reproduce both overlap tables and the 9,464-row `work/early_reference.csv`. That diagnostic uses one minute-bar source per pair through 31 Mar 2005, with the same starting dates and lag convention as the main early run. It includes D03-covered dates. Add `--offline` to refuse all downloads.

[Source receipts](early_sources.csv) give URLs, retrieval times and SHA-256. All price archives for the main early panel are pinned and hash-checked. H.10 and Yahoo control responses can refresh. The code compares the resulting diagnostic files against the committed values and stops on differences. Input acquisition times can follow the study cutoff. The comparison series end by 16 Dec 2026 and use no decision results.

## Sources wanted

* Independent tick history for sparse early minutes and a documented fixing time for the 2002–04 single-price D03 bars.
* The [Stooq daily request](https://stooq.com/q/d/l/?s=gbpusd&d1=19990101&d2=20021231&i=d) returned HTTP 404. A range request for [the separate intrade.bar AUDUSD QHS5 history](https://github.com/LimiNode/intrade-bar-historical-data/blob/d363a2eb0fd7b137a91c8b700627ef35315b8683/storage/AUDUSD.qhs5) returned HTTP 501. Neither contributed a mark.
