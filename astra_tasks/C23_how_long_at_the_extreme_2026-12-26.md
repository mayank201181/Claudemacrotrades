# C23 How long at the extreme: rarity, duration and what sits beside it (Sat 26 Dec 2026)

Coordinating agent: at most 12 agents, hard stop 2 hours. Public data only (environment allowlist plus branch `codex-inputs`),
every number from a dated source you fetched. No trade advice. Results feed the cards of the dashboard's Attention list.

## The idea
A new 52-week low says little about the next week: a downtrend keeps making lower lows. The owner's question is different: "It is
one thing to be at a new 52-week low. But it is another thing to be in the 52-week low region for the past 5 weeks." He wants to
know HOW RARE the present stay is, how such stays ENDED, and whether anything else in the same market makes the combination worth
reading. In his words: "I'm not really looking for prediction. Rarity is also valuable information." So part A is a result in its
own right. Parts B to E say honestly whether there is also direction. A plain "no" is a useful answer.

Known already, do not repeat: C13, C14 and C15 (`research/`) found almost no direction after a high attention score, a catalyst, or
several tabs agreeing. None of them measured time spent at the extreme. Read their summaries, and scan prior papers and public code
on range extremes, time since high or low, and reversal (`prior_research.csv`, at most 15 minutes).

## Freeze first
Commit `frozen.md` and the code before computing any forward return: definitions, grid, primary tests, split, grading.

## Markets and data
- The desk's daily markets: `technicals-data` branch, file list under `assets/` (about 140: FX, equity indices, commodities, yields and
  swaps, curves), plus the main US sector and country funds in Analogs where a long daily series exists. Daily closes from Yahoo,
  FRED, Treasury, central banks, Stooq. As far back as each goes; say the start date. Need at least 8 years.
- Traps: Yahoo currency bars dated on a weekend belong to Friday; blank or repeated closes; futures rolls (use a back-adjusted or
  ratio-adjusted series for returns, and say what the range uses); yields in bp, never %; funds without dividends for the range.
- Moves are scaled by the market's own volatility: 60-session standard deviation of daily changes known at entry, times root h (σ).

## Definitions (primary in bold; the rest is sensitivity, reported apart)
- Range position on day t = (close - lowest close) / (highest close - lowest close) over the last L sessions including t. L = 63, 126,
  **252**, 504, 1260.
- Zone: bottom or top 5% / **10%** of that range. Lows and highs are separate tests, never averaged into one figure.
- **Stay**: starts at the first close in the zone, ends at the first close beyond 25% of the range from that end. Small bounces do
  not end it. AGE = sessions since the start. Only days that are in the zone count as "at the extreme now". Strict variant: unbroken run
  of closes in the zone.
- Age buckets, fixed: 1-5, 6-10, 11-20, 21-40, over 40 sessions.
- ONE STAY = ONE CASE. Within a stay each age bucket is entered once, on its first eligible day. Stays in related markets in the same
  month (silver and gold, dollar pairs, equity indices) are not independent: cluster by calendar month and give the effective number.

## A. Rarity (describe, all years)
1. Per market and side: number of stays, median and 90th percentile length, how many reached 21 and 41 sessions, with DATES, and the longest.
   Then per asset class. Count silver (futures and spot) explicitly; an unchecked guess says it had "only a handful" of
   four-week stays at the 52-week low.
2. How stays end, by age: chance that it is over within 5, 10, 20 and 60 sessions, chance of a further new extreme before it ends, and
   how far beyond (σ). Does a stay that has lasted longer end sooner, later, or neither (hazard by age)?
3. After the end: where the market stood 20 and 60 sessions later relative to the extreme. Share of long stays whose end was a lasting
   turn (no new extreme within 60 sessions).

## B. Direction by age
Forward 2, 5 and 10 sessions (primary), 20 and 60 (background). For each age bucket and side: n, effective n, up / down, median and
mean σ, best and worst path. Compare with (i) all days of the same market, (ii) MATCHED days: same market, same 20-session move and
same distance from the 100-day average (terciles), not in the zone. Age 1-5 against age 21+ is the headline comparison. Equities drift up:
always against the market's own normal share of up moves.

