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
