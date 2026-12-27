# C54 Asian currency rules: what the currency does when an authority changes a rule instead of trading (Sun 27 Dec 2026)

## The question
C51 (draft PR #1178, `research/c51/`) tested announced purchases and sales with a size. Asian authorities more often change a RULE: how much foreign currency banks must lock up, what a forward costs, what exporters must convert, a dollar window
for oil importers, a hedge or swap line for the state pension fund, a limit on positions. After such a notice, does the dollar pair turn, pause or carry on, for how long, and does it matter whether the rule leans against the trend of the last months?

## Tests, in this order
1. THE LIST FIRST, before any price: every announced rule change since 2005 meant to move or steady the currency, or that plainly shifts demand for foreign currency, from the original notice. China (reserve ratio on foreign currency deposits,
   risk reserve on forwards, macro-prudential factors, bond and equity channel quotas), India (oil company dollar window, deposit schemes with a cheap swap, position limits of banks, export proceeds rules, foreign debt limits), Indonesia (export proceeds
   retention, purchase thresholds for dollars, underlying documents), Korea (pension fund swap line and hedge, forward position limits of banks, foreign currency liquidity ratio), Malaysia (export conversion, state companies' repatriation),
   Thailand (repatriation limits, non-resident accounts), Philippines, Taiwan (forward and position limits), Hong Kong (none expected; say so). `rules.csv`, one row each: day and hour of the news, first effective day, what changed from what to what, stated or
   plain direction for the local currency, official size if one is given, surprise or announced, link, the sentence with the terms. A rule whose direction is not clear from the text stays in the list and out of the tests.
2. WINDOWS: news day; next 5, 20 and 60 sessions. In the direction the rule intends. Main dollar pair (USDCNH for China, with USDCNY beside it) and against an equal basket of the other Asian pairs of that date. In basis points and normal days, net of cost.
3. THE STATE BEFORE IT, fixed before prices: with or against the pair's 60-session trend; distance from the one-year high or low; the dollar index up or down over 20 sessions; first step of a series or a repeat; alone or in the same week as spot intervention or a rate change.
   Matched days: same pair, same trend state, no rule change within 20 sessions.
4. BY TYPE: lock-up and cost rules, exporter conversion rules, dollar windows and swap lines, pension hedges, position limits. Which type was followed by a turn, and how often did the authority need a second step within 60 sessions?
5. VOLATILITY: realised volatility of the 20 sessions after against the 20 before, and against matched days. Implied volatility only if a free dated source has it.
6. TODAY: the changes of the last six months still in force (among them China's foreign currency deposit ratio of November 2026, India's oil company window of October 2026, Korea's pension hedge and swap extension of 24 December 2026; check each at the source and
   correct this text if it is wrong), sessions since each, what the pair has done, and what past cases of the same type and state did over the same number of sessions.

## A useful answer
What a holder of the dollar pair should expect in the week, month and quarter after such a notice, and in which state the rule was simply run over. "The trend carried on" is a full answer. No trade advice.

## Shared rules
- Coordinating agent: at most 40 agents, hard stop 5 hours; finish earlier if done. Public data only (environment allowlist plus branch `codex-inputs`). The original public notices of the authorities named here may be read through Exa web search, without any change to the network setting.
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
One draft PR on branch `astra/c54-asia-fx-rules-20261227`, files only under `research/c54/`: `rules.csv`, `verdict.md` (five-line answer first, at most 150 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `cases.csv`, `thin.csv`, `today.json`, `completeness.md`
(one row per item above: done / partial / not done and why), two charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one or two plain sentences that stand alone), and the code with tests.
CSV files hold dates, z and counts, no raw price series. A separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
