# C42 What kind of day was it: naming market days, and what follows each kind (Sun 27 Dec 2026)

## The question
The Movers page shows which prices moved. It does not say what KIND of day it was. Can the pattern across rates, equities, currencies, energy and gold name the driver (growth, inflation, central bank, term premium, risk aversion,
dollar funding, energy supply, China, AI and chips) from prices alone, the same evening, and does the kind say anything about the next 1, 5 and 20 sessions that the size of the move does not?

## Primary tests
1. NAMES FROM PRICES: fix sign rules in advance (for example 10y yield up, equities up, dollar up, breakevens up = growth). Show how many days no rule fits. Compare with one statistical method fitted on data through 2018 only.
2. ARE THE NAMES RIGHT: check them against dated events that are known (C33 event list, central bank days, CPI, payrolls, OPEC, chip limits, French budget news). Share of agreement per name and against a random label.
3. WHAT FOLLOWS, by name: does the leading market carry on, and which laggard catches up (Asian currencies, KOSPI, TAIEX, copper, European yields)? Beat the same move size on days with another name.
4. RUNS: how long does one driver stay in charge? After three, five or ten sessions of the same kind, does it end or feed itself? What ends it?
5. SPLIT DAYS: rates and equities, or gold and real yields, telling opposite stories. Which was right after five sessions?
6. BIG DAYS WITHOUT A NAME: do unexplained moves reverse more than explained ones? (Papers on jumps and news say so; test it.)

## Also deliver, for the tab
`day_types.json` with the kind of each of the last 60 sessions to 24 December 2026, the prices that decided it, the runner-up name, how sure, the number of like days, what followed at 5 and 20 sessions beside normal, and ONE
plain sentence; and `name_day.py`, a small function from a table of daily moves to a name, with tests. It must work from the 56 markets below alone. Nothing goes live.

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
One draft PR on branch `astra/c42-day-types-20261227`, files only under `research/c42/`, with the files named above and:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
