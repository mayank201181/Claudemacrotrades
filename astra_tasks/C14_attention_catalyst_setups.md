# C14 Potential trades: attention extremes plus a catalyst (18 Dec 2026)

Coordinating agent: fan out subagents freely (up to 120 in total). Hard stop 8 hours.
SCAN FIRST: describe, compare, tabulate. No holdout gates or multiple-testing machinery; never call a split an edge.
The PM uses this as a prompt for his own judgment, not as a system. Every figure carries n, the baseline and the
honest caveat. Public data only (environment allowlist, the public `*-data` branches and the `codex-inputs` branch).
If a source is blocked, list it under "Sources wanted"; never work around a block. This repo is PUBLIC: no
positions, no trade data, no desk views.

## Why
C11 scores every dashboard row as "unusual vs its own history" (`attention/score.py`); the desk list is
`attention-data/desk_attention.json` (top 50, Attention tab `site/attention.js`). C13 (`research/c13/study.md`,
`attention/forward.py`) found that, unconditionally, 98% of 1,422 row type x band x horizon comparisons show no
directional follow-through. The PM agrees: an extreme on its own is not a trade. The value is an extreme PLUS a
catalyst. He wants each top-50 row checked for these catalysts, shown as "potential trades" with the catalyst named,
and the Takeaways to use it.

## Catalysts to tag on every desk row (top 50) and every big reading CHANGE
1. CB meeting within the next 10 sessions for that asset's central bank; FOMC counts for every USD pair, US asset and
   global risk row. Include known big CB speeches (chair/governor) where a public calendar lists them.
2. CB-relevant data within 10 sessions: only releases that central bank targets or cites (CPI/core, labour report,
   wages, GDP where it matters; e.g. Australia monthly/quarterly CPI for AUD and ACGB rows). Source: the event library
   (`scripts/event_library/`, the 2027 calendar, dash event tables on public branches) and research/c03 if present.
3. Seasonality shift: the seasonality digest (`seasonality/`) says the next 1-2 weeks' seasonal sign or strength
   differs from the last 1-2 weeks', or runs against the extreme (year-end and first-January windows included).
4. Momentum turn against the extreme: price crosses back over its 5-day average (or the Trend tab TM1/momentum flags
   turn) in the direction opposite the extreme reading. Use the Trend/Technicals data as published.
5. Correlated or lagged turn: a correlated asset with the same-direction extreme (peers on the same tab, the equity
   index for an FX/rates row, the hybrid legs, the Drivers laggard scan `laggards.json`) has already turned (rule 4)
   while this one has not. Name the leader.
6. Reading change into an event: not at an extreme but a big change in the reading, e.g. CFTC net position flips sign
   or moves 2+ sd in 1-3 weeks, ahead of catalyst 1 or 2 (example from the PM: yen spec net flip long to short into
   BoJ).
7. Run-up pattern: the asset moved 1.5+ sd (20-day vol units) over the 5 sessions into the coming event in the same
   direction as the extreme ("buy the rumour, sell the fact").

## Conditional study (descriptive, reuse C13 events and code)
Branch `astra/c14-catalyst`. Using C13's event definitions (`research/c13/`, its branch `astra/c13-forward-research`
has the full event CSVs) and the same entries/horizons (2, 5, 10 sessions, sd units, MFE/MAE in signal direction):
- For each catalyst 1-7 (and the pairs 1+4, 2+4, 1+7, 3+4, 5+4), forward returns of extreme events WITH the catalyst
  vs the same row types WITHOUT it: n, mean, median, up/down counts, MFE/MAE, first-half/second-half.
- Event-run-up check (priority, the PM's BoE example): for every scheduled CB meeting 2005-2026 in the event library
  (G10 + major Asia), the asset's move in the 5 sessions BEFORE vs the 2/5/10 sessions AFTER, split by run-up size
  (terciles and 1.5+ sd). Did big run-ups reverse after the meeting, and does it differ hike/hold/cut or
  surprise/no surprise? Note: prior C12 work found the prior-week move barely matters overall (50.1% vs 50.7% falls,
  n=1,816) and a quick BoE split was 9/10 vs 6/11 (thin). Test whether size (1.5+ sd) changes that; report plainly
  if it does not.
- Mark n < 20 "thin". A combo that looks good on thin n is "watch", never a "setup".

## Deliverables
1. `research/c14/study.md` (answer first, two pages): which catalysts change what follows an extreme, with n and
   baseline; run-up result; caveats.
2. `attention/catalysts.py` + tests: given desk rows, an event calendar, seasonality, trend/momentum and peer rows,
   return per row `catalysts = [{"kind": 1-7 name, "when": date or null, "what": short text, "lead": peer id or null,
   "hist": {n, median_sd, up, down, read} or null}]`, using only published dashboard data. Wire it into the desk build
   (`attention/desk.py` / `.github/workflows/attention.yml`, before 06:40 SGT); write
   `attention-data/potential_trades.json` (rows with 1+ catalyst, ranked: catalyst count, then nearest date, then
   score) and `potential_trades.txt` (max 3,000 chars).
3. Site: an "Attention | Potential trades" sub-tab inside the Attention tab (`site/attention.js`, no new top-level tab).
   Columns: item and extreme (signal pill, score), catalysts as short chips with date ("BoE Thu", "AU CPI Wed",
   "seasonal flips", "5d MA turned", "SPX turned first", "CFTC flip", "run-up 1.8σ"), the conditional history
   ("with this catalyst: 5d median -0.4σ, 7↑ 15↓, n 22" or "thin"), and a plain "watch for" line (what would
   confirm). Never print a trade, entry, stop or size. Text via textContent only. Phone layout within width; extend
   `tests/c11_attention_browser.cjs`.
4. Desk pack: `scripts/deskpack/deskpack.py` adds section "B2 POTENTIAL TRADES (extreme + catalyst) · INPUT: judge,
   may card as a run-up or event trade with the catalyst named, do not reprint the list"; respect the 20-hour stale
   rule like section B. Update `docs/input_map.md` and the deskpack tests.
5. Fast tests pass: `tests/test_c11_*.py tests/test_c13_*.py`, new `tests/test_c14_*.py`, node c11/c13 tests.

Open draft PRs (research separate from live code; keep large CSVs on the research branch only, not in the PR).

## Addendum (PM, 18 Dec 01:37 SGT): the conditional backtest is the main deliverable
Run it in full, not as a side table: every extreme event (C13 bands 60-75 up to 99-100, plus reading-change events
under catalyst 6) x every catalyst alone (1-7), every pair, and "3 or more catalysts", at 2/5/10 sessions. Report
each cell beside (a) the same extremes WITHOUT that catalyst and (b) the unconditional baseline, with n, mean,
median, up/down, MFE/MAE, half-sample split. Answer first in `study.md`: does conditioning on a catalyst turn the
C13 "nothing" into a consistent direction anywhere, and in which direction (continuation or reversal of the extreme)?
Only catalysts knowable on the observation day count (no look-ahead on event dates added later or on outcomes).
