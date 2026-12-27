# C51 Announced central bank and state currency programmes: does the currency move on the news, before the start, or during it? (Sun 27 Dec 2026)

## The question
On 16 December 2026 the Riksbank said it will sell foreign currency for kronor from 1 February 2027, 16 to 26 billion kronor a month for four to six months, and from August let hedges of about 9 billion kronor a month run off
until June 2028 (press release "Riksbanken beslutar att finansiera en del av valutareserven med valutalån via Riksgälden", riksbank.se, 2026-12-16; read it first and correct this text if it says otherwise). The bank expects the effect on
the krona to be small. When a central bank or a state announces the size and the start day of its currency sales or purchases, is there anything left for the currency after the news, and at which stage?

## Tests, in this order
1. THE LIST FIRST, before any price: every programme since 1999 that was ANNOUNCED with a start day and a size or pace, from the original notice. Look at least at: Riksbank (2020-2022 krona sales, the hedging of the reserves from
   September 2023, reserve purchases earlier), Norges Bank (monthly notices of daily purchases and sales, each change of direction or of size by half or more), the Swiss National Bank, the Reserve Bank of New Zealand, the Reserve
   Bank of Australia, Bank of Israel (2008 on, 2021 programme, 2023 sales), Czech National Bank (sale of reserve income), Bank of England and Treasury (gold and reserves), Brazil, Mexico, Chile (2019, 2021, 2022), Colombia, Peru, Russia
   (budget rule), Hungary, Poland, Romania, Turkey, India (dollar swaps), Korea's pension swap, Japan's pension fund. For each: day and hour of the news, first day, end, sum, pace, stated motive, pace as a share of daily turnover in
   that year's BIS survey (spot plus outright forwards), whether it was expected, whether stopped early. `programmes.csv`, one row each, with the link and the sentence that carries the terms.
2. FOUR STAGES for each: news day; news to the day before the start; first 20 sessions; the rest. Move of the currency on its main pair and against a basket of like currencies (SEK against NOK and EUR, NOK against SEK and EUR and
   Brent), in basis points and in normal days, in the direction of the programme. Median, mean, count right, worst path.
3. THE SWEDISH 2023 CASE in full: what the krona did from the news to the start and month by month, against euro, dollar and Norwegian krone, beside the rate gap with Germany and world equities, and how much was actually sold in each month.
4. WHAT DECIDES IT: pace against turnover, surprise, position of speculators before the news, trend of the currency in the three months before, sales alongside or against monetary policy. Description, not a fitted model.
5. NORWAY, where there is a notice nearly every month: does a change in the daily amount move EURNOK on the notice day, and in the month? This is the only large sample, so give it proper matched days and costs.
6. TODAY: what EURSEK, USDSEK and NOKSEK did since 16 December 2026, how that compares with the list at the same number of sessions, one- and three-month implied volatility and risk reversals if a free dated source has them,
   and the dates still to come (first weekly report of the sales, Riksbank meetings, Egetis payments of 29 December and 22 January).

## A useful answer
Three lines a macro PM can use: at which stage the move came, how large, and what would make a holder of the currency lose. "The news was the whole move" and "nothing measurable" are full answers. With about twenty programmes this is
a set of cases, not proof. No trade advice.

## Shared rules
- Coordinating agent: at most 40 agents, hard stop 7 hours; finish earlier if done. Public data only (environment allowlist plus branch `codex-inputs`).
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
One draft PR on branch `astra/c51-official-fx-20261227`, files only under `research/c51/`, with the files named above and:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
