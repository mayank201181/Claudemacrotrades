# C58 | Specification before scoring

28 December 2026. Cut at 15:40 UTC for incoming information. Original request on
`699e4f8b448970fce8e8de798061e2d8bd52f152`, SHA-256
`43b5867eac0c6332c760389e19b69be650a8e50b8e05cd03683713f0cc2fe192`.
Prior verdicts and coverage reviewed. The wage and three-country patterns were
already known. Testing them on these dates is a replication, even with new controls.
C19 `eba8be1`, C20 `0f2aefc`, C21 `7c2d526`, C45 `c5eb9eb`,
inputs `7347b50`, FF `708acbc`. Reuse corrected calendars, first vintages, clocks
and price sources. Do not search again for the direction of the three headline prints.

## Observations

- Reference month for inputs, release year for scores. Warm up from 2007. Report
  2010–18, 2019–26, all, 2020–21, all and late excluding those two years.
  Pandemic exclusions remove scored dates, retaining what was then known.
  Estimate every scale, trend and conditional probability from earlier observations.
  No fitting on later years, no changing signs or cutoffs. Live probabilities
  describe analogues, with denominators and a benchmark. Use the inherited
  scripts' own calibrations only for their named outputs.
- First print minus own consensus, in native units. Prior first for changes.
  Exact prints separate, never hits. No co-release as a predictor. Require publication
  strictly before target, same reference month for the district and national
  cascade, adjacent observed months for changes. A date without a time needs an
  earlier day, conservatively bounded at local day end. No interpolation, later
  revisions, or model forecasts in a survey gap. Record exceptional clocks and
  unavailable panels. Prices and survey-month inputs stop before the target.
- A. Separate calendar snapshots, survey fields, vendor models and blanks. Require
  two dated pre-release quotes from the same provider. Use the earliest available
  within 14 days versus the last available before release. For last-week carry use
  the earliest in the last seven days versus that last quote. Count each release
  once per comparison, preferring the widest observed interval then latest finish.
  Strictly smaller absolute error wins. On changes, carry means the print goes
  strictly past the final quote in the direction of revision. No assumptions from
  previous-month fields or cross-vendor spreads.
- B. Replay C19's primary first-print pooled update and C20's late Chicago levels rule
  at their original polls, before and after Dallas. Hold other inputs fixed.
  Report the 6.5 scenario separately where unverified. Solve both Chicago boundaries
  at release precision. From 2007 report every covered month with falling activity
  or a negative activity surprise, rising production AND rising new orders. Count
  national changes and, separately, surprises on their own polls. Positive follows
  the internals, negative follows activity. Show overlap, zeros and missing dates.
- C. Each of M and S prices paid, orders and employment has at most two rules.
  Rule 1 takes the sign of the mean change sign across matching earlier district
  components and dated flash subindices, with zero votes retained. Require two
  reporters. Rule 2 for prices alone takes the sign of the equal vote on changes
  from prior month-end to last available survey-month close for oil, gasoline,
  copper and hot-rolled steel futures, minimum three. Label any missing leg.
  No inference from flash headline or a revised district history. Ties abstain.
  Use first prints against own polls wherever historical polls exist. For a series
  lacking polls report change only, in a distinct ledger. A correction for grading
  is 0.25 times the prior 60-observation surprise SD (at least 12), times vote sign.
- D1. Test the 20-weekday, fifteenth-outside condition against the rest **at that
  exact poll**, separately at 0.2 and 0.3. Down only, correction −0.05 pp.
  Compare against other same-poll dates with a one-sided Fisher test. Repeat for
  cents-based unrounded growth on the same issue, showing rounding-created and
  hidden shortfalls, plus December counts. Check reference-week boundaries.
- D2. Reapply first-to-first changes in the unemployed/labour force ratio to
  November's exact reconstructed rate. Show unconditional, falling survey-week
  initial, falling continuing, and both falling versus prior survey week, also both
  below own polls. Compare printed bins including tails and the poll. Score the
  conditional distribution against the expanding unconditional one on common
  dates (three-way Brier around the poll, at least 12 analogues). Isolate revisions
  of the previously published November number in December reports. Do not infer
  a seasonal-only counterfactual for unpublished December values.
