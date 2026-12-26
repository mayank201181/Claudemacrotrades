# C33 pre-registration

## Stage 1 · news admission, before compiling the ledger

Public evidence available by 26 Dec 2026 UTC. Case window 1 Jan 2005 to 24 Dec 2026 inclusive.
Start with the news, irrespective of subsequent price sign, size, volume, coverage or apparent importance.
Use dated, checkable actions or first releases. No inferred shock from market moves.
This is an archive-based case series. Hand-collected chronologies are purposive and incomplete.
Use the first evidenced public announcement of each new action, not subsequent commentary or a known implementation.
One row per kind per UTC day, earliest evidenced release wins, retain coincident kinds. Date-only news
is bounded at day end. Never estimate an hour from prices. Retrospective confirmations are flagged.

| # | News in scope, fixed before compiling cases |
|---|---|
| 1 | Attack on oil infrastructure or transit, actual shutdown, pipeline or route closure, force majeure, production embargo or disrupted exports. Exclude threats, demand, inventories and forecasts. |
| 2 | Announced ceasefire in an oil-producing or transit conflict, physical restart, lifting restrictions on supply, or emergency crude stock release. No price-based test for restoration. |
| 3 | US core CPI month on month, first reported print at least 0.1 percentage point above archived consensus (C22). |
| 4 | US nonfarm payrolls, first reported payroll gain at least 50 thousand below archived consensus (C21). No revisions or unemployment screen. |
| 5, 6 | Fed upper target, ECB main refinancing rate, BoJ short rate or upper end, BoE Bank Rate above (5) or below (6) forecast. For in-line BoE decisions include a simultaneous surprise of at least one in net hike minus cut votes against the poll. Rate surprise takes priority. No minutes-only dates, missing polls or inferences from returns. |
| 7 | Fiscal duration risk in US, UK, Japan or France. Adverse sovereign rating, watch or outlook action by the three major agencies, borrowing or unfunded fiscal expansion announcement, including US Treasury current-quarter borrowing raised at least USD 50bn from preceding same-quarter projection. No conditioning on a selloff. |
| 8 | Adverse single-company semiconductor or AI news, including reported quarterly earnings below consensus, downward preannouncement, guidance cut, loss of market access or identified competitive threat. Require dated issuer or reporting evidence independent of subsequent equity response. No index screen. |
| 9 | US action explicitly including China. Announcement, order, list, directive or formal proposal to raise tariffs or tighten export controls. |
| 10 | Concrete US or bilateral deferral, exemption, rescission, easing, standstill or agreement on those restrictions. For 9 and 10 exclude rhetoric, pure Chinese retaliation and unchanged measures. |
| 11 | China stimulus, property or credit action. Include CNY new loans missing or exceeding positive consensus by at least 25% of forecast magnitude, surprises to easing in loan prime rates and documented property or credit support or restrictions. Reverse sign for adverse news. |
| 12 | Confirmed or announced intervention or FX rule change in KRW, INR, IDR, TWD, MYR, CNH or JPY. Include dated MOF intervention operations with retrospective flag where only later disclosed. Reverse sign for weakening the local currency. |

For all survey series use reported actual and poll in identical units. Retain the forecast source and clock limitations.
Do not use a zero in place of a missing forecast. Report lack of a timestamped pre-release vintage.
For non-scheduled cases describe what was anticipated only where sourced, otherwise say unknown.
The analysis protocol and executable tests will be locked in stage 2 before computing any results.

## Stage 2 · executable protocol before the first event / return join

Admission above is unchanged. For kind 7, the borrowing revision screen is on **gross** projections. Show the cash component.
For kind 8 include the seven-firm US chip set AMD, AVGO, INTC, MU, NVDA, QCOM, TXN and specific adverse issuer or competitor announcements.
For kind 11 separate no-poll PBoC reserve-ratio actions from initial surprises. Use them only for the response calendar.
The central bank evidence includes in-line rates with BoE split surprises, so always show a rates-only sensitivity.
Case files, their source ledgers and clerical validation can be assembled after admission. No result may determine membership.
Primary news clock = stated release minute (drop seconds), upper bound of known hour, or conservative end of dated evidence.
A first-hour observation needs minute precision. Retrospective operations are retained with an after-operation column only.
Never use them to choose dates, define tired news, mark a policy response, improve a grade or select markets.

### Measurement

- Freeze the cross-section and denomination in [markets.csv](markets.csv). Quote signs are literal, a higher USDJPY means a weaker yen.
  Measure through the completed 24 December 2026 22:00 UTC snapshot. Start the input history in 2000 or at the first clean segment.
  Domestic reference yields are in yield bp. OHLC archives with unverified cuts stay separate from timed outcomes.
- Use venue and date-specific measurement, publication and DST clocks. First close is the first local session end strictly after the news.
  Drop exact bell ties and intervals waiting over seven calendar days. No forward fill. Suppress endpoints unavailable by the snapshot.
  Do not let a training outcome resolve in 2019. Labels may use then-unpublished benchmarks only as subsequent outcomes.
