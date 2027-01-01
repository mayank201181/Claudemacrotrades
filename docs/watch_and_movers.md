# Watch, Movers and Technicals charts

Start with the [dashboard map](../README.md) for navigation and access. Watch brings together
future events and unusual readings. Movers compares realised changes across markets.
A high rank tells you how unusual the observation is. Check its date and the direction separately.

## Next 2 days

[Watch](../site/attention.js) opens on **Upcoming** (called Next 2 days until 28 Dec 2026). The [calendar job](../nextdays/)
lists releases that have moved markets in the past, up to three markets each release tends to move
most over the following day, and what is unusual in them now. Two and five days are business days
through the final New York close. See [calendar conventions](next2days.md) and
[the historical comparisons](next2days_history.md).

## Attention on each tab

[The shared score](../research/c11/README.md) compares an observation with its own prior history.
Technicals, CFTC, Countries, Analogs, Vol and the live Trend view can show an Attention pane.
The choice persists per tab. An address ending in `?view=vol&sub=attention` selects that pane
when Vol opens after the normal access checks. The parameter does not grant access.
[The shared display](../site/attention-strip.js) reads optional `attention.json` files on the
corresponding data branches. Expired readings can stay visible with an age on the source tab.
Technicals combines daily and weekly readings with the four-hour file on `technicals-h4-data`.
Hybrid supplies a separate 1Y shortlist.

[Vol](../vol/attention.py) uses unrounded observations from its snapshot engine. Vega ranks
completed implied volatility. Gamma ranks one-week and one-month ATM straddle cost divided by
the matching trailing range. Missing sessions still use slots in the five- and 21-session changes.
Each lookback has its own top 50. The desk list uses the full-history version. Vol has no directional
spot mapping, so [forward returns](../attention/forward.py) and [catalyst prompts](../attention/catalysts.py)
exclude it. The [public replay](../research/c16/spot.py) uses named Cboe indices via Yahoo Finance.

## How the desk list is built

1. The 06:07 Singapore [marker](../.github/workflows/desk-jobs-trigger.yml) starts
   [Desk attention](../.github/workflows/attention.yml) on main. The [collector](../attention/morning.py)
   gathers optional public extremes and move comparisons in temporary storage while other jobs run.
   It waits for Hybrid, Technicals and Trend labels, and for Vol after a successful Hybrid.
   The deadline is the earlier of 27 minutes after the marker and 06:35 Singapore.
   A blank start time skips the wait for other jobs and ranks available editions.
2. [Ranking](../attention/desk.py) uses current observations only. For each instrument the strongest
   score wins. The row names the other tabs that flagged it. An analog's dispersion or a distance
   at or above its 50th percentile stays on the source tab. Countries has its own pane and no
   desk seats.
3. The top 20 reserve up to two eligible winners each for CFTC, Trend, Technicals, Analogs,
   Hybrid and Vol. A winner saved by this rule carries `floor=true` if it would have ranked below
   the first 20 by score. Remaining places follow score. Each source can take at most eight of
   the top 20 and 20 of the 50 retained.
4. The `attention-data` branch carries `desk_attention.json` and `desk_attention.txt`.
   The folded notes show build time and omitted or expired sources on their opening line.
   With no current input, the previous edition keeps its original date.
   [Desk pack B](../scripts/deskpack/deskpack.py) withholds rows more than 20 hours old, dated
   after the cutoff or failing validation. [Bundle section 2g](../scripts/bundle/bundle.py)
   includes that desk-pack text. After an approved change to the pair, sync both private project
   copies together. See the [offline replay and coverage rules](../research/c11/desk.md).

## Which end of the range

An extreme count or strong ADX can be near p100 at either end of the market's range.
[Technicals](../technicals/attention.py) counts low and high extremes separately (`n_low`, `n_high`).
ADX and Range / ATR have no directional end. The label, reason and colour convey the side.

[place.py](../attention/place.py) adds `places` after ranking. The bar shows the last close from zero
to 100 between the lowest and highest close over 52 weeks. The bottom fifth reads ▼ LOW and the
top fifth ▲ HIGH. A late observation shows its date. The lookup starts with Technicals, then the
row's own data, then eligible funds and indices via Yahoo daily closes. It avoids daily Yahoo FX. A missing series has
no bar. The two targets are the finished desk and potential-trades JSON files when present.
The bars leave the scores, ranks and digest text unchanged.

## Rare stays near an extreme

