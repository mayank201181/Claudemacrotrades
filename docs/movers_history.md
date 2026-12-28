# Movers · How rare was the move, and what followed?

In Last market update, select 1Y, 2Y, 5Y, 10Y, 20Y or Max above Movers. The visit starts at 10Y.
Open a cell for both tables. Bands from ±3σ or ±3 size steps open dates, newest first, 60 at a time.
Each date pairs move and σ. Signed-in readers can open History charts. The current move opens its own chart from the “Today” label in any band, and leads the opened list (not counted, no next moves yet). Share links never request private bars.

## Comparing the same day

**Last market update** opens on each visit. It uses each market’s latest close. The scanner,
search and health checks always use this edition. **Selected date** opens on the newest listed date.
Pick another day to compare only markets that actually closed that day. Expand the number left out to
see their names by group. Coverage counts every row of this edition’s table, including FX crosses.
The All button still excludes crosses. The moved count in this view uses the selected group, direction
and horizon and counts only rows with a measurable σ, including rows below the top 30.

- A refresh keeps the date and filters. If the date has left the list, the page announces the switch
  to the newest date. Staleness refers to the edition, independently of the day selected.
- A local holiday can put the preceding close further back than the previous weekday.
  “1d from Tue 22 Dec” gives the actual start. A missing scheduled close still leaves a gap.
- Corrections to earlier closes are included. This is a calculation through a given date using
  the edition’s market list and corrected observations. It does not reconstruct the original release.
- The selected sheet shows that date’s move, σ and percentile. Its horizon and lookback controls
  work without downloading the latest sheet. Bands, follow-through tables and charts are omitted
  because they could include observations made after that date.

The [latest](movers/latest-390.png) and [selected](movers/selected-390.png) phone examples use
synthetic observations. Reproduce them with `node tests/moves_browser.cjs - ../screens`.

### FX quote times

The cut stays at 17:00 New York. “Price from 14:00 New York” means the last active hourly bar
ended at 14:00. It gives no execution time. “1d starts from” flags an old starting quote when
that leg’s end is unflagged. Crosses and the dollar index name each affected leg, using the
actual shared dates in the calculation. A direct cross used without those legs has no leg labels.

History checks the original primary hours before any gaps are filled. Count the first observation
of the FX session, a change from the preceding observed close, or a range within an hour.
Identical flat bars, even after a gap, keep the earlier time. Flag a gap of two hours or more,
including a prior evening in that session. The raw bar must agree with the retained close.
Older dates without this evidence stay unlabelled.

History passes the hour ends and a separate flag for a carried final hour to Seasonality in the
same runner’s temporary directory. The run, build timestamp and series digest must match.
Only affected rows gain `oldQuote` or `oldStart`, each mapping a dollar pair to a New York
hour such as `14:00`. Files without these fields remain valid. No extra feed calls are made.

### Date files

`seasonality/moves_dates.py` runs after the latest table, ranks, sheets and scanner. History uploads
the entire Seasonality directory and the publisher replaces the data branch from that artifact.
Every build regenerates up to 60 dates, newest first. Keep weekdays with any closes, even a thin
holiday. Saturday or Sunday needs at least 10% of the edition and at least two markets. This keeps
the 13 weekday closes for 25 Dec 2026 selectable and excludes the single Sunday print on 27 Dec.

The page fetches `moves_dates.json` only on request, then `moves_dates/YYYY-MM-DD.json` for the
chosen day. Both v1 files must match `asof` and `built_at` in `moves.json`. A day contains market IDs,
five moves, five sigmas, five sets of six ranks, history starts and applicable row notes. The ID maps
to the edition’s name, group and unit. A change from percentage to points can require a different
unit at an earlier cut. No prices, volumes or private source fields are serialized. A missing,
damaged or mismatched file leaves Last market update usable. Limits are 180 KB per date,
9 MB for the supplement and 90 seconds for calculations. The index is written last.

