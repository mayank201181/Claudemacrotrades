# C43 Asian index options: when is implied volatility too high or too low (Sun 27 Dec 2026)

## The question
The reader trades APAC equity derivatives. Using free volatility indices only (Nikkei VI, VKOSPI, VHSI, India VIX, A-VIX, and any free history for Taiwan and the China 50 ETF index; VIX, VXN and VSTOXX beside them): in which states has
Asian index implied volatility been far from what was then realised, and what does the gap BETWEEN markets say? These are index levels, not tradable prices: say so, and never call a gap a trade.

## Primary tests
1. THE PREMIUM BY MARKET: implied less realised over the next 21 sessions, by year, before and since 2019, median and worst month. Who pays the most for protection, and who was too cheap in the shocks (Aug 2015, Mar 2020, Aug 2024, 2026)?
2. STATES: after a big fall, after a melt-up, after 21 quiet sessions, implied at the top or bottom tenth of its own year, implied up while the index rises, before elections, budgets, Lunar New Year, and central bank weeks.
3. SPOT UP, VOL UP: how often in KOSPI, TAIEX and Nikkei against S&P 500, what came next for the index and for implied, and is it a warning or just demand for calls?
4. RELATIVE: Nikkei VI less VIX, VKOSPI less VIX, VHSI less VIX, India VIX less VIX at the edge of their own three years: which leg closed the gap, over how many sessions, at what adverse move first?
5. OVERNIGHT AGAINST DAY: share of realised variance in the gap from close to open for each index. Does implied allow for it? What does that mean for daily hedging at the local close?
6. LINK TO THE CURRENCY: when USDJPY, USDKRW or USDTWD realised volatility jumps and equity implied does not, or the other way round, who follows?
7. TERM: where a free futures curve on a volatility index exists, slope against what followed.

## Also deliver
`vol_state.json`: for each index the last close, its place in 1, 3 and 10 years, implied less recent realised, the count of like cases, median outcome after 21 sessions beside normal, grade, ONE plain sentence. If the free history of
a market is too short or stale, print the last date and leave the state empty.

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
One draft PR on branch `astra/c43-asian-index-vol-20261227`, files only under `research/c43/`, with the files named above and:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
