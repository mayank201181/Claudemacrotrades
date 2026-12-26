# C33 When this kind of news hit before: a shock library (Sun 27 Dec 2026)

## The question
A morning themes page tells the reader what happened. It should also say: when this KIND of news hit before, what moved at once, what moved late, and what faded. Build that library.

## Twelve kinds of shock
(1) oil supply attack or closure; (2) ceasefire or supply returns; (3) hot US inflation print; (4) weak US jobs report; (5) hawkish and (6) dovish surprise by Fed, ECB, BoJ or BoE; (7) long-end bond selloff on fiscal
worry (US, UK, Japan, France); (8) semiconductor or AI rout led by one company's news; (9) US tariff or export-control step against China, and (10) truce or easing; (11) Chinese stimulus or property and credit shock; (12) currency
intervention or a rule change in Asia (KRW, INR, IDR, TWD, MYR, CNH, JPY).

## Build
- First look at what exists: `scripts/event_library/` and `supabase/` (event library), branches `event-analogs-data` and `events-data`. Reuse dates, do not repeat their questions; say in `verdict.md` what this adds.
- At least 15 dated cases for each kind from 2005 to 2026 from public dated sources, chosen by the NEWS, never by the market move that followed: write the rule for including a case in `frozen.md` first, then `events.csv`
  (date and hour in UTC, kind, one sentence, source link, scheduled or not, how expected it was). For data and central banks use the surprise against consensus, or against pricing.
- Windows: the first hour where intraday data exist, that day's close, next session, 5 and 20 sessions. For data and central bank events lead with the short windows; the longer ones are background.

## Primary tests
1. For each kind and each market of the list: median move in normal days, share in the expected direction, against matched days. Which three markets react most surely? Which one that everybody watches does not?
2. LATE MARKETS: which part of the 5-session move came after the first close? Name the late ones and check them on 2019-2026.
3. FADES: which first reactions had turned back by half within 5 sessions?
4. STATE: does the reaction differ when the same news is the second or third of its kind within 20 sessions (tired news), when positioning is extreme (CFTC), or when stock-bond correlation is positive?
5. SECOND ROUND: how often does the kind bring another of its kind, or a policy answer, within 20 sessions?

## Also deliver, for the page
`shock_cards.json`: per kind: cases, three surest markets with median move and hit rate, latest three cases with dates, late markets, what usually fades, what cancels it, ONE plain sentence a trader would not have guessed (or "nothing
beyond the obvious"). `match_shock.py`: takes a one-line description or a kind and returns the card and the closest five cases. With tests, no model calls, no keys.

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
One draft PR on branch `astra/c33-shock-library-20261227`, files only under `research/c33/`, with the files named above and:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
