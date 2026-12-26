# C29 Currency flows with a known date: which ones move the price, and when (Sun 27 Dec 2026)

## The question
Which currency flows with a KNOWN DATE have really moved Asian and G10 currencies, by how much, and how many days before the date does the move begin? The reader cares most about flows of the
coming weeks.

## Build the event list first, dated from public sources (company filings, exchanges, central banks, ministries), with the day the date became public
1. DIVIDENDS PAID TO FOREIGNERS: Korea (April, and quarterly payers), Taiwan (July to October, TSMC quarterly pay days), Indonesia (April to July, and interim), India (July to September), Thailand, Malaysia,
   Japan (June, December). Use total cash and foreign share where published, else the largest 10 payers.
2. INDEX REVIEWS: MSCI, FTSE (shares and WGBI, JPM GBI-EM bond inclusion phases): effective days with published flow estimates.
3. CROSS-BORDER TAKEOVERS above 5 bn dollars since 2005: announcement, financing, closing. Which currency was bought? Does it move between announcement and closing, or never?
4. TAX AND CORPORATE DATES: India advance tax, Brazil and Mexico year-end remittances, US tax dates, Japanese fiscal year-end, Australian superannuation quarter-end, Korean national pension hedging changes.
5. HOLIDAY AND TRAVEL FLOWS: Lunar New Year (CNH, KRW, TWD, SGD), Hajj (IDR, MYR), Diwali and gold imports (INR), Christmas remittances (PHP, INR, MXN).
6. MONTH-END AND QUARTER-END hedge rebalancing, by the sign of the month's equity return (known a day before). The best documented; use it to check that the method works.
7. OFFICIAL FLOWS: large sovereign bond redemptions and coupons to foreigners, IMF and swap repayments, announced intervention programmes (PBoC, Norges Bank's daily purchases, SNB).

## Primary tests
- Move against the dollar AND against the currency's nearest peers (so that a dollar move is not taken for a flow), in the 10, 5 and 2 sessions before, on the day, and 2, 5 and 10 after.
- Size: does the move grow with flow divided by normal daily turnover (BIS or central bank data)? From which size does it show at all? One curve over all flow types.
- TIMING: when does half of the move happen? Is it over before the date?
- SIGN: share of cases in the expected direction by flow type and by currency, with placebo dates in the same months of the same years.
- Is the effect smaller since 2015, when the flows became better known?

## Then
- RANKING of flow types: works, works only above a size, does not work. For each: expected move, best entry and exit relative to the date, n, worst case.
- "Everybody says it, the data do not show it": the popular flow stories that fail.

## Coming flows
`upcoming.csv`: every flow with a known public date from 28 Dec 2026 to 27 Feb 2027 that you can source, with amount, foreign share, turnover multiple, source link, and what past flows of that type and size did.
Never guess an amount: write "not published". `today.json` holds the ten largest by turnover multiple.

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
One draft PR on branch `astra/c29-known-flows-20261227`, files only under `research/c29/`:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