[Study C23's rule](../attention/stays.py) appeared on 26 Dec 2026. A stay starts at the first
close in the outer tenth of the last 252 closes. It ends after three consecutive closes more
than half an average daily range beyond that zone. The `plain` sentence appears only when
at least four in five earlier stays on that side ended sooner. It usually leads the card.
Rows about positioning, volatility or past paths can keep their own sentence first.

[Opening the card](../site/attention-stays.js) reads `stay` for past stays split at today's day
count, positioning, season, analogs, momentum, related markets, regime and the earlier dates.
[The frozen history](../attention/stays_history.json.gz) ends on 24 Dec 2026 and holds changes
without price levels. [The update reader](../attention/stays_feed.py) fills in subsequent closes.
Its currency window is two years of hourly data. The original maintenance plan calls for a fresh
export before the end of 2027. USDIDR and USDMYR used a midday fixing in the study. They are
left out, as are real yields, non-US yields and NZDSEK, which lacks a daily feed here.

## Movers

Movers became a main tab on 25 Dec 2026. Earlier comments call it Moves under Attention.
[History](../.github/workflows/history.yml) builds a Seasonality artifact that includes
[the Movers calculation](../seasonality/moves.py). The [publisher](../.github/workflows/seasonality.yml)
puts `moves.json` on `seasonality-data`. The original estimate of about 350 markets varies by
available inputs. The public file carries changes, dates and counts without outright market levels.

For 1, 2, 3, 4, 5, 10 and 20 sessions, the scale uses the same market and horizon. Divide the move by
√(π/2) times the mean absolute change over that horizon, measured through the starting close.
The baseline uses 21, 63 or 126 sessions depending on horizon. The module's docstring and
[Movers history](movers_history.md) give exact windows and treatment of gaps.
[The browser view](../site/moves.js) also links to historical distributions. See the
[scanner record](movers_scanner.md) before interpreting a comparison.

- [Official files](../seasonality/moves_feeds.py) supplement History with central-bank, ADB, LME,
  SGX, Eurex and ASX inputs. For Germany, France, Italy and Spain the desk uses Eurex bond
  futures at the 17:15 Frankfurt settlement and the cheapest deliverable bond.
  The Bundesbank reference is a midday fixing. A labelled German midday reading can stand in
  pending settlement. Australian 3Y and 10Y and Australian and New Zealand bills use ASX futures.
- Eurex serves one product and day per call, 30 seconds apart, capped at 24 calls per run.
  The earlier eight-minute estimate depends on the backlog. Bank of Korea serves ten rows,
  ASX a daily report and the Swiss National Bank five recent days plus completed months.
  `moves_kept.json` beside the edition stores changes so jobs need only ask for gaps.
- [Swaps](../seasonality/moves_swaps.py) read DTCC prints directly. Both Movers and History now
  use the [late-session convention](../technicals/sdr_prints.py). The older whole-day,
  notional-weighted median could be skewed by 30 bp or more by large bilateral prints.
  Movers reads more maturities and uses intraday files for the unfinished UTC reporting day.
- To add coverage, use a History id in the appropriate list in the calculation module
  (`SWAP_CURVE` for a swap), or a reader in `OFFICIAL` or a future in `EUREX` in the official
  feed module. The [browser check](../tests/moves_browser.cjs) covers 320, 390 and 1280 px.

## Technicals asset charts

The [vendored TradingView Lightweight Charts 5.3.0](../site/vendor/lightweight-charts-5.3.0/)
bundle is Apache-2.0 and 62,346 bytes with gzip level 9. It supports candlesticks, touch zoom
and drag. The original selection test reported both gestures with Apache ECharts at 368,202 bytes,
additional candle and gesture work for uPlot and panning without pinch scaling in Plotly Finance.
Those comparisons are historical measurements.

The [Technicals job](../.github/workflows/technicals.yml) publishes build-matched history to private
Vercel Blob storage. The [candle endpoint](../site/api/technicals/candles.mjs) applies the
[access checks](../site/lib/chart-read.mjs) before returning a window. Eligible readers include
desk members with a valid Supabase session, approved whole-dashboard devices and approved
Technicals scan devices. A display name alone is insufficient.

Open a chart beside an asset in a study ranking or **Newly flagged**. With a study selected,
the chart inherits the study and daily or weekly frame. Without one, it opens with price only,
as it does on Confluence and the asset cards.
The [Studies picker](../site/technical-charts.js) adds overlays, event markers or a lower oscillator
pane sharing the time axis. The crosshair shows the A51 reading when available. Older releases
can have candles without saved readings.
