# C32 Stretched curves, spreads and links across rates, energy, metals and equities (Sun 27 Dec 2026)

## The question
Curves, spreads and links between markets, not single prices: when one of them is stretched or snaps, what follows? The reader trades G3 rates, energy curves, gold, equity indices and Asian markets. Aim at things
a Watch page could show tomorrow morning in one line with a count.

## Primary tests (daily, longest clean history)
1. YIELD CURVES: 2s5s, 2s10s, 5s30s and 2s5s10s butterflies for the US, Germany, UK, Japan, Australia; and US minus Germany, US minus Japan, France, Italy and Spain minus Germany at 10 years. Move of two normal days or
   more over 1, 5 and 20 sessions, and level at the edge of its own 1, 5 and 10 years. Bull and bear steepening and flattening apart. What follows for the curve, for bonds outright, for equities, for the dollar?
2. AFTER AUCTIONS: US 10y and 30y, Japan 10y, 20y, 30y and 40y, Germany and UK 10y and 30y: tail or bid-cover far from its past year. How long does the effect last, and does the concession before it predict it?
3. ENERGY: front minus twelfth month in Brent, WTI, natural gas and TTF where contract history is free; Brent minus WTI; TTF minus US gas; crack spreads. After a jump into backwardation or a collapse, spot or curve: which corrects?
4. METALS: gold against real yields and the dollar, gold-silver, copper-gold. When the usual link breaks for 20 sessions or more, who comes back?
5. EQUITY LINKS: SOX against S&P 500, KOSPI and TAIEX against SOX, HSCEI against CSI 300, equal weight against cap weight, Europe banks against Bund curve. Gap of two normal months: catch-up or a true split?
6. STOCK-BOND LINK: 60-session correlation crossing zero; days when stocks, bonds and gold all fall by more than one normal day. What came in the next 5 and 20 sessions?
7. CREDIT AND VOL: high yield spread and VIX moving in opposite directions; MOVE high with VIX low. Which one was right?

## Also deliver, for the tab
`watch_candidates.json`: today's stretched curves, spreads and links with the count of like cases, dates, median outcome after 5 and 20 sessions beside the normal outcome, grade, and ONE plain sentence. And
`rejected.md`: the famous ones that did not hold (for example gold-silver ratio, copper-gold and yields), with the number that broke each.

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
One draft PR on branch `astra/c32-curves-links-20261227`, files only under `research/c32/`, with the files named above and:
`verdict.md` (five-line answer first, at most 200 lines), `frozen.md`, `prior_research.csv`, `tests.csv`, `thin.csv`, `today.json`, `completeness.md` (one row per item above:
done / partial / not done and why), three charts, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}; headline = one
or two plain sentences that stand alone), and the code with tests. CSV files hold dates, z and counts, no raw price series.
Before finishing, a separate agent recomputes five headline numbers from raw data without reading the first code; differences go into `completeness.md`.
Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
