# C28 How often do currencies really touch a level? (Sun 27 Dec 2026)

## The question
For a trader of one-touch options, barriers and digitals: how often do currencies really touch a level, against what a simple volatility model says, and when is the gap large
enough to matter? The end point and the path are different bets; this study is about the path.

## Primary tests (FX dollar pairs of the list, plus EURJPY, AUDJPY, EURCHF, EURGBP, EURNOK, EURSEK; gold and Brent as controls)
1. TOUCH AGAINST MODEL. Horizons 5, 10, 21, 63 sessions; barriers at 0.5, 1, 1.5, 2 and 3 times the expected move (volatility times root of time), up and down apart. Expected move from (a)
   realised vol of the last 21 sessions, (b) a one-year blend, (c) implied vol where a free dated history exists. Intraday highs and lows, non-overlapping and overlapping samples.
   Real touch rate against the reflection formula, corrected for daily or hourly sampling. State bad-tick filters.
2. TOUCH THEN WHAT? Of the paths that touch, how many finish beyond the barrier (the "touch is twice the digital" rule)? Where is the ratio far from 2, by pair and by side? That is the
   difference between owning the touch and owning the digital.
3. DOUBLE NO-TOUCH: share of windows that stay within plus or minus 1, 1.5 and 2 expected moves, by pair, by month, by regime. Compare with the model.
4. SIDE: is one side touched more in high-carry pairs, managed currencies and yen crosses? Separate the drift (carry and trend) from fat tails.
5. STATE known at the start: vol low or high against its one-year median, trend (50-day), carry, price near the edge of a one-year range, central bank meeting in the window, year-end. One at a time.
6. ROUND NUMBERS and one-year extremes: once price is within half a normal day of a big figure or a one-year high or low, how often does it break against a matched level without meaning?
   After the break, does it run or fall back? Fix "big figure" for each pair before you start.
7. MANAGED CURRENCIES: CNH, INR, IDR, MYR, SGD, TWD, KRW, PHP, THB. Do touches cluster after long calm? How large is the first move out of a calm range in expected moves?

## Then
- MAP: for each pair, the three places where the real touch rate departs most from the model, with n, dates split and grade; and a list of pairs where the model is fine.
- Rough value: translate the gap into points of premium for a one-touch with a 1-month life (real rate minus model rate, before the dealer's margin). Say how large a margin kills it.
- State clearly that vol is estimated, not traded, where no implied history exists.

## Today
`today.json`: for each pair, from the last close: expected move for 10 and 21 sessions, and real touch rates for plus and minus 1 and 2 expected moves in the present state, against the model.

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
One draft PR on branch `astra/c28-touch-odds-20261227`, files only under `research/c28/`:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
