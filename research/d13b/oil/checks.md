| 1 | Prior research | done | Four EIA studies. None tests the exact Tuesday threshold. |
| 1 | Frozen rule and dated attacks | partial | [78 weekends](attacks.csv), 37 precise clocks, 41 date-level reports. D13 9/10 vs 26/55 replicated. |
| 1 | Named WTI | partial | [First trade minute](../wti_named.csv) where delivery and three settlements could be checked. The [directly named archive](../wti_crosscheck.csv) agrees on all 27 overlapping openings. Some expired contracts and later marks are missing. |
| 1 | Ceasefire and peace mirror | partial | [43 reports](ceasefires.csv), two eligible gaps. Broader archive dates lack publication times. |
| 1 | Weekday overnight attacks | partial | [51 nights](weekday_reports.csv) in 2026, six eligible. A [separate 2007–09 screen](wire_design.md) prices 13/23 nights, three qualify at the hour. Incomplete wire and trade coverage. |
| 1 | Heating oil | done | HO front with month-end exclusion, HOF27 robustness and [individual paths](paths.csv). |
| 1 | First trade and timing bias | partial | [ICE 2019 and 18:00 hourly comparisons](opening_check.csv). Full ICE tape unavailable. WTI first positive-volume minute checked separately. |
| 1 | Raw and search-adjusted shuffles | done | 100,000 raw, 20,000 joint [oil searches](search_family.csv), second 100,000 and full-topic bound. A further 20,000 draws covered [all 2,425 archived rows](search_replay.csv). Consecutive July weekends grouped. |
| 1 | Matched controls and 2026 | done | [Daily matches](matched.csv) and [revised marks](matched_dated.csv). Abqaiq outside caliper. Control reuse disclosed. |
| 1 | Fragility | done | [96 cells](fragility.csv) across two clocks. All six thresholds, four closes and two retention levels. |
| 1 | Excursions and range multiples | partial | [Daily envelopes](paths.csv), available hourly extrema and separate weekday and WTI ledgers. Exact settlement-cutoff tape incomplete. June and September intraday discrepancies disclosed. |
| 1 | Contract roll and year-end | partial | [Roll ledger](excluded_rolls.csv) identifies 16 exclusions, seven paired bridges and [three ICE proxy estimates](roll_checks.csv). Zero scheduled roll in scored cases. Year-crossing lead-ins split. |
| 1 | 24 Dec contracts and 1% price | partial | [Six dated closes](christmas.csv) with exact and tick thresholds. [Same-provider checks](christmas_check.csv) pass. Separate TradingView and Straits.live records agree on prompt Brent and WTI. NYMEX close proxies only, no official ICE settlement or Friday anchor. |
| 1 | Weekend reports since settlement | partial | [Dated reports](christmas_reports.csv) separate Al Jubail, Ras Isa, older IMO entries and Iranian mine claims. Archive coverage limited, second-side confirmation unavailable for the new claims. |
| 1 | Chart, grade and holder implications | done | [Opening-price comparison](opening.svg), explicit rejection and remaining evidence. |
