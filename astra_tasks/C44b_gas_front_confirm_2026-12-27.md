# C44b Confirm run: does the front of the US gas curve keep giving way after a big fall from backwardation (Sun 27 Dec 2026)

## The question
C44 (draft branch `astra/c44-energy-curves-20261227`, tests 3104 and 3105) found: when Henry Hub first minus sixth month is positive and falls by two normal moves or more in a day, it narrowed another 21.5 cents (median) in the 20
sessions after the next close, against 1.8 normally (49 dates, 35 beat cost). It was one of 6,065 comparisons; 11 of the 49 dates are in 2022; the gain against matched days was -0.2 cents before 2019. The latest trigger was
17 December 2026. Is it real, or only what an expensive winter front month always does? "It was the season" is a full answer, and a likely one.

## Tests, in this order
1. DATA C44 DID NOT USE, ONE TEST FIRST: 1990 to 1999 daily NYMEX gas contracts 1 to 4 from the EIA, or any free dated strip. Same trigger on the longest spread available (first minus fourth). Also run first minus fourth on C44's
   own years, so the two can be compared. If this fails, say so in line one.
2. IS IT THE FALL OR THE LEVEL: compare each trigger date with days of the same calendar month, the same delivery month in front and the same size of premium (nearest five, other years) on which no big fall came. Report the median
   difference, before and since 2019. Then the same after a big RISE from backwardation. If all three narrow alike, the signal is the premium and the month, not the fall.
3. FIXED CONTRACTS, NO ROLL: hold the actual contracts that were first and sixth at entry, exit before the first one expires or at 20 sessions, whichever comes first. Then January, February and March against April fixed.
4. DROP 2022, drop the best three episodes, one entry per episode only (28 groups).
5. THE PATH: worst move against the position before the 20th session, how often it widened by 20, 50 and 100 cents first, by season; what weather, storage and freeze-offs did in the ten worst cases. State the payoff as median, mean, and worst.
6. TODAY: where the trigger of 17 December 2026 stands at the last close, how much of the usual narrowing is done, the like cases (December triggers) with every date and path, speculative position and storage then and now.
7. OTHER MARKETS with the same rule fixed in advance: TTF, WTI, Brent, gasoline, diesel.

## A useful answer
Three lines a macro PM can use: is it real, what decides it, and what would make a holder of this spread lose most. No trade advice.

## Shared rules
- Coordinating agent: at most 40 agents, hard stop 7 hours; finish earlier if done. Public data only (environment allowlist plus branch `codex-inputs`).
  Every number from a dated source you fetched. Reuse loaders under `research/` on main and on the open draft branches. No trade advice.
- First scan earlier papers and repositories on the question (`prior_research.csv`: source, link, what it found, sample, does our result agree).
- MARKETS, only where a test needs them (no full 55-market build in this run):
  FX dollar pairs EUR JPY GBP CHF AUD NZD CAD SEK NOK CNH KRW INR IDR THB SGD TWD MYR PHP BRL MXN ZAR; government yields in basis points US 2y 5y 10y 30y,
  Germany 2y 10y, UK 10y, Japan 10y, Australia 10y; equity indices S&P 500, Nasdaq 100, Russell 2000, Euro Stoxx 50, DAX, FTSE 100, Nikkei, TOPIX, KOSPI,
  TAIEX, Hang Seng, HSCEI, CSI 300, Nifty, STI, ASX 200, JCI, Bovespa; Brent, WTI, US natural gas, TTF, gold, silver, copper; VIX.
- DATES: FX days close 17:00 New York. Yahoo FX daily bars can be shifted by a day: check against a second source and write down the test. Futures: remove roll
  jumps (list the roll days removed). State for each market which close comes first in the day; nothing may use a price or fact not yet known.
- NORMAL DAY = mean absolute move of the 21 sessions BEFORE the day, times 1.2533. z = move / that. BIG DAY = |z| of 2 or more. For managed or stale series set a
  floor on the denominator and report it.
- FREEZE FIRST: commit `frozen.md` (definitions, features, cut-offs, tests, grading) and the code before any result is computed. Nothing is tuned afterwards.
- LUCK: choose nothing on 2019-2026 data; report through 2018 and 2019-2026 apart. Cluster by calendar date (20 markets moving on one day are ONE case).
  Placebo: circular date shifts, the same for all markets, 2,000 draws, repeated for the whole set of primary tests; 10% false-discovery cut over them. Drop
  the best two years, drop 2008 and 2020, drop each asset class once.
- COSTS: a conservative round-trip cost per market, sources named, beside each payoff.
- GRADES: A passes the cut, holds in both periods, and beats matched days; B two of three; C description only; D reversed. For every C or D: what looked good, the number
  that broke it, what still speaks for it, in plain words.
- THIN CASES ARE WELCOME: single-market results with 3 to 9 cases go in `thin.csv` with every date, what followed and how likely chance is. Never proof.
- THE BAR: the reader is a macro portfolio manager with 20 years in FX options, rates, energy and Asian equity derivatives. Lead with what they would NOT have guessed.
  "This does not work" and "works only in this state" are full answers. If nothing clears the bar, say so in the first line.

## Output
One draft PR on branch `astra/c44b-gas-front-20261227`, files only under `research/c44b/`, with the files named above and:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
