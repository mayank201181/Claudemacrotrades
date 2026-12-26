# C26 Big overnight moves and who is late in Asia (Sat 26 Dec 2026)

## The question
The reader sits in Singapore and wakes up to a big move made in New York or Europe. How much of it is already in the Asian open, what is left to trade during the Asian day, and which
linked market is late? Then the reverse: does a big Asian day carry into Europe and New York?

## Primary tests
1. OVERNIGHT TO ASIA. Source moves (big days, |z| of 2 or more, New York session): US 2y and 10y, S&P 500, SOX, Nasdaq 100, DXY, Brent, gold, copper, VIX. Targets: Nikkei, TOPIX,
   KOSPI, TAIEX, Hang Seng, CSI 300, Nifty, ASX 200, STI; USD against JPY, KRW, TWD, CNH, INR, IDR, THB, SGD, MYR, PHP, AUD; Japan and Australia 10y. For each pair split the
   response into (a) already done when the local market opens, (b) open to close, (c) the next session and the next five. Report share done at the open, and whether (b) goes on or fades.
2. SIZE FOR SIZE: expected response from past betas (rolling 250 sessions, known at the time). Residual at the open = over- or under-reaction. Does a large residual close during
   the Asian day, within 5 sessions, or never? WHICH SIDE MOVES when it closes: the late one or the first mover?
3. WHO IS HABITUALLY LATE: rank the targets by the share of the total five-session response that comes after the first open. Is the ranking the same through 2018 and 2019-2026?
4. ASIA TO THE WEST: big days in Nikkei, KOSPI, Hang Seng, CNH, JPY, Japan 10y made in Asian hours. Response of Bund, US 10y, S&P 500, DXY, AUD, copper in the following European and New York sessions.
5. BROKEN LINKS: days when the source made a big move and the target did not follow or went the other way. Does the target catch up, or is it telling the truth about the source?
   Split by the target's own local news day (release or central bank) or not.
6. STATE: same tests in high and low VIX and MOVE regimes, and with equity-bond correlation (60 sessions) positive or negative. One at a time.

## Data care
Session times decide this study. For FX use hourly or finer data (Dukascopy) to mark 17:00 New York, 08:00 and 17:00 Singapore; where only daily bars exist say so and leave the pair out of the
intraday split. Onshore KRW, TWD, INR, IDR trade in local hours: use the local open where a source exists, never a close that already contains the move. Local holidays: carry the source move
to the first open session and mark it.

## Today
`today.json`: from the last New York close before you run: which source moves were big in the last 5 sessions, the usual response of each target, what it has done, the gap in normal days, and what past gaps
of that size did. An empty list is a fine answer in a holiday week.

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
One draft PR on branch `astra/c26-overnight-asia-20261226`, files only under `research/c26/`:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