- D3. Negative NFP and absolute error strictly above 75k. Bucket the prior three
  monthly first prints' mean below zero, 0–100k inclusive or above 100k. Split
  forecaster range at the prior median (12 minimum). If only cross-vendor ranges
  exist, show them explicitly as a separate proxy. Compare running frequency
  forecasts by Brier score. No new payroll direction. D4 separates source systems,
  survey reference weeks and claims reporting.
- E1. Use the sign of the mean sign of strictly earlier national first core
  changes (Spain, France, Germany), at least one genuine reading, for the euro
  core and services errors separately. Also show same-definition national services
  where dated. Never substitute a headline. E2 reproduces C45's positive
  three-country flag including the original monthly fallback, with an annual-only
  check. For EURUSD, EURGBP, EURJPY, EURCHF, Schatz and Bund or dated proxies,
  test the first hour, same close and next close. Compare with nearest earlier
  non-unanimous euro flash (same era, prefer same euro headline side), before
  and since 2022, and remove any USD FF announcement in [0,60 minutes).
  Check net of one pip or 0.01 futures point per round trip. Flag concentrated
  effects. Do not choose a cross or a subsample by its score.

## F | Price response

1. Include Chicago, Dallas, ISMs and components, ADP, JOLTS, payrolls, wages,
   unemployment, national CPI, states and euro flash where an own poll exists.
   Use small (0 to <0.5), medium (0.5 to <1), large (≥1) absolute surprise
   in prior 60-release SDs, 12 minimum. Separate beats, misses and exacts.
   Prioritise TU, TY, DX and ES or cash SPX when open, spot EURUSD and USDJPY.
   Keep cash rates, DXY, CFD, German futures and noon yields distinct. Measure
   from last completed pre-release bar to +5, +15, +30, +60, local same and next
   close, at most two sessions inclusive. C19/C21 New York closes 15:00 for
   Treasury and DX futures, 16:00 stocks, 17:00 spot and cash DXY. C45 German
   futures 22:00 local or dated settlement, Bund proxy 17:15. Daily rates run
   from prior mark, labelled separately. No synthetic intraday cash history.
   Control is the nearest prior weekday within ten days at the same local clock
   free of medium/high FF news for the relevant currency from −60 to +59 minutes.
2. Last completed FOMC raised its target, US10 above prior 50 closes' mean,
   cash dollar index above its mean, S&P within ±1% of its mean. Use prior closes
   only. Each separately and all jointly. Within each state and size match
   opposite surprises without replacement by closest absolute standardized
   magnitude, gap ≤0.25 SD. Compare absolute moves, miss minus beat. Keep N.
3. Follow is the initial 15-minute sign times the remaining change. Fade is its
   opposite. Exclude zero first moves. Deduct once each way 1/128 TU, 1/64 TY,
   one pip spot, one tick DX (0.005), ES (0.25), German futures (0.01).
   For index or CFD proxies label any assumed equivalent separately. Show
   means, counts positive after costs and paired ordinary-clock benchmarks.
4. Hiking = last meeting hiked. Also show the wider last-change-up cycle
   separately. In opposing nonzero surprises compare NFP with negative U3
   surprise or positive AHE surprise. Count rates and USD agreements, ties
   separately. No attribution to individual releases within a packet.
5. Prior two sessions to the pre-print quote. Higher yields (lower bond prices)
   and stronger local FX for a positive surprise except U3 reverses. Equities
   up for activity, down for prices and wages. Orient EURUSD down for a US
   beat, up for a euro beat. These are signs for counting, never positioning data.

## Inference and decisions

One Benjamini–Hochberg family at 10% across **all** inferential comparisons,
including splits, conditional checks and both post-cost directions. Two-sided
exact sign tests on nonzero differences unless directional (right over wrong,
net wins, score improvement, carry, miss bigger, EUR falling) then one-sided.
Ties are shown in raw denominators. Benchmarks are paired where available.
Descriptive levels, quantiles, sample overlap, arithmetic and sensitivities
have no additional claim. Report a family-wide chance of matching the smallest p
with a union bound and independence reference, plus common date sign flips
for the sign-test search. Show event dates for thin extremes, drop the one
and two most supportive observations for concentration. No promotion on a
small or proxy-only cell. A needs lower error in both halves and a pooled
adjusted pass, B clears only one of these hurdles, C descriptive or insufficient,
D more wrong than right. A historical market association does not qualify a
forecast. Unverified poll means no live surprise lean. No trades or positions.
