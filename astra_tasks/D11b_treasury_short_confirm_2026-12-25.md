# D11b confirm run: do Treasury futures fall after a record leveraged-fund short? (Fri 25 Dec 2026)

One question, at most 3 agents in total, hard stop 60 minutes. Usage is SHORT: no side studies. Public data only (environment
allowlist plus `codex-inputs`). Reuse `research/d11/code` from branch `astra/d11-daily-20261225` (draft PR #995), topic 2.
This is a confirmation of an idea found in a scan of nine topics. State that at the top. Give no trade lean.

## The frozen rule (do not change it)
- CFTC Traders in Financial Futures, futures only, 10-year note, code 043602. Leveraged funds' net contracts divided by that
  report's open interest is negative and strictly below every report in the preceding three calendar years. Skip it if
  another such record fell in the preceding 12 report weeks.
- Entry: the ZN settlement on the publication day. Use the actual publication date, including holiday and shutdown delays.
- Hit: ZN lower at the tenth following settlement. The scan gave 7/8 against 416/817 on all publication days.
Commit this rule and the analysis code before computing any result below.

## Tests, in this order
1. **Entry you could trade.** Repeat with entry at the next session's settlement, because the report comes out after the
   ZN settlement on publication day. Use a back-adjusted or same-contract ZN series, so a quarterly roll is never counted as a
   price move, and show the 10y yield change beside it.
2. **Fresh evidence.** The same frozen rule on data the scan did not use: (a) 10-year reports from June 2009 to
   November 2010 from the CFTC history that starts in June 2006; (b) 2-year (042601), 5-year (044601), Ultra 10-year
   (043607), bond (020601) and Ultra bond (020604) futures. Show each separately, then a pooled figure that counts one date
   once when several contracts trigger within ten sessions. Say how many independent episodes there really are.
3. **Is it only trend?** Funds add shorts when prices fall, and prices fell for much of 2021-2026. Compare each event with
   non-event publication days matched on the prior 5, 20 and 60-session ZN moves and on the 200-day mean, and with
   non-event days in the same calendar year.
4. **Chance.** Shift the whole event calendar in time at least 10,000 times, keeping the spacing between events, and
   give the share of shifts with a hit rate and a median move at least as strong. Then repeat it allowing for the choices the scan
   made: contracts or share of open interest, and horizons of 5, 10 and 20 sessions. Report both figures.
5. **Fragility.** Lookbacks of 2, 3, 4 and 5 years; quiet gaps of 8, 12 and 26 weeks; horizons of 1, 3, 5, 10, 15 and 20
   sessions; leave one event out. One table. These describe the rule and must not be used to pick a better one.
6. **The path.** For every event: worst adverse move (ZN up) and best favourable move within ten sessions, in points and
   as multiples of 20-day average true range, and which came first of one ATR up or one ATR down.
7. **Why.** Were asset managers at a record long at the same time (cash-futures basis trade), and what was the main scheduled
   news in the ten sessions (FOMC, CPI, payrolls, refunding)? If one release explains most of an event's move, say so.
8. **Distance to a trigger now.** From the report for Mon 21 Dec 2026: the net short in contracts, at today's open interest, that
   would set a new three-year record, how far away it is, and the date when the current three-year extreme drops out of the
   lookback window, with the threshold that applies after that.

## Grade
- A: tradable entry holds, fresh evidence agrees in direction with a pooled chance figure under 5%, it beats the trend-matched days, and
  the search-adjusted chance figure is under 5%.
- B: tradable entry holds and fresh evidence agrees, but one of the chance or trend tests fails.
- C: anything weaker. D: the direction reverses on fresh evidence.
For every failed test write in plain words what looked good, the number that broke it, and what still speaks for the idea.

## Output
One draft PR on branch `astra/d11b-treasury-short-20261225`, files only under `research/d11b/`: `result.md` (grade and three-line
answer first, then the tables), `codex_research.json` (one item with {topic, headline, n, base_rate, caveat, assets, as_of,
why_rejected, grade}), one chart, the event ledger as CSV and the code. Do NOT mark ready, merge, push to main or
any data branch, run SQL, or ask for any login or key.
