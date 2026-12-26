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
- **Dates and sessions**: Yahoo's daily futures stamps shift with US summer time; convert them in New York time. Read in UTC they can land a day early and one session
  is lost each autumn. (Corrected 18:40 SGT: an earlier version said that Yahoo lacked a session; it does not.) Compare the last 252 sessions with the exchange calendar.
- **Gaps**: beside the age by the rule, give for each present stay the number of sessions since the market first entered the zone, if every return to the zone came
  within 10 sessions and it never closed above 20% (below 80%) of its range in between. Label it `sessions_in_area`. It is context; the rule in section 1 stays the main count.
- Desk check to reconcile: lows since 1975, two closes outside allowed. Gold: 92 finished stays, 11 of 45 sessions or more (all 1976 to 1999, longest 110), present stay day 9
  from 14 Dec. Silver: 145 finished, 129 ended before day 40, 16 reached it; present stay day 41.

## 7. A margin for leaving the zone (added 18:40 SGT; the owner's idea; replaces the exit rule of section 1)
A close that is only just above the 10% line should not end a stay.
- **Exit**: three closes IN A ROW, each above the 10% line by more than m x ATR (below the 90% line for highs). ATR = simple 14-day average true range. A close between the line
  and the margin neither ends the stay nor counts towards the three: it breaks the run. Entry is unchanged: a close at or inside the 10% line.
- **m = 0.5 is the main rule (the owner's decision, 26 Dec 18:25 SGT), m = 1 the check, m = 0 (section 1 as first written) for reference.** Fixed now, before any results of
  this study. Primary tests use m = 0.5.
  Give both m = 1 and m = 0.5 in full for each market, so that the owner can pick either: `today.json` carries `groups` and age for each.
- The age counts sessions from the first close inside to today. Beside it print how many of those closes were outside the line (`closes_outside`): above all with m = 1 a stay can hold weeks above
  the line. This replaces `sessions_in_area` of section 6.
- **No highs and lows** (London fixings, yields, noon rates; Yahoo futures show no range on about half of the days in 2000 to 2005): use the 14-day mean absolute
  close-to-close change times the median ratio of ATR to it in the same market when both exist (since 2006). If a market never has both, use its class's median ratio. Mark each count that rests on this.
  Present ages use real ATR wherever there is one; on spot currencies check that highs and lows are clean, else use the stand-in.
- Results of the ended group are still measured from the last close inside, and from the confirming third close.
- Desk check to reconcile (lows since 1975, stand-in ATR throughout). Gold m = 1: 58 finished, 44 ended before day 45, 14 reached it, present day 45 from 22 Oct, 13 closes outside;
  m = 0.5: 72 finished, present day 9. Silver at day 41: m = 1: 93 finished, 68 before; m = 0.5: 111 finished, 92 before.
- **Only where it is interesting** (the owner, same time): the time-at-extreme line goes on a card only when it says something for that market. Give each market in `today.json` a field
  `interesting` (yes or no) with one plain sentence why, and propose a simple rule for it from rarity, for example the present stay is longer than about 80% of that market's earlier
  ones. Show how many of today's cards would carry the line. The rule may not use the later returns; the owner sees it before it is used.

## 8. The regime filter for every past case (added 18:35 SGT, the owner's yes; replaces the definitions in section 3)
Tag every past stay, all markets, whole history, at the day it reached the present age (day N), using only data known then.
- **VIX**: above or below its 50-day average. FRED `VIXCLS` from 1990; `VXOCLS` for 1986 to 1989, marked as VXO (desk check: same side on 99.9% of days where both are settled).
- **Dollar**: above or below its 50-day average. The owner prefers BBDXY, because DXY is mostly the euro. Its daily history is licensed, so use the Federal Reserve's
  trade-weighted indices: `DTWEXM` (majors) 1973 to 1994, `DTWEXB` (broad) 1995 to 2005, `DTWEXBGS` (broad) from 2006. Never compute an average across a join: each index
  needs its own 50 days. The Fed index is published about a week late: for today's reading use fund USDU (built on a Bloomberg dollar index, from December 2013), with DXY
  beside it, and say so. Desk check with both settled: Fed broad agrees with USDU on 97% and with DXY on 95% of days. If you find BBDXY itself legally, use it and show the overlap.
- **Settled**: VIX and the dollar count as above or below only when the last FIVE closes were all on that side. Otherwise the tag is "just crossed", its own group.
- **2s10s** (`T10Y2Y`, from June 1976): inverted below 0; flat from 0 to the lowest third of all positive readings (58 bp on the desk's count); steep above that. Print the level
  used. Add steeper or flatter than 63 sessions ago as a second tag, not as a filter.
- **No reading**: a case before a series starts is shown as "no VIX reading" (or dollar, or curve) and counted. It never drops out silently.
- **Views**: (1) today's state of each of the three, one at a time: both groups of section 5 again, with counts; (2) all three together: a list of the cases, however few;
  (3) the unfiltered result beside both. Do this at day N for each market, and for its class at days 10, 20 and 45. Context, NOT odds: no test, no p-value, no claim, and
  no other cut-off tried after seeing the results. Say where a filtered group has fewer than ten cases.
- `today.json`: `regime_now` (value, average, state, date, source of each), and in `past` the three tags with their sources for every case. Desk reading: VIX 15.68 on 23 Dec against
  a 50-day average of 21.39, below; dollar above (USDU 28.20 against 27.61, 24 Dec); 2s10s 19 bp on 24 Dec, flat.
