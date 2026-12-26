# C27 Strict test: EURAUD over the year turn; and JGBs after BoJ purchase cuts (Sat 26 Dec 2026)

Coordinating agent: at most 6 agents, hard stop 75 minutes. Public data only (environment allowlist plus `codex-inputs`), dated sources, no trade advice. Folder `research/c27/`, branch
`astra/c27-euraud-jgb-20261226`. Freeze rules and code in `frozen.md` before scoring anything new.

## 1. EURAUD lower from the first full close after Christmas to 8 January
Seen AFTER the fact in C18 (branch astra/c18-layered-dollar-20261226): 15 of 20 turns lower from 2005, median -0.58%, against 53% in ordinary eight-session windows. Treat 2005-25 as spent. Judge it on:
- fresh years: 1985-2004 with the Deutschmark or ECU as the euro's predecessor, dated fixings, each clock labelled; fresh pairs with the same story: EURNZD, AUDCHF, NZDCHF, GBPAUD, EURCAD, EURNOK (which
  belong to "growth currencies beat European funders", which do not);
- the same rule at every other month-end and quarter-end (entry three sessions before, exit five after), nested families kept apart; entry a day earlier or later, exit 5 to 12 January;
- both legs and both halves of the window apart (split at 31 Dec); what it is after taking out equities, metals and China moves over the same days: is it only equity beta?
- prior research first (at most five sources): turn-of-year, January risk seasonality, commodity-currency seasonality, Australian summer liquidity. Mechanism, or "story unknown";
- today's state: S&P 500, DXY and US 10y against 50-day means, VIX against its one-year median, curve, EURAUD's own 1-week and 1-month move, CFTC positions; the nearest past turns with outcomes, thin cells shown
  with counts and dates. Does the current regime help or hurt?
- path: median and worst adverse move, first touch of one expected move either way, carry and cost, how much of the move was gone by 31 Dec;
- shuffled-date placebo that repeats the search over all 45 G10 crosses (how often does the BEST cross look this good by chance?), 10% false-discovery cut. Grade A to D: A = passes on fresh data and the search
  placebo; B = one of them; C = description only; D = reverses on fresh data.

## 2. JGBs after the BoJ cut its planned purchases
- Build a dated list of quarterly (monthly before 2021) purchase schedules and mid-quarter cuts since 2016 from dated public sources; the BoJ site may be blocked, then use dated news and say so. Yields: `codex-inputs`
  jp/mof_jgb_yields.csv (daily, 1974 on) and dated futures.
- Expected or not? Sort by what was expected in the press beforehand. Reaction the same day and the next session, at most two sessions: 5y, 10y, 20y, 30y, 10s30s, USDJPY, beside ordinary quarter-ends.
- The first-quarter 2027 schedule takes monthly buying to about 2.1tn yen from 2.3tn. What did cuts of that size do, by maturity? Thin cases welcome with counts and dates.

## Output
`verdict.md` (five-line answer first; plain sentences that stand alone; what an experienced macro trader would not have guessed), `frozen.md`, `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of,
grade, why_rejected}), `completeness.md` (one row per item: done / partial / not done and why), two charts, tables as CSV, code. One draft PR. Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask
for a login or key.