Use the captured winning series for the measured move and its base. Replay the earlier source overlap
and any front-month join through the chosen close. Rank against eligible ends strictly before it,
using calendar anniversaries and the same unrounded tie rule as the latest sheet. Only disputes
on the selected endpoints appear on that row. Disputed endpoints are excluded from the historical
sample and base, and an affected move has no percentile. The edition’s final reading and ranks
are copied exactly whenever that market’s last close is selected.

Commodity futures repeat the five-session volume comparison on the listed deliveries available
to this build. One named delivery supplies every move and base on the row. Prefer contracts with
at least 22 observations and flag a shorter history if none qualify. Expired deliveries may have
disappeared from the feed, so the winner can differ from a past edition. The roll-adjusted front
is used only for historical comparisons. A long archive for one delivery cannot extend another.
Eurex and Australian bond futures use stored settlement changes. The latest delivery name is
not projected backwards.

`_privacy_blocks` reserves the most recent 90 close dates across the history and available deliveries
before encoding events. All five horizons, including forward moves on the sheet, respect the same
cuts. A window crossing a cut loses its move, σ and ranks. Its close still counts. Short tapes can
therefore have gaps even in a full set of dates. The latest public windows stay intact. Reserve
space for a late close on eligible rows. On 24 Dec 2026 the published histories for Hong Kong 2Y,
Indonesia 2Y/5Y/10Y/30Y, and Philippines and Thailand 2Y/5Y/10Y started on 10 Dec and ended
on 23 Dec, at most ten weekdays each. Actual coverage depends on the private inputs.

`moves_late.py` reissues the index and date files after Eurex or Japan posts. Replace the affected
day, including a settlement that displaces a fixing under a different ID. Keep only matching ranks.
Earlier rows for a changed market keep their original source and say “Before late settlement”.
A late date can add a file, so the settlement script stages new dated files too. A failed update
invalidates the optional index.

## Reading the table

- Each end date contributes at most one move over 1, 2, 5, 10 or 20 sessions.
  Lookbacks include the calendar anniversary of this market’s close (28 Feb for a missing leap day).
  The close itself is excluded. Max uses everything held. * marks a shorter history and shows its start.
- Percentile ranks the absolute move in %, bp or points. Smaller moves count one, ties half.
  A valid move counts even without σ. Fewer than 120 earlier moves gives a dash.
  Whole percentiles round down so the 90th and 99th badges only appear at their thresholds.
- For each h, BASE is the mean absolute h-session close-to-close move over overlapping windows ending
  in the N sessions up to and including the starting close. Nothing inside the measured move enters.
  Use one month (21 sessions, at least 15 valid) for 1d and 2d, three months (63, 45) for 5d and 10d,
  and six months (126, 90) for 20d. The line between tables compares this move’s BASE with historical bases.
  Fewer independent windows make 10d and 20d rougher. More than half the valid one-session changes
  must exceed 0.000000001 in magnitude. An absent or zero base means “No usual day”.
- σ = move / (1.2533 × BASE), using √(π/2) in full. Regular moves allow one missing close at 5d and longer. Irregular
  prints count sessions and allow up to two extra at 5d and longer. Only a longer window is scaled
  by √(h / actual sessions), both in BASE and the numerator. Raw moves and percentiles stay unscaled.
  A missing end consumes a slot. Base moves that start or end on an excluded close do not count; one inside
  the window does not matter. Base windows crossing a switch without a usable quote do not count.
- Unrounded bands are ≤−5, (−5,−4], (−4,−3], (−3,−2], (−2,−1], (−1,0), [0,1), [1,2),
  [2,3), [3,4), [4,5), ≥5. Shares use all eligible days, including those without σ.
- Size uses the same edges in multiples of a step, with zero in the first positive band. Divide the 99th
  percentile of absolute moves in the ten calendar years through last December by five. Pick the nearest
  1, 2, 2.5 or 5 times a power of ten, respecting the quote tick and the 0.001 reporting floor.
  Use all available earlier moves even below 250, including this year only if no earlier year has a sample.
  The step stays fixed across lookbacks for the year. A failed cache read falls back to the calendar sample.
- Windows overlap. Times counts the oldest case in the band, then the first window starting
  at or after its end, and repeats. Next columns use all days in the band, including overlaps.