## C. The turn: which trigger
Inside stays aged 11+ and 21+: (1) first close back across the **5-day average**, (2) first close beyond the previous day's high (low side)
or low (high side), (3) both, (4) no trigger, same days. Same stays, head to head, forward 2, 5, 10 and 20 sessions from the trigger close.
Share of triggers that failed (new extreme within 10 sessions). The owner expects (1) to beat (2): test exactly that.

## D. RSI and MACD at an extreme, and for how long
RSI(14) at or under 30 / at or over 70. MACD(12,26,9) line divided by ATR(14) in the bottom / top 5% of its own past 3 years. Age: 1-2, 3-5,
6-10, over 10 sessions, small breaks of up to 2 sessions allowed. RSI alone, MACD alone, both; then each with trigger (1). Then the
question that matters: given a stay of the same age, does adding RSI or MACD change anything? They measure much the same as price
near its low, so expect overlap and show it (share of days shared).

## E. Different kinds of evidence beside a stay of 21+ sessions
Everything as known on that day. One at a time first, then pairs, never three-way:
- SEASONALITY: next 10 and 20 sessions, past years only (at least 10), up or down in 65% or more of them AND median of 0.25σ or more.
  For or against the turn. This is the owner's example: "gold or silver at the lows for weeks while seasonality turns up".
- ANALOGS: five nearest past 120-session paths by z-scored shape, past only, non-overlapping: 5 of 5 one way over 60 sessions.
- MOMENTUM: 20-session change improving while price is still in the zone (divergence); 20/100-day average gap.
- POSITIONING: CFTC net position at or beyond the 10th / 90th percentile of 3 years, on the release date, where a contract exists.
- VOLATILITY: 20-session realised volatility above or below its one-year median; range narrowing during the stay.
- CROSS-MARKET: how many related markets are in a stay at the same time (metals, dollar block, equity regions). Alone or in company?
For each: how often the combination occurs (rarity), and whether it changes the odds against stays without it.

## Guarding against luck
- Split: definitions tuned on nothing; report through 2015 and 2016-2026 apart. Primary tests, fixed: B headline (2 sides × 3 horizons), C
  trigger 1 against 2 (2 × 3), E seasonality for the turn (2 × 3) = 18. 10% false-discovery cut over these 18. All else is a scan and is labelled so.
- Placebo: circular shifts of each market's signal dates, same shift for all markets, 2,000 draws; repeated for the whole primary set.
- By asset class with partial pooling. Drop the best two years. Drop each class once. Drop currency crosses (keep dollar pairs).
- Grades: A = passes the cut, holds in both periods, beats matched days. B = two of three. C = description only. D = reversed. For every C
  or D: what looked good, the number that broke it, what still speaks for it, in plain words.
- THIN CASES ARE WELCOME: list single-market combinations with 2 to 9 cases, with every date and what followed, and how likely chance is.
  Never drop them, never call them proof.

## Today (closes of 24 Dec 2026)
`today.json`, one object per market in the zone on any L, or with RSI or MACD at an extreme: position for all five L; side; age; rank of that
age among the market's own past stays (e.g. "4th longest of 31 since 2000"); how many past stays got this far, dates, how each ended and when;
RSI, MACD and their ages; above or below the 5-day average and since when; seasonality next 10 and 20 sessions (n up of N); analogs;
CFTC; vol; related markets. Then `cards.md`: for the ten most unusual, ONE OR TWO PLAIN SENTENCES a trader reads in five seconds: what is
rare, how rare with the count, what stands beside it, what happened after. No jargon, no percentile, no sigma in the sentence.
Say where evidence points both ways. Silver must be there whatever its rank.

## Output
One draft PR on branch `astra/c23-time-at-extreme-20261226`, files only under `research/c23/`: `verdict.md` (five-line answer first, at most 200
lines), `frozen.md`, `rarity.csv` (one row per market, side, L), `stays.csv` (one row per stay: market, side, start, end, age, end type,
forward moves in σ; no price levels), `tests.csv`, `today.json`, `cards.md`, `completeness.md` (one row per item above: done / partial / not done and
why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}), and
`code/stay.py`: a pure function, standard library only, dated closes in, card facts out, with tests, so the daily job can use it.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