- Daily close reactions include any news since the preceding close. They are not executions at a pre-announcement level.
  Cumulative changes run from that prior close to first close, then +1, +5, +20 further local sessions.
  Sum daily bp moves (price difference divided by absolute prior price times 10,000, yield differences directly).
  For futures replace the prior price with the incoming settlement when both legs are documented, otherwise censor every crossing.
  Suppress feed transitions and gaps over ten days. No adjustment inferred from an opening gap or subsequent return.
- FX sessions close at 17:00 America/New_York. Reject pre-2005 OANDA placeholder ranges. Prefer C18 minute-derived early sessions,
  then active OANDA days through September 2026 and Yahoo hourly thereafter. Use Yahoo H1 earlier where OANDA is absent.
  C24's dealer chart rejected automated access. Diagnostic only, compare the Yahoo daily label with prior, same and next independent
  session by median absolute level error in bp. No Yahoo daily FX return enters any test.
  For sparse pairs require an active terminal hour or synchronized corroborated cross at both ends and first close.
  Require every intervening close for fade tests. Keep an explicitly separate last-active quote column, no more than 16 hours old.
- Normal = 1.2533 × mean absolute change in the 21 most recent eligible sessions **before** first close, as published by the preceding
  economic close. Look back at most 63 days to avoid stale segments. A missing roll move is not a zero. Keep this initial scale for all legs.
  Floor in bp per C24 is 5 for Asian managed FX, 1 for other FX, 0.5 for yields and 2 otherwise. Big first close means |z| ≥ 2.
- H1 spans the last complete bar at the news time to exactly 60 minutes later on the same tape. Require both endpoints, at least 45
  observed minutes inside the hour on M1, twelve consecutive five-minute bars on M5 or the exact adjacent H1 pair.
  Prefer the finer interval then provider name. No time rounding to make a release fit a grid. Exclude commodity switches.
  Cash-market closures do not turn into price changes of zero. As an explicitly separate supplement, TU, TY and ES are futures in
  price direction with same-session normals from the prior 21 complete 08:30–15:00 NY (ES 09:30–16:00) changes, avoiding overnight rolls.
- Apply C24's preassigned full round-trip **budgets** to each hypothetical directional change and also show double costs.
  See BIS 93, the Fed Treasury spread study and pysystemtrade spread assumptions linked in markets.csv. The three supplementary
  futures use the [A33 6% non-FX range allowance](../../technicals/costs.py) on their prior 21 complete daytime sessions. No transaction is assumed feasible in an
  index, yield or indicative FX quote. Cost in z is the budget divided by the starting normal. No carry, funding or option premium model.
  Probabilities and half-reversal indicators are not cash payoffs.

### Hypotheses, inference and grading

- [rules.py](rules.py) specifies all signs and the liquid watchlists. Positive z in tests means the expected sign, raw z in moves
  follows the ticker. For policy surprises the own currency strengthens on hawkish news. Other currencies lose against USD.
  Local FX support or positive Chinese credit news defines positive polarity, reverse the entire vector for the other side.
  No direction is estimated from returns. Report raw medians too. Flat moves miss.
- For each market match up to three earlier same-weekday closes 5–30 weeks back, excluding sessions containing a public catalogue event,
  with prior normal within a factor of two. Minimize absolute log scale distance, most recent first on ties.
  H1 controls use the exact same UTC minute, weekday and feed and exclude catalogue dates. No control is selected on a future outcome.
  Require control outcomes to be published by the preceding economic close. Missing comparisons reduce support. At least one usable match per horizon. Baseline z = within-case median,
  baseline success = share of matches in the predicted direction. Take the median z and mean success across dates.
- Test the paired-sample difference in median z and in success rate for each of the five horizons and for the +5 minus close leg.
  For late attribution also divide the sum of signed late legs by the sum of signed +5 moves on identical dates. Suppress the ratio
  below +0.1z mean total. Shares above 100% can occur when the first close goes the other way.
- A fade is a first close of either sign, at least half a normal day in magnitude, retracing at least half by **any** of the next
  five closes including overshoots. Require the full path. Match the sign and initial absolute-z band [0.5,1), [1,2), [2,∞),
  closest size then most recent, on up to three prior complete non-event paths 26–252 sessions back. Test excess crossing probability.
- Additionally test H1 fades on the 14 OANDA minute tapes. A ≥0.5z initial hour must finish by the first local close.
  Measure from the exact starting quote and require six exact 17:00 NY minute ends through +5, within 14 days on that same tape.
  Match direction and the same bands, closest size then recency, up to three earlier non-news dates 5–52 weeks back at the
  same UTC minute and weekday. Include in the pooled correction. Keep separate from page rankings and the closing fade test.
