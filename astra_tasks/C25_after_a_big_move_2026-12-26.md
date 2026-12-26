# C25 After a big move: go on, fade, or go quiet (Sat 26 Dec 2026)

## The question
A market has just moved two or more normal days. What now: does it go on, fade, or go quiet, and is volatility too rich or too cheap from here? The reader trades options, barriers
and digitals, so the path matters as much as the end point.

## Primary tests, entry at the close of the big day AND, apart, at the next session's open
1. Continue or fade after 1, 2, 5, 10 sessions: share in the same direction, median and mean in normal days, against matched ordinary days of the same market and vol level. Up and
   down moves apart; |z| 2 to 3, 3 to 4, above 4 apart.
2. PATH: within 10 sessions, share that touches back to the pre-move close (full retrace), half-way back, and one more normal day in the same direction; which comes first; median
   days to each. Compare with a random walk of the same volatility: a touch rate means nothing without it.
3. VOLATILITY: realised vol of the next 5, 10, 21 sessions against (a) the 21 before, (b) implied on the day of the move where a free index exists (VIX, VXN, MOVE, OVX, GVZ,
   FX vol indices). When was it right to buy after the move and when to sell?
4. WHAT KIND OF MOVE, by facts known that evening: (i) on a scheduled release or central bank day; (ii) no scheduled event; (iii) policy or official action, from a dated public list;
   (iv) shared by at least five linked markets, or alone; (v) breaks a 52-week extreme, or runs against the 50-day trend; (vi) month-end, quarter-end, expiry, thin holiday
   session; (vii) closes at the day's extreme, or gives back half of the range.
5. STATE: vol regime (VIX, MOVE, FX vol against one-year medians), trend (50-day), and for currencies whether carry favoured the move. One at a time, no three-way cells.
6. MANAGED CURRENCIES (CNH, INR, IDR, MYR, SGD, TWD, KRW, PHP, THB): does the authority lean against it? Fade share against free floaters.

## Then
- By market: one line each, "after a big up day" and "after a big down day": continues, fades or nothing, n, grade.
- The five strongest "don't": things traders commonly do after a big move that did not pay (buying the dip in X, chasing Y, selling vol the same evening).
- A same-size loss comparison: the worst path for someone who fades and for someone who follows, median and worst tenth.

## Today
`today.json`: every market with a big day in the last 5 sessions to its last close: date, z, kind (from 4), nearest past cases with dates, what followed, touch odds for full
retrace and for one more normal day within 10 sessions, against random walk.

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
One draft PR on branch `astra/c25-after-big-move-20261226`, files only under `research/c25/`:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
