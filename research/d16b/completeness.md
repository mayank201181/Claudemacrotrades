# D16b coverage · 30 December 2026

These are three selections from a twelve-topic scan with many splits each. **Done** means the test ran as specified, even if it failed or no match existed in one stratum. **Partial** identifies missing coverage, a proxy, or an unverified clock or forecast. **Not done** would mean no usable test. See [verdicts](verdicts.md), [source notes](code/README.md) and [joint calculations](joint_chance.csv). The [path ledger](path_marks.csv) and [offline verifier](code/verify.py) reproduce all 108 measured paths.

| Item | Test | Status | Evidence or limitation |
| --- | --- | --- | --- |
| 1 | Prior research | done | Five public studies, including Japan, Germany, the UK and US. |
| 1 | Frozen MOF comparison | done | 14/16 vs 149/264 on the day and 9/16 vs 137/264 through D+2 from the prior close. |
| 1 | Osaka 10y futures | partial | 12/16 dated marks. The Osaka closing time is unverified. MOF cash covers all 16. |
| 1 | Contract roll | partial | One switch contributed −0.40 of −0.51 point and 11 had zero roll. No marks for the last four. |
| 1 | Japan 5y | done | 12/16 after eight hikes vs 110/264. |
| 1 | Japan 20y | done | 8/16 after eight hikes vs 101/264. |
| 1 | Japan 30y | done | 4/13 after seven hikes vs 92/214. Already examined in D16. |
| 1 | Japan 10y, 1990–2004 | done | 180 sales. BIS dates plus C12 and BoJ for the Aug 2000 exit. Four hikes and eight qualifying observations. |
| 1 | US 10y | done | 249 sales with Treasury par marks. Overlap retained by hike and deduplicated by date. |
| 1 | UK 10y | done | 199 dated auction results from 2007 with BoE curve and Bank Rate decisions. |
| 1 | Germany 10y | done | 253 dated results from 2007 with fitted Bundesbank curve and ECB main refinancing decisions. |
| 1 | Equal hike weights | done | Eight historical decisions with two 10y sales each. December 2026 has no realized sale. |
| 1 | Every non-auction session | done | 155/303 other sessions higher, 119/237 after removing all covered nominal sales. |
| 1 | Fresh direction | done | The three prespecified domestic extensions beat their own bases by 28.1 percentage points on average. |
| 1 | Before or after 12:35 | partial | Eight hourly futures paths. Straddling bar prevents exact attribution. No intraday constant maturity. |
| 1 | Block shuffle | done | 20,000 synchronized reallocations of eight two-sale blocks. |
| 1 | Search correction | done | 20,000 draws across 3,114 recorded D16 return cells in cash, futures and FX. |
| 1 | Joint 10% false-discovery rate | done | Three search probabilities, JGB q of 99.995%. |
| 1 | Matched controls | done | All 16 exact high-state matches with nearest prior 20-session yield change. |
| 1 | One month | done | 7/8 sales. |
| 1 | Three months | done | 19/24 sales. |
| 1 | Four months | done | 25/30 distinct sales. Overlaps identified and the last window stops at the data cutoff. |
| 1 | Omit each hike | done | Eight separate exclusions with seven hikes remaining each time. |
| 1 | 2024–26 only | done | 11/12 sales after six hikes. |
| 1 | January | done | 1/1, also shown without January. |
| 1 | First sale after New Year | done | First regular nominal and first 10y coincide with January. No sale on the first trading session. |
| 1 | Net path | partial | All 16 bounded from closes. Eight include hourly futures samples. True intraday extrema unavailable. |
| 1 | Latest BoJ increase | done | 18 Dec 2026 decision, effective 21 Dec. |
| 1 | 5 Jan 2027 offer | done | About ¥2.6tn per the 28 Dec MOF announcement. |
| 1 | Latest published 10y close | partial | MOF stops at 2.765% on 25 Dec, three sessions stale. A separate 30 Dec 2.776% Naver mark is excluded from MOF. |
| 1 | One-year range | done | The 242 observations through the last MOF close span 2.039–3.111%. Calendar legs in jgb_lookbacks.csv. |
| 1 | Turn split | done | Both calendar legs, empty legs, the prior 20-session changes and the two cross-year daily comparisons are explicit. The opening gap belongs to January. |
| 1 | Grade and holder impact | done | C. Fresh domestic direction and matched controls pass. Search and joint tests fail. |
| 2 | Prior research | done | Five studies distinguish headline, unemployment, wages and revision effects. None validates the exact cell. |
| 2 | Frozen sample and clock | done | D16's 239 reports, 112 small gaps priced, 13 joint cases with all TU bars. Both 12/13 at 09:30 and 7/13 by the next 15:00 reconcile. |
| 2 | Five-year Treasury futures | partial | Four of 13 exact hours, 2/4 hits. Coverage before 2019 and in delivery months is sparse. Daily checks kept separate. |
| 2 | Ten-year Treasury futures | done | All 13 exact TY hours with 13 valid marks each, 9/13 hits. |
| 2 | Cash DXY | partial | One exact index hour. Separate DX futures cover 12/13 and the six-leg spot reconstruction covers 13/13. |
| 2 | USDJPY | done | All 13 D16 hours verified against OANDA minute bars, 7/13 hits. |
| 2 | Older forecasts and reactions | partial | No complete triplets in 1997–Sep 2000. Then 75 proxy triplets, six cases, three with complete TU bars. One earnings sign discrepancy outside the small sample. |
| 2 | Exactly one component opposed | done | 18/53, split into 6/26 unemployment alone and 12/27 earnings alone. |
| 2 | Delayed entry after half a tick | done | All 13 from 08:35 to 09:30. Median −1.75 units of 1/128, 6/13 positive. Fixed-cost sensitivity also shown. |
| 2 | Fixed shuffle | done | 20,000 draws across the 112 measured small surprises. Independent exact tail in the verifier. |
| 2 | Topic search correction | done | Same 20,000 draws across eight markets and seven windows, the 50k split, component, Fed and state cells. Both directions included. |
| 2 | Joint 10% false-discovery rate | done | Benjamini–Hochberg applied to the three search-adjusted probabilities, jobs q of 46.32%. |
| 2 | Matched controls | done | 12 distinct pairs at identical Fed stage and minimum total absolute size distance. Five controls for six hike dates leave 7 Jul 2017 unmatched. |
| 2 | Below 25k | done | 7/8 double conflicts against 30/70 small surprises. |
| 2 | Below 35k | done | 8/9 against 33/88. |
| 2 | Below 75k | done | 16/21 against 52/150. The 50k rule stays fixed. |
| 2 | Since 2015 | done | 10/11, same clock and threshold. |
| 2 | Since 2019 | done | 6/7, same clock and threshold. |
| 2 | Hiking cycles | done | Four episodes including one without a case. Holds within an episode, dates outside cycles and last decision also shown. |
| 2 | Net paths | done | Worst, best and exit after cost for all 13 primary events at both entries. Three of six earlier cases also measured, as detailed above. |
| 2 | Contract rolls | partial | FV daily roll measured at zero for all 13. One independent ID per series on all dates. M5 strips assume zero intraday roll. TU delivery is unchanged to the next close on 12 dates and unknown on 10 Jul 2017. |
| 2 | Year-end | done | No primary or earlier response window crosses 31 December. Daily comparison dates also checked. |
| 2 | 8 Jan payroll forecast | partial | TradingView +67k vs Myfxbook +25k. Two blank feeds. No contributor median verified. |
| 2 | 8 Jan unemployment forecast | partial | Both populated calendars give 4.1%. A common poll median is unverified. |
| 2 | 8 Jan monthly earnings forecast | partial | TradingView +0.3% vs Myfxbook +0.2%. Timestamps and empty feeds in forecasts.csv. |
| 2 | Grade and holder impact | done | C. Fresh rates direction and matched controls pass. Both probability tests fail. Execution is reported separately. |
| 3 | Prior studies | done | Four public papers cover attention, growth and price news, TIPS and release details. None tests this exact gold condition. |
| 3 | D16 replication | done | 20/24, 36/52, 60/113 and next 11/24 reconcile to the dated scan. Refetched 1 Dec prices differ in size, with identical sign. |
| 3 | Silver | partial | Spot fell 11/16 in the original panel, 5/6 on added Dukascopy dates and 1/1 on HistData. On 1 Dec 2026 dated SI covers the remaining spot gap. Daily SLV covers 24/24. |
| 3 | Cash DXY | partial | Index marks cover 5/24 half-hours, DX futures 21/24, and a separately labelled OANDA reconstruction 24/24. |
| 3 | Five-year real yield | partial | US Treasury real constant-maturity changes on 24/24 dates. No public half-hour TIPS tape found. |
| 3 | ISM services | partial | 116 gold windows and 37 paired forecasts yield seven qualifying releases. No substitution for missing price forecasts. |
| 3 | Mirror case | done | 25 observed manufacturing headline misses with prices above poll, already in D16. |
| 3 | 10:01 execution | partial | 23 original-instrument paths. On 2 Nov 2026 only five-minute GC was available, so a whole spot leg is reported separately. |
| 3 | Fixed-rule chance | done | 20,000 shuffles on all observed dates and another 20,000 among headline beats, with exact checks. |
| 3 | Search adjustment | done | 20,000 synchronized permutations across D16 assets, windows, cutoffs and splits. |
| 3 | Joint 10% false-discovery rate | done | Unconditional rule enters the three-item correction after the search, giving q of 99.995%. |
| 3 | Headline size and Fed stage | done | 22 distinct pairs. Two post-cut dates lacked unused controls and remain visible. |
| 3 | Since 2020 | done | 17 cases, same anchors. |
| 3 | 0.5-point minimum | done | 16 cases with both surprises large enough, headline-only shown separately. |
| 3 | 1-point minimum | done | Eight cases with both surprises large enough, headline-only shown separately. |
| 3 | Exclude other 10:00 releases | done | Exact-time filter on the archived US calendar leaves two dates. Unlisted announcements may remain. |
| 3 | Within-window adverse and favourable moves | done | All 24 pre-release paths use complete intrabar highs and lows after USD 0.30/oz round trip. |
| 3 | 5 Jan headline consensus | partial | Two sourced calendar estimates disagree. No verified survey median. |
| 3 | 5 Jan prices consensus | partial | Two sourced calendar estimates disagree. No verified survey median. |
| 3 | GC vs 50 sessions | done | 29 Dec 2026 completed close and 50-session continuous mean. |
| 3 | GC vs 200 sessions | done | Same close and 200-session continuous mean. Unadjusted contract changes are background only. |
| 3 | Year-turn legs | done | No scored path crosses year-end. The closes used by same-day checks and both moving-average histories stay within their calendar years. |
| 3 | Contract roll | partial | Dated GC confirms zero to 10:30 and the next 13:30. Dated SI has zero. DX assumes zero, with one independent delivery ID per measured date. |
| 3 | Grade and holder impact | done | C. Mixed fresh evidence even with higher matched hit share. Both probability tests fail. |
