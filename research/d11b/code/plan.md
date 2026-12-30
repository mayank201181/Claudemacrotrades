# D11b | Confirmation protocol

This confirms topic 2 selected from nine topics in D11. No trade conclusion.
The governing [brief](../../../astra_tasks/D11b_treasury_short_confirm_2026-12-25.md)
has SHA-256 `b092c90d7c7e8de64b3b0aafa7dca4c16232c4b3dc7c7da7861666d189370cc9`.
This file and the analysis are committed before the first result. Input coverage,
contract overlaps and the published D11 code and ledger can be checked first.

## Frozen rule

CFTC Traders in Financial Futures, futures only, CBOT 10-year note 043602.
Divide outright leveraged-fund longs less shorts by the same report's open
interest. Require a negative share strictly below **every** preceding report
in the open three-calendar-year interval on position dates. Skip a record if
there was any such record in the prior 12 report weeks, including records
previously skipped. Count distinct weeks, including both observations where
reports became twice weekly. Require a full lookback. No record is inferred
before the first full lookback. Align to actual New York publication dates,
including holidays and shutdowns. Enter at the ZN settlement on publication
day. A hit means strictly lower at the tenth following settlement. D11 gave
7/8 versus 416/817. No tuning or revision of this rule.

## Conventions fixed before testing

1. Replay D11, then use the adjusted series for both publication and strictly
   next-session entries. Count ten further settlements from each entry.
   Missing same-date yield or publication marks stay missing. Use the next
   entry for all diagnostics and grading. The price statistic is ZN points.
   The cutoff is the 24 December 2026 close.
2. Use the June 2006 backfill for early 10y and apply the identical signal
   to 042601, 044601, 043607, 020601 and 020604, starting after three full
   years per contract. November 30, 2010 positions released December 3 belong
   to D11. The early reconstruction is retrospective. Use legacy CBOT
   publication stamps before weekly TFF existed and the actual TFF clock
   thereafter. Separately flag everything before the backfill went public.
   Keep the frozen ZN response across contracts, and also check each
   triggering future's own direction over the same sessions. No raw roll
   gaps. Leave uncertain own-future windows unscored. Sort by first tradable
   entry, then publication, then the brief's contract order. Chain dates
   within ten sessions and retain the earliest observation per component.
   Show the full pool and exclude entire components touching D11 within ten
   sessions for the independent confirmation count and grade. Temporal
   separation alone cannot establish economic independence.
3. Match each original event to five non-record publication dates on the
   same side of the 200-session mean, nearest by Euclidean distance in
   standardised 5, 20 and 60-session point changes and distance to that mean.
   State ends at the last settlement strictly before publication. No control
   window may touch an original event within ten sessions. Match with
   replacement between events. Separately use all such same-year controls
   without the trend criteria. Compare event-weighted hit rates and median
   paired gaps against the local medians.
4. Circularly displace the entire calendar by the same number of settlement
   sessions. Include zero. Keep only complete, genuine, non-wrapping returns.
   Enumerate eligible offsets and run balanced seeded permutations of the
   complete sets until at least 10,000 draws. Report distinct offsets too.
   Count jointly a hit rate at least as high **and** a median no higher.
   For selection, let any of the six choices (net contracts or share, 5, 10
   or 20 sessions) clear **both** fixed 10-session share thresholds in the
   same cell. Use a common shift, preserving dependence and fixed complete
   event counts in each cell. Repeat the single test for the fresh pools.
   No adjustment for the other eight topics is claimed.
5. All 2/3/4/5-year × 8/12/26-week × 1/3/5/10/15/20-session cells,
   plus each omission from the frozen events. Descriptive only.
6. Measure adverse highs and favourable lows from the next settlement,
   zero-floored, over the following ten bars. Simple average true range
   over 20 sessions through entry. Mark both on one bar as unordered.
7. Use same-report AM net/OI record highs, also showing outright highs.
   No AM gap filter. Timestamp scheduled FOMC decisions, headline CPI,
   payrolls and quarterly refunding statements. Flag same-direction daily
   changes over half the net move. This measures concentration, not causality.
8. Use integer cross-products for strict thresholds at 21 December OI.
   Roll off the extreme on its third anniversary. Hold the observed history
   fixed apart from expiry and assume no intervening more extreme reports.

The grade follows the brief. Entry holds if the next hit rate exceeds half
and the all-release base with a negative median. A majority and negative
median in the unshared fresh ZN pool confirm direction. A minority with
positive median reverses it (D). A tie, no evidence or weaker entry is C.
For A both unshared pooled and six-choice joint frequencies must be below
5%, the hit rate must beat matched days, and the median paired point gap
must be negative. B requires entry and direction with at least one other
gate missed. No trade lean.
