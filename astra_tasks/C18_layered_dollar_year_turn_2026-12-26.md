# C18 Layered odds: the dollar to 31 December and to 8 January, given today's markets (Sat 26 Dec 2026)

Coordinating agent: at most 8 agents, hard stop 90 minutes. Public data only (environment allowlist plus `codex-inputs`), every
number from a dated source you fetched. Reuse code and data from `research/d10/`, `research/d10b/` (branch
`astra/d10b-g10-turn-20261224`) and C12's pre-event definitions. No trade advice.

## The idea
A one-asset calendar study says "the dollar tends to fall from 24 to 31 December". That is one case a year. The owner wants the next
levels: (1) one asset alone, (2) linked markets and laggards, (3) today's market regime. Each level must show HOW MUCH IT MOVES
THE ODDS against the level before it, on how many independent cases, and whether it would have helped out of sample. A level that
adds nothing is a useful answer: say so. Fundamentals (growth, inflation, policy) are a later study: leave them out.

## What is measured
- Target: the dollar. Primary series D = equal-weight USD against EUR, JPY, GBP, CHF, AUD, NZD, CAD, SEK, NOK, each divided by its own
  20-day volatility at entry. Then each of those pairs, DXY, and USD against CNH, KRW, INR, IDR, THB, SGD, TWD, MYR where dated closes exist.
- Windows, 17:00 New York closes: W1 = 24 Dec to 31 Dec. W1b = close of the first full session after Christmas to 31 Dec (the entry
  still available, Mon 28 Dec this year). W2 = 31 Dec to 8 Jan. Never merge windows across 31 Dec.
- Outcomes: dollar lower at the end; median and mean move in expected-move units (EM = 20-day vol times root of sessions) and in %;
  first touch of 1 EM each way; median worst move against a short-dollar and against a long-dollar holder.
- History: 1990 to 2025 where closes exist, main sample 2005 to 2025. D10b already showed 2005-2025 for W1 and W2, and the split at
  31 Dec was noticed after the fact: say plainly that these are not clean holdouts. 1990-2004 is the cleanest check.

## Freeze first (commit `frozen.md` and the code before computing any result)
Everything below, including the fixed regime list and its cut-offs, the similarity distance, the shrinkage and the grading.

## Level 0: any week
All same-length windows, all months, non-overlapping. This is the starting probability.

## Level 1: the calendar
Year-end against Level 0. Then the close cousins that share the likely mechanism (rebalancing, balance-sheet dates): the same last
sessions of every quarter and of every month, and the first sessions after them for W2. Is year-end special, or a bigger month-end? This
turns 21 cases into about 84 and 250. Report each family apart. Mechanism line: what is documented, else "story unknown".

## Level 2: linked markets and laggards
Known at entry only. Partners of the dollar: S&P 500, US 2y minus an average of German, UK and Japanese 2y (or the longest dated
free proxy), US 10y, Brent, gold.
a. Direction: given what each partner did over the prior 5 and 21 sessions, what did the dollar do next? All months, then year-end.
b. The gap: residual of the dollar's 21-session move on the partners (rolling 250-day betas, all moves vol-scaled), z-score against its own
   two years. Same for each pair against the broad dollar. Rule: |z| at or above 1.5 is a gap. The older desk scan found weak catch-up (one-week
   residual +0.13 sd, 55%, nothing at one and three months): start from that and test whether the calendar or the regime changes it.
c. WHEN GAPS CLOSE, WHICH SIDE MOVES? For every gap split the closing into the laggard's move and the partners' move. A "catch-up"
   that is really the leader falling back is the opposite trade: report both shares, the time to half-close, and the share that never
   closes within 21 sessions.
d. Joint outcomes: how often "equities up AND dollar down" happens in the window, against the product of the two single
   probabilities and against what current correlations imply. If equities do rise in the window, how much does that raise the chance
   of a lower dollar? (Label it as conditional on something not known at entry.)

## Level 3: market regime
Fixed list, one binary each, cut-offs set now: S&P 500 above its 50-day mean; DXY above its 50-day mean; US 10y above its 50-day mean;
2s10s below 50 bp, and separately flatter than 63 sessions ago; VIX below its one-year median; bond vol (MOVE, or 20-day realised
10y vol before MOVE exists) below its one-year median; FX vol (20-day realised, D basket) below its one-year median.
a. One flag at a time, all months: how do the odds of a lower dollar change? With 21 year-ends NEVER cross more than one flag with the
   year-end sample; show the counts of the owner's own combination (S&P above, DXY above, curve flat, 10y high) at year-end so he
   sees how few there are, without drawing a conclusion from them.
b. Similar days: distance across all the flags' underlying continuous values (standardised, past data only), the 100 nearest
   entry dates in all months, at least 10 sessions apart, weighted by closeness. What did the dollar do next?
c. Does the year-end tilt depend on regime? Test the interaction using all month-ends, quarter-ends and year-ends with partial
   pooling, one flag at a time, not separate thin buckets.

## Put together
One pooled model: penalised logistic (dollar lower) and ridge (move in EM), with blocks added in order: calendar, linked markets, regime,
calendar x regime. Thin blocks shrink to the level before. Pairs share a common dollar term plus a pair term: 9 pairs in one year are ONE
case, so cluster every interval and test by date, and by year for year-end.
- WALK FORWARD: train on the past only, refit yearly, from 2005. For each block: Brier score, log loss and mean payoff against the
  level before, with a year-block bootstrap interval. A block that does not improve is reported and dropped from the final figure.
- Placebo: shifted calendar dates and shuffled regime rows (same dates across pairs), at least 2,000 draws, repeated for the whole
  search; adjust across the final statements at a 10% false-discovery rate.
- Sensitivity, for description only: 40/100-day means, vol cut at the 40th/60th percentile, 50 and 200 neighbours, two best years out.

## Today's answer, for W1b and W2
Rebuild the state from the last close (24 Dec 2026, state each source and date). Then a LADDER table for D and for the three clearest
pairs: probability the dollar is lower, chance of touching 1 EM lower first and 1 EM higher first, median move in %, independent
cases, after Level 0, 1, 2, 3 and all together, with an interval. Beside it: current gaps (which pair lags or leads the broad dollar, z,
and which side usually moves). Compare the final probability with a driftless market.

## Statements that can be useful
Write the result as plain statements, each graded, including the "don't" kind: "long dollar rarely pays in this state", "works only when X",
"does not work when X", "the laggard is not a catch-up". Each needs: cases, odds against normal, payoff and worst path, whether it held
out of sample, and what would cancel it.
Grades: A beats the level before out of sample, survives the placebo and the 10% cut, and holds in both halves. B two of these. C
descriptive only. D reverses. For every C or D say in plain words what looked good, the number that broke it, what still speaks for it.

## Output
One draft PR on branch `astra/c18-layered-dollar-20261226`, files only under `research/c18/`: `verdict.md` (five-line answer first, then the
ladder, at most 200 lines), `frozen.md`, `codex_research.json` (list of {topic, headline, n, base_rate, caveat, assets, as_of,
grade, why_rejected}), `completeness.md` (one row per test above: done / partial / not done and why), three charts, tables as CSV, and
`code/run_state.py`: a reusable script that takes any target series, window rule and date and prints the ladder, so tomorrow's studies
can reuse it. Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
