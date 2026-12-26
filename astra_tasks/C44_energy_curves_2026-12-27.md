# C44 Energy curves: what moves calendar spreads, cracks and gas, and what they say next (Sun 27 Dec 2026)

## The question
The reader trades energy curves. C32 covered stretched curves in general and could not test TTF. Here: which facts known at the time (stocks against season, weather, freight, outages, positions, macro) moved the spreads, and in which
state does a spread carry on or snap back?

## Primary tests
1. STOCKS AGAINST SEASON: weekly US crude, Cushing, gasoline, distillate and gas; EU gas storage (GIE) and Singapore or ARA stocks where free. Surprise against season, first-day and 1, 5, 20 session response of front less second, front
   less sixth and front less twelfth month, not only the outright price. Use the values first published where archived; say where only revised data exist.
2. STATE: the same surprise with stocks low and high against five years, with backwardation or contango, with managed money crowded or not. Where does the curve become convex? Show the kink with a count.
3. SUPPLY SHOCKS: attacks, closures, sanctions, OPEC decisions (dates from C33 and C29). Front spreads against outright price: which kept the move after 5 and 20 sessions?
4. PRODUCTS: diesel and gasoline cracks against crude in shocks; does a crack lead crude lower (refinery cuts) or follow it?
5. GAS: Henry Hub winter spreads (January less February, March less April) and TTF by storage gap and by the size of the last weather swing (degree days from NOAA). What is given back when the forecast turns, and how fast?
6. ACROSS: TTF less Henry Hub, Brent less WTI, against freight and exports. Which leg closes the gap?
7. INTO MACRO: when does a jump in energy raise short yields and breakevens, and when does it lower them? Date the change of regime; check NOK, CAD, INR, JPY beside it.
8. JANUARY: what the first ten sessions of the year did to Brent, WTI and gas spreads (index reweighting, tax, weather), with every year listed.

## Also deliver
`energy_state.json`: each spread today, its place against season, the count of like cases, what followed at 5 and 20 sessions beside normal, grade, ONE plain sentence, with the date of each figure.

## Shared rules
- Coordinating agent: at most 40 agents, hard stop 7 hours; finish earlier if done. Public data only (environment allowlist plus branch `codex-inputs`).
  Every number from a dated source you fetched. Reuse loaders under `research/` on main and on the open draft branches. No trade advice.
- First scan earlier papers and repositories on the question (`prior_research.csv`: source, link, what it found, sample, does our result agree).
- MARKETS (daily open, high, low, close; from 2000 or the first clean date; at least 55):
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
One draft PR on branch `astra/c44-energy-curves-20261227`, files only under `research/c44/`, with the files named above and:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
