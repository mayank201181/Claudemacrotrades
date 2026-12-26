# C41 After a big US data surprise: how much of the first day is left five sessions later (Sun 27 Dec 2026)

## The question
C33 (draft branch `astra/c33-shock-library-20261227`) found that USDJPY falls in the first hour after weak US payrolls, but that from the first New York close it went on falling over the next five sessions in only
4 of 21 cases since 2019. That was noticed AFTER looking, and it was not true before 2019 (17 of 34). Is "the first day after US data is given back" a real pattern, in which state, and for which market? US payrolls are due
Friday 8 January 2027, CPI Wednesday 13 January. "It was luck" is a full answer.

## Primary tests
1. CONFIRMATION FIRST, ONE TEST: say in `frozen.md` how the C33 sample was seen, and test the idea on what C33 did not use: strong payrolls (beat of 50k or more), hot and cold core CPI, core PCE, retail sales, ISM and
   average hourly earnings, from the first New York close to +1, +2, +5, +10 sessions, for USDJPY. Then the older half (1999 to 2018) and the newer half apart.
2. OTHER MARKETS, same clock: EUR, GBP, CHF, AUD, CAD, KRW, SGD; US 2y, 5y, 10y; gold; S&P 500, Nasdaq 100. Where is the first day kept, and where is it given back? Report the share kept, not only the sign.
3. WHICH STATE DECIDES: does yield move with the dollar on the day or against it; size of the surprise against size of the move; Fed meeting within ten sessions; market pricing of the next meeting before the print (free sources
   only); payrolls and unemployment pointing opposite ways; revisions offsetting the headline; USDJPY one-month trend; CFTC yen position known by then; realised volatility high or low; year-turn and January releases.
4. PATH FOR AN OPTION BUYER: after the first close, how often is the pre-release level traded again within 5 and 10 sessions (one touch), against a random walk on the same volatility and against matched ordinary days? How far
   does it run the other way first? Median day of the touch.
5. FIRST HOUR AGAINST FIRST CLOSE: when the first hour is already half undone by the close, what follows?

## Also deliver
`release_cards.json`: one card per release type and side for the next releases (5 to 15 January 2027): cases, share of the first-day move kept after 5 sessions, chance the pre-release level is traded again, grade, ONE plain sentence.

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
One draft PR on branch `astra/c41-after-us-data-20261227`, files only under `research/c41/`, with the files named above and:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
