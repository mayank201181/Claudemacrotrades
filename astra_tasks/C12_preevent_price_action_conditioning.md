# C12 Pre-event price action: does the run-up explain the reaction? (17 Dec 2026)

Coordinating agent: fan out subagents freely (up to 120 in total). Hard stop 8 hours.
SCAN FIRST: describe, compare, tabulate and chart. No out-of-sample, holdout or multiple-testing machinery; never call a
split an edge. The PM uses this to sharpen a discretionary read, so give hit rates with n and the honest caveat.
Public data only (environment allowlist plus the `codex-inputs` branch). Every number from a dated source you fetched.
If a source is blocked, list it under "Sources wanted"; never work around a block. Print the exact window (start rule,
end rule, horizon) beside every figure.

## Why
D03 (PR #671, `research/d03/`) found home FX fell after priced central-bank hikes (e.g. GBP/USD 12/15 after BoE hikes
priced >=70%). A quick split by the claimant showed the BoE result held mainly when GBP/USD had RISEN in the week before
the meeting (10/11 fell) and was a coin flip when it had already fallen (5/9). The question: how much of any
post-event reaction is explained by the price action going into the event?

## Event set
Reuse `research/d03/code/t1_events.csv` (hikes) and extend to EVERY scheduled decision since 2000 for BoE, ECB, Fed,
BoJ, RBA, BoC, RBNZ (hikes, holds, cuts), with prior-day pricing (OIS/futures/money-market proxy, as D03 did) and the
surprise = delivered minus priced in bp. Also include the C03 release events (`research/c03/`, branch
astra/c03-reaction-table) for CPI, payrolls/labour and GDP where the reaction data already exist.

## Pre-event state (all measured to the last close BEFORE the event; never use post-event data)
1. Home FX vs USD return over 1 week, 1 month, 3 months, and its z-score vs its own 1-year history of such moves.
2. Trend: above/below the 50- and 200-day mean; 20-day momentum sign; distance from 52-week high/low.
3. Front end: 2y yield change over 1 week and 1 month; change in priced bp for this meeting over the prior week
   (repricing into the event).
4. Positioning: CFTC leveraged-funds net (TFF) for the currency, percentile in its own 3-year history, and the weekly
   change, using the report available before the event (Tuesday positions, released Friday).
5. Realised vol 20-day vs 1-year median; DXY 1-week move (to separate a USD move from a home-currency move).

## Outputs
Branch `astra/c12-preevent`, draft PR, files only under `research/c12/`:
- `study.md` (answer first, two pages): for each bank and for all banks pooled, the post-event home-FX reaction
  (prior close to day 0, +1, +5, same 17:00 New York convention as D03) split by each pre-event state above, hit rates
  with n, medians, worst cases. Rank which pre-event features separate outcomes most (simple spread in hit rate and
  median, plus a shallow decision tree or logistic fit shown descriptively, in-sample, clearly labelled as such).
- "Similar setups": for the next scheduled decisions (BoJ 18 Dec 2026; then the next ECB, Fed, RBA, BoC, RBNZ, BoE) and
  for tonight's BoE 17 Dec, the 10 nearest past events by pre-event state (standardised distance across items 1-5 plus
  pricing and surprise sign) with dates and what happened after. Show tonight's BoE pre-event state explicitly.
- `events.csv` (one row per event with all pre-event features and outcomes), `splits.csv`, `nearest.csv`,
  `today.json` (list of {event, date, pre_state, nearest_hit_rate, n, caveat, as_of}), charts under `charts/`,
  code under `code/`, `definitions.md` written before any outcome is joined.
- Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
