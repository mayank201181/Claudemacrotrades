# C23 addendum: the owner's definition of a stay, bounce or continuation, regime, past dates (Sat 26 Dec 2026)

Read together with `C23_how_long_at_the_extreme_2026-12-26.md`. Where the two differ this file wins. Say in `frozen.md` what was already
computed when it arrived. Time limit: 45 minutes more than the brief.

## 1. The main definition of a stay (owner's)
One stay = one case, never one case per day. A stay starts at the first close in the bottom (top) 10% of the 52-week range. One or two closes in
a row outside the 10% do not end it if the next one is back inside; the third close in a row outside ends it, dated at the last close inside.
AGE = sessions since the start, small breaks included. The brief's rule (ends beyond 25% of the range) becomes a sensitivity: say whether the
answer changes.

## 2. The question (this replaces B as the headline)
Given that a stay HAS REACHED day k, does it bounce or go on? k = 1, 5, 10, 20, 45. Entry = the first close inside the zone at age k or more. Only stays
that reached day k are cases: shorter ones had ended, using them would be hindsight. After 2, 5 and 10 sessions (20 as background):
- share that bounced, share that went on; median and average size of each side apart, in σ and in % (bp for yields). He expects many small
  bounces against few large continuations: show plainly whether that is so, with the worst 10%;
- chance the stay is over within 5 and 10 sessions, chance of a further new extreme within 5 and 10;
- which comes first, a bounce or a further move of one normal 10-session move, equal distance both ways;
- what the sizes and odds together are worth on average.
Next to each: the same market's normal days, and matched days as in the brief. Show also how the figure would look if days were counted, not stays.
Primary tests are now: day 45 against day 1 (2 sides × 3 horizons), trigger 1 against 2 (2 × 3), seasonality for the turn (2 × 3) = 18. By asset class:
FX and dollar pairs apart. A desk count hints at a bounce share near 60% at 10 sessions for currencies from day 45, both sides: check it as a hint, with dollar
pairs in one month counted as one case.

## 3. Current regime
Read the results for day 20 and day 45 through the regime known at entry: VIX above or below its 50-day average; DXY above or below its 50-day
average; 2s10s level under 50 bp or not, and flatter or steeper than 63 sessions ago. One switch at a time first, then today's combination of the three. Three or
four cases are welcome: list them, call them context and not odds.

## 4. The list behind each card
In `today.json` add for each market `past`: every earlier stay on the same side that reached the present age (or, if none did, the five longest), with start, end, length,
regime at entry, and the move 2, 5, 10 and 20 sessions after reaching the present age, in % (bp for yields). If the market has fewer than five, add the closest
relatives in its class in a separate list. The owner will open a card and read these dates, so they must be right: check ten by hand.

## 5. The two groups the owner wants on the card (added 18:20 SGT, same day)
For a market whose present stay is on day N, split ALL its earlier stays on that side into two groups, one stay = one case:
- **Ended before day N**: how many, what share. The 5-session move (also 2 and 10) measured from (a) the last close inside the zone, and (b) the close that ended
  the stay (third in a row outside). (a) holds the bounce itself and could not be known at the time; (b) could be traded. Always give both, always
  say which.
- **Reached day N**: how many, what share. The 2, 5 and 10-session move from day N, and the further fall (rise) from day N to the most extreme close of that stay.
In % (bp for yields), median first, average beside it, worst case. The share that ended before N says how UNUSUAL the present stay is. It is not the chance of a bounce from
here, because the present stay has already outlived that group. Print section 2's odds from day N onward beside it and never merge the two.
The owner accepts this and makes the regime and seasonality call himself. Put the block into `today.json` as `groups` (own market), and for the asset
class as `groups_class`. With fewer than five in the second group list every case. Known check from the desk (Yahoo SI=F closes, 52-week range,
since 2000): silver lows, N = 40: 49 ended before, 4 reached it. Reconcile any difference.

## 6. The whole history, not only since 2000 (added 18:35 SGT, same day; the owner's ask)
Use up to 50 years of daily closes wherever a sound series exists, and print the START YEAR and the source beside every count, on the card too.
- **Gold and silver**: London fixings from 1968 (LBMA; public copy in `github.com/unbalancedparentheses/forex-centuries`, `data/sources/lbma/`), used from 1975
  until futures closes begin in August 2000, futures after. Drop silver's bad row of Saturday 1983-02-05. Check the overlap (desk: median gap 0.5% gold, 1.1% silver).
- **Other markets**: longer series that you can reach (for example FRED H.10 currencies from 1971, Treasury yields from 1962, index closes, EIA crude from 1986). A
  noon rate or a fixing is not a close: say so, check the overlap, and never mix two sources inside one stay. No sound longer series: keep what you have, and say from when.
- Show results for the whole history and since 2000 side by side. The whole history is the main count.
- **Missing sessions**: Yahoo's daily futures file lacks one session at the end of October 2026 (its 29 Oct row holds the 30 Oct close). Compare every series
  with its exchange calendar over the last 252 sessions and correct the present ages; list what you corrected.
- **Gaps**: beside the age by the rule, give for each present stay the number of sessions since the market first entered the zone, if every return to the zone came
  within 10 sessions and it never closed above 20% (below 80%) of its range in between. Label it `sessions_in_area`. It is context; the rule in section 1 stays the main count.
- Desk check to reconcile: lows since 1975, two closes outside allowed. Gold: 92 finished stays, 11 of 45 sessions or more (all 1976 to 1999, longest 110), present stay day 9
  from 14 Dec, 46 sessions in the area. Silver: 145 finished, 129 ended before day 40, 16 reached it; present stay day 41.
