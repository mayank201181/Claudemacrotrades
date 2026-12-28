# D14b | Evidence register

[Verdicts](verdicts.md) · [Frozen protocol](protocol.md) · [Reproduction](README.md)

These three findings were selected from twelve topics with multiple splits. **Done** means the stated test ran. **Partial** means the available window, data source or measurement falls short of the target. **Not done** records a missing comparison even when the date search itself was completed.

| Item | Test | Status | Evidence and limits |
|---:|---|---|---|
| 1 | Prior research | done | Five public studies distinguish pre-sale pressure from the subsequent move. |
| 1 | D14 replay and rising 21-session split | done | [287 sales](tables/1_d14_replay.csv), both headline counts reproduced. |
| 1 | Pre-2003 two-year sales and DGS2 | partial | [276 monthly sales](tables/1_us_sales.csv), 1980–2002. Treasury auction archives via mirrors. DGS2 starts June 1976, earlier complete sales register unavailable. |
| 1 | No-coupon days and first session after Christmas | done | [Calendar](tables/1_december.csv) distinguishes the first session if free of supply from the first available no-coupon day. |
| 1 | Three-, five- and ten-year sales | done | [US ledger](tables/1_us_sales.csv). Only 5y has eligible dates. All 12 share a week with 2y supply. |
| 1 | Canada, Germany and UK | partial | [Coverage](tables/1_foreign_years.csv). No qualifying dates in available registers. Coverage differs by country. |
| 1 | Prior settlement and 18:00 Globex | partial | [TU](tables/1_paths.csv) has prior reference marks and daily opening proxies only. Exact historical overnight exchange marks unavailable. |
| 1 | 08:30, 11:00, bid, 15:00 and next | partial | Same-feed 5-minute endpoints for 13 modern cases, nine published bid times and four assumed. Twelve next-close pairs. |
| 1 | 11:00 Singapore remainder | partial | [CFD](tables/1_asia.csv) observations within five minutes in three cases. No exact Asian TU pairs. |
| 1 | State and December shuffles | done | [Two tests](tables/1_chance.csv), 10,000 each, one 2y sale per week and one December draw per eligible year. |
| 1 | Search correction | done | [Max-T family](tables/1_family.csv) includes both signs, 2y/5y/7y, cutoffs, states, auction metrics and horizons. The largest adjusted p is 94.51%. |
| 1 | Joint false discoveries | done | [Three tests](tables/joint.csv), Benjamini–Hochberg at 10%. Adjusted q is 100%. |
| 1 | Matched controls | done | [65 distinct matches](tables/1_matches.csv) on direction, size, days since Fed move and volatility. [Emergency moves](tables/1_matches_all_moves.csv) leave the 21/65 count intact. Days since move still differ. |
| 1 | Double sales and month-end | done | [Comparisons](tables/1_comparisons.csv) split within-week and same-day supply. Only one holiday same-day match. |
| 1 | Fragility | done | [Fixed alternatives](tables/1_fragility.csv), including verified versus assumed clocks, subsamples and horizons. |
| 1 | Adverse and favourable paths | partial | [18 cases](tables/1_paths.csv), cash endpoint bounds, 13 modern intraday TU paths and 20-day scales. Overnight and early high-low data incomplete. |
| 1 | Year turns and rolls | partial | All holiday D0 and +1 legs stay in December. Crossings split in ledgers. March contract unchanged on 15 mapped paths. Three early contract IDs missing. |
| 1 | Today | done | [Treasury update](tables/1_cash_quote.csv) and [timestamped TU](tables/1_quote.csv). The Treasury update is the publication clock. Sale still pending. |
| 2 | Prior research | done | Five studies on January FX seasonality, the tax year, weekly momentum, dollar exposure and year-end funding. None tests this exact rule. |
| 2 | Scan and closing clocks | done | [Lagged replication](tables/2_lag_months.csv) and [final-close comparison](tables/2_months.csv). Final DXY can follow a local fix. |
| 2 | Before 1990 | done | [Coverage](tables/2_h10_coverage.csv) and [calendar check](tables/2_h10_check.csv). The strict screen finds one year. Removing 33 universally blank H.10 rows gives six. |
| 2 | Legacy currencies before 1990 and 1999 | done | [Seven legacy series](tables/2_legacy_years.csv) from BIS, adjusted for euro conversion. The later extension overlaps 1990–98. |
| 2 | June and September | done | [Calendar controls](tables/2_fresh.csv) keep the same range, dollar and monthly conditions. |
| 2 | Mirror | done | [Constituents](tables/2_control_members.csv) reverse the range, prior month and dollar trend. |
| 2 | Trade-weighted dollar | done | [BIS nominal broad and narrow](tables/2_fresh.csv) replace DXY over available dates. |
| 2 | Asia and G10 | done | [Subsets](tables/2_fresh.csv) use disjoint G10 and Asian groups, plus Asia including Japan. |
| 2 | Carry | partial | [BIS rates](tables/2_members.csv) cover 69/82 legs. Separate [full-weight estimates](tables/2_funding_years.csv) cover all 17 baskets, including one rounded chart input, also excluded separately. No executable year-turn forwards. |
| 2 | 31 December split | done | Zero first leg from final December marks. [Constituent paths](tables/2_grid_members.csv), [annual lookbacks](tables/2_range_turns.csv) and [DXY legs](tables/2_years.csv). |
| 2 | Year-end and month-end shuffles | done | [10,000 per null](tables/2_chance.csv) on complete calendar baskets, both clocks and exact univariate cross-check. |
| 2 | Search adjustment | done | [Family](tables/2_search_family.csv) includes asset, state, threshold, average and horizon choices. Both adjusted tails are 100%. |
| 2 | Joint false discoveries | done | [Three tests](tables/joint.csv), Benjamini–Hochberg at 10%. Adjusted q is 100%. |
| 2 | Matched controls | done | [Three per year](tables/2_matches.csv), 43 distinct months, based on prior range location, dollar gap and monthly move. |
| 2 | Dollar attribution | done | [Yearly constituents and DXY](tables/2_years.csv) at own fifth sessions. Dates differ in ten pairs. Unit-exposure comparison only. |
| 2 | Fragility and largest year | done | [80 cells plus every omission](tables/2_fragility.csv), including 1997 and the largest gain in 2005. |
| 2 | Adverse and favourable paths | partial | [All cases](tables/2_paths.csv) at reference marks, net of 5 bp. [High–low scales](tables/2_path_scales.csv) for 12/17 modern baskets. Five need absolute close changes. [Restored paths](tables/2_h10_paths.csv) at five fixes. Intraday extremes unavailable. |
| 2 | Today’s currencies and distances | done | [All 22 on 24 December](tables/2_today.csv), 14 provisional qualifiers. Dollar, range and monthly thresholds supplied. |
| 2 | DXY switch | done | [Remaining closes](tables/2_switch.csv) and exact 49-close formula. The final threshold depends on 28–30 December. |
| 3 | Prior research | done | Five public studies covering the intraday minutes response, bond yields, tone and same-day news. |
| 3 | Overlap and disjoint primary rule | done | [Dated prices](tables/3_minutes.csv). D14 26/27 becomes 14/27. Exact endpoints add one July 2005 case. Verified-clock sensitivity separate. |
| 3 | 7 October 2026 missing 14:30 | partial | [Source checks](tables/3_october_clock.csv). M5 archive ends in April, Yahoo minute intervals expire at 60 days, and dealer quotes skip the required interval. |
| 3 | Independent quote check | done | [Dealer panel](tables/3_dealer.csv). Twenty common signed hikes, 12 hits on both feeds. Two additional dealer signals are flat on futures. |
| 3 | Separate next-session move | partial | [26/28](tables/3_hike_paths.csv) with 15:00 next-session marks. Two early closes lack the required clock. |
| 3 | Holds and cuts | done | [TU and TY](tables/3_comparisons.csv), both horizons and flat counts. |
| 3 | Ten-year futures | done | TY 12/31 after hikes, 10/29 for the subsequent leg. |
| 3 | ECB accounts | partial | [96 releases](tables/3_foreign.csv) from 2015. German ten-year and US dealer quotes. No exchange pair at those clocks. |
| 3 | BoE minutes before 2015 | partial | [96 vote releases](tables/3_foreign.csv), 2007–14. UK gilt and US dealer quotes. Three UK hikes. |
| 3 | Beige Book at 14:00 | done | [159 calendar dates](tables/3_controls.csv), 110 signed TU paths and 129 TY. |
| 3 | Quarterly refunding at 14:00 | not done | [88 quarters](tables/3_treasury_audit.csv), no verified 14:00 release across 176 official documents. 87 estimates lack times. Documented statement clocks are 08:30 or 09:00. |
| 3 | Raw and search shuffles | done | [20,000 draws](tables/3_chance.csv), unique publication dates, [four-asset family](tables/3_family.csv). Exact single-group check. |
| 3 | Joint false discoveries | done | [Three tests](tables/joint.csv) at 10%. The minutes search p and q are both 100%. |
| 3 | Other hours on the same days | done | [Matched by date](tables/3_matched.csv), 25 releases with a usable comparison across 11:00, 12:00 or 13:00. |
| 3 | Same clock without a release | partial | Same weekday within eight weeks. Economic calendar starts in 2007. 15 signed pairs, two flat controls and 11 uncovered early dates. |
| 3 | First-move sizes, lengths, since 2012 | done | [48 cells](tables/3_fragility.csv) for TU and TY. Prior-only sizes, all windows end at 15:00. |
| 3 | Net excursions and 20-session ranges | partial | [28/28 TU cases](tables/3_hike_paths.csv) have both scales. One interior zero-volume bar. Overnight extrema rely on incomplete dealer observations. |
| 3 | Roll and year-end | partial | No scored crossing. Intraday contribution set to zero. Independent contract pair IDs cover 24/26 next legs, including two switches. Archive IDs unavailable. |
| 3 | 30 December clock and usual moves | done | [Official Fed calendar](https://www.federalreserve.gov/newsevents/2026-december.htm) and [median absolute sizes](tables/3_usual.csv) with quartiles and coverage. |