- Next 1d, 2d and 5d each require an exact, completed endpoint after that close. Choose median,
  same direction or completed cases. A flat move counts in cases and never as a continuation.
  Median (σ) takes the median after dividing each next move by 1.2533 times that length’s BASE known
  at the event close, omitting missing scales. Both tables and All days follow these rules.

## Coverage

Examples below are source starts from the public 24 Dec 2026 Seasonality inventory and Yahoo daily
histories. Each sheet reports the actual first close after joins and names source changes when known.
The first usable window, first σ and private chart can start later. Coverage varies with the edition.

| Group | Sources and examples |
| --- | --- |
| FX | History, including earlier Fed H.10 or ECB fixings where available. USD/JPY 4 Jan 1971, EUR/USD 4 Jan 1999, USD/CNH 22 Apr 2014, CLP/COP/PEN 13 Dec 2024. |
| FX crosses | Shared dates of the dollar pairs. AUD/JPY legs from 4 Jan 1971. The dollar index needs all six legs, from 4 Jan 1999. |
| Equities | History indices, S&P 500 from 30 Dec 1927, Nikkei 225 from 5 Jan 1965. Yahoo adjusted funds, XLK from 22 Dec 1998. |
| Bonds | Government yields and exchange settlements. US 10Y 2 Jan 1962, Japan 10Y 5 Jul 1986, Australia 3Y 3 Jan 1995, Germany 10Y 7 Aug 1997. |
| Rates | Same-day yield differences for slopes and spreads. UK real yields and breakevens from 2 Jan 1985, US from 2 Jan 2003. DTCC swap histories start Dec 2024, USD 5Y SOFR on 3 Dec. Tenors without stored history use the recent reports only. |
| Credit | FRED offers about three years of spreads, including US IG and HY from 12 Dec 2023. Funds use Yahoo adjusted closes. |
| Commodities | History front months, WTI 23 Aug 2000, Brent 30 Jul 2007, platinum 29 Oct 1997. Westmetall annual tables supply LME three-month prices back to the earliest year available. |
| Vol | History and Cboe indices, VIX from 2 Jan 1990. Extra indices use daily Yahoo adjusted closes, VVIX from 3 Jan 2007. |

Keep the edition’s own series. For an older History prefix use the median ratio or difference on the
latest 20 shared dates, requiring 10 and the existing agreement checks. Units follow the current row.
Disputed or quarantined closes cannot be endpoints. Percentage returns require positive endpoints.
A 1d move of at least 5σ that reverses by more than 80% the next session stays in the sample with “Check print”.

Today’s commodity move uses one delivery. Join its recent closes to the front on a shared date.
Yahoo drops expired contracts, so the switch days come from each exchange's expiry rule (`seasonality/moves_rolls.py`,
checked on EIA contract prices for crude and gas and on volume for the rest), plus those History confirmed itself.
Never infer one from a jump. Remove each switch return and its session, adjust older prices and block crossings
without a usable switch quote. Cocoa has no checked rule: its sheet warns that rolls remain. The chart shows the quoted front.
December crude, December fed funds, bills and contracts without a front archive use only their own life.
Early trading can be thin. SGX uses the available one-year feed. A failed extension leaves a shorter sample.

## Publication

The History job saves `moves.json` first. Version 1 `moves_rank.json` retains the dates, moves, slugs
and ranks, plus annual steps by market and unit. Late updates drop changed ranks and preserve steps.
Version 2 `moves_history/<slug>.json` adds size bands (`s`) to σ bands (`b`), All days (`a`), missing σ
counts (`u`) and quantiles (`q`). Lines hold days, times, then median, cases, same-way count, median σ
and its own cases for 1d, 2d and 5d. The page also reads v1. Older pages reject v2.
Each event stores end, start, both bands, move, σ, three next moves and a check flag. Long sheets gzip
a JSON header and compact columns sharing each date’s next moves. Dense runs across either table have
linking values withheld, preserving dates and counts. No levels or daily paths leave the job.
Limits are 180 KB per detail, 200 KB for ranks, 25 MB together and five minutes. A failed market
shows unavailable. A failed supplement leaves the edition intact.