- At the first close test the difference in matched excess (both median and hit) for each binary state against its complement.
  Tired = second or third public case within 20 US sessions vs first, exclude fourth-plus. Recalculate on the rotated catalogue.
  Extreme = either outer decile of net noncommercial futures contracts versus up to 156 preceding reports, minimum 104.
  Use only the last earlier CFTC release within 21 days. Exclude known revisions, use the C23/C24 delay, shutdown and holiday calendars.
  Positive stock/bond = correlation >0 over 63 prior common SPX and negative US10Y yield changes published strictly before news.
  Unknown is not ordinary. Report each arm. Interactions are two-sided, orientation for replication is fixed from the early estimate.
- Second round = later UTC date by the twentieth subsequent SPX close. Test same kind, possible policy response and union
  separately against prior SPX-volatility/weekday controls. Keep the target calendars fixed as origins rotate. Never assert causality.
  For 1/2 look for a recorded policy relief/restraint within 2/1 using the terms in calendar_tests.py. For 3/4 use a Fed hike/cut.
  For 5/6 use an actual opposite move by that bank. For 7 use the issuer's central bank cutting, for 8 a Fed cut. For 9/10 use 10/9.
  For 11 use a PBoC reserve cut from 5 January 2007. For 12 use a BoJ rate change or local BIS policy-rate step, omit uncovered jurisdictions and dates.
  Require comparison paths to resolve before the event, omitting origins before 2005. Exclude right-censored windows and flag the end of each rate source. A sparse chronology measures recurrence in this archive only.
- Per kind one UTC date is one unit. Also test cross-market breadth at each horizon, late, fade, tired and stock/bond states.
  Within each date average paired z, successes and matched counterparts over ≥3 markets before the time-series test. Exclude proxies here.
  Interactions on CFTC tails remain market-specific. Drop each of FX, rates, equity, energy, metals and volatility from the date aggregates
  in turn. Separately recompute multiplicity for retained individual tests, removing the changing basket from these cuts.
- Use 2,000 distinct pairs of weekly circular rotations (NumPy PCG64 seed 331227), one shift per era common to every market and kind
  on each draw. Preserve weekday and UTC clock. Rotate within 2005–18 and 2019–24 Dec 2026 independently, padding each final week
  and treating spill days as missing. Exclude offsets within four weeks of identity. Reapply eligibility, matching, states, path
  rules and second-round tests. The statistic is event minus control times √n, or the difference of those excesses times
  √(n1 n0 / (n1+n0)) for interactions. Count ties and missing simulated estimates against discovery. Add one to numerator and denominator.
  Use upper tails, absolute for interactions. Report training and holdout apart. Apply **one** Benjamini–Hochberg 10% cut to every
  estimable primary comparison with ≥10 paired dates (each arm ≥5 for interactions), including supplementary H1 tests.
  State arms, individual eras, sensitivity cuts and rankings are diagnostics. Thin cells with 3–9 dates list every observation, its match,
  both shift tails and support. No thin estimate is proof.
- Three criteria are q ≤ 0.10, positive matched excess in both eras (≥3 dates each and in each needed arm), positive pooled
  excess in the target orientation. All three give A, two B, otherwise C. D overrides when the pooled sign is reversed or a supported
  positive early excess reverses later. Insufficient support remains C. Explain C/D individually. Stress by deleting the two calendar
  years with the largest summed supportive paired differences (arm-weighted for interactions) and separately 2008 and 2020.
  Also show exact-clock sensitivity, rate-only vs vote-only surprises and Chinese polls alone. No re-selection after exclusions.

### Page rules

- Select solely on training dates. For 3–6 lead with H1 where a market has ≥5 paired training dates, first close otherwise.
  Use first close for the other eight. Rank by the lower 95% Wilson bound of the early hit rate, then early matched lift, then ticker.
  Flag any fallback to the predeclared liquid list for fewer than three supported markets. Lowest early excess on the remaining liquid
  list is the watched counterexample. Do not call a fallback reliable.
- A late candidate needs ≥5 early dates, mean +5 ≥0.1z, at least half in the late leg, median late >0 and positive late hit excess.
  A fade candidate needs ≥5 early observations, at least half retraced and a positive excess. Rank by early excess, then market.
  Show the later check against its own controls, including failures. Cap lists at three. These descriptive screens confer no grade.
- Names, synonyms and examples in the offline lookup never use realized outcomes. Kind-only requests return the latest five.
  Dated snapshots are historical, not a current news feed. No live route, production migration or publication to data branches.
- For the page-wide replication count, take the three entries per kind with a real early rank, positive early hit lift
  and ≥5 pairs in each era. Count how often lift stays positive. Show the early versus later median lift across these
  entries. This is descriptive selection attrition. Entries share dates, especially across currencies.
- For timing attribution, compare first-hour and first-close statistics for data and central bank surprises on the
  same paired dates, with their own controls. Keep the exact currency hour-fade counts separate. Also show the
  share of at least 2z first closes. These decompositions do not generate additional hypotheses or ranks.
