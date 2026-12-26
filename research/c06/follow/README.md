# Second cross-tab snapshot

**All 1,101 checks were repeated at 20:09 UTC on 16 December.** Five of the [14 public heads](editions.csv) moved. They were Alt data, Countries, Drivers, Health and Trend. [Eleven files](files.csv) changed. The original [comparison register](../consistency.csv) remains fixed to the first snapshot. The [follow-up](differences.csv) contains rows with changed dates, results or differences and a full set of health checks.

## Where two answers can both be correct

- **Peer scores.** Trend was built at 19:55 UTC using the Laggards scan at 09:58 UTC. Every one of the [21 peer scores](peers.csv) agrees with that input after converting USD-positive to quote-positive. At 20:02 UTC the next scan changed 11 numbers on the same observation dates by at most 0.03 standard deviations. All flags were unchanged. These receipts identify different builds. They cannot identify a vendor revision, changing sample or any other specific cause. The CSV gives later minus embedded on quote sign. The comparison register uses the reverse subtraction.
- **Yields.** The same ECB AAA two-year spot series differs by 0.04 bp between panels. Drivers rounds to three percentage decimals at [publication](https://github.com/mayank201181/Claudemacrotrades/blob/6ca027b/drivers_live/build.py#L470). Countries prints four for this observation. The values agree to the coarser precision. Both US legs in Drivers had moved forward by a session, leaving an older Countries cutoff. Policy decisions are compared to two views within Countries. Drivers publishes two-year spreads.
- **CFTC.** All 28 Trend imports matched, across 26 contracts. For 25 of the 26, the 156 weekly observations occupy 156 weeks. The USD Nikkei sample covers 271 weeks including both endpoints. The CFTC screen and Trend details render independently. The [Trend tests](render.json) verified both cuts, with a publication time for all 21 peer rows, a sign note for all four USD-quoted pairs and a report count for all 28 CFTC imports.
- **Freshness.** At the second freeze 121 eligible daily confluence joins agreed. Twenty were withheld by the reader. The Health receipt at 20:04 UTC still recorded a failed Technicals job even though its tab status was a warning. The missing health counterparts remain explicit. India and Canada had caught up to announced policy rates. The other two decisions remained ahead of the displayed observations.

The [full counts](summary.json) separate matches, same dates, different builds, rounding, different instruments, excluded observations and inaccessible records. The first and second runs overlap and must not be added together.

## CFTC expiry across tabs

[All 12 browser cases](cot_clock.json) use two published snapshots, two code trees and three ways of crossing the [first release](../g7/release.md). Open details were tested at one millisecond before the deadline and at the release. A fresh visit and an immediate resume were tested separately. The first edition used a light phone and the second a dark phone. Both were 390 px wide.

At the release the earlier observation can still be shown if its date and delay are clear. The original Trend details supplied only the date. The draft warned on all 28. Drivers also showed an old CFTC component in the headline until the next build. Both other components stayed visible when the draft withheld the CFTC component. The two report rows kept their figures with separate warnings. These tests use the calendar, so the warning starts when a report is due, even if the [API takes longer](../g7/availability.csv). The new release does not establish that the aggregate would have changed direction or classification.

## Reproduction

Use the [pinned snapshot](../snapshot.py) including the extra G8 state input described in [its methods](../g8/methods.md). Keep the public cache outside the checkout. The capture uses the existing edition file when present. It does not refresh or overwrite the primary inputs. The [comparison](compare.py) reruns the original join code against the changed documents and validates every new exception. The final test renders the expanded Trend panel offline.

```sh
python research/c06/follow/capture.py
python research/c06/follow/compare.py
node research/c06/follow/render.mjs ../g1 af533bb | cmp - research/c06/follow/render.json
node research/c06/follow/cot_clock.cjs ../combined | cmp - research/c06/follow/cot_clock.json
```
