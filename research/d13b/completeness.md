# D13b | Coverage by test

**These three ideas were selected from a scan of ten topics with many splits each.** The original counts were known before confirmation. The tests below measure how much of that evidence survives.

| Item | Test | Status | Reason or evidence |
|:---:|---|:---:|---|
| 1 | Prior research | done | Four EIA studies. None tests the exact Tuesday threshold. |
| 1 | Frozen rule and dated attacks | partial | [78 weekends](oil/attacks.csv), 37 precise clocks, 41 date-level reports. D13 9/10 vs 26/55 replicated. |
| 1 | Named WTI | partial | [First trade minute](wti_named.csv) where delivery and three settlements could be checked. The [directly named archive](wti_crosscheck.csv) agrees on all 27 overlapping openings. Some expired contracts and later marks are missing. |
| 1 | Ceasefire and peace mirror | partial | [43 reports](oil/ceasefires.csv), two eligible gaps. Broader archive dates lack publication times. |
| 1 | Weekday overnight attacks | partial | [51 nights](oil/weekday_reports.csv) in 2026, six eligible. A [separate 2007–09 screen](oil/wire_design.md) prices 13/23 nights, three qualify at the hour. Incomplete wire and trade coverage. |
| 1 | Heating oil | done | HO front with month-end exclusion, HOF27 robustness and [individual paths](oil/paths.csv). [May 2026 minute tape](oil/heating_tape.md) recovers 2 March separately. |
| 1 | First trade and timing bias | partial | [ICE 2019 and 18:00 hourly comparisons](oil/opening_check.csv). Full ICE tape unavailable. First positive-volume minutes checked for WTI and the available May heating-oil tape. |
| 1 | Raw and search-adjusted shuffles | done | 100,000 raw, 20,000 joint [oil searches](oil/search_family.csv), second 100,000 and full-topic bound. A further 20,000 draws covered [all 2,425 archived rows](oil/search_replay.csv). Consecutive July weekends grouped. |
| 1 | Matched controls and 2026 | done | [Daily matches](oil/matched.csv) and [revised marks](oil/matched_dated.csv). Abqaiq outside caliper. [Distinct pairs](oil/distinct_matches.csv) with and without prior rolls. |
| 1 | Fragility | done | [96 cells](oil/fragility.csv) across two clocks. All six thresholds, four closes and two retention levels. |
| 1 | Excursions and range multiples | partial | [Daily envelopes](oil/paths.csv), available hourly extrema and separate weekday and WTI ledgers. Exact settlement-cutoff tape incomplete. June and September intraday discrepancies disclosed. |
| 1 | Contract roll and year-end | partial | [Roll ledger](oil/excluded_rolls.csv) identifies 16 exclusions, seven paired bridges and [three ICE proxy estimates](oil/roll_checks.csv). Zero scheduled roll in scored cases. Year-crossing lead-ins split. |
| 1 | 24 Dec contracts and 1% price | partial | [Six dated closes](oil/christmas.csv) with exact and tick thresholds. [Same-provider checks](oil/christmas_check.csv) pass. Separate TradingView and Straits.live records agree on prompt Brent and WTI. NYMEX close proxies only, no official ICE settlement or Friday anchor. |
| 1 | Weekend reports since settlement | partial | [Dated reports](oil/christmas_reports.csv) separate Al Jubail, Ras Isa, older IMO entries and Iranian mine claims. Archive coverage limited, second-side confirmation unavailable for the new claims. |
| 1 | Chart, grade and holder implications | done | [Opening-price comparison](oil/opening.svg), explicit rejection and remaining evidence. |
| 2 | Prior work | done | Five public sources in the report. None confirms the exact rule. |
| 2 | Frozen cut-offs and comparator | done | [D13 ledger](gas/ledger.csv) reproduces 11/13. Strict lower is 2,741/5,361 after removing 14 flat observations from the hit count. |
| 2 | Fresh NBP front | done | [One row per cut-off](gas/all_cutoffs.csv). ICE NBP covers 13/13. Grouped ICE is 6/9 versus 2/5 in the shorter UKG series. The [substitution](gas/audit.json) narrows the pooled reversal. |
| 2 | Freeport, Henry Hub and NBP | done | [Two dated shutdowns and four separate flow or report proxies](gas/cutoffs.csv), with US and European closes in the ledger. |
| 2 | Other advance cut-offs and OPEC+ | partial | [All six requested policies plus ten quota steps](cutoff_evidence.csv). LME [direct nickel check](gas/nickel_windows.csv) supplementary. Palm and products benchmarks are regional proxies. OPEC+ sample covers selected cuts. |
| 2 | Unexpected reductions | done | [Gassco first notices](gas/norway_notices.csv) give 12 unplanned contrasts against 26 planned. Abqaiq and the less clean Libyan date are separate. |
| 2 | Within-year shuffles and linked cases | done | [20,000 shuffles](gas/stats.json), nine episodes. Keep 11 May 2022 for May–June and disclose the four linked dates. |
| 2 | Search replay | done | [All 940 sign comparisons](gas/search.csv) reconcile to D13 counts. 847 have nonzero conditional variance. |
| 2 | Matched controls | done | [Five same-month matches on 8/9 strict histories](gas/matches.csv). [All nine](gas/holiday_matches.csv) after excluding UK bank holidays lacking an M1 mark. The latter is supplementary. |
| 2 | Fragility | done | [126 cells](gas/fragility.csv) include six ends, three starts, 2022 and EU stages, EUR and percent, plus fixed delivery. |
| 2 | Adverse and favourable moves | partial | [D0 to D+2](gas/windows.csv), [ICE ranges](gas/direct_windows.csv) for 10/13 TTF cases plus both 2026 stages, [TRPC 2014](gas/holiday_ranges.csv) separately. TTF in 2009 and 2010 and thin contracts have only close bounds or missing scales. |
| 2 | Ten sessions before and after | done | [Daily paths](gas/paths.csv) and [reaction versus rebound](gas/response.csv) for all 13 originals, both EU stages and contrasts. |
| 2 | Year-end legs | done | [Separate December and January legs](gas/fragility_legs.csv) use the last available December mark, 30 Dec for 2008. |
| 2 | Contract roll | partial | [TTF delivery decomposition](gas/ledger.csv) for all 13. Cash Brent has zero roll. [Calendar estimates](gas/estimated_roll.csv) split ICE NBP, TTF, Brent and Henry Hub. [Fixing NBP delivery](gas/fixed_nbp.json) changes one sign. Missing contract IDs or named quotes limit exact attribution. |
| 2 | 1 Jan 2027 Russian contracts | done | Regulation 2026/261 Articles 2–4, 13–14 and 833/2014 Article 3ra establish the import classes. Private termination terms are outside the statutes. |
| 2 | TTF, spread and storage | done | [24 Dec named months](gas/today.json), [estimated seasonal spread](gas/seasonal.csv) and [24 Dec EU aggregate](gas/storage.csv). Official ICE seasonal settlement unavailable. |
| 2 | December change beside prior cases | done | [18 and 17 session lead-ins](gas/runup.csv). Eight complete grouped histories. The 2027 deadline is still ahead. |
| 2 | Grade, failed tests and chart | done | Grade D, case-by-case [roll chart](gas/cutoffs.svg), timing, contradictory evidence and holder implications. |
| 3 | Prior research | done | Five public studies and their limits in [methods](equity/methods.md). No direct validation of the DXY threshold. |
| 3 | D13 replay | done | Rechecked original formation ranks, side membership, local exit dates and 5/20-session returns against the [pinned D13 source](https://github.com/mayank201181/Claudemacrotrades/tree/5205a4d9ca2bd47aacc48511af12c3b03ad902cf/research/d13). |
| 3 | Before 1995 | done | [Early and wider 3-name history](equity/events.csv) keep the original roster wherever available. A [separate available-close test](equity/early_events.csv) restores publisher records, flags [missing dates](equity/early_members.csv) and tests the [Singapore and Jakarta gaps](equity/early_disputed.csv). |
| 3 | USD returns | done | [Dollar ranks and local-session USD endpoints](equity/members.csv) use dated ECB, Fed and BIS fixes up to five calendar days old. |
| 3 | Country ETFs from 1996 | done | [Adjusted-close panel](equity/members.csv) requires two December endpoints and has survivorship risk. |
| 3 | Trade-weighted USD | done | [Fed nominal broad index](equity/dollar.csv), legacy before 2006. No average crosses bases. |
| 3 | Published country momentum | done | [AQR equity terciles, rank and time-series factors](equity/replications.csv) for whole Januaries. |
| 3 | Fixed chance | done | [20,000 shuffles plus identity](equity/stats.json) and a hypergeometric cross-check. Each January counts once. |
| 3 | Search chance | done | [Synchronized year permutations](equity/search.csv) cover both directions, anchors, markets, horizons and conditional splits. Discretionary choices and individual pooled-month masks cannot be recovered. |
| 3 | Matched controls | done | [Distinct controls](equity/matched.csv) by prior MSCI World return, dispersion and VIX with [balance](equity/balance.csv). [Exact mean balance](equity/control_balance.csv) leaves 7.3 effective controls. |
| 3 | Fragility grid | done | [All 80 combinations](equity/fragility.csv) and [each eligible year omitted once](equity/leave_one_out.csv). |
| 3 | Omitted years and January-end | done | [Seven omissions examined](equity/calendar_audit.csv), [comparable January-end samples](equity/calendar_counts.csv) and [open/closed scenarios](equity/calendar_scenarios.csv). Historical archive uncertainty remains. |
| 3 | Path and ranges | partial | [Local closes](equity/paths.csv), [excursions](equity/excursions.csv) and [name-level ranges](equity/leg_excursions.csv). [Eight complete scales and two bounded](equity/range_support.csv) across ten cases. No simultaneous high-low spread. AQR is monthly. |
| 3 | Current leaders and laggards | done | [Full provisional ranking](equity/current.csv) with local endpoints. 31 December formation remains open. |
| 3 | DXY distance and switch | done | [24 December gap, conditional 31 December threshold and flat illustration](equity/stats.json). |
| 3 | Calendar split | done | [Per-name formation and reaction windows](equity/members.csv) split at the last local December close. No contract rolls in the cash index or ETF panels. |
| 3 | Chart and source audit | done | [Chart](equity/equity.png), [dated downloads and hashes](equity/sources.csv), [rebuild and limits](equity/supplements.md). |
| 3 | Published factor rolls | partial | AQR reports monthly equity-index futures performance without individual delivery contracts or roll attribution. Cash and ETF tests have no explicit futures rolls. |
| All | Benjamini–Hochberg across three search probabilities | done | [Joint decisions](decisions.csv) use unrounded values at 10% FDR. |
