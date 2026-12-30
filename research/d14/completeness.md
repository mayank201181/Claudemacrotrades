# D14 · Coverage by request

**199 checks · 121 done · 74 partial · 4 not done.** Counts include the common requirements and one figure per topic. They measure delivery, not statistical confidence.

A completed comparison uses its stated sample. A partial row flags missing coverage, a material proxy or an unresolved input. A missing result means the required observation could not be established.

[01](topics/01.md) · [02](topics/02.md) · [03](topics/03.md) · [04](topics/04.md) · [05](topics/05.md) · [06](topics/06.md) · [07](topics/07.md) · [08](topics/08.md) · [09](topics/09.md) · [10](topics/10.md) · [11](topics/11.md) · [12](topics/12.md) · [Sources wanted](#sources-wanted)

## Common requirements

| Requested item | Status | Evidence or limitation |
|---|---|---|
| Verified task and scope | done | Fetched main, verified the supplied SHA-256 before reading. One draft branch and research/d14 files only. |
| Two priority topics first | done | Claims and restriction work committed first in 8ee95ee. Later claims revisions only refine current service status and gross exposure. |
| 28 December 2026 – 29 January 2027 calendar | done | Forward dates and tentative schedules distinguished from observed closes. [Ranked scan](stands_out.md). |
| Source dates and 22–25 December check | done | [Market dates](tables/market_dates.csv), topic audits and dated source receipts. Older or absent marks identified. No 26–28 Dec prices used. |
| Yahoo FX session dates | partial | Reference fixes or intraday session ends where possible. Earlier TWD vendor labels shifted back one weekday in topic 2 remain approximate. [Clock conventions](code/README.md). |
| Unresolved blanks | done | Keep explicit missing observations in the run. Flag or omit the affected window. Exchange calendars and sensitivity checks have coverage limits, especially on older venue histories. |
| Event universe and freeze | partial | Each topic records search and coverage before outcomes. The inventories are incomplete where archives or dates are missing. No post-result additions to event lists. |
| Release surprises, survey and own history | partial | Actual less survey. Separate prior dispersion by series. Continued surveys available only in the 2026 tail. Minutes have no numerical survey surprise. |
| Reaction horizons and controls | done | No release reactions beyond the next session within two calendar days. Other shocks use D0, +1, +2 with longer context identified separately. Episodes start at the qualifying close. |
| Year turns | done | Last observed local December close separates the two parts. Multiple turns in acquisitions are recorded individually. [Shared panel checks](tables/validation.csv). |
| C12 definition and matched references | done | All twelve have dated states, eligible controls, same-state controls, counts and ranked paths. Missing CFTC or other fields stay unknown. Instrument limitations below. |
| Thin cases and seasonal mechanisms | done | Dates and descriptive independent-draw probabilities for highlighted small groups. Mechanism given with source or labelled unknown. |
| Twelve short sections and figures | done | [Scan](stands_out.md) links detailed notes and tables. Twelve PNGs carry the window and denominators. |
| Eight-field digest | done | [Twelve records](codex_research.json). Unsupported extrapolations identified in why_rejected. |
| Frozen proposals for later work | done | [Three questions](confirm_candidates.md). No confirmation exercise run. |
| Reproducibility and validation | done | [Methods](code/README.md), [checks](code/verify.py), [receipts](tables/source_receipts.csv), [validation counts](tables/validation.csv). |

## 01 · [Claims system failures](topics/01.md)

[Main results](tables/01_releases.csv) · [Topic comparisons](tables/01_intraday_splits.csv) · [Nearest setups](tables/01_intraday_nearest.csv) · [State dates](tables/01_targets.csv) · [All C12 splits](tables/01_splits.csv) · [Rank before checking outcomes](tables/01_prior_nearest.csv) · [Complete paths ranked](tables/01_nearest.csv) · [Dated reactions](tables/01_state_paths.csv) · [Lookback legs](tables/01_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| State failures and delays inventory | partial | Four system changes, 23 storm-state labels, all dated DOL estimates and disaster notes in the available archive. No comprehensive state service log. |
| California and Nevada upgrades in 2013 | partial | All September releases plus two October releases and ETA 539 changes. Service start and restoration dates unverified. |
| Hurricanes and DOL disaster footnotes | partial | Five-week FEMA windows and each matched DOL hurricane note. Smaller storms and unmarked failures may be absent. |
| Fraud holds in 2020–21 | partial | Includes California estimates and revisions. Cannot isolate fraud holds from other causes. |
| Texas, Massachusetts and New York holidays | partial | Every matched estimate for each state and following advances. No official causation or holiday-delay ledger. |
| Cyberattacks and shutdown weeks | partial | Current public incident records, October 2013, 2018–19 and 2025 shutdown contexts. No normal release in the 2025 gap. |
| Release gaps and fixed roster | done | 01_calendar_audit, 01_events and 01_cases preserve the search and the unmatched dates. Current press checks do not extend the historical sample. |
| Initial claims versus consensus during and after | done | For the identified sample, FF and tail sources give 1,036 surveyed releases. First and second full weeks after transitions and after estimate runs are separate. |
| Continuing claims versus consensus during and after | partial | Only 30 TradingView pairs from 4 June through 23 December 2026. No earlier survey, historical national surprises unknown. |
| Separate standardisation and first vintages | partial | Own trailing three-year SD, minimum 12 earlier observations. FF initial first prints preferred. TradingView continued levels may include revisions. |
| State estimates, footnotes, revisions and catch-up | partial | Matched DOL archive, advance versus revised counts, later reporting and national calendar revisions. Filing and residence differences obscure exact catch-up. |
| Current official state availability | partial | The 19-state matrix indexes dated agency notices via the incident register, including phone-only Maine, paused new claims in Maryland and restored New Jersey. No direct state access or confirmed national loss. |
| Latest two releases, national results | done | 17 and 23 December initial and continued actual, survey and z. Excludes the duplicate empty 24 December placeholder. |
| Latest two releases, state tables and NSA changes | not done | 17 and 23 December DOL state tables outside allowlist. Latest available vintage is 10 December with state changes, status and notes. |
| Same-week historical state shares | done | 17 year turns using ETA 539, all 53 reporting areas in denominator. State and group weights with 53-area denominators. Last five turns for stress. |
| 31 December and January headline distortion | partial | Gross absence and held-flow scenarios through 28 January use historical mix and conversion proxies. 01_intake uses staggered disruption dates and separates year-end volumes. Actual estimation and backlog unknown. |
| Last December and first January releases | done | 19 completed Decembers and 20 Januaries from 2007, signed and absolute surprise versus all surveyed dates. 31 December 2026 pending. |
| Seasonal factors and story | partial | Story unknown. Historical SA to later-vintage NSA conversion proxy, no official vintage seasonal factors or isolated holiday mechanism. |
| TU, TY and EURUSD first 30 and 60 minutes | partial | Exact grids for 1,000–1,027 surveyed reactions per asset and window. Separate broad hourly proxy and daily fallback for gaps. |
| TU, TY and EURUSD to close and next | partial | NY 15:00 futures proxy and 17:00 FX. Missing intraday bars void a window. Daily D0 and next session within two calendar days. |
| Directional and absolute comparisons | done | 01_market_stats and 01_surprise_stats report unflagged and all surveyed bases with n alongside each group. |
| Pre-event splits | done | 01_intraday_splits supplements the daily state files with n, direction, signed and absolute medians and controls at each release clock. |
| Five nearest prior setups | done | 01_intraday_nearest applies C12 distance without conditioning on future availability. Groups with fewer than five show all available. |
| Year-turn windows | done | Separate daily return legs, pre-state lookback legs and Dec versus Jan held-flow contributions. Intraday windows remain on the same date. |
| [Chart 01](charts/t01.png) | done | Gross intake sensitivity versus national errors, five year turns. |

## 02 · [Known-start trade restrictions](topics/02.md)

[Main results](tables/02_windows.csv) · [Topic comparisons](tables/02_stats.csv) · [Nearest setups](tables/02_nearest.csv) · [State dates](tables/02_targets.csv) · [All C12 splits](tables/02_splits.csv) · [Rank before checking outcomes](tables/02_prior_nearest.csv) · [Complete paths ranked](tables/02_nearest.csv) · [Dated reactions](tables/02_state_paths.csv) · [Lookback legs](tables/02_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| US and China restrictions since 2017 with ≥5 calendar days of notice | partial | 61 frozen measures and 89 additional technical date pairs. Coverage by year and gaps in 02_coverage. No full official worldwide register. |
| Tariff inventory | partial | 39 main rows plus 151 GTA technical records. GTA files stop in 2025 Q2. Later dated chronologies are selective. |
| Export controls | partial | 12 technology or export rules including phased chip restrictions and China mineral licensing. Individual and third-country licences incomplete. |
| Entity listings | partial | 62 US listing documents checked. None reached five days between filing and first effective date. China list data lack systematic advance notice. |
| Investment bans | partial | Two executive orders and one Treasury outbound-investment rule. Later designations and enforcement actions incomplete. |
| Sanctions | partial | Seven dated Iran and Russia phases. No full global sanctions history. |
| Missing stretches and roster freeze | done | Year counts, 213-day longest internal gap, missing China years, source hashes and pre-price calendar pins. No additions after inspection. |
| Eight markets and December mark check | done | SOX, NDX, KOSPI, TAIEX, HSCEI, USDCNH, USDKRW, USDTWD checked on 22–25 Dec. End 24 Dec. ECB KRW and TWD daily dating are approximations. |
| Announcement D0, +1, +2 | partial | All eight local-session panels with signed and absolute returns. Some USDTWD gaps and uncertain statement times. |
| Between announcement and start | partial | Notice close to prior start close with equal-session controls and both year-turn legs. Missing observations invalidate some returns. |
| First start close, one more, +2 | partial | Nominal date inclusive, three cumulative windows and incremental second day. Missing USDTWD bars stay unknown. |
| US closures and smaller-move comparison | done | 8 shut and 48 open SOX first closes, one overlap. Matched notice and start D0 differences in 02_paired_summary with chance and controls. |
| Beijing action form and lag from notice or start | partial | 29 dated candidate actions. Twelve unique matches for 18 of 22 China-facing phases, with exact signed lags relative to implementation. Linkage is chronological. |
| Lag after legal signature | partial | Only three China-facing executive-order dates established as signature clocks. Filing dates are not substituted. |
| Chinese action reaction | done | All eight markets on 12 distinct actions at D0, +1 and +2, with earliest and latest D0 eligibility sensitivity and ordinary controls. |
| S.6088 calendar | partial | Dated public record and archive support presentment and conditional 2 Jan enactment after day ten. Outcome and precise implementation unverified. |
| Two Chinese trade-barrier probes | partial | 27 Dec archived report says findings to be revealed. Final texts, completion and remedy unverified. |
| C12 pre-event states | partial | Week, month, 50/200-day means, yields and relative RV. Direct leveraged-fund history only where available. 24 Dec proxy for the future setup. |
| Nearest five and subsequent paths | done | 02_nearest includes per-market and per-phase ranking to the 24 Dec state. |
| Ordinary bases, chance and turns | done | Window counts, direction, size, matched lags, last December close legs and sparse-case dates in linked tables. |
| [Chart 02](charts/t02.png) | done | Eight pairs of announcement and reopening closes. |

## 03 · [Chinese purchases of US farm goods](topics/03.md)

[Main results](tables/03_windows.csv) · [Topic comparisons](tables/03_returns.csv) · [Nearest setups](tables/03_nearest.csv) · [State dates](tables/03_targets.csv) · [All C12 splits](tables/03_splits.csv) · [Rank before checking outcomes](tables/03_prior_nearest.csv) · [Complete paths ranked](tables/03_nearest.csv) · [Dated reactions](tables/03_state_paths.csv) · [Lookback legs](tables/03_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| Threats, suspensions and cancellations since 2018 | partial | 14 adverse reports, 9 tariff cases, 7 repeats and 2 late recaps. Flash cancellations, private orders and a 668-day gap remain unresolved. |
| Chinese purchase pledges | partial | 16 pledges and reported commitments plus 3 support cases. Some terms and announcement clocks rely on US accounts. |
| Missing stretches and roster freeze | done | 03_coverage and 03_evidence, fixed digest, negative sales by crop week separately. No added cases after outcomes. |
| Bean, meal and corn D0 / +1 / +2 | partial | 51 / 50 / 50 paths per asset through 24 Dec. Continuous closes proxy settlements. Same-day news clocks uncertain. |
| USDBRL D0 / +1 / +2 | partial | 51 / 50 / 50 ECB reference cross paths through 24 Dec. Untimed news may follow fixing. |
| Brazilian export premium | not done | No comparable daily export premium in the public sources located. Regional farmgate and US basis are different markets. |
| First open to same and next settlement | partial | Both D0 and following open panels. 51 / 50 full opening paths per grain, 11 / 10 São Paulo hourly to ECB paths. After-close times partly inferred. |
| Did beans stay down or buy back | done | 03_buyback compares full and partial recovery, any bounce and both closes below prior level to ordinary declines. |
| Shipment split | done | China-specific cumulative exports since September with eight-day nominal lag and second-source check. Revisions and delayed publication possible. |
| Calendar-month split | done | News-month panels against sessions in that month. Most counts too small to interpret. |
| Checks and year-turn legs | done | 03_audit, 03_turns and 03_formation_turns. No event return straddles December. |
| C12 pre-event splits | partial | All four series, published leveraged funds for BRL only. No grain leveraged-fund history, some state gaps. |
| Nearest five setups | done | 03_nearest for four assets and both main groups against 24 Dec, with D0 / +1 / +2 paths. |
| Base rates and thin counts | done | All-session, matched month, shipped-bin and Monday bases. 03_returns and 03_buyback include ids and chance counts. |
| [Chart 03](charts/t03.png) | done | Soybean closes after adverse news and pledges, D0 through +2. |

## 04 · [Chip divergence and linked markets](topics/04.md)

[Main results](tables/04_closure.csv) · [Topic comparisons](tables/04_gap_splits.csv) · [Nearest setups](tables/04_gap_nearest.csv) · [State dates](tables/04_targets.csv) · [All C12 splits](tables/04_splits.csv) · [Rank before checking outcomes](tables/04_prior_nearest.csv) · [Complete paths ranked](tables/04_nearest.csv) · [Dated reactions](tables/04_state_paths.csv) · [Lookback legs](tables/04_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| Current five-session verification and distribution or split | done | 17–24 Dec prices, 21 Dec $1.242 SMH distribution and independently reconstructed adjustment. SOX −4.291%, SMH adjusted −3.938%, S&P +3.256%. |
| 1995–2026 event universe and gap audit | done | 8,049 complete S&P and SOX dates. SMH from June 2000. Frozen 36 fixed dates, 26 episodes, one open. |
| Separate SOX, SMH, union and scaled screens | done | First hit after five quiet closes, 20-clear sensitivity. Fixed plus prior 252-gap p90 and p95. Distinct SMH raw check. |
| Which side closes within 5 US sessions | done | Chip/S&P restoration timing, contribution, resets and deadline status versus opposite weeks and all large lags. |
| Which side closes within 20 US sessions | done | Same measures through +20. Cumulative and retained counts separated. Live case excluded. |
| KOSPI, TAIEX and Nikkei follow-through | partial | Formation plus local +1,2,3,5,10,20, first sign and one-sigma lags. KOSPI from Dec 1996, TAIEX July 1997, blanks invalidate paths. Tokyo 25 Dec observed separately. |
| USDKRW and USDTWD follow-through | partial | ECB KRW spot crosses from 1999 with independent H.10 history to 1995. TWD H.10, then NY noon hourly. Missing marks retained. |
| Equal-weight S&P follow-through | partial | Exact price index since Dec 2006. RSP price and adjusted histories since May 2003. No earlier reconstruction. |
| Timing and delay across peers | done | Every local clock anchored to its latest mark by US signal, subsequent own-venue closes. First sign and prior one-daily-sigma tests. |
| S&P, DXY and 10y relative to 50-day means | done | Strictly prior and signal-date marks, all 50 observations required. 24 Dec S&P crossover identified. |
| 2s10s sign and one-year median | done | Official Treasury yields. Positive and above preceding 252-mark median tested separately. |
| VIX and MOVE relative to one-year medians | partial | VIX covered. MOVE starts Nov 2002, 63 blank slots and incomplete 252-session windows remain unknown. |
| Layers and post-2015 comparison | done | 04_layers and 04_eras, each filter, matching combinations, eligible-denominator change, opposite state and matched controls. Only one completed strict episode since 2015. |
| C12 pre-event splits and gap-specific split | done | Dated 23 Dec targets, prior-session levels, full asset distributions plus direct SOX and S&P state splits for gap outcomes. Funds where represented. |
| Nearest five past setups | partial | Five analogues for all principal gap comparisons and all p90 and p95 assets. Four fixed TAIEX matches clear C12 state coverage. Other single-instrument gaps disclosed in tables. |
| Ordinary bases and thin cases | done | All eligible opposite weeks, episode sensitivity, large lags, all individual trading-date returns and thin-sample dates with descriptive chance. |
| Year-turn separation | done | 04_turns includes formation, full recovery date and forward legs for US and linked assets. Shared C12 formation turns separate. |
| [Chart 04](charts/t04.png) | done | Narrowing versus full and sustained recovery at +5 and +20. |

## 05 · [Volatility and tail pricing](topics/05.md)

[Main results](tables/05_summary.csv) · [Topic comparisons](tables/05_risk_states.csv) · [Nearest setups](tables/05_risk_nearest.csv) · [State dates](tables/05_targets.csv) · [All C12 splits](tables/05_splits.csv) · [Rank before checking outcomes](tables/05_prior_nearest.csv) · [Complete paths ranked](tables/05_nearest.csv) · [Dated reactions](tables/05_state_paths.csv) · [Lookback legs](tables/05_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| Current VIX, VVIX and SKEW tests | done | 05_current verifies 22–24 Dec closes and thresholds. 23 Dec alone hit all three, 24 Dec met two. Christmas closed. |
| Coverage, missing stretches and date freeze | done | NYSE calendar and releases checked before outcomes. Two unfilled index dates invalidate 252 sessions each, neither can hide a triple. Event, signal and release digests checked. |
| Three conditions singly and jointly | done | Inclusive and exclusive singles, all pairs, triple and wider versions in 05_summary. One strict observation, no mature strict path. |
| S&P 500 drawdown over 5 and 10 sessions | done | 05_paths includes worst peak-to-trough and worst close from entry. Daily closes only. |
| VIX over 5 and 10 sessions | done | Starting, end, highest close, percentage and point change on each complete path. |
| Realised versus implied, both horizons | done | Trading-day RV against VIX and calendar-day RV against VIX9D–VIX total variance interpolation from 2011. Matched sample counts. |
| Holiday weeks apart | done | Weeks with a full XNYS closure, other weeks, and holiday by calendar interaction at both horizons. Two Christmas episodes account for all five large holiday drawdowns after A. |
| Scheduled shocks within ten days apart | done | CPI, payrolls, scheduled FOMC and minutes within 1–10 calendar days. Separate definition excluding minutes. Actual release dates approximate prior schedules. |
| One-month 95 put, call spread and nothing | done | Model marks at +5, +10 and synthetic expiry. 100/105 call spread, flat alternative, model sensitivity and a 23–24 Dec SPY proxy check. No executable historical chain. |
| Year-turn splits and forward windows | done | 05_clock, 05_turns, 05_expiry_paths, 05_formation_legs and shared 05_formation_turns. Options keep original strikes. |
| C12 pre-event split | done | Prior SPX and VIX state, yield and TFF slices in 05_splits and matched risk metrics in 05_risk_states. Missing disclosures excluded. |
| Five nearest past states | done | 05_nearest and 05_risk_nearest with both 22 and 23 Dec states, including all-day context matches. No prior triple, thinner groups show all available. |
| Comparable bases, counts and THIN cases | done | 05_summary pairs each statistic with comparable dates and gives thin dates and nominal independent binomial counts. Clustered paths limit inference. |
| [Chart 05](charts/t05.png) | done | Median S&P drawdowns through +5 and +10. |

## 06 · [Asian currency dispersion](topics/06.md)

[Main results](tables/06_baskets.csv) · [Topic comparisons](tables/06_pool_setup.csv) · [Nearest setups](tables/06_nearest.csv) · [State dates](tables/06_targets.csv) · [All C12 splits](tables/06_splits.csv) · [Rank before checking outcomes](tables/06_prior_nearest.csv) · [Complete paths ranked](tables/06_nearest.csv) · [Dated reactions](tables/06_state_paths.csv) · [Lookback legs](tables/06_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| Current premise and record highs | done | 24 December levels, dated peaks, month-to-date and prior 21 marks for all eight. |
| Monthly top-decile gap and thirds since January 2005 | partial | 263 completed months checked before outcomes, 252 complete. Twelve TWD blanks exclude 11 months. |
| 5 and 20 sessions by strong and weak leg, gap closure | partial | All included paths dated. One weak-side and paired window lost to December 2018 TWD blank. |
| Oil and current-account splits | done | EIA spot and Yahoo futures plus prior-year WEO balances. Revised data and shared exposures limit attribution. |
| Defence by reserve declines | partial | Three prior reserve histories. Reserve changes do not identify intervention. |
| Defence by rate increases | partial | Six domestic policy-rate histories, with changes dated to formation. |
| Administrative defence and dollar sales | partial | Seven rule histories and selected intervention announcements. No consistent signed volume series. |
| Total return using one-month implied yields | not done | Matched implied forwards missing. Separate six-currency policy accrual sensitivity only. |
| C12 pre-event splits | partial | All eight spot histories, with USD two-year control. No matched leveraged-fund series. |
| Five nearest prior setups | done | Five comparisons for each of 24 side or joint groups. Individual conditioning cells can be smaller. |
| Comparable bases and thin counts | done | All comparable same-leg, same-condition controls beside medians and counts. Dated small cells in CSV. |
| Year-turn split | done | December and January legs for mark paths, accrual and lookbacks. Oil turns separately dated. |
| [Chart 06](charts/t06.png) | done | Strong, weak and paired local currency outcomes. |

## 07 · [CFETS highs and subsequent fixes](topics/07.md)

[Main results](tables/07_matched.csv) · [Topic comparisons](tables/07_splits.csv) · [Nearest setups](tables/07_nearest.csv) · [State dates](tables/07_targets.csv) · [All C12 splits](tables/07_splits.csv) · [Rank before checking outcomes](tables/07_prior_nearest.csv) · [Complete paths ranked](tables/07_nearest.csv) · [Dated reactions](tables/07_state_paths.csv) · [Lookback legs](tables/07_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| Every one-year high from 2015 | partial | 73 weekly and month-end highs, 13 episode starts. 40 reconstructed highs. Pre-Feb 2018 components incomplete. 2015 is the initial lookback. |
| Coverage and frozen dates | done | 674 grid rows, expected dates checked, event and policy digests fixed before outcomes. 25 Dec basket unavailable. |
| Next fixing versus market estimate | partial | Actuals, mirrored Reuters estimates from 2024 and pre-fix wire cross-check since July 2026. First five fixes, missing estimates kept blank. Official factor unobservable. |
| USDCNH, EURCNH and CNHJPY D0 / +1 / +2 | done | All 73 paths including matching SGDCNH. Index observation date, next NY close and two subsequent closes. Delayed-entry comparison included. |
| Current flat USD and stronger crosses | done | 21 matched NY sessions ending 24 Dec and prior state for all highs. 42 comparable highs. |
| Official remarks and rule changes | partial | 45 archived dates across guidance, remarks, deposit steps, rules and index weights. Press coverage thinner in 2024–25. |
| FX deposit reserve steps | done | Six announcement and effective date pairs since 2015, levels and 7 / 28-day speeds. |
| Level or speed of action | partial | Policy rates over 7 / 28 days by speed and level. Three hikes and overlapping windows limit interpretation. |
| 22–25 Dec checks and turns | done | 07_audit, 07_turns, 07_pre_cross_legs, 07_fix_turns and 07_formation_turns retain end dates and calendar splits. |
| C12 pre-event states | partial | Price, trend, yields and relative volatility. No usable leveraged-fund history. Intermittent prior blanks invalidate affected states. |
| Five nearest setups | done | 07_nearest by pair and group from the 24 Dec state. |
| Base rates and thin counts | done | 07_matched uses the Friday and month-end grid. 07_splits uses all NY sessions. Regime checks compare within-year. |
| [Chart 07](charts/t07.png) | done | First and repeat highs at 3, 5 and 20 subsequent closes. |

## 08 · [Fed minutes](topics/08.md)

[Main results](tables/08_retention.csv) · [Topic comparisons](tables/08_intraday_splits.csv) · [Nearest setups](tables/08_intraday_nearest.csv) · [State dates](tables/08_targets.csv) · [All C12 splits](tables/08_splits.csv) · [Rank before checking outcomes](tables/08_prior_nearest.csv) · [Complete paths ranked](tables/08_nearest.csv) · [Dated reactions](tables/08_state_paths.csv) · [Lookback legs](tables/08_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| December meeting, hike and multiple-dissent coverage | done | 176 distinct published dates. D12 dates reconciled to Fed calendars, FF from 2007, C12 actions and named directive dissenters. Co-published calls counted once. |
| Current meeting and scheduled release | done | 9 December 2026 decision +25 bp, 12–0. 30 December 14:00 NY scheduled and excluded from outcomes. |
| List gaps before outcomes | done | Eight focal meetings per decision year 2005–26, no gap over 60 days, 2004 December decision included by publication date. |
| 14:00 publication timestamp | partial | 2005 nominal. Three conflicts and 10 April 2013 early release daily only. |
| TU and TY 30 and 60 minutes | partial | Exact endpoint M5 and H1 with unknown intervals retained. Same-day 15:00 settlement proxy equals 60-minute mark. |
| S&P 500 and DXY 30 and 60 minutes | partial | Cash SPX from 2010. USD index bid proxy from 2018 then Yahoo. Earlier daily only. |
| Same-day and next close | partial | Daily and exact intraday paths where available. Next capped at two calendar days. Missing bars invalidate paths. |
| First move retained or extended | done | 08_retention reports nonzero first signs, 30 and 60 minute retention, daily fallback and extension with controls. |
| Ordinary release comparisons and base rates | done | Signed and absolute medians and positive counts versus 109 ordinary and all 176 releases as available at each clock. |
| Hawkish versus same-meeting press conference | done | 94 paired texts, reproducible directional sentence counts against Chair and separate opening-only comparison. No numeric consensus. |
| C12 pre-event splits | done | 08_intraday_splits includes n and base for all states, same-day and next, plus shared daily splits. |
| Five nearest state matches | done | 08_intraday_nearest lists ranked states, coverage and subsequent results. Daily fallback retained where clock missing. |
| Turn windows and holiday mechanism | done | Legs separated. One prior 26–31 December publication, story unknown. |
| [Chart 08](charts/t08.png) | done | Futures sign retention by meeting type. |

## 09 · [Treasury auctions](topics/09.md)

[Main results](tables/09_marks.csv) · [Topic comparisons](tables/09_auction_splits.csv) · [Nearest setups](tables/09_auction_nearest.csv) · [State dates](tables/09_targets.csv) · [All C12 splits](tables/09_splits.csv) · [Rank before checking outcomes](tables/09_prior_nearest.csv) · [Complete paths ranked](tables/09_nearest.csv) · [Dated reactions](tables/09_state_paths.csv) · [Lookback legs](tables/09_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| Historical 2y, 5y and 7y sale list and gaps | done | 784 advance-announced nominal auctions, 37 after Christmas. Fiscal Data plus TreasuryDirect archives checked against a second export. Explicit gap and frequency checks. |
| Actual 2026 dates, sizes and bid clocks | done | 23 Dec TreasuryDirect notice records confirm 28 Dec 2y $69bn at 11:30 NY, 5y $70bn at 13:00 and 29 Dec 7y $44bn at 13:00. TV 2y clock is late. Jan calendar separate. |
| Stop or tail against best public pre-auction yield | partial | All 784 stops against prior Treasury par mark. 760 futures-updated estimates, 657 with verified bid clock. No authenticated when-issued series. |
| Bid-to-cover versus five prior sales | done | All 37 holiday comparisons, 779/784 total. No five prior 7y sales at restart. |
| Dealers versus five prior sales | partial | 31/37 holiday comparisons and 647/784 overall. Accepted competitive awards split absent before Apr 2008. Five prior observations required. |
| Yield change into sale | partial | 36/37 holiday prebid estimates. Separate futures check and 37 observed prior close to stop changes. |
| Auction close, next close and second following close | done | 784/784 official Treasury observations, D0 and cumulative +1/+2, separate stop and incremental next legs. |
| Fed raising versus other | done | Prior scheduled decision strictly before sale, last-move 92-day sensitivity and same-regime references. |
| Ordinary and all-sales base rates | done | Same-tenor controls, ordinary and regime-matched counts in 09_summary. |
| C12 pre-event splits | done | 09_auction_splits includes volume, proxy gaps, price windows and matched controls. No 7y futures positioning. |
| Nearest five past setups | done | 09_auction_nearest includes all, holiday and holiday after hikes with outcomes. |
| Year-turn and seasonal mechanism | done | No D0 or next-day crossing. Eight +2 legs separated in 09_marks. Common settlement observed, mechanism unknown. |
| [Chart 09](charts/t09.png) | done | Auction sequence versus other two-year sales. |

## 10 · [Changes in tightening guidance](topics/10.md)

[Main results](tables/10_responses.csv) · [Topic comparisons](tables/10_matched.csv) · [Nearest setups](tables/10_korea_nearest.csv) · [State dates](tables/10_targets.csv) · [All C12 splits](tables/10_splits.csv) · [Rank before checking outcomes](tables/10_prior_nearest.csv) · [Complete paths ranked](tables/10_nearest.csv) · [Dated reactions](tables/10_state_paths.csv) · [Lookback legs](tables/10_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| Statement and annual plan removals in Asia and G10, 2005–26 | partial | 385 paired decisions across seven banks after gap review. Annual plans, other banks, early Asia and recent releases incomplete. |
| Current BoK case and prior hike | partial | ECOS confirms 26 November hike and 24 December KTB. Secondary reports distinguish the prior annual plan from the November decision. No authenticated plan text. D0 pending. |
| Local government yields at D0, +1 and +2 | partial | All 18 at D0, 17 at +1 and +2. India 2y blank on 10 October 2024. Local marks and 22–25 December checks in [10_marks.csv](tables/10_marks.csv). |
| Currency and equity index at D0, +1 and +2 | done | Both legs for all 18 captured decisions, local appreciation sign and dates in [10_responses.csv](tables/10_responses.csv). |
| Direction and months to next move, one more hike | done | 17 resolved, RBA November 2026 censored. Hold and hike-day panels, duplicate-cycle sensitivity. |
| Comparable dates and ordinary meetings | done | [10_matched.csv](tables/10_matched.csv) and [10_next.csv](tables/10_next.csv) show all paired same-action controls and ordinary subset. |
| Pre-event splits and leveraged funds | partial | Local rates and asset panels with common C12 supplement. Blank states preserved. Short Indian history and some TFF unavailable. |
| Nearest five prior setups | partial | [10_korea_nearest.csv](tables/10_korea_nearest.csv) uses latest Korean marks, [10_rate_nearest.csv](tables/10_rate_nearest.csv) and shared C12 files for covered instruments. Some stale yields and sparse state coverage. |
| Year-turn legs | done | Calendar wait broken out by year in [10_decisions.csv](tables/10_decisions.csv), cross-year formation legs in [10_local_turns.csv](tables/10_local_turns.csv) and response dec and jan columns. |
| [Chart 10](charts/t10.png) | done | Local yield reactions by horizon. |

## 11 · [Cross-border takeovers](topics/11.md)

[Main results](tables/11_peer_paths.csv) · [Topic comparisons](tables/11_peer_splits.csv) · [Nearest setups](tables/11_peer_nearest.csv) · [State dates](tables/11_targets.csv) · [All C12 splits](tables/11_splits.csv) · [Rank before checking outcomes](tables/11_prior_nearest.csv) · [Complete paths ranked](tables/11_nearest.csv) · [Dated reactions](tables/11_state_paths.csv) · [Lookback legs](tables/11_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| USD3bn Asian control-deal universe since 2003 | partial | Two Japanese control bids for India and Philippine assets. A separate Indian minority stake is outside the pool. No verified event dates for Thai or Indonesian targets or for Korean, Chinese or Gulf buyers. |
| 40 largest Japanese outbound acquisitions | partial | 40 public candidates with heterogeneous valuations. No defensible top-40 ranking. 36 dated announcement cases. |
| Event freeze and missing years | done | [11_ledger.csv](tables/11_ledger.csv) and [11_gaps.csv](tables/11_gaps.csv) fixed before reaction join. No announcements in 2003–05, 2009, 2013 and 2020. Search and exclusions in topics/11.md. |
| Target and buyer versus regional peers at announcement D0, +1 and +2 | done | [11_peer_paths.csv](tables/11_peer_paths.csv) shows both legs from last pre-fix on 36 dated announcements. [11_peer_stats.csv](tables/11_peer_stats.csv) compares USD, non-USD, ex-US and cash subsets. Exact release clocks uncertain. |
| Announcement to completion | partial | Ten pairs with both dates. Other 8-K, notice and deregistration endpoints expressly separate. Full December segments in [11_peer_turns.csv](tables/11_peer_turns.csv). |
| Completion D0, +1 and +2 and ten sessions round closing | partial | Six documented and five secondary close dates. C−5 to C+5 and both ten-session wings plus ±10. Dated filing proxies separate. |
| Open-offer payment windows | not done | Ranbaxy launch was delayed. No reliable exact open-offer payment date retrieved. |
| Cash, shares and hedge disclosures | partial | Terms in [11_ledger.csv](tables/11_ledger.csv). Cash, mixed structure and uncertain cases retained. Nippon Steel forwards disclosed without dates or notionals. No presumption of unhedged exposure. |
| Size vs daily BIS spot on both currencies | partial | [11_turnover.csv](tables/11_turnover.csv) uses published gross amounts over one April 2025 BIS spot day. PHP unavailable, scale is retrospective. |
| Pre-event splits and n for each leg | done | [11_peer_state.csv](tables/11_peer_state.csv) and [11_peer_splits.csv](tables/11_peer_splits.csv). C12 across both legs through the prior ECB fix. Earlier US two-year rate and available TFF only, USD index proxy. |
| Nearest five setups per currency | partial | [11_peer_nearest.csv](tables/11_peer_nearest.csv) contains five buyer analogues per stage and available target matches, fewer where a target has little history. USDJPY separately. |
| All-date bases, chance and thin dates | done | [11_peer_stats.csv](tables/11_peer_stats.csv) and [11_peer_splits.csv](tables/11_peer_splits.csv) have direction, median, same-pair and duration controls and explicit dates. Binomial chance is illustrative. |
| 22–25 December checks, clocks and year-turn separation | done | [11_fix_audit.csv](tables/11_fix_audit.csv) verifies 14 currencies including reference legs. [11_peer_turns.csv](tables/11_peer_turns.csv) and [11_peer_state_turns.csv](tables/11_peer_state_turns.csv) show every crossing in pieces. ECB calendar only. |
| [Chart 11](charts/t11.png) | done | Peer-relative announcement and completion counts. |

## 12 · [Year-end lows](topics/12.md)

[Main results](tables/12_summary.csv) · [Topic comparisons](tables/12_pre_matches.csv) · [Nearest setups](tables/12_closest.csv) · [State dates](tables/12_targets.csv) · [All C12 splits](tables/12_splits.csv) · [Rank before checking outcomes](tables/12_prior_nearest.csv) · [Complete paths ranked](tables/12_nearest.csv) · [Dated reactions](tables/12_state_paths.csv) · [Lookback legs](tables/12_formation_turns.csv)

| Requested item | Status | Evidence or limitation |
|---|---|---|
| Five asset groups and 1990–2026 history | partial | 69 instruments across 88 series segments. 23,700 valid of 30,166 candidate months. [12_coverage.csv](tables/12_coverage.csv) and [12_gaps.csv](tables/12_gaps.csv) give all start, end and missing stretches. Cocoa and six overseas bond futures are archive only. Bitcoin starts in 2014. |
| Inspect and freeze bottom tenth at month ends | done | [12_signal.csv](tables/12_signal.csv) SHA-256 checked before outcomes. 252 slots or 365 for bitcoin, inclusive close range, 236 lows among 1,929 Decembers in 1990–2025 and 2,582 other lows through November 2026. |
| 22–25 Dec checks and FX clocks | done | [12_coverage.csv](tables/12_coverage.csv) and market_dates.csv. 62 current marks through 23–25 December. Fed and ECB reference dates, TWD extends with New York hourly data. [12_closures.csv](tables/12_closures.csv) flags proxy calendars. |
| Current gold, silver, copper and AUD | done | [12_current.csv](tables/12_current.csv) gives marks, range, threshold and distance. Gold and silver inside, copper and AUD outside at 24 December. December 2026 is provisional only. |
| Last December close through local sessions 5 and 20 | done | [12_paths.csv](tables/12_paths.csv) and [12_unknown.csv](tables/12_unknown.csv). All 236 lows have both returns. Comparison panel omits 7 and 37 unresolved outcomes at +5 and +20 respectively. [12_sensitivity.csv](tables/12_sensitivity.csv) checks February spills. |
| Year-turn legs | done | [12_paths.csv](tables/12_paths.csv) shows end-December and remaining legs. [12_pre_turns.csv](tables/12_pre_turns.csv) and [12_range_turns.csv](tables/12_range_turns.csv) cover backward windows. Entry at final December close implies zero first leg. |
| Control frequencies, medians and denominator checks | done | [12_summary.csv](tables/12_summary.csv), [12_per_asset.csv](tables/12_per_asset.csv) and [12_roll.csv](tables/12_roll.csv) compare lows at other month ends and all eligible December marks. Same-contract sensitivity only for the archived panel. |
| December direction and prior DXY versus 50-session mean | done | [12_conditioned.csv](tables/12_conditioned.csv) includes both horizons, individual and joint cuts with matched controls. [12_by_month.csv](tables/12_by_month.csv) gives equal-weight calendar baskets. |
| Pre-event price, trend, yield and volatility | done | [12_pre_matches.csv](tables/12_pre_matches.csv) and [12_splits.csv](tables/12_splits.csv). Historical state ends one mark before formation. Unavailable fields are excluded from their splits only. |
| CFTC leveraged funds | partial | 41 of 236 low observations have matched published net positions. TFF mapping where available, no commodity managed-money substitution. [12_pre.csv](tables/12_pre.csv) and [12_pre_matches.csv](tables/12_pre_matches.csv). |
| Five nearest setups and outcomes | done | [12_closest.csv](tables/12_closest.csv) covers all 62 current instruments, five all-December matches each. 52 have one or more prior low Decembers. Short sets retained, including only four for gold. [12_nearest.csv](tables/12_nearest.csv) separates source histories. |
| Tax-loss story, thin cases and D07 / D13 comparison | done | topics/12.md links the original drafts and NBER w6616. No direct flow attribution. Dates, counts and illustrative binomial tails accompany small cells. |
| [Chart 12](charts/t12.png) | done | Median +20 returns by asset class, December versus other month lows. |

## Sources wanted

[Failed requests and affected URLs](tables/sources_unavailable.csv) · [Successful public source receipts](tables/source_receipts.csv) · [Series dates](tables/market_dates.csv)

The request log covers the shared downloader. The topic notes also identify missing public histories, inaccessible official hosts and sources that returned no usable dates. None of these gaps was treated as a zero observation.

- [01 · Claims system failures](topics/01.md) — DOL 17 and 23 Dec state releases and footnotes, direct state restoration pages, earlier fraud holds, continued surveys, seasonal factors and missing futures or FX intervals. FRED 503 and Dukascopy 429.
- [02 · Known-start trade restrictions](topics/02.md) — Complete US and Chinese notice, signature, implementation and response records, bill status and both probe texts. NBER w29315 returned 403.
- [03 · Chinese purchases of US farm goods](topics/03.md) — Shipment-matched Paranaguá basis, official CBOT settlements and first news clocks. Yahoo SAS=F and 6L=F lacked usable timestamps.
- [04 · Chip divergence and linked markets](topics/04.md) — Earlier linked equity and MOVE histories, historical exchange calendars, official FX reference marks through December.
- [05 · Volatility and tail pricing](topics/05.md) — Direct Cboe VIX, VVIX and SKEW CSVs returned 403. SPX bid/ask surfaces, historical schedules and two missing index observations.
- [06 · Asian currency dispersion](topics/06.md) — All-eight reserve series, intervention volumes and dated one-month forwards or NDF points. FRED TRESEG requests returned 503.
- [07 · CFETS highs and subsequent fixes](topics/07.md) — First-release CFETS history, pre-2024 fixing expectations, 25 Dec tracker and CCTV coverage, official PBoC and SAFE directions.
- [08 · Fed minutes](topics/08.md) — Fed publication clocks in 2005 and three disputed releases, missing Treasury bars, pre-2010 SPX and longer cash DXY intraday history.
- [09 · Treasury auctions](topics/09.md) — TreasuryDirect originals, dealer shares and timing before April 2008, same-CUSIP when-issued yields at the bid cutoff and missing futures observations.
- [10 · Changes in tightening guidance](topics/10.md) — Original Korean annual plans and complete Asia/G10 statement pairs, especially absent Japanese, New Zealand, Swiss and Nordic coverage. Longer Indian curve. BIS Korea and FRED CAD returned 503.
- [11 · Cross-border takeovers](topics/11.md) — Ranked outbound deals, regional issuer notices, payment dates, staged acquisitions, PHP spot turnover, hedge dates and financing amounts.
- [12 · Year-end lows](topics/12.md) — Exchange calendars and continuous contract history, foreign bond coverage past March 2024 and directly measured tax flows. Yahoo CC=F supplied no usable timestamps.

Other missing Yahoo histories include DX=F, ^HSTECH and ^SPXEWTR (404) and the daily CNH=X record without usable timestamps. The studies identify where a different index, reference fixing or intraday series supplies the observable instead.
