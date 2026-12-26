# C24 Which days turn into big days, and was it knowable the evening before? (Sat 26 Dec 2026)

## The question
Which days turn into big days, and could anyone have known the evening before? Direction is a second question. The desk's own two-month test found that its list of
upcoming events did not mark big days better than chance. Two months is short: this is the long version, with public, dated information only.

## Primary tests: does it raise the odds of a big day in the next 1, 3 and 5 sessions, against the same market's normal rate?
1. SCHEDULE known at least three sessions ahead: US payrolls, US CPI, Fed, ECB, BoJ, BoE, RBA, PBoC fixings of the loan rate, local CPI and local central bank for the
   market's own country, OPEC meetings, EIA storage for natural gas. Each apart, and "own-country event" against "US event".
2. FLOWS WITH A KNOWN DATE: month-end, quarter-end, option expiry (monthly, quarterly), futures roll, MSCI review effective days, US refunding auctions 10y and 30y,
   the first session after a long local holiday, Golden Week, Lunar New Year, year-end.
3. QUIET BEFORE THE STORM: 21-session range in the lowest tenth of its own past three years; an inside week; realised vol at a one-year low. Separate a true rise in the
   odds from the arithmetic effect that a small denominator makes "two normal days" easy: repeat with a 250-session denominator and report both.
4. VOL ALREADY HIGH: a big day in the last 1, 3, 5 sessions; realised vol above the 90th percentile.
5. STRETCHED PRICE: at a 52-week extreme; |z| of the 21-session move of 2 or more; CFTC net position beyond the 5th or 95th percentile, on its release date.
6. NEIGHBOURS: a big day in a linked market the session before (US rates for FX, SOX for KOSPI and TAIEX, Brent for INR and NOK, copper for AUD, CNH for Asian FX).
7. IMPLIED VOL where free history exists (VIX, VXN, MOVE, OVX, GVZ, FX vol indices): does it already price what 1 to 6 say? Realised move against implied: where is the event
   under-priced, and where over-priced? This is the most valuable part for an option trader.

## Then
- One pooled model of the odds (penalised logistic, walk-forward, refit yearly) with blocks added in order: own vol, schedule, flows, quiet, stretched, neighbours. Brier score and
  a calibration table for each block against the block before. Say in plain words how much of a big day's odds is knowable at all.
- DIRECTION: for days that had raised odds, is any side favoured? Expect no; test it.
- TWO TABLES the reader will use: by market, the three things that raise its big-day odds most (normal rate, raised rate, n); by event, the five markets with the largest jump in
  odds, and those people watch for it that do not react.

## Today
`today.json`: for each market, odds of a big day in the next 5 sessions from the close of 24 Dec 2026 (or the last close), its normal odds, and the reason. Holiday-thinned sessions
are flagged. Top ten and bottom ten in `verdict.md`.

## Shared rules
- Coordinating agent: at most 40 agents, hard stop 6 hours; finish earlier if done. Public data only (environment allowlist plus branch `codex-inputs`).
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
One draft PR on branch `astra/c24-big-day-odds-20261226`, files only under `research/c24/`:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
