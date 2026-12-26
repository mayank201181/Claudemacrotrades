# C31 What followed such flows in Asia (Sun 27 Dec 2026)

## The question
The dashboard's Asia flows tab says who bought and sold, how much, and how rare that is. It does not say what followed. Give every line a history: what the currency, the share index and the bond
market did before, during and after such flows. A flow that did NOT move the price is a full finding: say how large it was and who took the other side.

## Data
Branch `asiaflows-data`, files `asiaflows_state.json` (daily and weekly history) and `asiaflows_summary.txt` (series names, units, start dates, gaps). Also the Ministry of Finance of Japan weekly flows
since 2005, Bank of Korea monthly balance of payments, Taiwan and India official monthly data. Check ten values against the official source first.

## Primary tests
1. PER LINE: 1, 5, 20 and 60-day sums, percentile in its own past. After the top and bottom 5% and 10%: currency, index, 10-year yield over the next 1, 5, 10, 20 sessions, against matched days
   with the same price move but an ordinary flow. The match matters: foreigners sell when prices fall, and that alone is no signal.
2. STREAKS: 5, 10, 15 and more days of one-way flow. How do they end? What does the first day against the streak mean?
3. DIVERGENCE: heavy foreign selling while the currency holds or rises (hedge ratios, exporters, dividends, central bank), and the reverse. Which side gives way, and when?
4. WHO IS ON THE OTHER SIDE: foreigners against retail and institutions in Korea; does it matter who absorbs?
5. JOINT FLOWS: Korea and Taiwan together; all of Asia; Japanese buying of foreign bonds against US and French yields and USDJPY.
6. KNOWN DATES: dividend season, MSCI days, holiday closures. Take them out, and show what they add.
7. CURRENCY SHARE: percent move in the currency per 1 bn US dollars of net flow, by year. Has the link weakened, and since when?

## Also deliver, for the tab
`flows_stats.json`: per line, today's 1, 5, 20 and 60-day sums, percentile, number of past cases at least as large, their dates (up to 30), median move and share up for currency, index and yield after 5 and
20 sessions, normal values beside them, and ONE plain sentence. Under 300 KB. Plus `build_flows_stats.py` that rebuilds it from the state file alone plus public prices, with tests.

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
One draft PR on branch `astra/c31-asia-flows-20261227`, files only under `research/c31/`, with the files named above and:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
